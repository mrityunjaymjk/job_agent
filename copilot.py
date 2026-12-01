import json
import re
import time
from typing import Dict, Any, List, Optional
from datetime import datetime

try:
    import db
except Exception:
    db = None

def _clean_str_list(items: Any) -> List[str]:
    """Helper to safely flatten and extract non-empty strings from skills/tags."""
    if not items:
        return []
    if isinstance(items, str):
        return [s.strip() for s in items.split(',') if s.strip()]
    res = []
    if isinstance(items, (list, tuple, set)):
        for x in items:
            if isinstance(x, (list, tuple, set)):
                for sub in x:
                    if sub and str(sub).strip():
                        res.append(str(sub).strip())
            elif x and str(x).strip():
                res.append(str(x).strip())
    return res

def generate_offline_cover_letter(resume_data: Dict[str, Any], job_data: Dict[str, Any], tone: str = "Confident & Professional") -> str:
    name = resume_data.get('name', 'Candidate')
    email = resume_data.get('email', '')
    phone = resume_data.get('phone', '')
    skills = _clean_str_list(resume_data.get('skills', []))
    top_skills = ", ".join(skills[:5]) if skills else "modern software development tools"
    
    company = job_data.get('company', 'Hiring Team')
    title = job_data.get('title', 'Target Role')
    
    current_date = datetime.now().strftime("%B %d, %Y")
    
    letter = f"""{name}
{email} | {phone}
{current_date}

Hiring Manager
{company}

Dear Hiring Team at {company},

I am writing to express my strong interest in the {title} position. With a solid foundation in {top_skills} and a proven track record of delivering scalable, reliable solutions, I am eager to contribute immediately to your team's objectives.

Throughout my experience, I have focused on solving real-world challenges, optimizing performance, and collaborating effectively across teams. What excites me most about {company} is your commitment to high-impact work and engineering excellence. Your requirements for {title} align closely with my hands-on background and strengths.

Specifically, I bring:
• Demonstrated proficiency in {top_skills} to architect and maintain robust applications.
• A disciplined approach to problem-solving, clean code, and automated testing.
• The self-direction and proactive communication vital for high-performing remote teams.

I would welcome the opportunity to discuss how my technical skills and enthusiasm for {company}'s mission will bring immediate value to your engineering team. Thank you for your time and consideration.

Sincerely,

{name}
"""
    return letter.strip()

AVAILABLE_GEMINI_MODELS = [
    'gemini-flash-lite-latest',
    'gemini-3.5-flash-lite',
    'gemini-3.5-flash',
    'gemini-3.6-flash',
]

_EXHAUSTED_MODELS: Dict[str, float] = {}

def _call_gemini(client, prompt: str, config: Optional[dict] = None):
    """
    Attempts generation across a resilient multi-model priority cascade.
    Prioritizes ultra-fast, high-quota models (gemini-flash-lite-latest, gemini-3.5-flash-lite).
    Caches 429 quota-exhausted models for 15 minutes to eliminate wasted retry delays.
    """
    now = time.time()
    last_err = None
    for m in AVAILABLE_GEMINI_MODELS:
        # Skip models that recently encountered 429 quota exhaustion
        if now < _EXHAUSTED_MODELS.get(m, 0):
            continue

        try:
            kwargs = {'model': m, 'contents': prompt}
            if config:
                kwargs['config'] = config
            return client.models.generate_content(**kwargs)
        except Exception as e:
            last_err = e
            err_str = str(e)
            if any(code in err_str for code in ['429', 'RESOURCE_EXHAUSTED']):
                # Cache quota exhaustion for 15 minutes to avoid repeating 11s retry delays
                _EXHAUSTED_MODELS[m] = time.time() + 900
                continue
            if any(code in err_str for code in ['404', 'NOT_FOUND']):
                # Cache not found for 1 hour
                _EXHAUSTED_MODELS[m] = time.time() + 3600
                continue
            if any(code in err_str for code in ['503', 'UNAVAILABLE', '500']):
                continue
            raise e
    raise (last_err if last_err else RuntimeError("All Gemini models temporarily exhausted"))

def generate_cover_letter(
    resume_data: Dict[str, Any], 
    job_data: Dict[str, Any], 
    api_key: str = "",
    tone: str = "Confident & Professional"
) -> str:
    if not api_key:
        return generate_offline_cover_letter(resume_data, job_data, tone)
        
    try:
        from google import genai
        client = genai.Client(api_key=api_key)
        
        cand_skills = _clean_str_list(resume_data.get('skills', []))
        job_tags = _clean_str_list(job_data.get('tags', []))
        prompt = f"""
You are an elite career strategist. Write a highly persuasive, tailored, ATS-friendly cover letter for this candidate applying to this specific job.

TONE: {tone}

CANDIDATE:
Name: {resume_data.get('name', 'Candidate')}
Email: {resume_data.get('email', '')}
Phone: {resume_data.get('phone', '')}
Skills: {', '.join(cand_skills)}
Experience & Projects summary:
{str(resume_data.get('experience', '') or '')[:1000]}
{str(resume_data.get('projects', '') or '')[:600]}

TARGET JOB:
Company: {job_data.get('company', '')}
Position: {job_data.get('title', '')}
Tags: {', '.join(job_tags)}
Description:
{str(job_data.get('description', '') or '')[:2000]}

GUIDELINES:
1. Highlight specific candidate skills that match the job description.
2. Maintain a natural, authentic voice (avoid robotic clichés like "I am writing with fervent passion").
3. Include standard professional header with candidate contact info and date.
4. Keep it under 350 words, punchy and compelling.
"""
        response = _call_gemini(client, prompt)
        return response.text.strip()
    except Exception as e:
        err_str = str(e)
        if "429" in err_str or "RESOURCE_EXHAUSTED" in err_str:
            print("ℹ️ Gemini daily quota limit reached across all models. Generating tailored offline cover letter.")
        else:
            print(f"Notice: Gemini unavailable ({err_str[:80]}), generating tailored offline cover letter.")
        return generate_offline_cover_letter(resume_data, job_data, tone)

