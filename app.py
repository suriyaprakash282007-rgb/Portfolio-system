"""SURIYA — DOOMSDAY PROTOCOL backend (Flask).
Serves the site, resume download, /api/chat (Claude, resume-grounded) and /api/contact (SMTP or local file)."""
import json, os, re, smtplib, time
from collections import defaultdict, deque
from datetime import datetime, timezone
from email.message import EmailMessage
from pathlib import Path
from flask import Flask, jsonify, request, send_from_directory

try:
    from dotenv import load_dotenv; load_dotenv()
except ImportError:
    pass

BASE = Path(__file__).parent
app = Flask(__name__, static_folder="static", static_url_path="/static")
app.config["MAX_CONTENT_LENGTH"] = 32 * 1024

OWNER_EMAIL = os.getenv("OWNER_EMAIL", "suriyaprakash282007@gmail.com")
MODEL = os.getenv("ANTHROPIC_MODEL", "claude-sonnet-5-5")

RESUME_CONTEXT = """You are DOOMSDAY AI, the assistant on Suriya Prakash V's portfolio. Answer ONLY from the facts below, briefly and in a confident, slightly cinematic tone. If something is not in the facts, say you don't have it and suggest contacting Suriya. Never invent links, results, dates or skills.
PROFILE: B.Tech Artificial Intelligence and Data Science undergraduate at Jansons Institute of Technology, Coimbatore (expected graduation 2028). Roles: AI & Data Science, Full Stack Developer, Data Analyst, Cloud Engineer, App Developer. Based in Coimbatore, Tamil Nadu, India. Languages: English (Advanced), Tamil (Advanced), Telugu (Intermediate), Malayalam (Good).
CONTACT: suriyaprakash282007@gmail.com; LinkedIn linkedin.com/in/suriya-prakash-v-ab3ba634a; GitHub github.com/suriyaprakash282007-rgb.
SKILLS: Java, Python, JavaScript, SQL; HTML5, CSS3, Bootstrap, React.js, Node.js, REST APIs; Spring Boot, MySQL, MongoDB; Machine Learning, Data Visualization, Power BI, Pandas, NumPy, Cloud Computing Fundamentals; Git, GitHub, VS Code, Android Studio, Postman, Microsoft Excel.
INTERNSHIPS: Full Stack Developer, iStudio (3 mo: React, Java APIs, MySQL, CRUD, API testing, Git); Web Development, Axlero Solutions (3 mo: responsive React components, REST APIs, Agile); Web Development, Developers Arena (3 mo: dynamic responsive apps, performance, GitHub); Web Development, Ether Services (1 mo); Cloud Computing, Appin Technology (1 mo: IaaS/PaaS/SaaS, security, virtualization); Web Development, Thamizhan Skills (1 mo); Data Science, Swynex Technologies (1 mo: Python, Pandas, NumPy, EDA, ML basics); Data Analyst, Appin Technology (1 mo: Python, SQL, Excel, Power BI, dashboards).
PROJECTS (completed): FoodSave - leftover food redistribution (Java, Spring Boot, React, MySQL); Public Complaint Text Analyzer (Python, NLP, AWS Comprehend, React); AI-Based Face Recognition Biometric Authentication (Python, OpenCV, face_recognition, NumPy); Hand Gesture to Text Recognition (Python, OpenCV, MediaPipe); Password Strength Checker & Hashing Tool (Python, Streamlit, hashlib, RegEx, SHA-256).
PROJECTS (ongoing): Workspace & Notion Assistant, agentic AI (Python, LLMs, MCP, Notion API); Sentiment Analysis & Text Categorization Toolkit (Python, LLMs, Hugging Face, Streamlit, Pandas); Legal AI Assistant, RAG (Python, LangChain, FAISS, Streamlit); Answer Sheet Validator (Python, React, OCR, OpenCV).
CERTIFICATIONS: IBM SkillsBuild; Supply Chain Management Fundamentals; Frontend Web Development; internship certificates from Appin Technology (web, cloud), Ether Services, Thamizhan Skills, iStudio, Axlero Solutions, Developers Arena.
ACHIEVEMENTS: multiple internships; AI-powered web apps across healthcare, agriculture and civic domains; hackathon participation."""

