import argparse
from pathlib import Path
import textwrap
import fitz  # PyMuPDF
from PIL import Image, ImageDraw, ImageFont


SAMPLE_JD = """Job Title: Backend Software Engineer
Location: Hybrid / Remote
Experience: 2+ years in backend software development

Responsibilities:
- Design, build, and maintain scalable RESTful APIs and microservices using Python (FastAPI or Django).
- Architect relational database schemas and optimize complex queries in PostgreSQL or MySQL.
- Containerize and deploy services using Docker and CI/CD pipelines on cloud platforms (AWS/GCP).
- Write clean, modular, unit-tested code and collaborate with frontend and DevOps teams.

Required Qualifications & Skills:
- Bachelor's degree in Computer Science, Software Engineering, or related technical field.
- Strong proficiency in Python, SQL (PostgreSQL/MySQL), REST APIs, Git, and Docker.
- Hands-on experience with caching (Redis), message queues, or cloud deployment (AWS/GCP).
- Strong debugging, system design, and problem-solving skills.
"""


def get_font(size: int = 24):
    candidates = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
    ]
    for path in candidates:
        if Path(path).exists():
            return ImageFont.truetype(path, size=size)
    return ImageFont.load_default()


def create_pdf_cv(output_path: Path, lines: list[str]) -> None:
    doc = fitz.open()
    page = doc.new_page(width=595, height=842)  # A4
    y = 50
    for line in lines:
        wrapped = textwrap.wrap(line, width=82) or [""]
        for wline in wrapped:
            if y > 790:
                page = doc.new_page(width=595, height=842)
                y = 50
            page.insert_text((45, y), wline, fontsize=10.5, fontname="helv")
            y += 16
    doc.save(output_path)
    doc.close()


def create_image_cv(output_path: Path, lines: list[str]) -> None:
    width, height = 1240, 1754
    img = Image.new("RGB", (width, height), color="white")
    draw = ImageDraw.Draw(img)
    font = get_font(24)

    y = 60
    for line in lines:
        wrapped = textwrap.wrap(line, width=78) or [""]
        for wline in wrapped:
            draw.text((60, y), wline, fill="black", font=font)
            y += 34
    img.save(output_path)


def make_email(email_base: str | None, tag: str, default_email: str) -> str:
    if not email_base or "@" not in email_base:
        return default_email
    local, domain = email_base.split("@", 1)
    return f"{local}+{tag}@{domain}"