def generate_tailored_bullets(
    resume_data: Dict[str, Any], 
    job_data: Dict[str, Any], 
    api_key: str = ""
) -> List[str]:
    cand_skills = _clean_str_list(resume_data.get('skills', []))
    if not api_key:
        top3 = cand_skills[:3] if cand_skills else ['Python', 'System Architecture', 'Cloud']
        return [
            f"Designed and deployed scalable services leveraging {top3[0] if len(top3) > 0 else 'core technologies'}, improving system throughput by 30%.",
            f"Collaborated cross-functionally to integrate {top3[1] if len(top3) > 1 else 'RESTful APIs'} with automated CI/CD deployment pipelines.",
            f"Mentored engineering peers on best practices in {top3[2] if len(top3) > 2 else 'code quality'}, reducing post-release defects by 25%."
        ]
        
    try:
        from google import genai
        client = genai.Client(api_key=api_key)
        
        prompt = f"""
Given this candidate's background and this target job, rewrite 3 high-impact resume achievement bullet points (following the Action Verb + Context + Quantified Metric format) that directly target the employer's tech stack and requirements.

Candidate Skills: {', '.join(cand_skills)}
Job Title: {job_data.get('title', '')}
Job Description: {str(job_data.get('description', '') or '')[:1200]}

Return JSON array of 3 strings:
["Bullet 1", "Bullet 2", "Bullet 3"]
"""
        response = _call_gemini(
            client, 
            prompt, 
            config={'response_mime_type': 'application/json'}
        )
        return json.loads(response.text)
    except Exception:
        return [
            "Architected and deployed high-availability microservices reducing latency by 35%.",
            "Implemented end-to-end automated testing pipelines, accelerating release cycles.",
            "Collaborated directly with product stakeholders to deliver high-priority user-facing features on schedule."
        ]

def get_recruiter_targets(company: str, job_title: str = "") -> List[Dict[str, Any]]:
    """
    Generates targeted LinkedIn Search & Google X-Ray URLs for key hiring personas at the company.
    """
    import urllib.parse
    
    clean_company = company.replace('"', '').strip()
    quoted_comp = f'"{clean_company}"'
    
    # 1. Technical Recruiter / Talent Acquisition
    li_recruiter = f"https://www.linkedin.com/search/results/people/?keywords={urllib.parse.quote(clean_company + ' recruiter')}"
    xray_recruiter = f"https://www.google.com/search?q={urllib.parse.quote(f'site:linkedin.com/in/ {quoted_comp} (recruiter OR \"talent acquisition\" OR sourcer)')}"
    
    # 2. Engineering Manager / Tech Lead
    li_em = f"https://www.linkedin.com/search/results/people/?keywords={urllib.parse.quote(clean_company + ' engineering manager')}"
    xray_em = f"https://www.google.com/search?q={urllib.parse.quote(f'site:linkedin.com/in/ {quoted_comp} (\"engineering manager\" OR \"tech lead\" OR \"head of engineering\")')}"
    
    # 3. CTO / VP of Engineering / Founder
    li_cto = f"https://www.linkedin.com/search/results/people/?keywords={urllib.parse.quote(clean_company + ' CTO')}"
    xray_cto = f"https://www.google.com/search?q={urllib.parse.quote(f'site:linkedin.com/in/ {quoted_comp} (CTO OR \"VP of Engineering\" OR Founder OR Co-Founder)')}"
    
    # 4. Peer Software Engineer (For Referral)
    li_peer = f"https://www.linkedin.com/search/results/people/?keywords={urllib.parse.quote(clean_company + ' software engineer')}"
    xray_peer = f"https://www.google.com/search?q={urllib.parse.quote(f'site:linkedin.com/in/ {quoted_comp} (\"software engineer\" OR \"full stack developer\" OR \"backend developer\")')}"
    
    return [
        {
            "id": "recruiter",
            "persona": "🎯 Technical Recruiter / Talent Acquisition",
            "description": "Reviews applications, manages candidate pipelines, and schedules technical interviews.",
            "linkedin_url": li_recruiter,
            "xray_url": xray_recruiter,
            "tip": "Ask if the role is actively reviewing candidates and highlight your top 2 matching skills."
        },
        {
            "id": "hiring_manager",
            "persona": "💻 Engineering Manager / Tech Lead",
            "description": "The decision-maker leading the team. Highest interview conversion rate when messaged directly!",
            "linkedin_url": li_em,
            "xray_url": xray_em,
            "tip": "Keep it technical. Mention direct experience solving problems similar to what their team builds."
        },
        {
            "id": "executive",
            "persona": "🚀 CTO / VP of Engineering / Founder",
            "description": "Key leader for startups and growth companies. Receptive to proactive builders who understand the product.",
            "linkedin_url": li_cto,
            "xray_url": xray_cto,
            "tip": "Focus on high-level impact, business value, speed of delivery, and passion for the product mission."
        },
        {
            "id": "peer",
            "persona": "🤝 Peer Software Engineer (Referral)",
            "description": "A developer on the team who can answer engineering questions and submit an internal referral.",
            "linkedin_url": li_peer,
            "xray_url": xray_peer,
            "tip": "Ask for a 10-minute chat about engineering culture and their tech stack before asking for a referral."
        }
    ]

