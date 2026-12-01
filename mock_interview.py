import json
import re
import time
from typing import Dict, Any, List, Optional
from datetime import datetime

try:
    import db
except Exception:
    db = None

try:
    import copilot
except Exception:
    copilot = None


DEFAULT_INTERVIEW_TOPICS = [
    "🎯 Comprehensive (Technical Core + Architecture + Behavioral)",
    "☕ Java & Spring Boot Deep Dive (Multithreading, Spring Core, JPA)",
    "⚛️ Frontend & React (Hooks, State Management, Performance)",
    "🏗️ System Design & Microservices (Scalability, Caching, Kafka, APIs)",
    "🤝 Behavioral & Leadership (STAR Method, Conflict, Ownership)"
]

DIFFICULTY_LEVELS = [
    "Junior / Associate (1-2 Years)",
    "Mid-Level Engineer (3-5 Years)",
    "Senior Engineer / Lead (5+ Years)"
]


def clean_transcript_text(text: str) -> str:
    """Cleans and formats speech recognition transcript."""
    if not text:
        return ""
    cleaned = text.strip()
    cleaned = re.sub(r'\s+', ' ', cleaned)
    if cleaned and cleaned[-1] not in '.!?':
        cleaned += '.'
    return cleaned


def transcribe_audio_with_gemini(
    audio_bytes: bytes, 
    mime_type: str = "audio/wav", 
    api_key: str = ""
) -> str:
    """
    Transcribes candidate spoken audio recording using Gemini multimodal perception.
    Supports audio/wav, audio/webm, audio/mp3, audio/ogg.
    """
    if not audio_bytes or not api_key:
        return ""
    try:
        from google import genai
        from google.genai import types
        client = genai.Client(api_key=api_key)
        audio_part = types.Part.from_bytes(data=audio_bytes, mime_type=mime_type)
        prompt = "Transcribe the following interview candidate spoken response accurately into clean English text. Return strictly the transcribed speech text without meta commentary."
        res = copilot._call_gemini(client, [audio_part, prompt])
        return res.text.strip()
    except Exception as e:
        print(f"Notice: Gemini audio transcription notice ({str(e)[:80]})")
        return ""


def get_default_mock_questions(
    job_data: Optional[Dict[str, Any]] = None, 
    resume_data: Optional[Dict[str, Any]] = None, 
    topic: str = "Comprehensive",
    difficulty: str = "Mid-Level Engineer (3-5 Years)"
) -> List[Dict[str, Any]]:
    """
    Offline heuristic questions customized to candidate stack and target company.
    Guarantees instantaneous test availability with zero latency or network dependencies.
    """
    if not job_data:
        job_data = {}
    if not resume_data:
        resume_data = {}
    company = job_data.get("company", "Target Employer")
    title = job_data.get("title", "Full Stack Software Engineer")
    skills = resume_data.get("skills", []) if resume_data else ["Java", "Spring Boot", "React", "SQL"]
    primary_skill = skills[0] if skills else "Java"
    secondary_skill = skills[1] if len(skills) > 1 else "Spring Boot"
    tertiary_skill = skills[2] if len(skills) > 2 else "React"

    is_senior = "Senior" in difficulty or "Lead" in difficulty
    is_junior = "Junior" in difficulty

    questions = [
        {
            "id": 1,
            "category": "Warm-up & Engineering Background",
            "role_focus": "Background & Architecture Overview",
            "question": f"Hello! Welcome to your interview for the {title} position at {company}. Could you please walk me through your engineering journey, highlighting your core experience with {primary_skill} and how you've designed production-grade services?",
            "eval_criteria": "Clear elevator pitch, concise timeline, explicit technical stack mention, confidence, and passion.",
            "sample_good_answer": f"Hi! I'm an engineer specializing in backend and full-stack development, primarily working with {primary_skill}, {secondary_skill}, and modern cloud architectures. In my recent roles, I have architected RESTful microservices, optimized query latency, and collaborated cross-functionally to ship scalable solutions. I'm excited about this opportunity at {company} because of your focus on high-impact scalable engineering.",
            "key_points": ["Elevator pitch", "Key technologies", "Scalability mindset", "Company alignment"]
        },
        {
            "id": 2,
            "category": "Core Technical Mastery",
            "role_focus": f"{primary_skill} & {secondary_skill} Deep-Dive",
            "question": f"In a high-throughput system handling thousands of concurrent requests, how would you prevent memory leaks and optimize database connection pooling when using {secondary_skill} and SQL databases?",
            "eval_criteria": "Understanding of connection poolers (HikariCP), garbage collection tuning, indexing, query optimization, and avoiding N+1 query antipatterns.",
            "sample_good_answer": f"To optimize concurrency, I configure HikariCP with optimal pool sizing matching available CPU cores and DB capacity. I ensure transactions are kept short to release connections quickly, implement database indexing for frequently filtered columns, and avoid N+1 queries using JOIN FETCH or batch fetching. For memory safety, I avoid unclosed streams or lingering thread-local references.",
            "key_points": ["HikariCP / Pool sizing", "Transaction boundaries", "Index optimization", "Avoid N+1 queries", "Thread safety"]
        },
        {
            "id": 3,
            "category": "System Architecture & Real-World Problem Solving",
            "role_focus": "Distributed Systems & Reliability",
            "question": f"Suppose a third-party downstream service that {company} relies on starts experiencing severe 5-second latency spikes and intermittent 503 errors. How would you architect our system to protect our users from cascading failures?",
            "eval_criteria": "Circuit breaker patterns (Resilience4j), asynchronous queuing (Kafka/RabbitMQ), fallback caches (Redis), idempotency, and graceful degradation.",
            "sample_good_answer": "I would implement the Circuit Breaker pattern with Resilience4j to fail fast when error thresholds are crossed. For read-heavy operations, I would serve stale cached data from Redis. For write operations, I'd buffer requests in an asynchronous message queue (like Kafka) with exponential backoff retries and dead-letter queues, ensuring our users receive immediate 202 Accepted status rather than timing out.",
            "key_points": ["Circuit breaker pattern", "Async queueing", "Cache fallback", "Dead-letter queues", "Graceful degradation"]
        },
        {
            "id": 4,
            "category": "Behavioral & STAR Execution",
            "role_focus": "Ownership, Collaboration & Pressure",
            "question": "Can you share a time when a critical bug or production outage occurred right before a scheduled release? How did you diagnose it, communicate with stakeholders, and prevent future recurrences?",
            "eval_criteria": "Structured STAR method (Situation, Task, Action, Result), calm systematic troubleshooting, transparent communication, and root cause post-mortems.",
            "sample_good_answer": "Situation: A critical null pointer exception surfaced in our payment processing pipeline 2 hours before release. Task: I needed to triage the root cause without delaying the release window. Action: I analyzed application logs, identified an unexpected API payload variation, implemented a defensive fallback null check with regression unit tests, and communicated ETA clearly to leadership. Result: We deployed with only a 15-minute delay, and I scheduled a blameless post-mortem that added automated contract testing to our CI/CD pipeline.",
            "key_points": ["Structured STAR response", "Root-cause triage", "Defensive coding & tests", "Blameless post-mortem"]
        }
    ]

    if "Frontend" in topic or "React" in topic:
        questions[1] = {
            "id": 2,
            "category": "Frontend Architecture & React",
            "role_focus": "State Management & Performance",
            "question": f"When building complex user interfaces in React, how do you handle state management across deeply nested components while preventing unnecessary re-renders?",
            "eval_criteria": "Knowledge of React Context vs Zustand/Redux, useMemo, useCallback, memoization, virtualized lists for large datasets, and code splitting.",
            "sample_good_answer": "I use atomic state management like Zustand or Context API with separated state/dispatch providers to avoid full tree re-renders. I utilize React.memo alongside useCallback for props stability, and implement virtualization with TanStack Virtual for long lists. For asynchronous server state, I rely on TanStack Query with automated caching and deduplication.",
            "key_points": ["State architecture", "useMemo & useCallback", "Virtualization", "Server-state caching"]
        }

    return questions