FALLBACK = [
    (r"project|mission|built", "Nine projects. Completed: FoodSave, Public Complaint Text Analyzer, Face Recognition Biometric Authentication, Hand Gesture to Text, Password Strength Checker & Hashing Tool. Ongoing: Workspace & Notion Assistant, Sentiment Analysis Toolkit, Legal AI Assistant (RAG), Answer Sheet Validator."),
    (r"skill|tech|stack|language", "Java, Python, JavaScript, SQL; React.js, Node.js, Spring Boot, REST APIs; MySQL, MongoDB; Machine Learning, Pandas, NumPy, Power BI; Git, GitHub, Postman."),
    (r"intern|experience|career", "Eight internships: iStudio, Axlero Solutions, Developers Arena, Ether Services, Thamizhan Skills, Appin Technology (cloud and data analyst) and Swynex Technologies."),
    (r"educat|college|graduat", "B.Tech AI & Data Science, Jansons Institute of Technology, Coimbatore, expected 2028."),
    (r"contact|email|linkedin|github|hire", f"Email {OWNER_EMAIL} · linkedin.com/in/suriya-prakash-v-ab3ba634a · github.com/suriyaprakash282007-rgb"),
]

_hits = defaultdict(deque)
def limited(key, n, per=60):
    now, q = time.time(), _hits[key]
    while q and now - q[0] > per: q.popleft()
    if len(q) >= n: return True
    q.append(now); return False

def ip(): return request.headers.get("X-Forwarded-For", request.remote_addr or "?").split(",")[0].strip()

@app.get("/")
def index(): return send_from_directory("static", "index.html")

@app.get("/resume")
def resume():
    return send_from_directory("static/resume", "Suriya_Prakash_V_Resume.docx", as_attachment=True)

@app.get("/api/health")
def health(): return {"status": "online", "llm": bool(os.getenv("ANTHROPIC_API_KEY")), "mail": bool(os.getenv("SMTP_HOST"))}

@app.post("/api/chat")
def chat():
    if limited("chat:" + ip(), 15): return jsonify(error="Too many requests"), 429
    d = request.get_json(silent=True) or {}
    msg = str(d.get("message", "")).strip()[:500]
    if not msg: return jsonify(error="Empty message"), 400
    hist = [{"role": m["role"], "content": str(m["content"])[:800]} for m in (d.get("history") or [])[-6:]
            if isinstance(m, dict) and m.get("role") in ("user", "assistant")]
    while hist and hist[0]["role"] != "user": hist.pop(0)
    if os.getenv("ANTHROPIC_API_KEY"):
        try:
            import anthropic
            r = anthropic.Anthropic().messages.create(model=MODEL, max_tokens=400, system=RESUME_CONTEXT,
                                                      messages=hist + [{"role": "user", "content": msg}])
            return jsonify(reply="".join(b.text for b in r.content if b.type == "text"), source="llm")
        except Exception as e:
            app.logger.warning("LLM failed: %s", e)
    low = msg.lower()
    for pat, ans in FALLBACK:
        if re.search(pat, low): return jsonify(reply=ans, source="rules")
    return jsonify(reply="I can only answer from Suriya's resume: profile, projects, skills, internships, education or contact details.", source="rules")

@app.post("/api/contact")
def contact():
    if limited("contact:" + ip(), 3, 300): return jsonify(error="Too many messages, try later"), 429
    d = request.get_json(silent=True) or {}
    name, email, msg = (str(d.get(k, "")).strip() for k in ("name", "email", "message"))
    if d.get("website"): return jsonify(ok=True)  # honeypot
    if not (1 <= len(name) <= 100 and 1 <= len(msg) <= 3000 and re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email) and len(email) <= 200):
        return jsonify(error="Invalid input"), 400
    rec = {"time": datetime.now(timezone.utc).isoformat(), "name": name, "email": email, "message": msg}
    (BASE / "messages.jsonl").open("a", encoding="utf-8").write(json.dumps(rec, ensure_ascii=False) + "\n")
    if os.getenv("SMTP_HOST"):
        try:
            m = EmailMessage()
            m["Subject"], m["From"], m["To"], m["Reply-To"] = f"Portfolio message from {name.replace(chr(10), ' ')}", os.environ["SMTP_USER"], OWNER_EMAIL, email
            m.set_content(f"From: {name} <{email}>\n\n{msg}")
            with smtplib.SMTP(os.environ["SMTP_HOST"], int(os.getenv("SMTP_PORT", 587))) as s:
                s.starttls(); s.login(os.environ["SMTP_USER"], os.environ["SMTP_PASS"]); s.send_message(m)
        except Exception as e:
            app.logger.warning("SMTP failed (message saved to messages.jsonl): %s", e)
    return jsonify(ok=True)

@app.after_request
def headers(r):
    r.headers.update({"X-Content-Type-Options": "nosniff", "Referrer-Policy": "strict-origin-when-cross-origin"})
    return r

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.getenv("PORT", 5000)), debug=os.getenv("FLASK_DEBUG") == "1")