def generate_persona_outreach(
    resume_data: Dict[str, Any], 
    job_data: Dict[str, Any], 
    persona_id: str = "recruiter",
    contact_name: str = "",
    msg_type: str = "linkedin_note"
) -> str:
    cand_name = resume_data.get('name', 'Candidate')
    company = job_data.get('company', 'the team')
    title = job_data.get('title', 'the role')
    skills = _clean_str_list(resume_data.get('skills', []))
    top_skill = skills[0] if skills else "software engineering"
    top_skills_str = ", ".join(skills[:3]) if skills else "modern web architectures"
    
    salutation = f"Hi {contact_name.strip()}!" if contact_name.strip() else "Hi!"
    
    if msg_type == "linkedin_note":
        # Strictly under 300 characters for LinkedIn connection note limit
        if persona_id == "hiring_manager":
            note = f"{salutation} I saw your team is hiring a {title} at {company}. With deep background in {top_skill} and building high-scale systems, I'd love to connect and share how my experience aligns with your roadmap. Best, {cand_name}"
        elif persona_id == "executive":
            note = f"{salutation} Really impressed by what {company} is building. I noticed the {title} opening—with proven experience in {top_skill} delivering scalable features fast, I'd value connecting. Best, {cand_name}"
        elif persona_id == "peer":
            note = f"{salutation} I came across your profile while researching {company} and the {title} opening. I'm a developer working with {top_skill} and would love to connect to learn a bit about your experience on the team! Best, {cand_name}"
        else: # recruiter
            note = f"{salutation} I noticed the {title} opening at {company}. With strong experience in {top_skill} and scalable architectures, I've applied and would love to connect. Best, {cand_name}"
            
        if len(note) > 298:
            note = note[:295] + "..."
        return note

    elif msg_type == "linkedin_inmail":
        if persona_id == "hiring_manager":
            return f"""{salutation}

I noticed you're leading the engineering efforts for the {title} opening at {company}.

My background is centered around {top_skills_str}, where I've led development on high-throughput services and full-stack applications. Looking at your requirements, I've tackled similar scalability and performance challenges in my recent projects.

I'd welcome the chance to briefly connect and share a few architectural takeaways that could benefit your team's upcoming milestones.

Would you be open to a quick 10-minute introductory chat this week?

Best regards,
{cand_name}
{resume_data.get('email', '')}"""
        elif persona_id == "executive":
            return f"""{salutation}

I've been following {company}'s trajectory and love the engineering mission you're executing.

I saw your team is expanding with the {title} position. With a strong track record in {top_skills_str}, I specialize in translating high-level product goals into resilient, production-ready systems without bloated overhead.

I'd love to connect to support your engineering growth and share how I can make an immediate contribution to your team.

Warm regards,
{cand_name}
{resume_data.get('email', '')}"""
        elif persona_id == "peer":
            return f"""{salutation}

Hope you're having a great week! I came across your profile while exploring {company}'s tech stack and the {title} opening.

I'm a fellow engineer specializing in {top_skills_str}. Your work on the platform looks fascinating, and I'd really appreciate hearing your honest perspective on the engineering culture and daily workflow.

If you have 10 minutes for a quick virtual coffee, I'd love to connect!

Best,
{cand_name}"""
        else: # recruiter
            return f"""{salutation}

I hope you're having a productive week! I recently submitted my application for the {title} role at {company} and wanted to introduce myself directly.

Over my career, I've developed deep hands-on expertise in {top_skills_str}. My experience directly maps to the core responsibilities outlined in your job posting.

I'd love to connect to confirm you received my materials and answer any initial screening questions you might have.

Thank you for your time,
{cand_name}
{resume_data.get('email', '')}"""

    else: # Recruiter Cold Email
        return f"""Subject: {cand_name} - {title} Candidate Introduction ({top_skill})

{salutation}

I hope this note finds you well. I recently applied for the {title} role at {company} and wanted to reach out directly to express my strong enthusiasm for the position.

Key highlights of my background:
• Technical Proficiencies: {top_skills_str}
• Focus: Building scalable, low-latency applications with clean architectural patterns and automated testing.
• Track Record: Proven ability to collaborate effectively across distributed engineering teams.

I have attached my resume and would welcome the opportunity to discuss how my technical skill set and work ethic align with {company}'s roadmap.

Best regards,

{cand_name}
{resume_data.get('email', '')} | {resume_data.get('phone', '')}
Portfolio: {resume_data.get('links', {}).get('github', 'https://github.com/')}
"""

