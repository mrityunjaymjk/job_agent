import re
from pathlib import Path
from typing import Dict, Any, List, Optional, Tuple
import pypdf
import docx

# Comprehensive Tech & Professional Skill Dictionary
COMMON_SKILLS = [
    # Languages & Scripting
    "Python", "JavaScript", "TypeScript", "Java", "C++", "C#", "Go", "Rust", "PHP", 
    "Ruby", "Swift", "Kotlin", "Scala", "R", "SQL", "HTML", "CSS", "Bash", "Shell",
    "PowerShell", "Shell Scripting",

    # IT Support, Service Desk & Enterprise Administration
    "ServiceNow", "Salesforce", "Active Directory", "Azure Active Directory", "Microsoft Entra ID",
    "Entra ID", "Intune", "Microsoft Intune", "Incident Management", "Problem Management",
    "Change Management", "SLA Compliance", "Service Desk", "Technical Support", "Helpdesk",
    "ITIL", "ITSM", "Virtual Desktop Infrastructure", "VDI", "Citrix", "VMware", "Hyper-V",
    "Virtualization", "Performance Monitoring", "Exchange Admin Portal", "Microsoft 365",
    "Office 365", "M365", "Windows", "Windows Server", "Linux", "Unix", "Ubuntu", "CentOS",
    "RHEL", "Red Hat", "Dell PowerEdge", "Root Cause Analysis", "RCA", "Microsoft Dynamics",
    "Dynamics 365", "Admin Portal", "Remote Desktop", "RDP", "AnyDesk", "TeamViewer",
    "Network Troubleshooting", "Hardware Troubleshooting", "LAN/WAN", "DNS", "DHCP",
    "TCP/IP", "VPN", "Firewall", "Zendesk", "Freshdesk", "Confluence", "Jira",
    
    # Frontend & Fullstack
    "React", "React Native", "Vue.js", "Vue", "Angular", "Next.js", "Nuxt.js", 
    "Svelte", "Redux", "Tailwind CSS", "Bootstrap", "Webpack", "Vite", "GraphQL", 
    "REST API", "Node.js", "Express.js", "Django", "Flask", "FastAPI", "Spring Boot",
    "Ruby on Rails", "ASP.NET", "Laravel",
    
    # Data & AI / ML
    "Machine Learning", "Deep Learning", "Artificial Intelligence", "LLM", "NLP",
    "Computer Vision", "TensorFlow", "PyTorch", "Keras", "Scikit-Learn", "Pandas",
    "NumPy", "OpenCV", "Hugging Face", "LangChain", "LlamaIndex", "Generative AI",
    "Prompt Engineering", "Data Engineering", "Apache Spark", "Airflow", "Kafka",
    "Snowflake", "Databricks", "BigQuery", "Tableau", "Power BI",
    
    # Cloud & DevOps
    "AWS", "Amazon Web Services", "Azure", "Google Cloud", "GCP", "Docker", 
    "Kubernetes", "Terraform", "CI/CD", "GitHub Actions", "GitLab CI", "Jenkins", 
    "Ansible", "Prometheus", "Grafana", "Nginx", "Microservices",
    
    # Databases
    "PostgreSQL", "MySQL", "MongoDB", "Redis", "Elasticsearch", "DynamoDB", 
    "SQLite", "Cassandra", "Supabase", "Firebase",
    
    # Tools & Practices
    "Git", "GitHub", "GitLab", "Agile", "Scrum", "TDD", "Unit Testing",
    "System Design", "OOP", "Software Architecture", "Cybersecurity", "Penetration Testing"
]

def extract_text_from_pdf(file_bytes_or_path) -> str:
    reader = pypdf.PdfReader(file_bytes_or_path)
    text = ""
    for page in reader.pages:
        page_text = page.extract_text()
        if page_text:
            text += page_text + "\n"
        # Extract embedded hyperlink annotations
        try:
            if "/Annots" in page:
                for annot in page["/Annots"]:
                    obj = annot.get_object()
                    if "/A" in obj and "/URI" in obj["/A"]:
                        uri = str(obj["/A"]["/URI"])
                        text += f" {uri} \n"
        except Exception:
            pass
    return text

