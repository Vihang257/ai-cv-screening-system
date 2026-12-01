# CV Screening, Shortlisting & Email Automation System

This project automates CV screening for a given Job Description (JD). You can upload multiple CVs (PDF, JPG, PNG) at once, extract candidate details, score each profile using Gemini, categorize candidates into Shortlisted / Manual Review / Rejected, and automatically send email notifications for shortlisted candidates.

## How It Works

1. **Text Extraction (`src/extractor.py`)**
   - Digital PDFs are parsed directly using `PyMuPDF` (`fitz`).
   - Image resumes (`.jpg`, `.jpeg`, `.png`) and scanned PDFs are processed locally using `Pillow` and `RapidOCR` (`rapidocr-onnxruntime`). No Tesseract or external OS binaries are required.
2. **AI Parsing & Scoring (`src/evaluator.py`)**
   - Extracted text is sent to Gemini (`google-genai` SDK using `v1beta`) to extract structured fields (Name, Email, Phone, Education, Skills, Experience, Projects) and evaluate the candidate semantically against the JD.
   - Instead of plain keyword matching, the model scores five areas based on actual relevance and transferable skills:
     - Technical Skills: 30%
     - Work Experience: 25%
     - Projects: 20%
     - Overall Profile Relevance: 15%
     - Education: 10%
   - The final weighted score determines the category:
     - **Shortlisted:** Score >= 75 (and a valid email address is present)
     - **Manual Review:** Score between 50 and 74, unreadable/too-short CV text, or strong match missing a valid email address
     - **Rejected:** Score < 50
3. **Email Automation & Duplicate Prevention (`src/emailer.py`, `src/database.py`)**
   - For shortlisted candidates, the system sends:
     - An internal email to `RECRUITER_EMAIL` with candidate details, score, shortlisting reason, and the original CV attached.
     - A confirmation email to the candidate's email address with the job title and next steps.
   - Sent emails are recorded in a local SQLite database (`screening_system.db`) keyed by JD + candidate email so re-uploading the same CV will not send duplicate emails.
4. **Dashboard (`app.py`)**
   - A Streamlit interface showing upload/processing counts, category breakdowns, candidate details, score explanations, and an Email Audit Log.

## Project Structure

```text
cv-screening-system/
├── app.py                  # Streamlit dashboard and main workflow
├── requirements.txt        # Python dependencies
├── .env.example            # Template for environment variables
├── sample_data/
│   ├── job_description.txt # Default sample JD (Backend Software Engineer)
│   └── cvs/                # Pre-generated dummy CVs (PDF, PNG, JPG) for testing
└── src/
    ├── config.py           # Loads settings from .env
    ├── models.py           # Pydantic schemas
    ├── extractor.py        # PDF parsing and local RapidOCR
    ├── evaluator.py        # Gemini evaluation and weighted scoring logic
    ├── database.py         # SQLite logging and duplicate-email check
    └── emailer.py          # SMTP email builder and sender
```

## Setup Instructions

### 1. Clone and Create a Virtual Environment

```bash
git clone <your-repo-url>
cd cv-screening-system
python3 -m venv venv
source venv/bin/activate
```

### 2. Install Dependencies

```bash
pip install -r requirements.txt
```

*(Note: On the first run, RapidOCR will automatically download ~15 MB of ONNX OCR models locally.)*

### 3. Create the `.env` File

Copy `.env.example` to `.env`:

```bash
cp .env.example .env
```

Open `.env` and fill in your values:

```env
GEMINI_API_KEY=your_gemini_api_key_here
GEMINI_MODEL=gemini-3.6-flash

SHORTLIST_THRESHOLD=75
MANUAL_REVIEW_THRESHOLD=50

SMTP_HOST=smtp.gmail.com
SMTP_PORT=587
SMTP_USER=your_sender_email@gmail.com
SMTP_PASSWORD=your_16_character_app_password
RECRUITER_EMAIL=recruiter_inbox@gmail.com
```

#### Getting your Gemini API Key
1. Go to Google AI Studio (`https://aistudio.google.com/`).
2. Create or copy an API key and paste it into `GEMINI_API_KEY` in `.env`.
3. `GEMINI_MODEL` defaults to `gemini-3.6-flash`, which you can change in `.env` if needed.

#### Setting Up Email (Gmail SMTP + App Password)
Google does not allow your normal Gmail password for SMTP scripts. You need an **App Password**:

1. Go to your Google Account (`https://myaccount.google.com/`).
2. Open the **Security** tab on the left.
3. Make sure **2-Step Verification** is turned ON (App Passwords will not appear without it).
4. In the Security page (or using the top search bar in your Google Account), search for **App passwords** and open it.
5. Enter an app name (e.g., `CV Screening App`) and click **Create**.
6. Google will show a **16-character password** (e.g., `abcd efgh ijkl mnop`). Copy it.
7. Update `.env`:
   - `SMTP_HOST=smtp.gmail.com`
   - `SMTP_PORT=587`
   - `SMTP_USER=your_sender_email@gmail.com` (the Gmail account where you generated the App Password)
   - `SMTP_PASSWORD=abcdefghijklmnop` (paste the 16-character App Password, with or without spaces)
   - `RECRUITER_EMAIL=your_recruiter_email@gmail.com` (the inbox where you want to receive internal shortlisting alerts and CV attachments)

*Note: If `SMTP_USER`, `SMTP_PASSWORD`, or `RECRUITER_EMAIL` are left empty in `.env`, the system automatically switches to **Dry-Run Mode**, which simulates email sending in the UI without sending actual emails.*

## Running the Application

```bash
streamlit run app.py
```

Open the local URL printed in the terminal (usually `http://localhost:8501`). Live logs and any errors are also printed directly in the terminal.

## How to Test

1. **Using the Existing Sample Data:**
   - The Job Description box loads `sample_data/job_description.txt` automatically on startup.
   - Pre-generated dummy CVs in `.pdf`, `.png`, and `.jpg` formats are already available inside `sample_data/cvs/`.
   - Upload all files from `sample_data/cvs/` together and click **Screen & Shortlist CVs**.
   - Check the dashboard metrics and the **Shortlisted**, **Manual Review**, **Rejected**, and **Email Audit Log** tabs.

2. **Testing Real Candidate & Recruiter Emails:**
   - The dummy CVs in `sample_data/cvs/` use placeholder email addresses, so candidate confirmation emails won't arrive in a real inbox unless you replace them.
   - To verify both the **Recruiter Notification (with CV attached)** and the **Candidate Confirmation Email** in a real inbox, create a test CV (PDF, PNG, or JPG) containing your own test email address (for example, `yourname+candidate@gmail.com`) and upload it.
   - Make sure `RECRUITER_EMAIL` in `.env` is set to an inbox you can check(for recruiter).

3. **Testing Duplicate-Email Prevention:**
   - Re-upload a shortlisted CV with the same JD and run screening again.
   - The dashboard will mark its email status as `Skipped (Duplicate Safeguard)` and will not send another email.
   - If you want to clear the sent-email history and test sending again from scratch, delete the local SQLite database file:
     ```bash
     rm -f screening_system.db
     ```