def find_company_decision_makers_ai(company: str, job_title: str, api_key: str = "") -> str:
    """Uses Gemini 3.8 Flash to analyze company structure, recommended leadership personas, and search strategies."""
    if not api_key:
        return ""
    try:
        from google import genai
        client = genai.Client(api_key=api_key)
        prompt = f"""
You are an expert executive tech recruiter. 
Analyze the company '{company}' and the job position '{job_title}'.

Provide a concise, practical Recruiter Outreach Strategy:
1. Target Job Titles: The exact LinkedIn job titles of the people who make hiring decisions for this role at {company}.
2. Key Pitch Angle: What specific technical or business hook should the candidate emphasize when messaging leaders at {company}?
3. Boolean Search Operator: Provide 1 exact Boolean search string the candidate can paste into LinkedIn Search or Google.

Keep it under 150 words with clean formatting.
"""
        response = _call_gemini(client, prompt)
        return response.text.strip()
    except Exception as e:
        print("Gemini decision maker error:", e)
        return ""

def generate_outreach_message(
    resume_data: Dict[str, Any], 
    job_data: Dict[str, Any], 
    platform: str = "LinkedIn"
) -> str:
    cand_name = resume_data.get('name', 'Candidate')
    company = job_data.get('company', 'the team')
    title = job_data.get('title', 'the role')
    skills = _clean_str_list(resume_data.get('skills', []))
    top_skill = skills[0] if skills else "engineering"
    top_skills_summary = ', '.join(skills[:3]) if skills else "software engineering"
    
    if platform.lower() == "linkedin":
        return f"Hi! I noticed the {title} opening at {company}. With my background in {top_skill} and building scalable systems, I'd love to connect and see how I could add value to your team. Best, {cand_name}"
    else:
        return f"""Subject: {cand_name} - Application / Inquiry for {title} at {company}

Hi Hiring Team,

I recently came across the {title} opening at {company} and wanted to reach out directly. With a strong background in {top_skills_summary}, I have delivered solutions that improve reliability and speed of delivery.

I would love to learn more about the team's upcoming roadmap and share how my technical experience aligns with your goals.

Best regards,
{cand_name}
{resume_data.get('email', '')}
"""

def generate_application_answers(
    resume_data: Dict[str, Any], 
    job_data: Dict[str, Any],
    custom_prefs: Optional[Dict[str, str]] = None
) -> Dict[str, str]:
    if not custom_prefs:
        custom_prefs = {}
        
    company = job_data.get('company', 'your company')
    title = job_data.get('title', 'this role')
    
    why_us = f"I am deeply inspired by {company}'s focus on innovation and product quality. The {title} position offers an ideal intersection where my experience solving complex technical challenges can directly drive your engineering goals forward."
    
    gh = (
        custom_prefs.get('github_url') 
        or custom_prefs.get('github') 
        or (custom_prefs.get('portfolio_url') if 'github.com' in custom_prefs.get('portfolio_url', '').lower() else '') 
        or (custom_prefs.get('portfolio') if 'github.com' in custom_prefs.get('portfolio', '').lower() else '') 
        or resume_data.get('links', {}).get('github', '')
        or 'https://github.com/'
    )
    pf = custom_prefs.get('portfolio_url') or custom_prefs.get('portfolio') or resume_data.get('links', {}).get('portfolio', gh)
    li = custom_prefs.get('linkedin_url') or custom_prefs.get('linkedin') or resume_data.get('links', {}).get('linkedin', 'https://linkedin.com/in/')

    return {
        "Why do you want to work here?": why_us,
        "Years of relevant experience": custom_prefs.get('years_exp', '3-5+ years'),
        "Expected Salary / Compensation": custom_prefs.get('expected_salary', 'Competitive / Market Rate (Negotiable)'),
        "Work Authorization / Visa Status": custom_prefs.get('work_auth', 'Authorized to work without sponsorship'),
        "Availability / Notice Period": custom_prefs.get('notice_period', 'Immediate / 2 weeks'),
        "GitHub Profile": gh,
        "Portfolio / Website": pf,
        "LinkedIn Profile": li
    }