def extract_text_from_docx(file_bytes_or_path) -> str:
    doc = docx.Document(file_bytes_or_path)
    full_text = []
    try:
        from docx.oxml.text.paragraph import CT_P
        from docx.oxml.table import CT_Tbl
        from docx.text.paragraph import Paragraph
        from docx.table import Table

        for block in doc.element.body:
            if isinstance(block, CT_P):
                p = Paragraph(block, doc)
                if p.text:
                    full_text.append(p.text)
            elif isinstance(block, CT_Tbl):
                t = Table(block, doc)
                for row in t.rows:
                    seen_cells = set()
                    row_cells = []
                    for cell in row.cells:
                        if cell._tc not in seen_cells:
                            seen_cells.add(cell._tc)
                            ctext = cell.text.strip().replace('\r', ' ')
                            if ctext:
                                row_cells.append(ctext)
                    if row_cells:
                        full_text.append(" | ".join(row_cells))
    except Exception:
        # Fallback to paragraph and table iteration
        full_text = [p.text for p in doc.paragraphs if p.text]
        for t in doc.tables:
            for row in t.rows:
                row_cells = [c.text.strip().replace('\n', ' ') for c in row.cells if c.text.strip()]
                if row_cells:
                    full_text.append(" | ".join(row_cells))

    # Extract embedded hyperlink URLs from DOCX package relationships
    try:
        for rel in doc.part.rels.values():
            if "hyperlink" in getattr(rel, "reltype", "").lower() and getattr(rel, "target_ref", None):
                full_text.append(f" {rel.target_ref} ")
    except Exception:
        pass

    return "\n".join(full_text)

def extract_email(text: str) -> str:
    match = re.search(r'[\w\.-]+@[\w\.-]+\.\w+', text)
    return match.group(0) if match else ""

def extract_phone(text: str) -> str:
    match = re.search(r'(\+?\d{1,3}[-.\s]?)?(\(?\d{3}\)?[-.\s]?)?\d{3}[-.\s]?\d{4}', text)
    return match.group(0).strip() if match else ""

def extract_location(text: str) -> str:
    lines = [l.strip() for l in text.split('\n') if l.strip()][:12]
    countries = r'India|USA|United States|UK|United Kingdom|Canada|Germany|Australia|Singapore|France|Netherlands|Ireland|UAE|Dubai|Japan|Poland|Spain|Remote'
    cities = r'Pune|Mumbai|Bangalore|Bengaluru|Delhi|New Delhi|Hyderabad|Chennai|Kolkata|Noida|Gurgaon|Gurugram|Ahmedabad|Aundh|San Francisco|New York|Seattle|Austin|London|Berlin|Toronto|Vancouver'
    
    for line in lines:
        parts = re.split(r'\||•|·|\t', line)
        for part in parts:
            p = part.strip()
            if '@' in p or re.search(r'\b\d{7,}\b', p):
                continue
            # Pattern 1: City, Country / Pincode (e.g. Aundh, India 411007)
            m = re.search(rf'([A-Za-z\s]+,\s*(?:{countries})\b(?:\s*\d{{5,6}})?)', p, re.I)
            if m:
                return m.group(1).strip()
            # Pattern 2: City, US State Zip (e.g. San Francisco, CA 94105)
            m2 = re.search(r'([A-Za-z\s]+,\s*[A-Z]{2}\b(?:\s*\d{5})?)', p)
            if m2 and len(m2.group(1).split()) <= 6:
                return m2.group(1).strip()
            # Pattern 3: City, State/Region (e.g. Pune, Maharashtra)
            m3 = re.search(rf'(\b(?:{cities})\b(?:,\s*[A-Za-z\s]+)?)', p, re.I)
            if m3 and len(m3.group(1).split()) <= 4:
                return m3.group(1).strip()
            # Pattern 4: Standalone country/Remote
            m4 = re.search(rf'^(?:{countries})$', p, re.I)
            if m4:
                return m4.group(0).strip()
    return ""

