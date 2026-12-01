"""
Job Agent - Extension Profile & Resume Synchronizer
Exports current profile & resume data from local SQLite database and files to extension/profile_data.json
"""

import os
import sys
import json
import base64
from pathlib import Path

# Add project root to path
PROJECT_ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(PROJECT_ROOT))

import db
import resume_parser

def _pick_resume_binary(project_root: Path, safe_name: str):
    """Selects the most recently updated active_resume file (pdf/docx) if available."""
    candidates = []
    pdf_path = project_root / "active_resume.pdf"
    docx_path = project_root / "active_resume.docx"
    if pdf_path.exists():
        candidates.append((pdf_path.stat().st_mtime, pdf_path, f"{safe_name}_Resume.pdf", "application/pdf"))
    if docx_path.exists():
        candidates.append((docx_path.stat().st_mtime, docx_path, f"{safe_name}_Resume.docx", "application/vnd.openxmlformats-officedocument.wordprocessingml.document"))

    if not candidates:
        return "", f"{safe_name}_Resume.pdf", "application/pdf"

    candidates.sort(key=lambda item: item[0], reverse=True)
    _, best_path, resume_fn, resume_mime = candidates[0]
    with open(best_path, "rb") as f:
        resume_b64 = base64.b64encode(f.read()).decode("utf-8")
    return resume_b64, resume_fn, resume_mime

def sync_profile() -> dict:
    r = db.get_active_resume() or {}
    name = r.get("name") or db.get_setting("user_name", "")
    parts = name.split()
    first_name = parts[0] if parts else ""
    last_name = " ".join(parts[1:]) if len(parts) > 1 else ""
    links = db.get_candidate_links(r)

    # Clean name for filename
    safe_name = (name or "Candidate").replace(" ", "_")

    # Locate resume files (preferring the most recently updated binary)
    resume_b64, resume_fn, resume_mime = _pick_resume_binary(PROJECT_ROOT, safe_name)

    txt_path = PROJECT_ROOT / "active_resume.txt"
    raw_text = (r.get("raw_text") or "").strip()
    if not raw_text and txt_path.exists():
        with open(txt_path, "r", encoding="utf-8") as f:
            raw_text = f.read()
    if not raw_text and (r.get("experience") or r.get("education")):
        raw_text = f"{name}\n{r.get('email', '')}\n\nSUMMARY\n{r.get('experience', '')}\n\nEDUCATION\n{r.get('education', '')}"

    sections = None
    if r.get("experience") or r.get("education"):
        parsed_sec = resume_parser.extract_sections(raw_text) if raw_text else {}
        sections = {
            "experience": r.get("experience") or parsed_sec.get("experience", ""),
            "education": r.get("education") or parsed_sec.get("education", ""),
            "summary": parsed_sec.get("summary", ""),
        }
    structured = resume_parser.extract_structured_details(raw_text, sections=sections)

    location = r.get("location") or db.get_setting("user_location", "")
    inferred_country, inferred_state = resume_parser.infer_country_and_state(location)
    phone_val = r.get("phone") or db.get_setting("user_phone", "")
    if not inferred_country and phone_val.startswith("+91"):
        inferred_country = "India"

    profile = {
        "name": name,
        "first_name": first_name,
        "last_name": last_name,
        "email": r.get("email") or db.get_setting("user_email", ""),
        "phone": phone_val,
        "location": location,
        "city": location.split(",")[0].strip() if location else "",
        "state": inferred_state,
        "country": inferred_country,
        "linkedin": links.get("linkedin", ""),
        "github": links.get("github", ""),
        "portfolio": links.get("portfolio", "") or links.get("github", ""),
        "years_exp": db.get_setting("years_exp", "") or structured.get("years_exp", ""),
        "expected_salary": db.get_setting("expected_salary", ""),
        "notice_period": db.get_setting("notice_period", "Immediate (2 weeks)"),
        "work_auth": "Yes",
        "sponsorship": "No",
        "skills": r.get("skills", []),
        "experience": r.get("experience", "") or (sections or {}).get("experience", ""),
        "education": r.get("education", "") or (sections or {}).get("education", ""),

        # Work & Education structured fields dynamically extracted from active resume
        "current_company": structured.get("current_company", ""),
        "current_title": structured.get("current_title", ""),
        "experience_start": structured.get("experience_start", ""),
        "experience_end": structured.get("experience_end", ""),
        "previous_company": structured.get("previous_company", ""),
        "previous_title": structured.get("previous_title", ""),
        "previous_exp_start": structured.get("previous_exp_start", ""),
        "previous_exp_end": structured.get("previous_exp_end", ""),
        "degree": structured.get("degree", ""),
        "major": structured.get("major", ""),
        "school": structured.get("school", ""),
        "university": structured.get("university", ""),
        "grad_year": structured.get("grad_year", ""),
        "education_start": structured.get("education_start", ""),
        "education_end": structured.get("education_end", ""),
        "undergrad_degree": structured.get("undergrad_degree", ""),
        "undergrad_major": structured.get("undergrad_major", ""),
        "undergrad_school": structured.get("undergrad_school", ""),
        "undergrad_university": structured.get("undergrad_university", ""),
        "undergrad_grad_year": structured.get("undergrad_grad_year", ""),
        "undergrad_start": structured.get("undergrad_start", ""),
        "undergrad_end": structured.get("undergrad_end", ""),

        # Resume file payload (for 1-click file upload and download)
        "resume_filename": resume_fn,
        "resume_mime": resume_mime,
        "resume_base64": resume_b64,
        "resume_raw_text": raw_text,

        "gemini_api_key": "",  # Blank for security - users enter this securely in extension popup
        "gemini_model": "gemini-1.5-flash",
        "enable_ai_answers": True,
        "show_floating_pill": True,
        "eeo_gender": "Prefer not to disclose",
        "eeo_race": "Prefer not to disclose",
        "eeo_veteran": "I am not a protected veteran",
        "eeo_disability": "No, I do not have a disability"
    }

    out_file = PROJECT_ROOT / "extension" / "profile_data.json"
    with open(out_file, "w", encoding="utf-8") as f:
        json.dump(profile, f, indent=2)

    print(f"✅ Successfully synced profile & resume ({resume_fn}) to {out_file}")
    return profile

if __name__ == "__main__":
    sync_profile()