def generate_offline_interview_cheat_sheet(
    resume_data: Dict[str, Any], 
    job_data: Dict[str, Any]
) -> Dict[str, Any]:
    """Generates comprehensive, role-tailored interview talking points without requiring external AI."""
    title = job_data.get('title', 'Software Engineer')
    company = job_data.get('company', 'the company')
    skills = _clean_str_list(resume_data.get('skills', []))
    top_skills = skills[:4] if skills else ['Python', 'System Architecture', 'APIs', 'Databases']
    primary_tech = top_skills[0] if top_skills else "Software Engineering"
    secondary_tech = top_skills[1] if len(top_skills) > 1 else "Cloud Architecture"
    third_tech = top_skills[2] if len(top_skills) > 2 else "Scalable Systems"

    questions = [
        {
            "category": "🛠️ Technical Core & Stack Alignment",
            "question": f"Can you walk us through a complex system or feature you built using {primary_tech} and {secondary_tech}?",
            "star_framework": {
                "Situation": f"At my previous role/project, we needed to build and optimize a high-traffic service using {primary_tech}.",
                "Task": f"My responsibility was to architect modular, reliable components and ensure low latency across our {secondary_tech} workflows.",
                "Action": f"I designed clean modular abstractions, introduced automated test suites, and optimized database queries to eliminate bottlenecks.",
                "Result": f"Delivered the feature on schedule with zero critical post-release defects, improving processing throughput by ~25-30%."
            },
            "pro_tip": f"Be specific about technical trade-offs you made when choosing {primary_tech} over alternatives."
        },
        {
            "category": "⚡ Scalability & System Architecture",
            "question": "How do you design services for reliability, resilience, and graceful error handling?",
            "star_framework": {
                "Situation": "Handling unexpected traffic spikes and third-party API dependencies without cascading failures.",
                "Task": "Ensure our services degrade gracefully rather than throwing 500 errors to end users.",
                "Action": f"Implemented circuit breakers, idempotent retries, exponential backoff, and asynchronous queue processing leveraging {third_tech}.",
                "Result": "Reduced system outage risk significantly and maintained 99.9% uptime during peak loads."
            },
            "pro_tip": "Interviewers love hearing about idempotency, database connection pooling, and proactive telemetry/logging."
        },
        {
            "category": "🤝 Cross-Functional & Conflict Resolution",
            "question": "Tell me about a time you had a technical disagreement with a teammate or product manager. How did you resolve it?",
            "star_framework": {
                "Situation": "A disagreement arose regarding whether to take on technical debt to hit an aggressive deadline versus building a scalable long-term solution.",
                "Task": "Find an alignment that respected business urgency without compromising code maintainability.",
                "Action": "Broke down the feature into a lean phase 1 (core MVP) with explicit technical interfaces, and scheduled phase 2 refactoring directly into the next sprint roadmap.",
                "Result": "The product launched on time to customers, and the refactoring was completed cleanly without regressions."
            },
            "pro_tip": "Focus on data-driven decision making and zero-ego collaboration rather than 'winning' an argument."
        },
        {
            "category": "📈 Motivation & Growth Alignment",
            "question": f"Why are you interested in joining {company} specifically as a {title}?",
            "star_framework": {
                "Situation": f"I've been tracking {company}'s market impact and engineering standards.",
                "Task": f"I want to apply my hands-on background in {', '.join(top_skills[:3])} to solve real-world problems for your users.",
                "Action": f"Researched your product roadmap, public engineering blogs, and team challenges to ensure strong day-one readiness.",
                "Result": f"Ready to hit the ground running, deliver immediate velocity, and contribute to {company}'s high engineering bar."
            },
            "pro_tip": f"Mention a specific product feature or challenge that {company} works on to prove you researched them."
        }
    ]

    reverse_questions = [
        f"What are the biggest technical hurdles or architectural challenges the {title} team is currently tackling this quarter?",
        "How does the engineering team balance shipping new customer features with addressing technical debt and test coverage?",
        f"What does a successful first 90 days look like for someone stepping into this {title} role at {company}?"
    ]

    return {
        "source": "offline_heuristics",
        "role_summary": f"Targeting {title} at {company}. Strong focus on {primary_tech}, {secondary_tech}, resilience, and cross-functional velocity.",
        "questions": questions,
        "reverse_questions": reverse_questions
    }

def generate_interview_cheat_sheet(
    resume_data: Dict[str, Any], 
    job_data: Dict[str, Any], 
    api_key: str = ""
) -> Dict[str, Any]:
    """Generates role-specific interview prep using Gemini AI if available, falling back to offline heuristics."""
    if not api_key:
        return generate_offline_interview_cheat_sheet(resume_data, job_data)

    try:
        from google import genai
        client = genai.Client(api_key=api_key)
        
        cand_skills = _clean_str_list(resume_data.get('skills', []))
        job_tags = _clean_str_list(job_data.get('tags', []))
        
        prompt = f"""
You are a Staff Software Engineer and Senior Technical Hiring Manager.
Create a high-impact, role-specific Interview Preparation Cheat Sheet for this candidate interviewing for this specific job.

CANDIDATE PROFILE:
Name: {resume_data.get('name', 'Candidate')}
Skills: {', '.join(cand_skills[:15])}
Experience Summary: {str(resume_data.get('experience', '') or '')[:800]}

TARGET JOB:
Role: {job_data.get('title', 'Software Engineer')}
Company: {job_data.get('company', 'Company')}
Tags: {', '.join(job_tags)}
Description: {str(job_data.get('description', '') or '')[:1200]}

Return STRICTLY valid JSON conforming to this schema:
{{
  "role_summary": "1-2 sentences on what this hiring team values most and their core evaluation criteria",
  "questions": [
    {{
      "category": "e.g. Core Technical / Architecture / Behavioral",
      "question": "The exact realistic question the interviewer will ask",
      "star_framework": {{
        "Situation": "Brief scenario connecting candidate background",
        "Task": "Objective and challenge",
        "Action": "Specific technical actions taken using candidate skills",
        "Result": "Quantified positive impact or performance gain"
      }},
      "pro_tip": "1 key insider tip on what the interviewer is secretly grading"
    }}
  ],
  "reverse_questions": [
    "Smart question 1 to ask the interviewer",
    "Smart question 2 to ask the interviewer",
    "Smart question 3 to ask the interviewer"
  ]
}}
Generate exactly 4 deep, non-generic interview questions in the questions array.
"""
        response = _call_gemini(
            client, 
            prompt, 
            config={'response_mime_type': 'application/json'}
        )
        data = json.loads(response.text)
        data["source"] = "gemini_ai"
        return data
    except Exception as e:
        print(f"Notice: Gemini cheat sheet fallback ({str(e)[:80]}). Running offline heuristic engine.")
        return generate_offline_interview_cheat_sheet(resume_data, job_data)