def generate_mock_interview_questions(
    job_data: Optional[Dict[str, Any]] = None,
    resume_data: Optional[Dict[str, Any]] = None,
    topic: str = "Comprehensive",
    difficulty: str = "Mid-Level Engineer (3-5 Years)",
    count: int = 4,
    api_key: str = ""
) -> List[Dict[str, Any]]:
    """
    Dynamically generates personalized mock interview questions via Gemini AI.
    Falls back gracefully to high-caliber offline questions if Gemini is unavailable.
    """
    job_data = job_data or {}
    resume_data = resume_data or {}

    if not api_key:
        return get_default_mock_questions(job_data, resume_data, topic, difficulty)

    try:
        from google import genai
        client = genai.Client(api_key=api_key)

        company = job_data.get("company", "Target Company")
        title = job_data.get("title", "Software Engineer")
        cand_name = resume_data.get("name", "Candidate")
        skills = resume_data.get("skills", [])
        experience = str(resume_data.get("experience", ""))[:800]
        job_desc = str(job_data.get("description", ""))[:1200]

        prompt = f"""
You are an expert Technical Interviewer and Engineering Hiring Manager at {company}.
Create exactly {count} realistic, role-specific, conversational mock interview questions for this candidate applying for {title}.

INTERVIEW CONFIGURATION:
- Focus Topic: {topic}
- Target Seniority: {difficulty}
- Target Employer: {company}
- Target Position: {title}
- Job Description: {job_desc}

CANDIDATE BACKGROUND:
- Name: {cand_name}
- Core Skills: {', '.join(skills[:12]) if isinstance(skills, list) else skills}
- Experience Highlight: {experience}

STRUCTURE OF QUESTIONS:
- Question 1: Warm-up & architectural background (conversational greeting + asking about candidate's background with their core stack).
- Question 2: Deep technical core question directly testing primary skills required in the job description.
- Question 3: Real-world system design / problem-solving scenario tailored to {company}'s domain.
- Question 4: Behavioral question following the STAR framework (Situation, Task, Action, Result).

Return STRICTLY valid JSON conforming to this schema:
{{
  "questions": [
    {{
      "id": 1,
      "category": "e.g. Core Technical Mastery / System Design / Behavioral",
      "role_focus": "Short topic label (e.g. Spring Boot Concurrency)",
      "question": "The spoken interview question as the interviewer would say it aloud to the candidate",
      "eval_criteria": "What the interviewer is specifically evaluating in the response",
      "sample_good_answer": "A concise model answer representing a senior engineer response",
      "key_points": ["Key concept 1", "Key concept 2", "Key concept 3"]
    }}
  ]
}}
"""
        res = copilot._call_gemini(client, prompt, config={"response_mime_type": "application/json"})
        parsed = json.loads(res.text)
        qs = parsed.get("questions", [])
        if qs and len(qs) >= 2:
            return qs[:count]
    except Exception as e:
        print(f"Notice: Gemini question generation unavailable ({str(e)[:80]}). Using offline questions.")

    return get_default_mock_questions(job_data, resume_data, topic, difficulty)


