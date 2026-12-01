import logging
from pathlib import Path
import sys
import pandas as pd
import streamlit as st

from src.config import settings
from src.database import (
    compute_sha256,
    fetch_email_logs,
    has_email_been_sent,
    init_db,
    log_email_sent,
    save_screening_result,
)
from src.emailer import send_shortlist_emails
from src.evaluator import evaluate_cv
from src.extractor import extract_text_from_file
from src.models import CandidateResult


def setup_logger() -> logging.Logger:
    app_logger = logging.getLogger("cv_screener")
    app_logger.setLevel(logging.INFO)
    app_logger.propagate = False
    if not app_logger.handlers:
        handler = logging.StreamHandler(sys.stdout)
        handler.setFormatter(
            logging.Formatter("%(asctime)s | %(levelname)s | %(name)s | %(message)s")
        )
        app_logger.addHandler(handler)
    return app_logger


logger = setup_logger()

st.set_page_config(
    page_title="AI CV Screening & Shortlisting System",
    page_icon="📄",
    layout="wide",
)

init_db()

if "results" not in st.session_state:
    st.session_state.results = []
if "uploaded_count" not in st.session_state:
    st.session_state.uploaded_count = 0
if "jd_text" not in st.session_state:
    sample_jd_path = Path("sample_data/job_description.txt")
    st.session_state.jd_text = (
        sample_jd_path.read_text(encoding="utf-8") if sample_jd_path.exists() else ""
    )


def render_candidate_card(res: CandidateResult) -> None:
    badge_color = {
        "Shortlisted": "🟢",
        "Manual Review": "🟡",
        "Rejected": "🔴",
    }[res.category]

    header = (
        f"{badge_color} **{res.extracted_info.candidate_name}** | "
        f"Score: **{res.overall_score}/100** | "
        f"File: `{res.file_name}` | "
        f"Email Status: `{res.email_status}`"
    )
    with st.expander(header, expanded=(res.category == "Shortlisted")):
        col1, col2 = st.columns([1.2, 1])

        with col1:
            st.markdown("#### Candidate Profile")
            st.write(f"**Email:** {res.extracted_info.email}")
            st.write(f"**Phone:** {res.extracted_info.phone}")
            st.write(f"**Total Experience:** {res.extracted_info.total_years_experience} yrs")
            st.write(f"**Extraction Method:** `{res.extraction_method}`")
            st.write("**Education:**")
            for edu in res.extracted_info.education or ["Not Found"]:
                st.write(f"- {edu}")

            st.write("**Technical Skills:**")
            st.write(", ".join(res.extracted_info.technical_skills) or "None detected")

            st.write("**Work Experience:**")
            for exp in res.extracted_info.work_experience or ["None detected"]:
                st.write(f"- {exp}")

            st.write("**Projects:**")
            for proj in res.extracted_info.projects or ["None detected"]:
                st.write(f"- {proj}")

        with col2:
            st.markdown("#### Evaluation Breakdown")
            st.progress(int(res.overall_score), text=f"Overall Weighted Score: {res.overall_score}/100")
            st.write(f"- **Skills (30%):** {res.scores.skills_score}/100")
            st.write(f"- **Experience (25%):** {res.scores.experience_score}/100")
            st.write(f"- **Projects (20%):** {res.scores.projects_score}/100")
            st.write(f"- **Education (10%):** {res.scores.education_score}/100")
            st.write(f"- **Overall Relevance (15%):** {res.scores.overall_relevance_score}/100")

            st.markdown("#### Reasoning")
            st.info(res.reasoning)

            if res.relevant_matched_skills:
                st.write("**Matched Skills:**", ", ".join(res.relevant_matched_skills))
            if res.missing_critical_requirements:
                st.write("**Missing / Gaps:**", ", ".join(res.missing_critical_requirements))

            with st.popover("View Extracted Text Preview"):
                st.text(res.raw_text_preview)