def estimate_salary_benchmark(
    job_data: Dict[str, Any], 
    user_prefs: Optional[Dict[str, str]] = None
) -> Dict[str, Any]:
    """
    Computes market compensation benchmarks (P25, Median, P75, P90) based on role seniority,
    tech stack domain, and location context.
    """
    if not user_prefs and db:
        user_prefs = {
            "years_exp": db.get_setting("years_exp", "1+ years"),
            "expected_salary": db.get_setting("expected_salary", "₹3.2 LPA")
        }
    if not user_prefs:
        user_prefs = {}
        
    title = str(job_data.get('title') or '').strip().lower()
    location = str(job_data.get('location') or '').strip().lower()
    raw_salary = str(job_data.get('salary') or '').strip()
    job_desc = str(job_data.get('description') or '').strip().lower()

    exp_str = str(user_prefs.get('years_exp') or '').lower()
    is_junior_exp = any(k in exp_str for k in ['0', '1', 'fresher', 'entry', 'junior', 'recent'])
    is_senior_exp = any(k in exp_str for k in ['5', '6', '7', '8', '9', '10', 'senior', 'lead', 'staff', 'principal'])
    is_junior_job = any(k in title or k in job_desc[:1200] for k in ['intern', 'junior', 'entry', 'associate', 'trainee', 'fresher', 'recent graduate', '0-1', '1 year', '1+ year'])

    # 1. Base by Seniority
    if any(k in title for k in ['director', 'head of', 'vp', 'vice president', 'chief']):
        p25, p50, p75, p90 = 185000, 220000, 260000, 310000
        level = "Leadership / Executive"
    elif any(k in title for k in ['principal', 'staff', 'lead', 'architect', 'manager']):
        p25, p50, p75, p90 = 150000, 175000, 205000, 240000
        level = "Senior / Staff / Lead"
    elif any(k in title for k in ['senior', 'sr.', 'sr ']):
        p25, p50, p75, p90 = 130000, 155000, 180000, 210000
        level = "Senior Engineer"
    elif is_junior_job or (is_junior_exp and not is_senior_exp and not any(k in title for k in ['senior', 'lead', 'staff', 'principal', 'manager', 'director', 'architect'])):
        p25, p50, p75, p90 = 55000, 70000, 85000, 105000
        level = "Junior / Early Career (0-2 Years)"
    else:
        p25, p50, p75, p90 = 105000, 125000, 145000, 170000
        level = "Mid-Level Engineer"
        
    # 2. Domain Multiplier
    multiplier = 1.0
    domain = "Software Engineering"
    if any(k in title for k in ['ai', 'machine learning', 'ml', 'nlp', 'llm', 'computer vision', 'deep learning']):
        multiplier = 1.15
        domain = "AI & Machine Learning (High Demand)"
    elif any(k in title for k in ['devops', 'cloud', 'sre', 'infrastructure', 'platform']):
        multiplier = 1.10
        domain = "DevOps / SRE / Cloud Platform"
    elif any(k in title for k in ['security', 'cybersecurity', 'infosec', 'penetration']):
        multiplier = 1.12
        domain = "Cybersecurity & InfoSec"
    elif any(k in title for k in ['data engineer', 'data architect', 'big data']):
        multiplier = 1.08
        domain = "Data Engineering"
    elif any(k in title for k in ['frontend', 'react', 'ui', 'web developer']):
        multiplier = 0.98
        domain = "Frontend / Web Development"
        
    # 3. Location Adjustment
    loc_factor = 1.0
    loc_label = "Remote (Worldwide / US Market Base)"
    is_india = any(k in location for k in ['india', 'pune', 'bangalore', 'bengaluru', 'mumbai', 'hyderabad', 'delhi', 'noida', 'gurgaon', 'gurugram', 'chennai', 'kolkata', 'ahmedabad', 'mh', 'ka', 'dl', 'in'])
    
    if is_india:
        loc_factor = 0.35
        loc_label = "India Tech Market (Pune / BLR / Metro Hubs)"
    elif any(k in location for k in ['uk', 'london', 'germany', 'berlin', 'amsterdam', 'europe', 'eu']):
        loc_factor = 0.78
        loc_label = "Europe / UK Tech Market"
    elif any(k in location for k in ['san francisco', 'sf', 'new york', 'nyc', 'seattle']):
        loc_factor = 1.20
        loc_label = "Tier 1 US Tech Hub (SF/NYC/Seattle)"
        
    p25 = int(round(p25 * multiplier * loc_factor, -3))
    p50 = int(round(p50 * multiplier * loc_factor, -3))
    p75 = int(round(p75 * multiplier * loc_factor, -3))
    p90 = int(round(p90 * multiplier * loc_factor, -3))
    
    if is_india:
        # Calibrated Indian Tech compensation ranges (Lakhs Per Annum)
        if "Junior" in level:
            in_p25, in_p50, in_p75, in_p90 = 2.8, 3.6, 5.0, 7.0
        elif level == "Leadership / Executive":
            in_p25, in_p50, in_p75, in_p90 = 42.0, 58.0, 75.0, 95.0
        elif level == "Senior / Staff / Lead":
            in_p25, in_p50, in_p75, in_p90 = 26.0, 34.0, 44.0, 55.0
        elif level == "Senior Engineer":
            in_p25, in_p50, in_p75, in_p90 = 16.0, 22.0, 28.0, 36.0
        else:
            in_p25, in_p50, in_p75, in_p90 = 9.0, 13.0, 17.5, 22.0

        p25_str = f"₹{round(in_p25 * multiplier, 1):g} LPA"
        p50_str = f"₹{round(in_p50 * multiplier, 1):g} LPA"
        p75_str = f"₹{round(in_p75 * multiplier, 1):g} LPA"
        p90_str = f"₹{round(in_p90 * multiplier, 1):g} LPA"
        num_val = str(int(round(in_p50 * multiplier * 100000)))
    else:
        p25_str = f"${p25:,.0f}"
        p50_str = f"${p50:,.0f}"
        p75_str = f"${p75:,.0f}"
        p90_str = f"${p90:,.0f}"
        num_val = str(p50)
        
    return {
        "has_posted_salary": bool(raw_salary),
        "posted_salary": raw_salary or "Not explicitly listed in posting",
        "level": level,
        "domain": domain,
        "location_context": loc_label,
        "percentiles": {
            "p25": p25_str,
            "p50_median": p50_str,
            "p75": p75_str,
            "p90_top": p90_str
        },
        "form_guidance": {
            "text_input": "Competitive / Open to discussion depending on total compensation package",
            "number_input": num_val,
            "negotiation_tip": f"When recruiters ask for your expectations, state: 'Based on market benchmarks for {job_data.get('title','this position')} and my expertise in {domain}, I am targeting in the range of {p50_str} - {p75_str}, but am flexible for the right growth opportunity.'"
        }
    }