def evaluate_candidate_answer(
    question_obj: Dict[str, Any],
    candidate_answer: str,
    job_data: Optional[Dict[str, Any]] = None,
    resume_data: Optional[Dict[str, Any]] = None,
    api_key: str = ""
) -> Dict[str, Any]:
    """
    Evaluates candidate's spoken or written answer:
    Returns score (0-100), verbal feedback (spoken by Voice AI), strengths, improvements, and model answer.
    """
    job_data = job_data or {}
    resume_data = resume_data or {}
    clean_ans = clean_transcript_text(candidate_answer)
    word_count = len(clean_ans.split())

    if word_count < 8:
        return {
            "score": 35,
            "verdict": "Needs More Detail",
            "verbal_feedback": "Thank you for that start, but in a real interview, you'll want to elaborate with specific technical details and concrete examples.",
            "strengths": ["Clear initial direction"],
            "improvements": ["Answer is too brief (< 10 words)", "Explain the architectural 'why' behind your decision", "Include measurable metrics or real project context"],
            "ideal_answer": question_obj.get("sample_good_answer", "Provide a comprehensive answer covering technical mechanisms and trade-offs."),
            "technical_depth": "Basic",
            "communication_rating": "Too Brief"
        }

    if api_key:
        try:
            from google import genai
            client = genai.Client(api_key=api_key)

            q_text = question_obj.get("question", "")
            eval_criteria = question_obj.get("eval_criteria", "")
            sample_ans = question_obj.get("sample_good_answer", "")
            role_focus = question_obj.get("role_focus", "")

            prompt = f"""
You are an encouraging but rigorous Senior Technical Interviewer assessing a candidate's answer during a live mock interview.

INTERVIEW CONTEXT:
- Role: {job_data.get('title', 'Software Engineer')} at {job_data.get('company', 'Tech Company')}
- Topic: {role_focus}
- Question Asked: {q_text}
- Evaluation Criteria: {eval_criteria}
- Benchmark Model Answer: {sample_ans}

CANDIDATE'S ACTUAL SPOKEN RESPONSE:
"{clean_ans}"

Evaluate the response objectively. Return STRICTLY valid JSON conforming to this schema:
{{
  "score": integer between 40 and 98,
  "verdict": "Strong Answer" | "Competent & On Track" | "Needs Expansion",
  "verbal_feedback": "A natural, conversational 2-sentence remark that an interviewer would say aloud right now (e.g., 'Nice explanation of connection pooling. I liked how you mentioned query indexing. To take it further, remember to mention...'). Keep it under 40 words.",
  "strengths": ["Specific strong point 1", "Specific strong point 2"],
  "improvements": ["Specific area for improvement 1", "Specific missing concept 2"],
  "technical_depth": "High" | "Moderate" | "Foundational",
  "communication_rating": "Clear & Structured" | "Good" | "Unstructured"
}}
"""
            res = copilot._call_gemini(client, prompt, config={"response_mime_type": "application/json"})
            evaluated = json.loads(res.text)
            evaluated["ideal_answer"] = sample_ans
            return evaluated
        except Exception as e:
            print(f"Notice: Gemini evaluation fallback ({str(e)[:80]}). Running offline heuristic evaluation.")

    # Offline Heuristic Evaluation
    key_points = question_obj.get("key_points", ["architecture", "performance", "scalability"])
    matched_points = [kp for kp in key_points if any(w.lower() in clean_ans.lower() for w in kp.split() if len(w) > 3)]
    
    score = 65
    if word_count > 40:
        score += 10
    if len(matched_points) >= 2:
        score += 15
    if len(matched_points) >= 3:
        score += 5
    score = min(95, max(45, score))

    verdict = "Strong Answer" if score >= 80 else ("Competent & On Track" if score >= 65 else "Needs Expansion")
    spoken = f"Good discussion on {matched_points[0] if matched_points else 'the core problem'}. You demonstrated solid fundamentals. For a senior bar, make sure to also quantify your impact and highlight technical trade-offs."

    return {
        "score": score,
        "verdict": verdict,
        "verbal_feedback": spoken,
        "strengths": [f"Addressed {mp}" for mp in matched_points] if matched_points else ["Clear verbal response", "Relevant technical focus"],
        "improvements": [f"Elaborate on {kp}" for kp in key_points if kp not in matched_points][:2] or ["Quantify production outcomes with metrics", "Discuss trade-offs against alternative approaches"],
        "ideal_answer": question_obj.get("sample_good_answer", "Structure your answer using Action Verb + Technical Trade-off + Quantified Impact."),
        "technical_depth": "Moderate" if score >= 75 else "Foundational",
        "communication_rating": "Clear & Structured" if word_count > 30 else "Moderate"
    }


def generate_final_interview_scorecard(
    conversation_history: List[Dict[str, Any]],
    job_data: Optional[Dict[str, Any]] = None,
    resume_data: Optional[Dict[str, Any]] = None
) -> Dict[str, Any]:
    """Computes comprehensive interview scorecard and actionable coaching feedback."""
    job_data = job_data or {}
    resume_data = resume_data or {}
    if not conversation_history:
        return {}

    scores = [item.get("evaluation", {}).get("score", 70) for item in conversation_history]
    avg_score = int(round(sum(scores) / len(scores))) if scores else 70

    if avg_score >= 85:
        recommendation = "Strong Hire (Top 10% Candidate)"
        badge_color = "#10B981"
    elif avg_score >= 70:
        recommendation = "Recommend Hire / Meets Standard"
        badge_color = "#38BDF8"
    else:
        recommendation = "Needs Additional Preparation"
        badge_color = "#F59E0B"

    all_strengths = []
    all_improvements = []
    for item in conversation_history:
        ev = item.get("evaluation", {})
        all_strengths.extend(ev.get("strengths", []))
        all_improvements.extend(ev.get("improvements", []))

    # Deduplicate while preserving order
    unique_strengths = list(dict.fromkeys(all_strengths))[:5]
    unique_improvements = list(dict.fromkeys(all_improvements))[:5]

    return {
        "total_score": avg_score,
        "average_score": avg_score,
        "recommendation": recommendation,
        "badge_color": badge_color,
        "questions_answered": len(conversation_history),
        "strengths": unique_strengths or ["Solid technical vocabulary", "Cooperative tone"],
        "improvements": unique_improvements or ["Elaborate with deeper metrics", "Follow STAR framework more strictly"],
        "date_taken": datetime.now().strftime("%B %d, %Y at %I:%M %p")
    }