# ---------------- CONFIGURATION FROM .ENV ----------------
api_key = settings.GEMINI_API_KEY
model_name = settings.GEMINI_MODEL
shortlist_threshold = settings.SHORTLIST_THRESHOLD
manual_threshold = settings.MANUAL_REVIEW_THRESHOLD
smtp_host = settings.SMTP_HOST
smtp_port = settings.SMTP_PORT
smtp_user = settings.SMTP_USER
smtp_password = settings.SMTP_PASSWORD
recruiter_email = settings.RECRUITER_EMAIL
dry_run = not bool(smtp_user and smtp_password and recruiter_email)


# ---------------- MAIN UI ----------------
st.title("AI-Based CV Screening, Shortlisting & Email Automation")
st.caption("Local OCR (PyMuPDF + RapidOCR) • Semantic Evaluation (Gemini) • Duplicate-Safe SMTP Automation")

col_jd, col_upload = st.columns([1.2, 1])

with col_jd:
    job_title = st.text_input("Job Position Title", value="Backend Software Engineer")
    jd_text = st.text_area("Job Description (JD)", height=230, key="jd_text")

with col_upload:
    uploaded_files = st.file_uploader(
        "Upload CVs (Batch Supported: PDF, JPG, PNG)",
        type=["pdf", "jpg", "jpeg", "png"],
        accept_multiple_files=True,
    )
    st.info(
        f"Mode: **{'DRY RUN (Simulated)' if dry_run else 'LIVE SMTP'}** | "
        f"Shortlist >= **{shortlist_threshold}** | Manual Review >= **{manual_threshold}**"
    )
    run_btn = st.button("Screen & Shortlist CVs", type="primary", use_container_width=True)

if run_btn:
    if not jd_text.strip():
        st.error("Please provide a Job Description.")
    elif not uploaded_files:
        st.error("Please upload at least one CV file.")
    elif not api_key:
        st.error("Please configure GEMINI_API_KEY in your .env file.")
    else:
        st.session_state.uploaded_count = len(uploaded_files)
        st.session_state.results = []
        jd_hash = compute_sha256(jd_text.strip().encode("utf-8"))

        logger.info("Starting batch screening for %d file(s) | Job: %s | Dry-Run: %s", len(uploaded_files), job_title, dry_run)
        progress_bar = st.progress(0, text="Starting batch processing...")
        processed_results = []

        for idx, up_file in enumerate(uploaded_files):
            progress_bar.progress(
                idx / len(uploaded_files),
                text=f"Processing ({idx + 1}/{len(uploaded_files)}): {up_file.name}...",
            )
            file_bytes = up_file.read()
            file_hash = compute_sha256(file_bytes)
            logger.info("[%d/%d] Processing '%s' (%d bytes)...", idx + 1, len(uploaded_files), up_file.name, len(file_bytes))

            try:
                raw_text, method = extract_text_from_file(file_bytes, up_file.name)
                logger.info("Extraction complete for '%s' -> Method: %s | Chars: %d", up_file.name, method, len(raw_text))

                result = evaluate_cv(
                    raw_text=raw_text,
                    job_description=jd_text,
                    file_name=up_file.name,
                    file_hash=file_hash,
                    extraction_method=method,
                    api_key=api_key,
                    model_name=model_name,
                    shortlist_threshold=shortlist_threshold,
                    manual_threshold=manual_threshold,
                )

                # Automatic Email Workflow for Shortlisted Candidates
                if result.category == "Shortlisted":
                    cand_email = result.extracted_info.email
                    if has_email_been_sent(jd_hash, cand_email):
                        result.email_status = "Skipped (Duplicate Safeguard)"
                        logger.info("Duplicate safeguard triggered for '%s' (%s). Email skipped.", result.extracted_info.candidate_name, cand_email)
                    else:
                        int_sent, cand_sent, err = send_shortlist_emails(
                            result=result,
                            cv_bytes=file_bytes,
                            job_title=job_title,
                            smtp_host=smtp_host,
                            smtp_port=int(smtp_port),
                            smtp_user=smtp_user,
                            smtp_password=smtp_password,
                            recruiter_email=recruiter_email,
                            dry_run=dry_run,
                        )
                        if err:
                            result.email_status = f"Failed ({err})"
                            logger.error("Email send failed for '%s': %s", cand_email, err)
                        else:
                            mode_label = "DRY_RUN" if dry_run else "LIVE_SMTP"
                            log_email_sent(
                                jd_hash=jd_hash,
                                candidate_email=cand_email,
                                candidate_name=result.extracted_info.candidate_name,
                                file_hash=file_hash,
                                internal_sent=int_sent,
                                candidate_sent=cand_sent,
                                mode=mode_label,
                            )
                            result.email_status = (
                                "Simulated Sent (Dry Run)"
                                if dry_run
                                else "Sent (Team + Candidate)"
                            )
                            logger.info("Email workflow complete for '%s' (%s) -> %s", cand_email, mode_label, result.email_status)
                else:
                    result.email_status = "N/A (Not Shortlisted)"

                save_screening_result(jd_hash, result)
                processed_results.append(result)

            except Exception as exc:
                logger.exception("Error processing '%s'", up_file.name)
                st.error(f"Error processing {up_file.name}: {exc}")

        progress_bar.progress(1.0, text="Batch processing complete!")
        logger.info("Batch processing finished: %d/%d succeeded.", len(processed_results), len(uploaded_files))
        st.session_state.results = processed_results