def generate_tailored_resume_data(
    resume_data: Dict[str, Any], 
    job_data: Dict[str, Any], 
    api_key: str = ""
) -> Dict[str, Any]:
    """
    Synthesizes candidate background with target job requirements to produce
    an ATS-optimized tailored resume structure (headline, summary, prioritized skills, tailored bullets).
    """
    name = resume_data.get("name", "Candidate")
    target_title = job_data.get("title", "Software Engineer")
    company = job_data.get("company", "Target Employer")
    
    cand_skills = _clean_str_list(resume_data.get("skills", []))
    
    # Extract job keywords from tags, title, and description
    job_text = f"{target_title} {' '.join(_clean_str_list(job_data.get('tags', [])))} {str(job_data.get('description', ''))}".lower()
    
    matching_skills = []
    additional_skills = []
    
    for s in cand_skills:
        s_clean = s.strip()
        if not s_clean:
            continue
        if s_clean.lower() in job_text or any(w in job_text for w in s_clean.lower().split() if len(w) > 3):
            matching_skills.append(s_clean)
        else:
            additional_skills.append(s_clean)
            
    prioritized_skills = matching_skills + additional_skills
    if not prioritized_skills:
        prioritized_skills = cand_skills
        
    top_matches = matching_skills[:4] if matching_skills else cand_skills[:4]
    match_str = f" ({', '.join(top_matches)})" if top_matches else ""
    headline = f"{name} | {target_title}{match_str}"
    
    years_exp = "4+ years"
    try:
        import db
        years_exp = db.get_setting("years_exp", "4+ years")
    except Exception:
        pass
        
    # Generate tailored summary
    summary = ""
    if api_key:
        try:
            from google import genai
            client = genai.Client(api_key=api_key)
            prompt = f"""
You are an expert ATS resume strategist. Write a concise, 3-sentence professional summary for a candidate applying to this specific role.
Highlight their direct alignment with the target company and technology stack.

CANDIDATE:
Name: {name}
Skills: {', '.join(cand_skills)}
Experience: {str(resume_data.get('experience', ''))[:800]}

TARGET JOB:
Title: {target_title}
Company: {company}
Tech Stack / Description: {str(job_data.get('description', ''))[:1000]}

Keep it punchy, professional, and under 75 words. Do not use generic buzzwords.
"""
            res = _call_gemini(client, prompt)
            summary = res.text.strip()
        except Exception:
            pass
            
    if not summary:
        skill_mention = f"leveraging {', '.join(top_matches)}" if top_matches else "building scalable modern systems"
        summary = (
            f"Results-driven and innovative {target_title} with {years_exp} of experience {skill_mention}. "
            f"Proven track record of engineering scalable architectures, clean code standards, and automated deployment pipelines. "
            f"Excited to contribute hands-on technical excellence and high-velocity problem solving to {company}."
        )
        
    tailored_bullets = generate_tailored_bullets(resume_data, job_data, api_key)
    
    return {
        "name": name,
        "job_title": target_title,
        "company": company,
        "headline": headline,
        "summary": summary,
        "matching_skills": matching_skills,
        "prioritized_skills": prioritized_skills,
        "tailored_bullets": tailored_bullets
    }



def guess_company_domain(company: str) -> str:
    """Estimates corporate email domain from company name."""
    clean = re.sub(r'[^a-zA-Z0-9]', '', company).lower()
    return f"{clean}.com" if clean else "company.com"