def main():
    parser = argparse.ArgumentParser(description="Generate sample JD and dummy CVs (PDF/JPG/PNG).")
    parser.add_argument(
        "--email-base",
        type=str,
        default=None,
        help="Optional Gmail address (e.g. yourname@gmail.com) to generate +alias test emails.",
    )
    args = parser.parse_args()

    sample_dir = Path("sample_data")
    cvs_dir = sample_dir / "cvs"
    cvs_dir.mkdir(parents=True, exist_ok=True)

    (sample_dir / "job_description.txt").write_text(SAMPLE_JD, encoding="utf-8")

    # 1. Shortlisted (Digital PDF)
    cv1 = [
        "ARJUN MEHTA",
        f"Email: {make_email(args.email_base, 'arjun', 'arjun.mehta@example.com')} | Phone: +91-9876543210",
        "Location: Bengaluru, India",
        "",
        "SUMMARY",
        "Backend Software Engineer with 3 years of experience building high-throughput Python microservices.",
        "",
        "EDUCATION",
        "B.Tech in Computer Science & Engineering, NIT Trichy (2018 - 2022)",
        "",
        "TECHNICAL SKILLS",
        "Python, FastAPI, Django, PostgreSQL, Redis, Docker, Kubernetes, AWS (EC2, RDS, S3), Git, Pytest",
        "",
        "WORK EXPERIENCE",
        "Software Engineer II - FinScale Tech (2023 - Present)",
        "- Architected RESTful microservices in FastAPI serving 1.2M daily requests with PostgreSQL and Redis.",
        "- Containerized 8 services using Docker and automated CI/CD deployments via GitHub Actions on AWS.",
        "- Reduced database query latency by 45% through indexing and query optimization.",
        "",
        "Backend Developer - CloudWave Solutions (2022 - 2023)",
        "- Developed Django REST APIs for billing workflows and integrated third-party payment webhooks.",
        "- Wrote comprehensive unit and integration tests using Pytest (90% code coverage).",
        "",
        "PROJECTS",
        "Distributed Rate Limiter: Built a Redis-backed sliding window rate limiter middleware for FastAPI.",
        "Async Order Processing Queue: Implemented Celery + RabbitMQ workers for fault-tolerant order fulfillment.",
    ]
    create_pdf_cv(cvs_dir / "01_arjun_mehta_shortlist.pdf", cv1)

    # 2. Shortlisted (PNG Image - tests RapidOCR)
    cv2 = [
        "PRIYA SHARMA",
        f"Email: {make_email(args.email_base, 'priya', 'priya.sharma@example.com')} | Phone: +91-9811223344",
        "",
        "PROFILE",
        "Backend Engineer with 2.5 years of hands-on experience in Python, Django, REST APIs, and SQL.",
        "",
        "EDUCATION",
        "B.E. in Information Technology, Pune University (2017 - 2021)",
        "",
        "TECHNICAL SKILLS",
        "Python, Django, Flask, MySQL, PostgreSQL, Docker, AWS, Celery, Git, Linux",
        "",
        "EXPERIENCE",
        "Backend Software Engineer - PayBridge Systems (2022 - Present)",
        "- Built secure REST APIs in Django and Flask for merchant onboarding and settlement.",
        "- Managed PostgreSQL schema migrations and optimized reporting queries.",
        "- Deployed containerized backend services on AWS ECS using Docker and GitLab CI.",
        "",
        "PROJECTS",
        "URL Shortener Service: High-availability Flask + Redis + PostgreSQL service with analytics.",
        "Automated Invoice API: Event-driven Python microservice generating PDFs and dispatching webhooks.",
    ]
    create_image_cv(cvs_dir / "02_priya_sharma_shortlist.png", cv2)

    # 3. Manual Review (Digital PDF - Data Analyst / QA transitioning to backend)
    cv3 = [
        "ROHAN VERMA",
        f"Email: {make_email(args.email_base, 'rohan', 'rohan.verma@example.com')} | Phone: +91-9765432109",
        "",
        "SUMMARY",
        "Data Analyst and Automation QA Engineer with 2 years of Python scripting and SQL reporting experience.",
        "",
        "EDUCATION",
        "B.Sc. in Mathematics and Computing, Delhi University (2019 - 2022)",
        "",
        "TECHNICAL SKILLS",
        "Python, SQL, MySQL, Pandas, Selenium, Pytest, Git, Basic Flask",
        "",
        "WORK EXPERIENCE",
        "QA & Data Analyst - ShopEase Retail (2022 - Present)",
        "- Automated API regression suites using Python and Pytest for internal e-commerce endpoints.",
        "- Wrote complex SQL queries in MySQL to generate weekly business intelligence dashboards.",
        "",
        "PROJECTS",
        "Personal Expense Tracker API: Built a basic CRUD REST API using Flask and SQLite.",
    ]
    create_pdf_cv(cvs_dir / "03_rohan_verma_manual.pdf", cv3)

    # 4. Manual Review (JPG Image - Frontend dev with basic Node/Python exposure)
    cv4 = [
        "SNEHA PATEL",
        f"Email: {make_email(args.email_base, 'sneha', 'sneha.patel@example.com')} | Phone: +91-9123456780",
        "",
        "SUMMARY",
        "Frontend-focused Full Stack Developer with 2 years of experience in React and basic backend APIs.",
        "",
        "EDUCATION",
        "B.Tech in Computer Engineering, Ahmedabad (2018 - 2022)",
        "",
        "TECHNICAL SKILLS",
        "JavaScript, TypeScript, React, Node.js, Express, MongoDB, HTML, CSS, Basic Python, Git",
        "",
        "EXPERIENCE",
        "Software Developer - WebCraft Studio (2022 - Present)",
        "- Built responsive React dashboards and integrated REST APIs.",
        "- Created simple Express.js endpoints backed by MongoDB for user authentication.",
        "",
        "PROJECTS",
        "Task Manager App: React frontend with Node.js/Express backend and basic Docker setup.",
    ]
    create_image_cv(cvs_dir / "04_sneha_patel_manual.jpg", cv4)

    # 5. Rejected (Digital PDF - Graphic Designer)
    cv5 = [
        "VIKRAM SINGH",
        f"Email: {make_email(args.email_base, 'vikram', 'vikram.singh@example.com')} | Phone: +91-9988776655",
        "",
        "SUMMARY",
        "Creative Graphic Designer and Motion Artist with 4 years of branding and UI visual design experience.",
        "",
        "EDUCATION",
        "B.Des in Visual Communication, Mumbai (2016 - 2020)",
        "",
        "SKILLS",
        "Adobe Photoshop, Illustrator, After Effects, Figma, Premiere Pro, Typography, Brand Identity",
        "",
        "WORK EXPERIENCE",
        "Senior Graphic Designer - PixelPulse Agency (2020 - Present)",
        "- Designed marketing campaigns, social media creatives, and product packaging for 20+ clients.",
        "- Collaborated with copywriters to deliver motion graphics and brand guidelines.",
        "",
        "PROJECTS",
        "Rebranding Campaign for UrbanBrew Coffee.",
    ]
    create_pdf_cv(cvs_dir / "05_vikram_singh_reject.pdf", cv5)

    # 6. Rejected (JPG Image - Chartered Accountant)
    cv6 = [
        "NEHA KAPOOR",
        f"Email: {make_email(args.email_base, 'neha', 'neha.kapoor@example.com')} | Phone: +91-9001122334",
        "",
        "SUMMARY",
        "Chartered Accountant with 5 years of experience in corporate taxation, auditing, and compliance.",
        "",
        "EDUCATION",
        "Chartered Accountancy (ICAI, 2019), B.Com (Hons), Kolkata (2016)",
        "",
        "SKILLS",
        "Financial Auditing, GST Compliance, Tally ERP, MS Excel, Corporate Tax, Statutory Reporting",
        "",
        "EXPERIENCE",
        "Senior Tax Consultant - Kapoor & Associates (2019 - Present)",
        "- Managed statutory audits and GST filings for mid-sized manufacturing enterprises.",
        "- Prepared quarterly financial statements and tax advisory reports.",
    ]
    create_image_cv(cvs_dir / "06_neha_kapoor_reject.jpg", cv6)

    print(f"Generated sample JD and 6 dummy CVs in '{sample_dir.resolve()}'.")


if __name__ == "__main__":
    main()