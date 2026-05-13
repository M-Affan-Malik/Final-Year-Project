import io
import os
import re
from pathlib import Path

from email_validator import EmailNotValidError, validate_email
from groq import Groq


def extract_email_from_text(text: str) -> str | None:
    """Find a candidate email in resume text; skips common placeholder domains."""
    if not text or not text.strip():
        return None
    text = re.sub(r"mailto:\s*", "", text, flags=re.IGNORECASE)
    pattern = re.compile(r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}")
    candidates = pattern.findall(text)
    blocked = (
        "example.com",
        "example.org",
        "test.com",
        "email.com",
        "yourname.com",
        "domain.com",
        "company.com",
        "yoursite.com",
    )
    for addr in candidates:
        a = addr.strip()
        dom = a.lower().split("@")[-1] if "@" in a else ""
        if dom in blocked or "example" in dom:
            continue
        try:
            return validate_email(a, check_deliverability=False).normalized
        except EmailNotValidError:
            continue
    return None


def _extract_text_from_pdf(pdf_bytes: bytes) -> str:
    import pdfplumber

    text_parts: list[str] = []
    with pdfplumber.open(io.BytesIO(pdf_bytes)) as pdf:
        for page in pdf.pages:
            page_text = page.extract_text()
            if page_text:
                text_parts.append(page_text)
    return "\n".join(text_parts).strip()


def _extract_text_from_docx(docx_bytes: bytes) -> str:
    from docx import Document

    doc = Document(io.BytesIO(docx_bytes))
    parts = [p.text for p in doc.paragraphs if p.text and p.text.strip()]
    return "\n".join(parts).strip()


def extract_resume_text(data: bytes, filename: str) -> str:
    """
    Extract raw resume text from a PDF/DOCX.

    If the PDF is scanned (no embedded text), this may return an empty string.
    """
    ext = Path(filename).suffix.lower().lstrip(".")
    if not data:
        return ""
    if ext == "pdf":
        return _extract_text_from_pdf(data)
    if ext in {"docx", "doc"}:
        return _extract_text_from_docx(data)
    return ""


def parse_resume_to_markdown(*, resume_text: str) -> str:
    """
    Use the LLM to transform raw resume text into a structured Markdown summary.

    Output is Markdown-only (no JSON), because this is easier to plug into the question-generation prompt.
    """
    groq_api_key = os.getenv("GROQ_API_KEY")
    groq_model = os.getenv("GROQ_MODEL", "openai/gpt-oss-20b")

    if not groq_api_key:
        raise RuntimeError("GROQ_API_KEY is not set")

    if not resume_text.strip():
        return ""

    prompt_template = """
You are an intelligent resume parser and formatter.

Given the text of a resume, extract and organize the key information into the following Markdown structure.
If any section is missing, skip it gracefully.

Return Markdown ONLY (no JSON, no explanation).

### *CV Extraction Output*

#### *1. Personal Information*
* *Full Name:* [Extracted Full Name]
* *Email:* [Extracted Email Address]
* *Phone:* [Extracted Phone Number]
* *Location:* [Extracted City, State, Country]
* *LinkedIn:* [LinkedIn URL if available]
* *Portfolio/GitHub:* [Portfolio or GitHub link if available]

---

#### *2. Technical Skills*
List the main technical skills with short one-line descriptions of how they were used.
Format each skill as:
* *Skill:* Description of usage or proficiency.

---

#### *3. Job Experience*
List each job in reverse chronological order with:
* Job Title | Company Name | Start Date – End Date | Location

---

#### *4. Professional Competencies*
Summarize professional capabilities (teamwork, leadership, project management, problem-solving).
Format as bullet points with italicized headings.

---

#### *5. Education & Certifications*
Include academic degrees and certifications in bullet points:
* *Degree:* [Degree Name]
  * *University:* [University Name]
  * *Graduation Year:* [Year]
* *Certifications:*
  * [Certification Name] ([Year if available])

Now extract and format the following resume text:

Resume Text:
{resume_text}
""".strip()

    client = Groq(api_key=groq_api_key)
    completion = client.chat.completions.create(
        model=groq_model,
        temperature=0.2,
        messages=[
            {"role": "system", "content": "You output Markdown only. No JSON."},
            {"role": "user", "content": prompt_template.format(resume_text=resume_text)},
        ],
    )
    content = completion.choices[0].message.content or ""
    return content.strip()


def parse_resume(cv_bytes: bytes, *, filename: str) -> str:
    """
    Full parse pipeline:
    1) Extract raw text from file
    2) Send to LLM to format into structured Markdown
    """
    raw = extract_resume_text(cv_bytes, filename=filename)
    if not raw.strip():
        return ""

    # Keep within reasonable bounds to avoid huge prompts.
    raw = raw[:12000]
    return parse_resume_to_markdown(resume_text=raw)