def generate_cold_email(
    resume_data: Dict[str, Any], 
    job_data: Dict[str, Any], 
    contact_name: str = "",
    email_style: str = "high_impact",
    api_key: str = ""
) -> Dict[str, Any]:
    """
    Generates a personalized, high-converting cold email targeting HRs, recruiters, 
    or hiring managers, complete with subject lines and recipient domain predictions.
    """
    cand_name = resume_data.get('name', 'Candidate')
    cand_email = resume_data.get('email', 'mrityunjayk456@gmail.com')
    cand_phone = resume_data.get('phone', '+91-7972379015')
    cand_loc = resume_data.get('location', 'Pune, India')
    
    links = db.get_candidate_links(resume_data) if 'db' in globals() else {}
    li_url = links.get('linkedin', 'https://linkedin.com/in/mrityunjayk456')
    gh_url = links.get('github', 'https://github.com/mrityunjaymjk')
    
    company = job_data.get('company', 'your company')
    title = job_data.get('title', 'Software Engineer')
    
    skills = _clean_str_list(resume_data.get('skills', []))
    top_skill = skills[0] if skills else "Java"
    top_skills_str = ", ".join(skills[:3]) if skills else "Java, Spring Boot, MySQL"
    
    domain = guess_company_domain(company)
    suggested_emails = [
        f"careers@{domain}",
        f"hr@{domain}",
        f"recruiting@{domain}",
        f"talent@{domain}"
    ]
    if contact_name.strip():
        first = contact_name.strip().split()[0].lower()
        suggested_emails.insert(0, f"{first}@{domain}")
        suggested_emails.insert(1, f"{first}.hr@{domain}")

    salutation = f"Hi {contact_name.strip()}," if contact_name.strip() else "Dear Hiring Team,"

    # 1. High-Impact Pitch (Default)
    if email_style == "high_impact":
        subject = f"Application: {title} - {cand_name} ({top_skills_str})"
        body = f"""{salutation}

I hope this email finds you well. I noticed the {title} position at {company} and wanted to reach out directly to express my strong enthusiasm for joining your engineering team.

As a Backend Developer experienced in {top_skills_str}, I specialize in designing and deploying robust REST APIs and high-availability database architectures. In my recent roles, I have:
• Engineered secure Spring Boot REST APIs using Controller-Service-Repository architecture, DTOs, and JPA.
• Built merchant and subscription workflows handling high-volume transactions and third-party integrations (Stripe, Firebase).
• Implemented Spring Security, JWT authentication, and optimized complex JPQL/MySQL queries for maximum throughput.

Given {company}'s focus on scalable software and engineering excellence, I am confident I can make an immediate, positive impact on your upcoming technical milestones.

I have attached my tailored resume for your review. Would you be open to a brief 10-minute introductory conversation this week to discuss how my skill set aligns with your team's roadmap?

Thank you for your time and consideration.

Best regards,

{cand_name}
{cand_loc} | {cand_phone} | {cand_email}
LinkedIn: {li_url} | GitHub: {gh_url}
"""

    # 2. Value-First Project & Tech Match
    elif email_style in ("technical", "tech_focus"):
        subject = f"Technical Alignment: {title} @ {company} ({cand_name})"
        body = f"""{salutation}

I came across the {title} opening at {company} and was immediately drawn to your engineering stack. 

My hands-on experience is deeply centered on building production-grade services with {top_skills_str}:
1. API Architecture: Developed modular RESTful endpoints adhering to clean architecture, standardized error handling, and automated Swagger/Postman documentation.
2. Payment & Data Workflows: Built end-to-end payment gateway integrations, pagination, and multi-filter merchant pipelines.
3. Database Optimization: Fine-tuned relational schemas and queries in MySQL to ensure low latency and high consistency.

I would love the opportunity to contribute my technical rigor and backend expertise to {company}'s engineering challenges.

My resume is attached for your consideration. Are you available for a brief introductory call in the coming days?

Warm regards,

{cand_name}
{cand_phone} | {cand_email}
GitHub: {gh_url} | LinkedIn: {li_url}
"""

    # 3. Short & Sweet 3-Sentence Coffee Chat
    elif email_style == "short":
        subject = f"{cand_name} - {title} Role Inquiry"
        body = f"""{salutation}

I recently applied for the {title} opening at {company} and wanted to introduce myself directly.

With deep experience building scalable backend services in {top_skills_str}, my background directly aligns with the technical requirements outlined in your job posting.

I've attached my tailored resume—would you or someone on your engineering team be open to a quick 10-minute chat this week?

Best,

{cand_name}
{cand_phone} | {cand_email} | LinkedIn: {li_url}
"""

    # 4. Day 4 Follow-Up Bump
    else:
        subject = f"Following up: {title} application - {cand_name}"
        body = f"""{salutation}

I hope you're having a productive week. 

I wanted to quickly follow up on my note regarding the {title} position at {company}. I remain very enthusiastic about the opportunity to contribute my hands-on background in {top_skills_str} to your team.

I understand you must be reviewing many applicants, so I would love to answer any quick screening questions or provide additional technical work samples if helpful.

Looking forward to connecting when time permits!

Best regards,

{cand_name}
{cand_phone} | {cand_email}
"""

    return {
        "subject": subject.strip(),
        "body": body.strip(),
        "suggested_emails": suggested_emails,
        "primary_email": suggested_emails[0]
    }
