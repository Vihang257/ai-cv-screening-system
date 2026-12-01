import logging
import time
from google import genai
from google.genai import types
from src.config import settings
from src.models import (
    CandidateResult,
    EvaluationBreakdown,
    ExtractedCV,
    LLMEvaluationOutput,
)

logger = logging.getLogger("cv_screener.evaluator")

# Deterministic scoring weights summing to 1.0
WEIGHTS = {
    "skills_score": 0.30,
    "experience_score": 0.25,
    "projects_score": 0.20,
    "education_score": 0.10,
    "overall_relevance_score": 0.15,
}


def _compute_weighted_score(scores: EvaluationBreakdown) -> float:
    total = (
        scores.skills_score * WEIGHTS["skills_score"]
        + scores.experience_score * WEIGHTS["experience_score"]
        + scores.projects_score * WEIGHTS["projects_score"]
        + scores.education_score * WEIGHTS["education_score"]
        + scores.overall_relevance_score * WEIGHTS["overall_relevance_score"]
    )
    return round(total, 2)


def _determine_category(
    overall_score: float,
    email: str,
    extracted_text_len: int,
    shortlist_threshold: int,
    manual_threshold: int,
) -> tuple[str, str]:
    """
    Deterministically categorize candidate and note any edge-case flags.
    """
    if extracted_text_len < 80:
        return "Manual Review", " [Flagged: Insufficient readable text extracted from CV.]"

    if overall_score >= shortlist_threshold:
        if not email or "@" not in email or email.lower() == "not found":
            return (
                "Manual Review",
                " [Flagged: Strong profile match, but valid email address could not be extracted for automated outreach.]",
            )
        return "Shortlisted", ""

    if overall_score >= manual_threshold:
        return "Manual Review", ""

    return "Rejected", ""


def evaluate_cv(
    raw_text: str,
    job_description: str,
    file_name: str,
    file_hash: str,
    extraction_method: str,
    api_key: str,
    model_name: str,
    shortlist_threshold: int = settings.SHORTLIST_THRESHOLD,
    manual_threshold: int = settings.MANUAL_REVIEW_THRESHOLD,
) -> CandidateResult:
    """
    Uses Gemini structured JSON output to extract CV fields and semantically evaluate
    candidate suitability against the Job Description.
    """
    if not api_key:
        raise ValueError("Gemini API key is missing. Add it in .env or the sidebar.")

    if len(raw_text.strip()) < 40:
        logger.warning("Insufficient text (%d chars) in '%s'. Routing to Manual Review.", len(raw_text.strip()), file_name)
        empty_info = ExtractedCV(
            candidate_name="Unknown",
            email="Not Found",
            phone="Not Found",
            education=[],
            technical_skills=[],
            work_experience=[],
            total_years_experience=0.0,
            projects=[],
        )
        zero_scores = EvaluationBreakdown(
            skills_score=0,
            experience_score=0,
            projects_score=0,
            education_score=0,
            overall_relevance_score=0,
        )
        return CandidateResult(
            file_name=file_name,
            file_hash=file_hash,
            extraction_method=extraction_method,
            raw_text_preview=raw_text[:400],
            extracted_info=empty_info,
            scores=zero_scores,
            overall_score=0.0,
            category="Manual Review",
            relevant_matched_skills=[],
            missing_critical_requirements=["Readable CV content"],
            reasoning="Could not extract sufficient readable text from the uploaded file. Please review manually.",
        )

    client = genai.Client(
        api_key=api_key,
        http_options=types.HttpOptions(api_version="v1beta"),
    )

    prompt = f"""
You are a senior technical recruiter and engineering hiring manager.
Analyze the following extracted CV text against the provided Job Description (JD).

Evaluation Guidelines:
1. Extract all candidate details accurately. Do NOT fabricate missing fields (use "Not Found" if absent).
2. Perform SEMANTIC evaluation, not superficial keyword matching:
   - Understand transferable skills and equivalent technologies (e.g., Flask/Django experience is relevant to FastAPI; AWS/GCP experience transfers well across cloud stacks).
   - Assess depth of projects and real-world engineering impact, not just buzzwords.
   - Compare years of relevant experience and educational background fairly against JD expectations.
3. Score each pillar objectively from 0 to 100:
   - 80-100: Strong match / exceeds expectations
   - 60-79: Good match / minor gaps
   - 40-59: Partial or transferable match / borderline
   - 0-39: Unrelated background / major gaps
4. Provide a concise, evidence-based reasoning summary citing specific strengths or gaps.

=== JOB DESCRIPTION ===
{job_description}

=== EXTRACTED CV TEXT ===
{raw_text}
"""

    last_error = None
    parsed_output = None

    logger.info("Sending '%s' to Gemini (model=%s, api_version=v1beta)...", file_name, model_name)

    # Retry loop for transient rate limits on free tier
    for attempt in range(3):
        try:
            response = client.models.generate_content(
                model=model_name,
                contents=prompt,
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    response_schema=LLMEvaluationOutput,
                    temperature=0.1,
                ),
            )
            parsed_output = LLMEvaluationOutput.model_validate_json(response.text)
            break
        except Exception as exc:
            last_error = exc
            if "429" in str(exc) or "RESOURCE_EXHAUSTED" in str(exc):
                wait_sec = 3 * (attempt + 1)
                logger.warning("Rate limited on '%s' (attempt %d/3). Retrying in %ds...", file_name, attempt + 1, wait_sec)
                time.sleep(wait_sec)
            else:
                logger.exception("Gemini API call failed for '%s'", file_name)
                raise exc

    if parsed_output is None:
        raise RuntimeError(f"Gemini evaluation failed after retries: {last_error}")

    overall_score = _compute_weighted_score(parsed_output.scores)
    category, flag_note = _determine_category(
        overall_score=overall_score,
        email=parsed_output.extracted_info.email,
        extracted_text_len=len(raw_text.strip()),
        shortlist_threshold=shortlist_threshold,
        manual_threshold=manual_threshold,
    )

    logger.info(
        "Evaluated '%s' -> Candidate: %s | Score: %.2f | Category: %s",
        file_name,
        parsed_output.extracted_info.candidate_name,
        overall_score,
        category,
    )

    return CandidateResult(
        file_name=file_name,
        file_hash=file_hash,
        extraction_method=extraction_method,
        raw_text_preview=raw_text[:500],
        extracted_info=parsed_output.extracted_info,
        scores=parsed_output.scores,
        overall_score=overall_score,
        category=category,
        relevant_matched_skills=parsed_output.relevant_matched_skills,
        missing_critical_requirements=parsed_output.missing_critical_requirements,
        reasoning=parsed_output.reasoning + flag_note,
    )