def extract_links(text: str) -> Dict[str, str]:
    links = {}
    # 1. LinkedIn (with or without https://)
    linkedin = re.search(r'(?:https?://)?(?:www\.)?linkedin\.com/in/([A-Za-z0-9_-]+)', text, re.I)
    if linkedin and linkedin.group(1).lower() not in ["in", "jobs", "feed", "posts"]:
        links['linkedin'] = f"https://linkedin.com/in/{linkedin.group(1)}"

    # 2. GitHub (with or without https://)
    github = re.search(r'(?:https?://)?(?:www\.)?github\.com/([A-Za-z0-9_-]+)', text, re.I)
    if github and github.group(1).lower() not in ["join", "login", "features", "explore", "about", "pricing", "topics"]:
        links['github'] = f"https://github.com/{github.group(1)}"

    # 3. Portfolio / Personal Site
    portfolio = re.search(r'(https?://(?:www\.)?[A-Za-z0-9-]+\.(?:com|dev|io|me|org|tech|app|in)(?:/[A-Za-z0-9_/-]*)?)', text, re.I)
    if portfolio:
        p_url = portfolio.group(0)
        if 'linkedin.com' not in p_url.lower() and 'github.com' not in p_url.lower():
            links['portfolio'] = p_url
    return links

def extract_skills_from_section(skills_raw: str) -> List[str]:
    raw_skills = []
    lines = skills_raw.split('\n')
    for line in lines:
        tokens = re.split(r'\||•|·|\u2022|\uf0b7|\ufffd|\t|;', line)
        for t in tokens:
            cleaned = re.sub(r'^[\s\u2022\uf0b7\ufffd\*\-\•\·\>\#\:\.\,\;\|\d\)]+', '', t)
            cleaned = re.sub(r'[\s\.\,\;\|]+$', '', cleaned).strip()
            if not cleaned or len(cleaned) < 2 or len(cleaned) > 50 or len(cleaned.split()) > 5:
                continue
            # Filter noise words
            if cleaned.lower() in ["skills", "technical skills", "competencies", "tools", "technologies"]:
                continue
            raw_skills.append(cleaned)
    return raw_skills

def extract_skills(text: str) -> List[str]:
    found_skills = set()
    lower_map = {}
    
    # 1. First extract skills listed under explicit SKILLS sections (including tables)
    sections = extract_sections(text)
    if sections.get("skills_raw"):
        explicit_items = extract_skills_from_section(sections["skills_raw"])
        for item in explicit_items:
            found_skills.add(item)
            lower_map[item.lower()] = item
            
    # 2. Check full text against COMMON_SKILLS dictionary
    for skill in COMMON_SKILLS:
        pattern = rf'\b{re.escape(skill)}\b'
        if re.search(pattern, text, re.IGNORECASE):
            if skill.lower() not in lower_map:
                found_skills.add(skill)
                lower_map[skill.lower()] = skill
            
    # Sort alphabetically by case-insensitive key
    return sorted(list(found_skills), key=lambda x: x.lower())

def extract_sections(text: str) -> Dict[str, str]:
    sections = {
        "summary": "",
        "experience": "",
        "education": "",
        "projects": "",
        "skills_raw": ""
    }
    
    lines = text.split("\n")
    current_sec = None
    sec_lines = {
        "summary": [],
        "experience": [],
        "education": [],
        "projects": [],
        "skills_raw": []
    }
    
    for line in lines:
        clean = line.strip().lower()
        if not clean:
            continue
            
        if re.match(r'^(summary|professional summary|executive summary|about me|profile|overview)\b', clean):
            current_sec = "summary"
            continue
        elif re.match(r'^(experience|work experience|employment history|work history|professional experience|career history)\b', clean):
            current_sec = "experience"
            continue
        elif re.match(r'^(education|academic background|academics|qualifications|educational background)\b', clean):
            current_sec = "education"
            continue
        elif re.match(r'^(projects|personal projects|technical projects|key projects|academic projects)\b', clean):
            current_sec = "projects"
            continue
        elif re.match(r'^(skills|technical skills|core competencies|key skills|technologies|tools & technologies|tools|competencies|areas of expertise)\b', clean):
            current_sec = "skills_raw"
            continue
        elif re.match(r'^(languages|certifications|certificates|awards|honors|publications|hobbies|interests|hobbies & interests|activities|extracurricular|volunteer|references)\b', clean):
            current_sec = None
            continue
            
        if current_sec and current_sec in sec_lines:
            sec_lines[current_sec].append(line)
            
    sections["summary"] = "\n".join(sec_lines["summary"][:20]).strip()
    sections["experience"] = "\n".join(sec_lines["experience"][:60]).strip()
    sections["education"] = "\n".join(sec_lines["education"][:25]).strip()
    sections["projects"] = "\n".join(sec_lines["projects"][:40]).strip()
    sections["skills_raw"] = "\n".join(sec_lines["skills_raw"][:40]).strip()
    return sections

