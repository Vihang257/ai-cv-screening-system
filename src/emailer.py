import smtplib
from email.message import EmailMessage
from typing import Optional
from src.models import CandidateResult


def _build_internal_email(
    sender_email: str,
    recruiter_email: str,
    job_title: str,
    result: CandidateResult,
    cv_bytes: bytes,
) -> EmailMessage:
    info = result.extracted_info
    msg = EmailMessage()
    msg["Subject"] = f"[Shortlisted] {info.candidate_name} - {job_title} (Score: {result.overall_score}/100)"
    msg["From"] = sender_email
    msg["To"] = recruiter_email

    skills_str = ", ".join(result.relevant_matched_skills) or ", ".join(info.technical_skills[:8])
    exp_str = "\n".join(f"  - {item}" for item in info.work_experience) or "  - Not explicitly listed"

    body = f"""Hello Recruitment Team,

A candidate has been automatically shortlisted for the {job_title} position.

Candidate Details:
- Name: {info.candidate_name}
- Email: {info.email}
- Contact Number: {info.phone}
- Matching Score: {result.overall_score} / 100
- Total Experience: {info.total_years_experience} years

Relevant Skills:
{skills_str}

Experience Summary:
{exp_str}

Shortlisting Reason:
{result.reasoning}

The candidate's CV ({result.file_name}) is attached to this email.

Regards,
AI Recruitment Automation System
"""
    msg.set_content(body)

    # Attach original CV file
    ext = result.file_name.lower().rsplit(".", 1)[-1]
    subtype_map = {"pdf": "pdf", "png": "png", "jpg": "jpeg", "jpeg": "jpeg"}
    maintype = "application" if ext == "pdf" else "image"
    subtype = subtype_map.get(ext, "octet-stream")
    msg.add_attachment(cv_bytes, maintype=maintype, subtype=subtype, filename=result.file_name)

    return msg


def _build_candidate_email(
    sender_email: str,
    job_title: str,
    result: CandidateResult,
) -> EmailMessage:
    info = result.extracted_info
    msg = EmailMessage()
    msg["Subject"] = f"Application Update: Shortlisted for {job_title}"
    msg["From"] = sender_email
    msg["To"] = info.email

    body = f"""Dear {info.candidate_name},

Thank you for applying for the {job_title} position.

We are pleased to inform you that after reviewing your profile, you have been shortlisted for the next stage of our recruitment process!

Next Steps:
Our recruitment team will reach out within 2-3 business days with available time slots for your initial technical discussion. Please keep an eye on your inbox and ensure your contact number ({info.phone}) is reachable.

Best regards,
Talent Acquisition Team
"""
    msg.set_content(body)
    return msg


def send_shortlist_emails(
    result: CandidateResult,
    cv_bytes: bytes,
    job_title: str,
    smtp_host: str,
    smtp_port: int,
    smtp_user: str,
    smtp_password: str,
    recruiter_email: str,
    dry_run: bool = False,
) -> tuple[bool, bool, Optional[str]]:
    """
    Sends:
      1) Internal notification to recruitment team (with CV attached)
      2) Confirmation email to shortlisted candidate
    Returns: (internal_sent, candidate_sent, error_message)
    """
    if dry_run:
        return True, True, None

    if not all([smtp_host, smtp_port, smtp_user, smtp_password, recruiter_email]):
        return False, False, "Incomplete SMTP credentials. Check .env or sidebar settings."

    internal_msg = _build_internal_email(
        sender_email=smtp_user,
        recruiter_email=recruiter_email,
        job_title=job_title,
        result=result,
        cv_bytes=cv_bytes,
    )
    candidate_msg = _build_candidate_email(
        sender_email=smtp_user,
        job_title=job_title,
        result=result,
    )

    try:
        if smtp_port == 465:
            with smtplib.SMTP_SSL(smtp_host, smtp_port, timeout=20) as server:
                server.login(smtp_user, smtp_password)
                server.send_message(internal_msg)
                server.send_message(candidate_msg)
        else:
            with smtplib.SMTP(smtp_host, smtp_port, timeout=20) as server:
                server.starttls()
                server.login(smtp_user, smtp_password)
                server.send_message(internal_msg)
                server.send_message(candidate_msg)

        return True, True, None
    except Exception as exc:
        return False, False, str(exc)