def get_voice_audio_player_html(
    text_to_speak: str, 
    auto_play: bool = True, 
    element_id: str = "voice_player"
) -> str:
    """
    Renders browser-native Web Speech Synthesis audio player:
    Speaks out loud in natural voice, with visual audio waveform and manual controls.
    Zero external dependencies, zero API costs, zero audio latency!
    """
    safe_text = json.dumps(text_to_speak)
    
    html = f"""
    <div id="container_{element_id}" style="background: rgba(15, 23, 42, 0.65); border: 1px solid rgba(56, 189, 248, 0.3); border-radius: 12px; padding: 12px 16px; margin: 10px 0; display: flex; align-items: center; justify-content: space-between; gap: 12px;">
        <div style="display: flex; align-items: center; gap: 10px;">
            <div id="wave_{element_id}" style="display: flex; align-items: center; gap: 3px; height: 24px;">
                <span class="bar" style="width: 3px; height: 6px; background: #38BDF8; border-radius: 2px; transition: height 0.2s;"></span>
                <span class="bar" style="width: 3px; height: 14px; background: #38BDF8; border-radius: 2px; transition: height 0.2s;"></span>
                <span class="bar" style="width: 3px; height: 8px; background: #38BDF8; border-radius: 2px; transition: height 0.2s;"></span>
                <span class="bar" style="width: 3px; height: 20px; background: #38BDF8; border-radius: 2px; transition: height 0.2s;"></span>
                <span class="bar" style="width: 3px; height: 10px; background: #38BDF8; border-radius: 2px; transition: height 0.2s;"></span>
            </div>
            <div>
                <div style="font-size: 0.82rem; font-weight: 700; color: #38BDF8; text-transform: uppercase; letter-spacing: 0.5px;">🎙️ AI Interviewer Voice</div>
                <div id="status_{element_id}" style="font-size: 0.75rem; color: #94A3B8;">Ready to speak</div>
            </div>
        </div>
        <div style="display: flex; gap: 8px;">
            <button id="btn_play_{element_id}" onclick="speakQuestion_{element_id}()" style="background: #0284C7; color: white; border: none; border-radius: 8px; padding: 6px 14px; font-size: 0.82rem; font-weight: 700; cursor: pointer; display: flex; align-items: center; gap: 5px; box-shadow: 0 2px 8px rgba(2, 132, 199, 0.4);">
                🔊 Listen
            </button>
            <button id="btn_stop_{element_id}" onclick="stopVoice_{element_id}()" style="background: rgba(239, 68, 68, 0.2); color: #F87171; border: 1px solid #EF4444; border-radius: 8px; padding: 6px 12px; font-size: 0.82rem; font-weight: 600; cursor: pointer;">
                ⏹️ Stop
            </button>
        </div>
    </div>

    <script>
    var currentUtterance_{element_id} = null;
    var speechText_{element_id} = {safe_text};
    var waveInterval_{element_id} = null;

    function animateWave_{element_id}(active) {{
        var wave = document.getElementById("wave_{element_id}");
        if (!wave) return;
        var bars = wave.getElementsByClassName("bar");
        if (active) {{
            if (waveInterval_{element_id}) clearInterval(waveInterval_{element_id});
            waveInterval_{element_id} = setInterval(function() {{
                for (var i = 0; i < bars.length; i++) {{
                    var h = Math.floor(Math.random() * 20) + 4;
                    bars[i].style.height = h + "px";
                }}
            }}, 150);
        }} else {{
            if (waveInterval_{element_id}) clearInterval(waveInterval_{element_id});
            for (var i = 0; i < bars.length; i++) {{
                bars[i].style.height = "6px";
            }}
        }}
    }}

    function speakQuestion_{element_id}() {{
        if (!('speechSynthesis' in window)) {{
            document.getElementById("status_{element_id}").innerText = "Speech synthesis not supported in this browser.";
            return;
        }}
        window.speechSynthesis.cancel();

        var u = new SpeechSynthesisUtterance(speechText_{element_id});
        u.rate = 1.0;
        u.pitch = 1.0;

        // Prioritize natural English voices
        var voices = window.speechSynthesis.getVoices();
        var selectedVoice = voices.find(function(v) {{
            return v.lang.startsWith("en") && (v.name.includes("Natural") || v.name.includes("Google") || v.name.includes("Samantha") || v.name.includes("David"));
        }}) || voices.find(function(v) {{ return v.lang.startsWith("en"); }});
        
        if (selectedVoice) u.voice = selectedVoice;

        u.onstart = function() {{
            document.getElementById("status_{element_id}").innerText = "Speaking aloud...";
            animateWave_{element_id}(true);
        }};
        u.onend = function() {{
            document.getElementById("status_{element_id}").innerText = "Finished speaking";
            animateWave_{element_id}(false);
        }};
        u.onerror = function() {{
            document.getElementById("status_{element_id}").innerText = "Audio playback ended";
            animateWave_{element_id}(false);
        }};

        currentUtterance_{element_id} = u;
        window.speechSynthesis.speak(u);
    }}

    function stopVoice_{element_id}() {{
        if ('speechSynthesis' in window) {{
            window.speechSynthesis.cancel();
            document.getElementById("status_{element_id}").innerText = "Audio stopped";
            animateWave_{element_id}(false);
        }}
    }}

    {'setTimeout(speakQuestion_' + element_id + ', 400);' if auto_play else ''}
    </script>
    """
    return html