_DATE_TOKEN = r'(?:(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec)[a-z]*\.?\s+\d{4}|\d{1,2}/\d{4}|\d{4})'
_DATE_RANGE_RE = re.compile(
    rf'({_DATE_TOKEN})\s*(?:-|–|—|to)\s*({_DATE_TOKEN}|Present|Current|Now)',
    re.I,
)
_DEGREE_LINE_RE = re.compile(
    r'\b(?:Post\s*Graduate\s*Diploma|PG[\s\-]?DAC|Master(?:\s+of\s+\w+)?|M\.?\s*Tech|M\.?\s*S\.?|MBA|MCA|Bachelor(?:\s+of\s+\w+)?|B\.?\s*Tech|B\.?\s*E\.?|B\.?\s*Sc\.?|B\.?\s*S\.?|BCA|Diploma|Associate(?:\s+of\s+\w+)?|Ph\.?\s*D\.?)\b',
    re.I,
)
_SCHOOL_LINE_RE = re.compile(
    r'\b(?:University|Institute|College|School|Academy|IIT|NIT|IIIT|BITS|Polytechnic|MIT)\b',
    re.I,
)

def infer_country_and_state(location: str) -> Tuple[str, str]:
    """Infers country and optional state from a location string."""
    loc = (location or "").strip()
    if not loc:
        return "", ""
    low = loc.lower()
    if any(k in low for k in ["india", "pune", "mumbai", "bangalore", "bengaluru", "delhi", "hyderabad", "chennai", "kolkata", "noida", "gurgaon", "gurugram", "ahmedabad", "maharashtra"]):
        state = "Maharashtra" if any(k in low for k in ["pune", "mumbai", "maharashtra", "nagpur", "nashik"]) else ""
        return "India", state
    if any(k in low for k in ["united states", "usa", "u.s.", "san francisco", "new york", "seattle", "austin", "boston", "chicago", "los angeles"]) or re.search(r',\s*(?:CA|NY|TX|WA|MA|IL|FL|GA|NC|NJ|VA|CO)\b', loc):
        return "United States", ""
    if any(k in low for k in ["united kingdom", "uk", "london", "manchester", "england", "scotland"]):
        return "United Kingdom", ""
    if any(k in low for k in ["canada", "toronto", "vancouver", "montreal"]):
        return "Canada", ""
    if any(k in low for k in ["germany", "berlin", "munich", "frankfurt"]):
        return "Germany", ""
    if "singapore" in low:
        return "Singapore", ""
    if any(k in low for k in ["australia", "sydney", "melbourne"]):
        return "Australia", ""
    return "", ""

def _clean_entity(text: str) -> str:
    s = re.sub(r'^[\s\-\|,•·]+|[\s\-\|,•·]+$', '', text or '').strip()
    while s.startswith('(') and s.count('(') > s.count(')'):
        s = s[1:].strip()
    while s.endswith(')') and s.count(')') > s.count('('):
        s = s[:-1].strip()
    while s.endswith('('):
        s = s[:-1].strip()
    while s.startswith(')'):
        s = s[1:].strip()
    return re.sub(r'^[\s\-\|,•·]+|[\s\-\|,•·]+$', '', s).strip()

