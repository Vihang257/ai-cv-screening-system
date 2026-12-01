from typing import List, Literal, Optional
from pydantic import BaseModel, Field


class ExtractedCV(BaseModel):
    candidate_name: str = Field(description="Full name of the candidate, or 'Unknown'")
    email: str = Field(description="Email address of the candidate, or 'Not Found'")
    phone: str = Field(description="Contact phone number, or 'Not Found'")
    education: List[str] = Field(description="List of degrees, institutions, and graduation years")
    technical_skills: List[str] = Field(description="Extracted technical skills, languages, frameworks, tools")
    work_experience: List[str] = Field(description="Summarized roles, companies, durations, and key responsibilities")
    total_years_experience: float = Field(description="Estimated total relevant years of work experience (numeric)")
    projects: List[str] = Field(description="Key projects mentioned in the CV")


class EvaluationBreakdown(BaseModel):
    skills_score: int = Field(ge=0, le=100, description="Score 0-100 for required technical skills match")
    experience_score: int = Field(ge=0, le=100, description="Score 0-100 for relevant work experience")
    projects_score: int = Field(ge=0, le=100, description="Score 0-100 for project relevance and complexity")
    education_score: int = Field(ge=0, le=100, description="Score 0-100 for educational qualifications")
    overall_relevance_score: int = Field(ge=0, le=100, description="Score 0-100 for overall semantic profile fit")


class LLMEvaluationOutput(BaseModel):
    extracted_info: ExtractedCV
    scores: EvaluationBreakdown
    relevant_matched_skills: List[str] = Field(description="Candidate skills that directly support the JD requirements")
    missing_critical_requirements: List[str] = Field(description="Important JD requirements missing from the CV")
    reasoning: str = Field(description="2-4 sentence clear explanation justifying the evaluation and suitability")


class CandidateResult(BaseModel):
    file_name: str
    file_hash: str
    extraction_method: str
    raw_text_preview: str
    extracted_info: ExtractedCV
    scores: EvaluationBreakdown
    overall_score: float
    category: Literal["Shortlisted", "Rejected", "Manual Review"]
    relevant_matched_skills: List[str]
    missing_critical_requirements: List[str]
    reasoning: str
    email_status: str = "Not Triggered"