def get_live_voice_mic_html(element_id: str = "voice_mic") -> str:
    """
    Interactive Live Microphone component using Web Speech Recognition (Chrome/Edge/Brave).
    Captures spoken candidate answers in real-time with waveform animation and one-click copy.
    """
    html = f"""
    <div id="mic_box_{element_id}" style="background: rgba(30, 41, 59, 0.7); border: 2px dashed rgba(56, 189, 248, 0.4); border-radius: 14px; padding: 18px; text-align: center; margin: 12px 0;">
        <div style="display: flex; align-items: center; justify-content: center; gap: 12px; margin-bottom: 10px;">
            <button id="mic_btn_{element_id}" onclick="toggleMic_{element_id}()" style="width: 58px; height: 58px; border-radius: 50%; background: linear-gradient(135deg, #0284C7 0%, #38BDF8 100%); border: none; color: white; font-size: 24px; cursor: pointer; box-shadow: 0 4px 16px rgba(2, 132, 199, 0.4); transition: transform 0.2s, background 0.2s; display: flex; align-items: center; justify-content: center;">
                🎙️
            </button>
            <div style="text-align: left;">
                <div id="mic_label_{element_id}" style="font-weight: 700; color: #F8FAFC; font-size: 1rem;">Click Mic to Start Speaking</div>
                <div id="mic_sub_{element_id}" style="font-size: 0.78rem; color: #94A3B8;">Real-time Speech Recognition (Chrome, Edge & Safari supported)</div>
            </div>
        </div>

        <div id="transcript_preview_{element_id}" style="min-height: 48px; background: rgba(15, 23, 42, 0.85); border: 1px solid rgba(148, 163, 184, 0.2); border-radius: 8px; padding: 10px 14px; color: #F1F5F9; font-size: 0.90rem; text-align: left; font-style: italic; margin-top: 10px;">
            Your live spoken words will appear here in real-time...
        </div>

        <div style="margin-top: 12px; display: flex; justify-content: flex-end; gap: 8px;">
            <button onclick="copyTranscript_{element_id}()" style="background: rgba(56, 189, 248, 0.15); color: #38BDF8; border: 1px solid rgba(56, 189, 248, 0.35); border-radius: 6px; padding: 5px 12px; font-size: 0.78rem; font-weight: 600; cursor: pointer;">
                📋 Copy Spoken Answer
            </button>
            <button onclick="clearTranscript_{element_id}()" style="background: transparent; color: #94A3B8; border: 1px solid rgba(148, 163, 184, 0.2); border-radius: 6px; padding: 5px 12px; font-size: 0.78rem; cursor: pointer;">
                Clear
            </button>
        </div>
    </div>

    <script>
    var recognition_{element_id} = null;
    var isListening_{element_id} = false;
    var finalTranscript_{element_id} = "";

    function initRecognition_{element_id}() {{
        var SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
        if (!SpeechRecognition) {{
            document.getElementById("mic_label_{element_id}").innerText = "Web Speech API not supported";
            document.getElementById("mic_sub_{element_id}").innerText = "Please use Chrome, Edge, or type your answer below.";
            return null;
        }}
        var r = new SpeechRecognition();
        r.continuous = true;
        r.interimResults = true;
        r.lang = "en-US";

        r.onstart = function() {{
            isListening_{element_id} = true;
            document.getElementById("mic_btn_{element_id}").style.background = "linear-gradient(135deg, #EF4444 0%, #DC2626 100%)";
            document.getElementById("mic_btn_{element_id}").style.transform = "scale(1.08)";
            document.getElementById("mic_label_{element_id}").innerText = "Listening to your voice... (Click to Stop)";
            document.getElementById("mic_label_{element_id}").style.color = "#EF4444";
        }};

        r.onresult = function(event) {{
            var interim = "";
            for (var i = event.resultIndex; i < event.results.length; ++i) {{
                if (event.results[i].isFinal) {{
                    finalTranscript_{element_id} += event.results[i][0].transcript + " ";
                }} else {{
                    interim += event.results[i][0].transcript;
                }}
            }}
            var disp = finalTranscript_{element_id} + interim;
            document.getElementById("transcript_preview_{element_id}").innerText = disp || "Listening...";
            document.getElementById("transcript_preview_{element_id}").style.fontStyle = "normal";
        }};

        r.onerror = function(event) {{
            console.warn("Speech recognition error:", event.error);
            stopMic_{element_id}();
        }};

        r.onend = function() {{
            stopMic_{element_id}();
        }};

        return r;
    }}

    function toggleMic_{element_id}() {{
        if (!recognition_{element_id}) {{
            recognition_{element_id} = initRecognition_{element_id}();
        }}
        if (!recognition_{element_id}) return;

        if (isListening_{element_id}) {{
            recognition_{element_id}.stop();
            stopMic_{element_id}();
        }} else {{
            try {{
                recognition_{element_id}.start();
            }} catch(e) {{
                console.log(e);
            }}
        }}
    }}

    function stopMic_{element_id}() {{
        isListening_{element_id} = false;
        var btn = document.getElementById("mic_btn_{element_id}");
        if (btn) {{
            btn.style.background = "linear-gradient(135deg, #0284C7 0%, #38BDF8 100%)";
            btn.style.transform = "scale(1)";
        }}
        var lbl = document.getElementById("mic_label_{element_id}");
        if (lbl) {{
            lbl.innerText = "Click Mic to Speak Again";
            lbl.style.color = "#F8FAFC";
        }}
    }}

    function copyTranscript_{element_id}() {{
        var text = document.getElementById("transcript_preview_{element_id}").innerText;
        if (text && text.indexOf("Your live spoken words") === -1) {{
            navigator.clipboard.writeText(text).then(function() {{
                var lbl = document.getElementById("mic_label_{element_id}");
                var old = lbl.innerText;
                lbl.innerText = "✅ Answer Copied to Clipboard! (Paste into text box below)";
                setTimeout(function() {{ lbl.innerText = old; }}, 2500);
            }});
        }}
    }}

    function clearTranscript_{element_id}() {{
        finalTranscript_{element_id} = "";
        document.getElementById("transcript_preview_{element_id}").innerText = "Your live spoken words will appear here in real-time...";
        document.getElementById("transcript_preview_{element_id}").style.fontStyle = "italic";
    }}
    </script>
    """
    return html