def _parse_experience_entries(exp_text: str) -> List[Dict[str, str]]:
    if not exp_text:
        return []
    lines = [l.strip() for l in exp_text.splitlines() if l.strip()]
    entries: List[Dict[str, str]] = []
    i = 0
    while i < len(lines):
        line = lines[i]
        # Skip bullet descriptions
        if line.startswith(("•", "-", "*", "▪", "◦", "–")):
            i += 1
            continue

        m_date = _DATE_RANGE_RE.search(line)
        header_text = line
        if not m_date and i + 1 < len(lines) and not lines[i + 1].startswith(("•", "-", "*")):
            next_m = _DATE_RANGE_RE.search(lines[i + 1])
            if next_m:
                header_text = f"{line} | {lines[i + 1]}"
                m_date = _DATE_RANGE_RE.search(header_text)
                i += 1

        if not m_date:
            i += 1
            continue

        start_dt = m_date.group(1).strip()
        end_dt = m_date.group(2).strip()
        if end_dt.lower() in ("present", "current", "now"):
            end_dt = "Present"

        # Strip date range and any opening paren immediately wrapping the date range
        before_date = re.sub(r'\s*\(\s*$', '', header_text[:m_date.start()]).strip()
        after_date = re.sub(r'^\s*\)\s*', '', header_text[m_date.end():]).strip()
        combined_left = _clean_entity(f"{before_date} {after_date}".strip())

        title = ""
        company = ""

        if "|" in combined_left:
            parts = [_clean_entity(p) for p in combined_left.split("|") if _clean_entity(p)]
            if len(parts) >= 2:
                title, company = parts[0], parts[1]
            elif parts:
                title = parts[0]
        elif " at " in combined_left.lower():
            idx = combined_left.lower().find(" at ")
            title = _clean_entity(combined_left[:idx])
            company = _clean_entity(combined_left[idx + 4:])
        elif re.search(r'\s+[—\-–]\s+', combined_left):
            parts = [_clean_entity(p) for p in re.split(r'\s+[—\-–]\s+', combined_left, maxsplit=1) if _clean_entity(p)]
            if len(parts) >= 2:
                title, company = parts[0], parts[1]
        elif before_date.count("(") > before_date.count(")"):
            # Unmatched nested paren like "Software Developer (Intern) (Tubhyam IT Solution"
            p_idx = before_date.rfind("(")
            title = _clean_entity(before_date[:p_idx])
            company = _clean_entity(before_date[p_idx + 1:])
        elif "," in combined_left:
            parts = [_clean_entity(p) for p in combined_left.split(",", 1) if _clean_entity(p)]
            if len(parts) >= 2:
                title, company = parts[0], parts[1]
        else:
            title = combined_left

        # Strip trailing "(Remote)" / location tag from company if it's purely a tag at end
        company = re.sub(r'\s*\((?:Remote|Hybrid|On-?site)\)\s*$', '', company, flags=re.I).strip()

        if title or company:
            entries.append({
                "title": title,
                "company": company,
                "start": start_dt,
                "end": end_dt,
            })
        i += 1
    return entries

def _extract_major_from_degree(degree_str: str) -> str:
    if not degree_str:
        return ""
    m_in = re.search(r'\bin\s+([A-Za-z0-9 &/,]+?)(?:\s*\(|$)', degree_str, re.I)
    if m_in:
        return m_in.group(1).strip()
    m_dash = re.search(r'(?:B\.?\s*Tech|B\.?\s*E\.?|M\.?\s*Tech|B\.?\s*Sc|M\.?\s*S)\s*[-–:]\s*([A-Za-z0-9 &/,]+?)(?:\s*\(|$)', degree_str, re.I)
    if m_dash:
        return m_dash.group(1).strip()
    if "advanced computing" in degree_str.lower() or "pg-dac" in degree_str.lower():
        return "Advanced Computing / Computer Science"
    return ""

