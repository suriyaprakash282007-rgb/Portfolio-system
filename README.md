# SURIYA — DOOMSDAY PROTOCOL (Flask backend)
    python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
    pip install -r requirements.txt
    cp .env.example .env     # add ANTHROPIC_API_KEY and SMTP details
    python app.py            # http://localhost:5000
Production: `gunicorn app:app`. Endpoints: `GET /`, `GET /resume`, `GET /api/health`, `POST /api/chat`, `POST /api/contact`.
Gmail SMTP needs an App Password. Without a key/SMTP the site still works (rule-based chat, messages saved to messages.jsonl).