def render_voice_mock_interview_studio(
    target_job: Optional[Dict[str, Any]] = None,
    session_key: str = "mock_interview_session"
):
    """
    Renders the complete Voice AI Mock Interview studio.
    Can be seamlessly embedded as a tab inside 'Match & Co-Pilot' or as a standalone page.
    """
    import streamlit as st
    import streamlit.components.v1 as components

    active_resume = db.get_active_resume() if db else {}
    gemini_key = db.get_setting("gemini_api_key", "") if db else ""
    all_jobs = db.get_all_jobs() if db else []

    # Initialize session state for this interview instance
    if session_key not in st.session_state:
        st.session_state[session_key] = {
            "status": "setup",  # 'setup', 'active', 'scorecard'
            "job": target_job,
            "questions": [],
            "current_idx": 0,
            "history": [],
            "last_eval": None,
            "auto_speak": True,
            "draft_answer": ""
        }
    session = st.session_state[session_key]

    # If target_job was provided externally, update it in session
    if target_job and not session.get("job"):
        session["job"] = target_job

    # ================= 1. SETUP VIEW =================
    if session["status"] == "setup":
        st.markdown("### 🎙️ Voice AI Interactive Mock Interview Studio")
        st.markdown(
            "Practice live technical and behavioral interviews with an autonomous Voice AI Hiring Manager. "
            "The AI **speaks questions aloud**, listens to your voice via microphone, grades your technical depth, "
            "and delivers immediate spoken coaching before the next round."
        )

        with st.container(border=True):
            st.markdown("#### ⚙️ Configure Your Mock Interview")

            # Job Selection
            current_job = session.get("job") or target_job
            if current_job:
                st.markdown(f"""
                <div style="background: rgba(56, 189, 248, 0.1); border: 1px solid rgba(56, 189, 248, 0.3); border-radius: 10px; padding: 12px 16px; margin-bottom: 15px;">
                    <div style="font-size: 0.75rem; font-weight: 700; color: #38BDF8; text-transform: uppercase;">🎯 Target Position</div>
                    <div style="font-size: 1.15rem; font-weight: 800; color: #F8FAFC;">{current_job.get('title', 'Role')} @ {current_job.get('company', 'Employer')}</div>
                    <div style="font-size: 0.85rem; color: #94A3B8; margin-top: 2px;">📍 {current_job.get('location', 'Remote')} &nbsp;•&nbsp; 🏷️ {current_job.get('source', 'Web')}</div>
                </div>
                """, unsafe_allow_html=True)
                selected_job = current_job
            else:
                if all_jobs:
                    job_options = {f"{j.get('title')} @ {j.get('company')} ({j.get('location', 'Remote')})": j for j in all_jobs[:80]}
                    job_label = st.selectbox("Select Target Role for Interview Practice:", list(job_options.keys()))
                    selected_job = job_options[job_label]
                    session["job"] = selected_job
                else:
                    selected_job = {
                        "title": "Full Stack Java Developer",
                        "company": "Target Tech Employer",
                        "location": "Pune, India / Remote",
                        "description": "Full stack development with Java, Spring Boot, React, Microservices, and REST APIs."
                    }
                    session["job"] = selected_job

            col_cfg1, col_cfg2, col_cfg3 = st.columns(3)
            with col_cfg1:
                selected_topic = st.selectbox(
                    "Interview Focus Round:",
                    DEFAULT_INTERVIEW_TOPICS,
                    index=0,
                    key=f"topic_{session_key}"
                )
            with col_cfg2:
                selected_diff = st.selectbox(
                    "Seniority Level:",
                    DIFFICULTY_LEVELS,
                    index=1,
                    key=f"diff_{session_key}"
                )
            with col_cfg3:
                q_count = st.selectbox(
                    "Number of Rounds:",
                    [3, 4, 5],
                    index=1,
                    format_func=lambda x: f"{x} Interview Questions",
                    key=f"cnt_{session_key}"
                )

            auto_speak_pref = st.checkbox(
                "🔊 Auto-Speak AI Interviewer Questions & Verbal Feedback (Natural Voice)",
                value=session.get("auto_speak", True),
                key=f"voice_toggle_{session_key}",
                help="When enabled, your browser speaks the question out loud automatically as soon as each round begins!"
            )
            session["auto_speak"] = auto_speak_pref

            st.write("")
            if st.button("🚀 Begin Voice AI Mock Interview", type="primary", use_container_width=True, key=f"btn_start_{session_key}"):
                with st.spinner("AI Interviewer is analyzing the job description and preparing tailored interview rounds..."):
                    qs = generate_mock_interview_questions(
                        job_data=selected_job,
                        resume_data=active_resume,
                        topic=selected_topic,
                        difficulty=selected_diff,
                        count=q_count,
                        api_key=gemini_key
                    )
                    session["questions"] = qs
                    session["current_idx"] = 0
                    session["history"] = []
                    session["last_eval"] = None
                    session["status"] = "active"
                    session["job"] = selected_job
                    st.rerun()

    # ================= 2. ACTIVE INTERVIEW VIEW =================
    elif session["status"] == "active":
        questions = session.get("questions", [])
        idx = session.get("current_idx", 0)
        total_qs = len(questions)

        if idx >= total_qs:
            session["status"] = "scorecard"
            st.rerun()
            return

        curr_q = questions[idx]
        job = session.get("job", {})

        # Header with Round Counter & Progress
        st.markdown(f"#### 🎙️ Voice Mock Test: Round {idx + 1} of {total_qs}")
        pct_done = int(((idx) / total_qs) * 100)
        st.progress(pct_done / 100, text=f"Progress: {idx}/{total_qs} questions completed ({pct_done}%)")

        # Previous Question Verbal Feedback
        last_eval = session.get("last_eval")
        if last_eval and idx > 0:
            with st.container(border=True):
                c_fb1, c_fb2 = st.columns([3.2, 1.2])
                with c_fb1:
                    st.markdown(f"**🗣️ AI Interviewer Feedback on Previous Question:**")
                    st.markdown(f'<div style="font-size: 0.95rem; color: #38BDF8; font-style: italic;">"{last_eval.get("verbal_feedback", "")}"</div>', unsafe_allow_html=True)
                with c_fb2:
                    sc = last_eval.get("score", 70)
                    sc_color = "#10B981" if sc >= 80 else ("#38BDF8" if sc >= 65 else "#F59E0B")
                    st.markdown(f'<div style="text-align: right; font-size: 1.3rem; font-weight: 800; color: {sc_color};">{sc}/100</div>', unsafe_allow_html=True)
                    st.markdown(f'<div style="text-align: right; font-size: 0.8rem; color: #94A3B8;">{last_eval.get("verdict", "")}</div>', unsafe_allow_html=True)

                # Voice player for the previous verbal feedback
                components.html(get_voice_audio_player_html(last_eval.get("verbal_feedback", ""), auto_play=True, element_id=f"voice_fb_{idx-1}"), height=60)

                with st.expander(f"📋 View Technical Analysis & Model Answer for Q{idx}", expanded=False):
                    col_str, col_imp = st.columns(2)
                    with col_str:
                        st.markdown("**✅ Key Strengths Identified:**")
                        for s in last_eval.get("strengths", []):
                            st.write(f"- {s}")
                    with col_imp:
                        st.markdown("**💡 Areas for Improvement:**")
                        for imp in last_eval.get("improvements", []):
                            st.write(f"- {imp}")
                    st.markdown("**🏆 Benchmark Model Answer:**")
                    st.info(last_eval.get("ideal_answer", ""))

            st.divider()

        # CURRENT QUESTION CARD
        with st.container(border=True):
            col_qh1, col_qh2 = st.columns([3, 1.2])
            with col_qh1:
                st.markdown(f'<span style="background: rgba(56, 189, 248, 0.15); color: #38BDF8; border: 1px solid rgba(56, 189, 248, 0.35); padding: 3px 10px; border-radius: 9999px; font-size: 0.75rem; font-weight: 700; text-transform: uppercase;">{curr_q.get("category", "Technical Competency")}</span>', unsafe_allow_html=True)
            with col_qh2:
                st.markdown(f'<div style="text-align: right; font-size: 0.8rem; color: #94A3B8;">Target: <strong>{job.get("company", "Company")}</strong></div>', unsafe_allow_html=True)

            # Web Speech API Audio Player (Speaks question out loud)
            components.html(get_voice_audio_player_html(curr_q.get("question", ""), auto_play=session.get("auto_speak", True), element_id=f"voice_q_{idx}"), height=65)

            # Question Text
            st.markdown(f"""
            <div style="background: rgba(15, 23, 42, 0.7); border-left: 4px solid #38BDF8; padding: 14px 18px; border-radius: 8px; margin: 10px 0;">
                <div style="font-size: 1.15rem; font-weight: 700; color: #F8FAFC; line-height: 1.5;">
                    💬 "{curr_q.get('question', '')}"
                </div>
            </div>
            """, unsafe_allow_html=True)
            st.caption(f"🎯 **Evaluation Focus:** {curr_q.get('eval_criteria', 'Technical accuracy and structured explanation')}")

            # CANDIDATE ANSWERING SECTION
            st.markdown("##### 🎙️ Your Spoken / Written Response:")

            # Interactive Live Voice Mic Widget
            components.html(get_live_voice_mic_html(f"mic_{idx}"), height=170)

            # Native Audio Recording (Fallback / Multimodal)
            audio_col1, audio_col2 = st.columns([2.5, 1.5])
            with audio_col1:
                user_audio_file = st.audio_input("Or Record Voice Audio Directly:", key=f"audio_input_{session_key}_{idx}")
            with audio_col2:
                if user_audio_file is not None:
                    st.write("")
                    st.write("")
                    if st.button("✨ Transcribe Audio to Text", key=f"btn_trans_{idx}", use_container_width=True):
                        with st.spinner("Transcribing your spoken recording with Gemini..."):
                            audio_bytes = user_audio_file.read()
                            trans_text = transcribe_audio_with_gemini(audio_bytes, mime_type=user_audio_file.type, api_key=gemini_key)
                            if trans_text:
                                session["draft_answer"] = trans_text
                                st.success("Transcribed! Review below.")
                                st.rerun()

            # Text Area for Spoken Response
            user_answer_text = st.text_area(
                "Spoken Transcript / Final Response:",
                value=session.get("draft_answer", ""),
                placeholder="Click the microphone above to speak aloud (words will appear live), or type your response here...",
                key=f"ans_text_area_{session_key}_{idx}",
                height=130
            )

            # Action Buttons
            btn_c1, btn_c2, btn_c3 = st.columns([2, 1, 1])
            with btn_c1:
                submit_ans_clicked = st.button("📤 Submit Answer to Voice AI", type="primary", use_container_width=True, key=f"btn_sub_{idx}")
            with btn_c2:
                skip_clicked = st.button("⏭️ Skip Question", use_container_width=True, key=f"btn_skip_{idx}")
            with btn_c3:
                end_clicked = st.button("⏹️ End Test", use_container_width=True, key=f"btn_end_{idx}")

            if submit_ans_clicked:
                if not user_answer_text or len(user_answer_text.strip()) < 5:
                    st.warning("⚠️ Please speak into the microphone or type your response before submitting!")
                else:
                    with st.spinner("Voice AI is analyzing your answer against technical criteria and grading delivery..."):
                        evaluation = evaluate_candidate_answer(
                            question_obj=curr_q,
                            candidate_answer=user_answer_text,
                            job_data=job,
                            resume_data=active_resume,
                            api_key=gemini_key
                        )
                        session["history"].append({
                            "question": curr_q,
                            "answer": user_answer_text,
                            "evaluation": evaluation
                        })
                        session["last_eval"] = evaluation
                        session["draft_answer"] = ""
                        session["current_idx"] += 1

                        if session["current_idx"] >= total_qs:
                            session["status"] = "scorecard"
                        st.rerun()

            elif skip_clicked:
                session["current_idx"] += 1
                session["draft_answer"] = ""
                session["last_eval"] = None
                if session["current_idx"] >= total_qs:
                    session["status"] = "scorecard"
                st.rerun()

            elif end_clicked:
                session["status"] = "scorecard"
                st.rerun()

    # ================= 3. SCORECARD VIEW =================
    elif session["status"] == "scorecard":
        history = session.get("history", [])
        job = session.get("job", {})

        st.markdown("### 🏆 Live Mock Interview Scorecard")
        st.markdown(f"Performance report for **{job.get('title', 'Software Engineer')}** at **{job.get('company', 'Employer')}**.")

        if not history:
            st.info("No answers were recorded during this session. Click below to start a new mock test!")
            if st.button("🔄 Start New Mock Test", type="primary"):
                session["status"] = "setup"
                st.rerun()
            return

        scorecard = generate_final_interview_scorecard(history, job, active_resume)

        # Big Hero Score Banner
        st.markdown(f"""
        <div style="background: rgba(15, 23, 42, 0.85); border: 2px solid {scorecard['badge_color']}; border-radius: 16px; padding: 26px 20px; text-align: center; margin: 15px 0 25px 0; box-shadow: 0 0 30px rgba(56, 189, 248, 0.2);">
            <div style="font-size: 2.6rem; margin-bottom: 2px;">🏆 🎯</div>
            <div style="font-size: 1.4rem; font-weight: 800; color: #FFFFFF; text-transform: uppercase; letter-spacing: 0.5px;">
                Overall Interview Performance Score
            </div>
            <div style="font-size: 3.2rem; font-weight: 900; color: {scorecard['badge_color']}; line-height: 1.1; margin: 10px 0;">
                {scorecard['total_score']} / 100
            </div>
            <div style="display: inline-block; background: rgba(56, 189, 248, 0.12); border: 1px solid {scorecard['badge_color']}; color: {scorecard['badge_color']}; padding: 6px 20px; border-radius: 9999px; font-weight: 700; font-size: 1.05rem;">
                {scorecard['recommendation']}
            </div>
            <div style="font-size: 0.85rem; color: #94A3B8; margin-top: 10px;">
                {scorecard['questions_answered']} Rounds Evaluated &nbsp;•&nbsp; {scorecard['date_taken']}
            </div>
        </div>
        """, unsafe_allow_html=True)

        # Strengths & Growth Areas Columns
        col_res1, col_res2 = st.columns(2)
        with col_res1:
            with st.container(border=True):
                st.markdown("#### ✅ Demonstrated Strengths")
                for st_point in scorecard.get("strengths", []):
                    st.write(f"🌟 **{st_point}**")
        with col_res2:
            with st.container(border=True):
                st.markdown("#### 💡 High-Impact Growth Areas")
                for imp_point in scorecard.get("improvements", []):
                    st.write(f"🎯 **{imp_point}**")

        st.divider()

        # Detailed Question Breakdown
        st.markdown("#### 📋 Question-by-Question Detailed Breakdown")
        for idx, item in enumerate(history, 1):
            q_info = item.get("question", {})
            user_ans = item.get("answer", "")
            eval_info = item.get("evaluation", {})
            sc = eval_info.get("score", 70)
            sc_color = "#10B981" if sc >= 80 else ("#38BDF8" if sc >= 65 else "#F59E0B")

            with st.expander(f"Round {idx}: {q_info.get('role_focus', 'Question')} — Score: {sc}/100 ({eval_info.get('verdict', '')})", expanded=(idx == 1)):
                st.markdown(f"**💬 Question Asked:** {q_info.get('question', '')}")
                st.markdown(f"**🗣️ Your Spoken Answer:**")
                st.info(f'"{user_ans}"')

                st.markdown(f"**🤖 AI Interviewer Evaluation ({sc}/100):**")
                st.write(f"_{eval_info.get('verbal_feedback', '')}_")

                col_e1, col_e2 = st.columns(2)
                with col_e1:
                    st.markdown("**What went well:**")
                    for s in eval_info.get("strengths", []):
                        st.write(f"- {s}")
                with col_e2:
                    st.markdown("**How to score higher:**")
                    for imp in eval_info.get("improvements", []):
                        st.write(f"- {imp}")

                st.markdown("**🏆 Reference Benchmark Answer:**")
                st.success(eval_info.get("ideal_answer", q_info.get("sample_good_answer", "")))

        st.divider()

        # Restart / Retake Button
        col_end1, col_end2 = st.columns(2)
        with col_end1:
            if st.button("🔄 Retake Mock Interview / Practice Again", type="primary", use_container_width=True):
                session["status"] = "setup"
                session["history"] = []
                session["current_idx"] = 0
                session["last_eval"] = None
                st.rerun()
        with col_end2:
            if st.button("📊 View Application Tracker", use_container_width=True):
                st.session_state.current_page = "📊 Application Tracker"
                st.rerun()