def _parse_education_entries(edu_text: str) -> List[Dict[str, str]]:
    if not edu_text:
        return []
    lines = [l.strip() for l in edu_text.splitlines() if l.strip()]
    entries: List[Dict[str, str]] = []
    i = 0
    while i < len(lines):
        line = lines[i]
        low = line.lower()
        if any(skip in low for skip in ["achievements", "certifications", "hackerrank", "awards"]):
            i += 1
            continue

        is_deg = bool(_DEGREE_LINE_RE.search(line))
        if not is_deg:
            i += 1
            continue

        m_range = _DATE_RANGE_RE.search(line)
        m_year = re.search(r'\b(19\d{2}|20\d{2})\b', line)
        edu_start = m_range.group(1).strip() if m_range else ""
        edu_end = m_range.group(2).strip() if m_range else ""
        grad_year = ""
        if edu_end:
            ym = re.search(r'(\d{4})', edu_end)
            if ym:
                grad_year = ym.group(1)
        elif m_year:
            grad_year = m_year.group(1)

        deg_clean = line
        if m_range:
            deg_clean = f"{line[:m_range.start()]} {line[m_range.end():]}".strip()
        elif m_year:
            deg_clean = re.sub(rf'\(?\b{m_year.group(1)}\b\)?', '', deg_clean).strip()

        school = ""
        # Check if same line also has "Degree - School" or "Degree | School"
        if "|" in deg_clean:
            parts = [_clean_entity(p) for p in deg_clean.split("|") if _clean_entity(p)]
            deg_clean = parts[0]
            if len(parts) > 1:
                school = parts[1]
        elif re.search(r'\s+[—\-–]\s+', deg_clean):
            parts = [_clean_entity(p) for p in re.split(r'\s+[—\-–]\s+', deg_clean, maxsplit=1) if _clean_entity(p)]
            if len(parts) == 2 and _SCHOOL_LINE_RE.search(parts[1]):
                deg_clean, school = parts[0], parts[1]

        deg_clean = _clean_entity(re.sub(r'\(\s*\)', '', deg_clean))

        # Check next line for school / dates if school not yet found or dates missing
        if i + 1 < len(lines):
            nxt = lines[i + 1]
            nxt_low = nxt.lower()
            if not _DEGREE_LINE_RE.search(nxt) and not any(s in nxt_low for s in ["achievements", "certifications", "hackerrank"]):
                if _SCHOOL_LINE_RE.search(nxt) or "|" in nxt or _DATE_RANGE_RE.search(nxt):
                    nxt_range = _DATE_RANGE_RE.search(nxt)
                    if nxt_range and not edu_end:
                        edu_start = nxt_range.group(1).strip()
                        edu_end = nxt_range.group(2).strip()
                        ym = re.search(r'(\d{4})', edu_end)
                        if ym:
                            grad_year = ym.group(1)
                        nxt_clean = f"{nxt[:nxt_range.start()]} {nxt[nxt_range.end():]}".strip()
                    else:
                        nxt_yr = re.search(r'\b(19\d{2}|20\d{2})\b', nxt)
                        if nxt_yr and not grad_year:
                            grad_year = nxt_yr.group(1)
                            nxt_clean = re.sub(rf'\(?\b{grad_year}\b\)?', '', nxt).strip()
                        else:
                            nxt_clean = nxt
                    nxt_clean = _clean_entity(nxt_clean)
                    if nxt_clean and not school:
                        school = nxt_clean
                    i += 1

        major = _extract_major_from_degree(deg_clean)
        university = school if "university" in school.lower() else ""

        entries.append({
            "degree": deg_clean,
            "major": major,
            "school": school,
            "university": university,
            "grad_year": grad_year,
            "start": edu_start,
            "end": edu_end,
        })
        i += 1
    return entries