# ---------------- DASHBOARD RESULTS ----------------
results: list[CandidateResult] = st.session_state.results
if results:
    st.divider()
    st.subheader("Screening Dashboard")

    shortlisted = [r for r in results if r.category == "Shortlisted"]
    manual_review = [r for r in results if r.category == "Manual Review"]
    rejected = [r for r in results if r.category == "Rejected"]

    m1, m2, m3, m4, m5 = st.columns(5)
    m1.metric("Total CVs Uploaded", st.session_state.uploaded_count)
    m2.metric("Total CVs Processed", len(results))
    m3.metric("Shortlisted", len(shortlisted))
    m4.metric("Manual Review", len(manual_review))
    m5.metric("Rejected", len(rejected))

    tab_all, tab_short, tab_manual, tab_reject, tab_emails = st.tabs(
        [
            f"All Results ({len(results)})",
            f"Shortlisted ({len(shortlisted)})",
            f"Manual Review ({len(manual_review)})",
            f"Rejected ({len(rejected)})",
            "Email Audit Log",
        ]
    )

    with tab_all:
        df = pd.DataFrame(
            [
                {
                    "Candidate": r.extracted_info.candidate_name,
                    "Email": r.extracted_info.email,
                    "File": r.file_name,
                    "Method": r.extraction_method,
                    "Score": r.overall_score,
                    "Category": r.category,
                    "Email Notification": r.email_status,
                }
                for r in results
            ]
        ).sort_values(by="Score", ascending=False)
        st.dataframe(df, use_container_width=True, hide_index=True)

        for r in sorted(results, key=lambda x: x.overall_score, reverse=True):
            render_candidate_card(r)

    with tab_short:
        if not shortlisted:
            st.info("No candidates were shortlisted.")
        for r in sorted(shortlisted, key=lambda x: x.overall_score, reverse=True):
            render_candidate_card(r)

    with tab_manual:
        if not manual_review:
            st.info("No candidates require manual review.")
        for r in sorted(manual_review, key=lambda x: x.overall_score, reverse=True):
            render_candidate_card(r)

    with tab_reject:
        if not rejected:
            st.info("No candidates were rejected.")
        for r in sorted(rejected, key=lambda x: x.overall_score, reverse=True):
            render_candidate_card(r)

    with tab_emails:
        logs = fetch_email_logs()
        if logs:
            st.dataframe(pd.DataFrame(logs), use_container_width=True, hide_index=True)
        else:
            st.info("No email notifications logged yet.")