def extract_structured_details(raw_text: str, sections: Optional[Dict[str, str]] = None) -> Dict[str, Any]:
    """Extracts structured work experience, education, and career metadata from resume text."""
    sec = sections if sections is not None else extract_sections(raw_text or "")
    exp_text = sec.get("experience", "") or raw_text or ""
    edu_text = sec.get("education", "") or raw_text or ""

    exp_entries = _parse_experience_entries(exp_text) if sec.get("experience") else _parse_experience_entries(raw_text or "")
    edu_entries = _parse_education_entries(edu_text)

    years_exp = ""
    ym = re.search(r'(\d+\+?\s*(?:years?|yrs?))\s+(?:of\s+)?(?:[\w-]+\s+){0,2}experience', raw_text or "", re.I)
    if ym:
        years_exp = ym.group(1).strip()

    curr_exp = exp_entries[0] if len(exp_entries) > 0 else {}
    prev_exp = exp_entries[1] if len(exp_entries) > 1 else {}
    top_edu = edu_entries[0] if len(edu_entries) > 0 else {}
    second_edu = edu_entries[1] if len(edu_entries) > 1 else {}

    return {
        "current_company": curr_exp.get("company", ""),
        "current_title": curr_exp.get("title", ""),
        "experience_start": curr_exp.get("start", ""),
        "experience_end": curr_exp.get("end", ""),
        "previous_company": prev_exp.get("company", ""),
        "previous_title": prev_exp.get("title", ""),
        "previous_exp_start": prev_exp.get("start", ""),
        "previous_exp_end": prev_exp.get("end", ""),
        "degree": top_edu.get("degree", ""),
        "major": top_edu.get("major", ""),
        "school": top_edu.get("school", ""),
        "university": top_edu.get("university", ""),
        "grad_year": top_edu.get("grad_year", ""),
        "education_start": top_edu.get("start", ""),
        "education_end": top_edu.get("end", ""),
        "undergrad_degree": second_edu.get("degree", ""),
        "undergrad_major": second_edu.get("major", ""),
        "undergrad_school": second_edu.get("school", ""),
        "undergrad_university": second_edu.get("university", ""),
        "undergrad_grad_year": second_edu.get("grad_year", ""),
        "undergrad_start": second_edu.get("start", ""),
        "undergrad_end": second_edu.get("end", ""),
        "years_exp": years_exp,
    }

def parse_resume_text(raw_text: str, filename: str = "Pasted Resume") -> Dict[str, Any]:
    """Parse resume from raw string text directly."""
    lines = [l.strip() for l in raw_text.split('\n') if l.strip()]
    guessed_name = "Candidate"
    
    for l in lines[:6]:
        lower_l = l.lower()
        if any(h in lower_l for h in ["resume", "curriculum vitae", "cv", "portfolio", "profile", "contact", "summary"]):
            continue
        if "@" in l or re.search(r'\b\d{6,}\b', l):
            continue
        if len(l.split()) <= 5 and not any(ch in l for ch in ["|", ":", "/", "\\", "@"]):
            guessed_name = l.title() if l.isupper() else l
            break
            
    email = extract_email(raw_text)
    phone = extract_phone(raw_text)
    location = extract_location(raw_text)
    links = extract_links(raw_text)
    sections = extract_sections(raw_text)
    skills = extract_skills(raw_text)
    structured = extract_structured_details(raw_text, sections)
    
    return {
        "name": guessed_name[:60],
        "email": email,
        "phone": phone,
        "location": location,
        "links": links,
        "skills": skills,
        "summary": sections.get("summary", ""),
        "experience": sections.get("experience", ""),
        "education": sections.get("education", ""),
        "projects": sections.get("projects", ""),
        "structured": structured,
        "raw_text": raw_text
    }

def parse_resume(file_obj_or_path, filename: str) -> Dict[str, Any]:
    raw_text = ""
    lower_fn = filename.lower()
    
    if lower_fn.endswith('.pdf'):
        raw_text = extract_text_from_pdf(file_obj_or_path)
    elif lower_fn.endswith('.docx'):
        raw_text = extract_text_from_docx(file_obj_or_path)
    elif lower_fn.endswith('.txt'):
        if hasattr(file_obj_or_path, 'read'):
            raw = file_obj_or_path.read()
            raw_text = raw.decode('utf-8', errors='ignore') if isinstance(raw, bytes) else str(raw)
        else:
            with open(file_obj_or_path, 'r', encoding='utf-8', errors='ignore') as f:
                raw_text = f.read()
    else:
        # Fallback treat as text
        if hasattr(file_obj_or_path, 'read'):
            raw = file_obj_or_path.read()
            raw_text = raw.decode('utf-8', errors='ignore') if isinstance(raw, bytes) else str(raw)
        elif isinstance(file_obj_or_path, str):
            raw_text = file_obj_or_path
        else:
            raw_text = str(file_obj_or_path)
            
    return parse_resume_text(raw_text, filename)
