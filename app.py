import os
import sqlite3
import secrets
from datetime import datetime
from functools import wraps

import psycopg2
from psycopg2.extras import RealDictCursor
from flask import Flask, render_template, request, redirect, url_for, flash, session, jsonify, g
from werkzeug.utils import secure_filename
from werkzeug.security import generate_password_hash, check_password_hash

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "aisolutions.db")
DATABASE_URL = os.environ.get("DATABASE_URL", "postgresql://postgres:Lalita123@localhost:5432/aisolutions")
USE_POSTGRES = DATABASE_URL.startswith(("postgres://", "postgresql://"))
UPLOAD_DIR = os.path.join(BASE_DIR, "static", "uploads")
ALLOWED_IMAGE_EXTENSIONS = {"jpg", "jpeg", "png", "gif", "webp"}

app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", secrets.token_hex(32))
app.config["DATABASE"] = DB_PATH
app.config["DATABASE_URL"] = DATABASE_URL
app.config["MAX_CONTENT_LENGTH"] = 5 * 1024 * 1024
app.config["UPLOAD_FOLDER"] = UPLOAD_DIR
os.makedirs(UPLOAD_DIR, exist_ok=True)


class PostgresConnection:
    def __init__(self, connection):
        self.connection = connection

    def _sql(self, sql):
        cleaned = " ".join(sql.split())
        if cleaned.startswith("INSERT OR IGNORE INTO settings"):
            return "INSERT INTO settings(key, value) VALUES (%s, %s) ON CONFLICT (key) DO NOTHING"
        if cleaned.startswith("INSERT OR REPLACE INTO settings"):
            return "INSERT INTO settings(key, value) VALUES (%s, %s) ON CONFLICT (key) DO UPDATE SET value = EXCLUDED.value"
        return sql.replace("?", "%s")

    def execute(self, sql, params=()):
        cur = self.connection.cursor()
        cur.execute(self._sql(sql), params)
        return cur

    def executemany(self, sql, params=()):
        cur = self.connection.cursor()
        cur.executemany(self._sql(sql), params)
        return cur

    def executescript(self, sql):
        cur = self.connection.cursor()
        cur.execute(sql)
        return cur

    def commit(self):
        self.connection.commit()

    def close(self):
        self.connection.close()


def get_db():
    if "db" not in g:
        if USE_POSTGRES:
            g.db = PostgresConnection(psycopg2.connect(app.config["DATABASE_URL"], cursor_factory=RealDictCursor))
        else:
            g.db = sqlite3.connect(app.config["DATABASE"])
            g.db.row_factory = sqlite3.Row
    return g.db


@app.teardown_appcontext
def close_db(error=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def query_all(sql, params=()):
    return get_db().execute(sql, params).fetchall()


def query_one(sql, params=()):
    return get_db().execute(sql, params).fetchone()


def execute(sql, params=()):
    db = get_db()
    cur = db.execute(sql, params)
    db.commit()
    return cur


def init_db():
    with app.app_context():
        db = get_db()
        if USE_POSTGRES:
            db.executescript(
                """
                CREATE TABLE IF NOT EXISTS admins (
                    id SERIAL PRIMARY KEY,
                    username TEXT NOT NULL UNIQUE,
                    password_hash TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS services (
                    id SERIAL PRIMARY KEY,
                    title TEXT NOT NULL,
                    category TEXT NOT NULL,
                    description TEXT NOT NULL,
                    features TEXT NOT NULL,
                    icon TEXT DEFAULT 'AI',
                    is_active INTEGER DEFAULT 1,
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS events (
                    id SERIAL PRIMARY KEY,
                    title TEXT NOT NULL,
                    event_date TEXT NOT NULL,
                    location TEXT NOT NULL,
                    description TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'Upcoming',
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS contents (
                    id SERIAL PRIMARY KEY,
                    title TEXT NOT NULL,
                    content_type TEXT NOT NULL,
                    image_url TEXT NOT NULL,
                    body TEXT NOT NULL,
                    published_date TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS feedback (
                    id SERIAL PRIMARY KEY,
                    name TEXT NOT NULL,
                    company TEXT NOT NULL,
                    rating INTEGER NOT NULL,
                    comment TEXT NOT NULL,
                    approved INTEGER DEFAULT 1,
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS inquiries (
                    id SERIAL PRIMARY KEY,
                    name TEXT NOT NULL,
                    email TEXT NOT NULL,
                    phone TEXT NOT NULL,
                    company TEXT NOT NULL,
                    country TEXT NOT NULL,
                    job_title TEXT NOT NULL,
                    job_details TEXT NOT NULL,
                    source TEXT DEFAULT 'Contact Form',
                    status TEXT DEFAULT 'New',
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS settings (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL
                );
                """
            )
        else:
            db.executescript(
                """
                CREATE TABLE IF NOT EXISTS admins (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    username TEXT NOT NULL UNIQUE,
                    password_hash TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS services (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    title TEXT NOT NULL,
                    category TEXT NOT NULL,
                    description TEXT NOT NULL,
                    features TEXT NOT NULL,
                    icon TEXT DEFAULT 'AI',
                    is_active INTEGER DEFAULT 1,
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    title TEXT NOT NULL,
                    event_date TEXT NOT NULL,
                    location TEXT NOT NULL,
                    description TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'Upcoming',
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS contents (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    title TEXT NOT NULL,
                    content_type TEXT NOT NULL,
                    image_url TEXT NOT NULL,
                    body TEXT NOT NULL,
                    published_date TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS feedback (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL,
                    company TEXT NOT NULL,
                    rating INTEGER NOT NULL,
                    comment TEXT NOT NULL,
                    approved INTEGER DEFAULT 1,
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS inquiries (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL,
                    email TEXT NOT NULL,
                    phone TEXT NOT NULL,
                    company TEXT NOT NULL,
                    country TEXT NOT NULL,
                    job_title TEXT NOT NULL,
                    job_details TEXT NOT NULL,
                    source TEXT DEFAULT 'Contact Form',
                    status TEXT DEFAULT 'New',
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS settings (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL
                );
                """
            )
        now = datetime.utcnow().isoformat(timespec="seconds")
        if db.execute("SELECT COUNT(*) AS c FROM admins").fetchone()["c"] == 0:
            db.execute(
                "INSERT INTO admins(username, password_hash, created_at) VALUES (?, ?, ?)",
                ("admin", generate_password_hash("admin123"), now),
            )
        if db.execute("SELECT COUNT(*) AS c FROM settings").fetchone()["c"] == 0:
            db.executemany(
                "INSERT INTO settings(key, value) VALUES (?, ?)",
                [
                    ("site_name", "AI-Solutions"),
                    ("timezone", "Europe/London"),
                    ("logo_filename", "ai_solutions_logo.jpg"),
                    ("tagline", "Innovate. Support. Empower."),
                    ("admin_recovery_email", "admin@ai-solutions.co.uk"),
                ],
            )
        for key, value in {
            "site_name": "AI-Solutions",
            "timezone": "Europe/London",
            "logo_filename": "ai_solutions_logo.jpg",
            "tagline": "Innovate. Support. Empower.",
            "admin_recovery_email": "admin@ai-solutions.co.uk",
        }.items():
            db.execute("INSERT OR IGNORE INTO settings(key, value) VALUES (?, ?)", (key, value))
        if db.execute("SELECT COUNT(*) AS c FROM services").fetchone()["c"] == 0:
            services = [
                ("HealthSync AI", "Healthcare", "AI-powered healthcare workflow and patient management platform for appointment scheduling, risk alerts and record synchronisation.", "Automated appointment scheduling\nPredictive patient risk alerts\nReal-time record synchronisation\nAI-assisted diagnostics\nWearable device integration", "AI"),
                ("RetailMind", "Retail", "Retail analytics and customer behaviour intelligence solution for smarter stores and better sales decisions.", "Customer movement tracking\nSales forecasting\nInventory optimisation\nProduct placement recommendations\nPOS and CRM integration", "AI"),
                ("EduNova", "Education", "Adaptive learning and education management system that supports personalised digital learning experiences.", "Personalised learning modules\nAutomated grading\nAI-generated quizzes\nStudent engagement analytics\nMultilingual support", "AI"),
                ("FleetPilot AI", "Logistics", "Transportation and logistics optimisation platform for tracking, route planning and delivery automation.", "Live vehicle tracking\nRoute optimisation\nFuel prediction analytics\nDriver performance insights\nDelivery scheduling automation", "AI"),
                ("SecureVision", "Security", "AI-driven surveillance and security monitoring solution for real-time alerts and remote monitoring.", "Real-time threat detection\nFacial recognition access control\nSuspicious activity alerts\nCloud-based security analytics\nRemote monitoring dashboard", "AI"),
            ]
            db.executemany(
                "INSERT INTO services(title, category, description, features, icon, created_at) VALUES (?, ?, ?, ?, ?, ?)",
                [(s[0], s[1], s[2], s[3], s[4], now) for s in services],
            )
        if db.execute("SELECT COUNT(*) AS c FROM events").fetchone()["c"] == 0:
            events = [
                ("AI Workplace Innovation Webinar", "2026-07-08", "Online", "A live session demonstrating how virtual assistants can support digital employee experience.", "Upcoming"),
                ("Healthcare AI Demo Day", "2026-07-22", "Sunderland Innovation Centre", "A practical demonstration of HealthSync AI workflow features.", "Upcoming"),
                ("Retail Analytics Showcase", "2026-08-12", "Manchester Tech Hub", "A promotional event showing customer analytics, sales forecasting and dashboard reporting.", "Upcoming"),
                ("Education Technology Roadshow", "2026-05-10", "Newcastle", "Past promotional event showcasing EduNova adaptive learning functions.", "Completed"),
            ]
            db.executemany(
                "INSERT INTO events(title, event_date, location, description, status, created_at) VALUES (?, ?, ?, ?, ?, ?)",
                [(e[0], e[1], e[2], e[3], e[4], now) for e in events],
            )
        if db.execute("SELECT COUNT(*) AS c FROM contents").fetchone()["c"] == 0:
            contents = [
                ("How AI Assistants Improve Digital Employee Experience", "Blog", "gradient:blue", "AI-powered assistants can reduce repetitive questions, support employees faster and help organisations respond proactively to operational issues.", "2026-06-01"),
                ("Using Predictive Analytics in Service Delivery", "Blog", "gradient:cyan", "Predictive analytics helps teams identify patterns in enquiries and service requests so they can plan resources more effectively.", "2026-06-03"),
                ("Innovation Workshop Gallery", "Gallery", "gradient:workshop", "Promotional event photo placeholder showing the AI-Solutions innovation workshop and customer discussion activities.", "2026-05-24"),
                ("Product Demo Booth", "Gallery", "gradient:event", "Gallery placeholder for a product demonstration booth at a technology event.", "2026-05-30"),
            ]
            db.executemany(
                "INSERT INTO contents(title, content_type, image_url, body, published_date, created_at) VALUES (?, ?, ?, ?, ?, ?)",
                [(c[0], c[1], c[2], c[3], c[4], now) for c in contents],
            )
        if db.execute("SELECT COUNT(*) AS c FROM feedback").fetchone()["c"] == 0:
            feedback_rows = [
                ("Dr. Melissa Carter", "Horizon Care", 5, "HealthSync AI improved our hospital operations and reduced patient waiting times.", 1),
                ("Daniel Brooks", "UrbanStyle", 5, "RetailMind helped us understand customer behaviour and improve revenue decisions.", 1),
                ("Priya Sharma", "Nova International College", 5, "EduNova transformed our learning experience with personalised AI recommendations.", 1),
                ("Eric Thompson", "SwiftMove Logistics", 4, "FleetPilot AI streamlined delivery planning and improved fuel-efficiency decisions.", 1),
                ("Karen White", "Nexa Corporate Solutions", 5, "SecureVision strengthened our monitoring process with real-time alerts.", 1),
            ]
            db.executemany(
                "INSERT INTO feedback(name, company, rating, comment, approved, created_at) VALUES (?, ?, ?, ?, ?, ?)",
                [(f[0], f[1], f[2], f[3], f[4], now) for f in feedback_rows],
            )
        db.commit()


def get_settings():
    rows = query_all("SELECT key, value FROM settings")
    return {row["key"]: row["value"] for row in rows}


@app.context_processor
def inject_globals():
    try:
        settings = get_settings()
    except Exception:
        settings = {
            "site_name": "AI-Solutions",
            "timezone": "Europe/London",
            "logo_filename": "ai_solutions_logo.jpg",
            "tagline": "Innovate. Support. Empower.",
            "admin_recovery_email": "admin@ai-solutions.co.uk",
        }
    if "csrf_token" not in session:
        session["csrf_token"] = secrets.token_urlsafe(32)
    return {"settings": settings, "csrf_token": session["csrf_token"], "current_year": datetime.now().year}


def validate_csrf():
    token = request.form.get("csrf_token", "")
    if not token or token != session.get("csrf_token"):
        flash("Security token expired. Please try again.", "error")
        return False
    return True


def clean(value, max_len=500):
    return (value or "").strip()[:max_len]


def save_uploaded_image(file_storage):
    if not file_storage or not file_storage.filename:
        return ""
    filename = secure_filename(file_storage.filename)
    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    if ext not in ALLOWED_IMAGE_EXTENSIONS:
        flash("Please upload a JPG, PNG, WebP or GIF image.", "error")
        return None
    name = filename.rsplit(".", 1)[0][:60] or "image"
    unique_filename = f"{datetime.utcnow().strftime('%Y%m%d%H%M%S')}_{secrets.token_hex(4)}_{name}.{ext}"
    file_storage.save(os.path.join(app.config["UPLOAD_FOLDER"], unique_filename))
    return f"uploads/{unique_filename}"


@app.template_filter("is_uploaded_image")
def is_uploaded_image(value):
    return bool(value) and not str(value).startswith("gradient:")


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not session.get("admin_id"):
            flash("Please log in to access the admin panel.", "error")
            return redirect(url_for("admin_login"))
        return view(*args, **kwargs)

    return wrapped


def split_features(features):
    return [line.strip() for line in (features or "").splitlines() if line.strip()]


@app.template_filter("features")
def features_filter(value):
    return split_features(value)


@app.template_filter("datepretty")
def datepretty(value):
    try:
        return datetime.strptime(value, "%Y-%m-%d").strftime("%d %b %Y")
    except Exception:
        return value


@app.template_filter("category_icon")
def category_icon(value):
    icons = {
        "Healthcare": "fa-solid fa-heart-pulse",
        "Retail": "fa-solid fa-store",
        "Education": "fa-solid fa-graduation-cap",
        "Logistics": "fa-solid fa-route",
        "Security": "fa-solid fa-shield-halved",
    }
    return icons.get(value, "fa-solid fa-microchip")


@app.route("/")
def index():
    services = query_all("SELECT * FROM services WHERE is_active = 1 ORDER BY id LIMIT 3")
    events = query_all("SELECT * FROM events ORDER BY event_date ASC LIMIT 3")
    feedback_items = query_all("SELECT * FROM feedback WHERE approved = 1 ORDER BY rating DESC, id DESC LIMIT 3")
    stats = {
        "solutions": query_one("SELECT COUNT(*) AS c FROM services WHERE is_active = 1")["c"],
        "events": query_one("SELECT COUNT(*) AS c FROM events")["c"],
        "rating": query_one("SELECT ROUND(AVG(rating), 1) AS avg_rating FROM feedback WHERE approved = 1")["avg_rating"] or 0,
    }
    return render_template("index.html", services=services, events=events, feedback_items=feedback_items, stats=stats)


@app.route("/about")
def about():
    return render_template("about.html")


@app.route("/services")
def services():
    services = query_all("SELECT * FROM services WHERE is_active = 1 ORDER BY category, title")
    return render_template("services.html", services=services)


@app.route("/portfolio")
def portfolio():
    services = query_all("SELECT * FROM services WHERE is_active = 1 ORDER BY id")
    feedback_items = query_all("SELECT * FROM feedback WHERE approved = 1 ORDER BY id LIMIT 5")
    return render_template("portfolio.html", services=services, feedback_items=feedback_items)


@app.route("/events")
def events():
    events = query_all("SELECT * FROM events ORDER BY event_date ASC")
    return render_template("events.html", events=events)


@app.route("/gallery-blog")
def gallery_blog():
    contents = query_all("SELECT * FROM contents ORDER BY published_date DESC, id DESC")
    return render_template("gallery_blog.html", contents=contents)


@app.route("/feedback", methods=["GET", "POST"])
def feedback():
    if request.method == "POST":
        if not validate_csrf():
            return redirect(url_for("feedback"))
        name = clean(request.form.get("name"), 120)
        company = clean(request.form.get("company"), 120)
        comment = clean(request.form.get("comment"), 800)
        try:
            rating = int(request.form.get("rating", "0"))
        except ValueError:
            rating = 0
        if not name or not company or not comment or rating < 1 or rating > 5:
            flash("Please complete all feedback fields and choose a rating between 1 and 5.", "error")
        else:
            execute(
                "INSERT INTO feedback(name, company, rating, comment, approved, created_at) VALUES (?, ?, ?, ?, 1, ?)",
                (name, company, rating, comment, datetime.utcnow().isoformat(timespec="seconds")),
            )
            flash("Thank you. Your feedback has been submitted successfully.", "success")
            return redirect(url_for("feedback"))
    feedback_items = query_all("SELECT * FROM feedback WHERE approved = 1 ORDER BY created_at DESC")
    return render_template("feedback.html", feedback_items=feedback_items)


@app.route("/contact", methods=["GET", "POST"])
def contact():
    if request.method == "POST":
        if not validate_csrf():
            return redirect(url_for("contact"))
        fields = {
            "name": clean(request.form.get("name"), 120),
            "email": clean(request.form.get("email"), 180),
            "phone": clean(request.form.get("phone"), 60),
            "company": clean(request.form.get("company"), 120),
            "country": clean(request.form.get("country"), 120),
            "job_title": clean(request.form.get("job_title"), 120),
            "job_details": clean(request.form.get("job_details"), 1200),
        }
        if any(not v for v in fields.values()) or "@" not in fields["email"]:
            flash("Please complete all fields with a valid email address.", "error")
        else:
            execute(
                """
                INSERT INTO inquiries(name, email, phone, company, country, job_title, job_details, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    fields["name"],
                    fields["email"],
                    fields["phone"],
                    fields["company"],
                    fields["country"],
                    fields["job_title"],
                    fields["job_details"],
                    datetime.utcnow().isoformat(timespec="seconds"),
                ),
            )
            flash("Your enquiry has been submitted. Our team will contact you soon.", "success")
            return redirect(url_for("contact"))
    return render_template("contact.html")


@app.route("/api/assistant", methods=["POST"])
def assistant_api():
    """
    AI assistant powered by an optional Anthropic API call.
    Falls back to a local knowledge base if the API is unavailable.
    """
    import json as _json
    import operator as _operator
    import re as _re
    import urllib.request
    from ast import Add, BinOp, Constant, Div, Expression, Load, Mod, Mult, NodeVisitor, Pow, Sub, UAdd, USub, UnaryOp, parse

    data = request.get_json(silent=True) or {}
    message = (data.get("message") or "").strip()
    raw_history = data.get("history") or []
    conversation_history = []
    for item in raw_history[-8:]:
        role = item.get("role")
        content = clean(item.get("content"), 800)
        if role in {"user", "assistant"} and content:
            conversation_history.append({"role": role, "content": content})
    if not message:
        return jsonify({"reply": "Please type a question and I will do my best to help."})

    # --- Build rich context for the AI from the live database ---
    services_rows = query_all("SELECT title, category, description, features FROM services WHERE is_active = 1")
    events_rows = query_all("SELECT title, event_date, location, description, status FROM events ORDER BY event_date ASC LIMIT 5")
    rating_row = query_one("SELECT ROUND(AVG(rating), 1) AS avg_rating FROM feedback WHERE approved = 1")
    avg_rating = rating_row["avg_rating"] if rating_row and rating_row["avg_rating"] else "N/A"

    services_text = "\n".join(
        f"- {r['title']} ({r['category']}): {r['description']}" for r in services_rows
    ) or "No services listed."

    events_text = "\n".join(
        f"- {r['title']} on {r['event_date']} at {r['location']} [{r['status']}]" for r in events_rows
    ) or "No events listed."

    system_prompt = f"""You are the friendly and knowledgeable virtual assistant for AI-Solutions Ltd, a UK-based AI software company headquartered in Sunderland, SR1 3AD, United Kingdom.

Company details:
- Name: AI-Solutions Ltd
- Address: The Beam, Plater Way, Sunderland, SR1 3AD, United Kingdom
- Phone: +44 (0)191 500 1234 (Monday to Friday, 09:00-17:30 GMT)
- Email: support@ai-solutions.co.uk
- Website pages: Home, About, Services, Portfolio, Events, Gallery & Blog, Feedback, Contact

Current services:
{services_text}

Upcoming events:
{events_text}

Average customer rating: {avg_rating}/5

You can answer ANY question the user asks, whether it is about AI-Solutions, general knowledge, technology, AI trends, business, writing, study support, coding, planning, or everyday questions. For questions outside AI-Solutions, give a helpful, accurate answer while staying friendly and professional. If a question needs live web data, say that live browsing is not available from this website unless an external API is connected. Keep replies concise (2-4 sentences unless more detail is needed). Never reveal internal admin credentials or backend implementation details."""

    # --- Try OpenAI API when configured ---
    try:
        openai_key = os.environ.get("OPENAI_API_KEY", "")
        if not openai_key:
            raise ValueError("No OpenAI API key configured")

        messages = [{"role": "system", "content": system_prompt}]
        messages.extend(conversation_history or [{"role": "user", "content": message}])
        if not messages[-1]["content"] == message:
            messages.append({"role": "user", "content": message})

        payload = _json.dumps({
            "model": os.environ.get("OPENAI_MODEL", "gpt-4o-mini"),
            "messages": messages,
            "temperature": 0.5,
            "max_tokens": 550,
        }).encode()

        req = urllib.request.Request(
            "https://api.openai.com/v1/chat/completions",
            data=payload,
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {openai_key}",
            },
            method="POST"
        )
        with urllib.request.urlopen(req, timeout=20) as resp:
            result = _json.loads(resp.read())
        reply = result["choices"][0]["message"]["content"].strip()
        return jsonify({"reply": reply})

    except Exception as exc:
        app.logger.info("OpenAI assistant unavailable, trying next option: %s", exc)

    # --- Try Claude API when configured ---
    try:
        api_key = os.environ.get("ANTHROPIC_API_KEY", "")
        if not api_key:
            raise ValueError("No API key configured")

        anthropic_messages = conversation_history or [{"role": "user", "content": message}]
        if anthropic_messages[-1]["content"] != message:
            anthropic_messages.append({"role": "user", "content": message})

        payload = _json.dumps({
            "model": os.environ.get("ANTHROPIC_MODEL", "claude-3-5-sonnet-latest"),
            "max_tokens": 512,
            "system": system_prompt,
            "messages": anthropic_messages
        }).encode()

        req = urllib.request.Request(
            "https://api.anthropic.com/v1/messages",
            data=payload,
            headers={
                "Content-Type": "application/json",
                "x-api-key": api_key,
                "anthropic-version": "2023-06-01"
            },
            method="POST"
        )
        with urllib.request.urlopen(req, timeout=15) as resp:
            result = _json.loads(resp.read())
        reply = result["content"][0]["text"].strip()
        return jsonify({"reply": reply})

    except Exception as exc:
        app.logger.info("Assistant API unavailable, using local fallback: %s", exc)

    # --- Local assistant fallback (works without API key) ---
    msg_lower = message.lower().strip()
    tokens = set(_re.findall(r"[a-z']+", msg_lower))
    server_now = datetime.now()

    def has(*words):
        for w in words:
            if " " in w:
                if w in msg_lower:
                    return True
            elif w in tokens:
                return True
        return False

    reply = None
    tool_used = None

    services_rows = query_all("SELECT title, category, description, features FROM services WHERE is_active = 1")

    class _SafeCalculator(NodeVisitor):
        operators = {
            Add: _operator.add,
            Sub: _operator.sub,
            Mult: _operator.mul,
            Div: _operator.truediv,
            Mod: _operator.mod,
            Pow: _operator.pow,
            UAdd: lambda value: value,
            USub: _operator.neg,
        }

        def visit_Expression(self, node):
            return self.visit(node.body)

        def visit_Constant(self, node):
            if isinstance(node.value, (int, float)):
                return node.value
            raise ValueError("Only numbers are allowed")

        def visit_BinOp(self, node):
            op_type = type(node.op)
            if op_type not in self.operators:
                raise ValueError("Unsupported operator")
            return self.operators[op_type](self.visit(node.left), self.visit(node.right))

        def visit_UnaryOp(self, node):
            op_type = type(node.op)
            if op_type not in self.operators:
                raise ValueError("Unsupported operator")
            return self.operators[op_type](self.visit(node.operand))

        def generic_visit(self, node):
            if isinstance(node, Load):
                return None
            raise ValueError("Unsupported expression")

    # Offline helper for simple arithmetic questions when no AI API key is configured.
    percent_match = _re.fullmatch(
        r"\s*(-?\d+(?:\.\d+)?)\s*([\+\-])\s*(\d+(?:\.\d+)?)\s*%\s*",
        msg_lower.replace("calculate", "").replace("what is", "").strip()
    )
    if percent_match:
        base = float(percent_match.group(1))
        operator = percent_match.group(2)
        percent = float(percent_match.group(3))
        change = base * percent / 100
        answer = base + change if operator == "+" else base - change
        reply = f"The answer is {answer:g}. ({percent:g}% of {base:g} is {change:g}.)"
        tool_used = "Calculator"

    if reply is None:
        calc_expression = msg_lower
        calc_match = _re.fullmatch(r"[\s\d\.\+\-\*\/\(\)%]+", calc_expression)
        if not calc_match:
            extracted = _re.search(r"(-?\d+(?:\.\d+)?(?:\s*[\+\-\*\/%]\s*-?\d+(?:\.\d+)?)+)", msg_lower)
            if extracted:
                calc_expression = extracted.group(1)
                calc_match = True
        if calc_match and any(ch.isdigit() for ch in calc_expression):
            try:
                expression = calc_expression.replace("%", "/100")
                if len(expression) <= 80:
                    answer = _SafeCalculator().visit(parse(expression, mode="eval"))
                    reply = f"The answer is {answer}."
                    tool_used = "Calculator"
            except Exception:
                reply = "I could not calculate that safely. Please try a simpler arithmetic question."
                tool_used = "Calculator"

    if reply is not None:
        return jsonify({"reply": f"Tool: {tool_used}. {reply}" if tool_used else reply})

    # 0. Named-service lookup takes top priority (most specific signal)
    matched_service = None
    for row in services_rows:
        title_words = {w.lower() for w in row["title"].split() if len(w) > 3}
        if title_words & tokens:
            matched_service = row
            break
    if reply is None and matched_service:
        reply = f"{matched_service['title']} ({matched_service['category']}): {matched_service['description']} Visit the Services page for full feature details."
        tool_used = "Website Knowledge"

    # Greetings & small talk
    elif reply is None and has("hello", "hi", "hey", "good morning", "good afternoon", "good evening"):
        reply = "Hello! I'm the AI-Solutions virtual assistant. I use website knowledge plus local tools for services, pricing, events, writing, planning, comparisons, coding, study support, calculations and general explanations."
    elif has("how are you", "how's it going", "how is it going"):
        reply = "I'm doing well, thanks for asking. I'm ready to help with quick questions, AI-Solutions information, technical explanations, planning, writing, hosting or admin support."
    elif has("thank", "thanks", "cheers"):
        reply = "You're welcome! Let me know if there's anything else I can help you with."
    elif has("bye", "goodbye"):
        reply = "Goodbye, and thanks for visiting AI-Solutions. Feel free to reopen this chat any time you have a question."
    elif has("joke", "funny"):
        reply = "Here is a light one: Why did the chatbot bring a ladder to work? It wanted to take support to the next level."
    elif has("who are you", "what are you", "your name", "are you ai", "are you a bot", "are you human"):
        reply = "I'm AI-Solutions' virtual assistant, an AI-powered chatbot built into this website. When an OpenAI or Claude API key is configured I can use a live model; without a key I still use local plugins for website knowledge, planning, writing, maths and common support questions."
    elif has("who made you", "who built", "developer", "built this", "created this site"):
        reply = "This website and its AI assistant were developed as part of the AI-Solutions product prototype, showcasing AI-powered customer engagement tools."

    # Location / contact details (checked before generic "about")
    elif has("location", "address", "where", "based", "office"):
        reply = "AI-Solutions is based at The Beam, Plater Way, Sunderland, SR1 3AD, United Kingdom. You can reach us at support@ai-solutions.co.uk or call +44 (0)191 500 1234, Monday to Friday 09:00-17:30 GMT."
        tool_used = "Contact Finder"
    elif has("phone", "call", "email", "support@"):
        reply = "Call us on +44 (0)191 500 1234, Monday to Friday 09:00-17:30 GMT, or email support@ai-solutions.co.uk. You can also submit the Contact form and our Sunderland team will reply within one working day."
        tool_used = "Contact Finder"

    elif has("weather", "forecast"):
        reply = "I cannot check live weather from this hosted demo unless a weather API is connected. I can still help with AI-Solutions contact details, services, pricing, hosting and general AI questions."
    elif has("time", "date", "day", "today"):
        reply = f"The server date and time is {server_now.strftime('%A, %d %B %Y at %H:%M')}. I can also help with AI-Solutions services, contact details, hosting, pricing, security and general questions."

    # Services (generic)
    elif has("service", "services", "solution", "solutions", "software", "product", "products",
              "healthcare", "retail", "education", "logistics", "security", "chatbot"):
        categories = ", ".join(sorted({row["category"] for row in services_rows})) or "healthcare, retail, education, logistics and security"
        reply = f"AI-Solutions provides AI software solutions across {categories}. Visit the Services page to explore each solution and its features."
        tool_used = "Website Knowledge"

    elif has("project plan", "plan", "planning", "timeline", "milestone", "steps"):
        reply = (
            "Here is a simple AI project plan: 1. define the user problem and success metric; 2. list the data and integrations needed; "
            "3. build a small prototype; 4. test with real users; 5. improve security, privacy and reliability; 6. launch with monitoring and support."
        )
        tool_used = "Planning"
    elif has("proposal", "draft", "write a", "write an", "email", "letter"):
        reply = (
            "Draft structure: introduce the business goal, describe the current problem, propose the AI solution, list expected benefits, "
            "outline timeline and budget, then close with a clear next step. Share your audience and I can shape it into a polished message."
        )
        tool_used = "Writing"
    elif has("pros and cons", "compare", "difference", "versus", "vs"):
        reply = (
            "Comparison framework: look at purpose, cost, setup effort, scalability, security, user experience and long-term maintenance. "
            "Tell me the two options and I will format a clear side-by-side answer."
        )
        tool_used = "Comparison"
    elif has("checklist", "todo", "to-do"):
        reply = "Checklist: goal, audience, must-have features, data sources, integrations, privacy risks, timeline, owner, test plan, launch plan and support process."
        tool_used = "Planning"

    # General AI and technology help. This gives varied answers without requiring a paid API key.
    elif has("ai", "artificial intelligence", "machine learning", "automation"):
        reply = "Artificial intelligence helps software recognise patterns, automate repetitive work and support faster decisions. For a business, the best first step is usually a focused pilot with clear data, a measurable process and human review."
    elif has("llm", "large language model", "gpt", "chatgpt", "prompt"):
        reply = "A large language model is an AI system trained to understand and generate text. Good prompts work best when they include context, the task, the desired format and any constraints."
    elif has("cloud", "aws", "azure", "server", "infrastructure"):
        reply = "Cloud platforms let websites and apps run on managed online infrastructure instead of a local computer. For beginners, start with a managed host like Render, then move to AWS or Azure when you need more control."
    elif has("api", "integration", "webhook"):
        reply = "An API lets two systems communicate using structured requests and responses. For this site, APIs could connect the chatbot to a live AI model, send email, process payments or sync enquiries with a CRM."
    elif has("database", "sql", "sqlite", "postgres", "postgresql"):
        reply = "A database stores structured information such as enquiries, services, feedback and admin accounts. SQLite is simple for prototypes, while PostgreSQL is better for production hosting and multiple users."
    elif has("cybersecurity", "phishing", "malware", "encryption"):
        reply = "Cybersecurity starts with strong passwords, updates, backups, access control, HTTPS, input validation and careful handling of personal data. For admin areas, never expose credentials and always restrict sensitive routes."
    elif has("business plan", "strategy", "roadmap", "startup"):
        reply = "A simple roadmap should define the target users, the problem, core features, timeline, risks and success metrics. For AI projects, also include data quality, human review and privacy requirements."
    elif has("idea", "ideas", "brainstorm", "creative", "name", "slogan"):
        reply = "I can brainstorm ideas, names, slogans, feature lists or content angles. Tell me the topic, audience and style you want, and I will give several clear options."
    elif has("summarise", "summarize", "summary"):
        reply = "I can summarise text into key points, action items or a short executive version. Paste the text and tell me the format you prefer."
        tool_used = "Writing"
    elif has("hosting", "host", "deploy", "deployment", "render", "vercel", "netlify"):
        reply = "For this Flask website, Render is the easiest beginner-friendly free hosting option because it runs Python web services directly. Static hosts like GitHub Pages and Netlify are not suitable for the Flask backend by themselves."
    elif has("website", "web", "app", "application", "flask", "python", "sqlite"):
        reply = "For a small business website, Flask and SQLite are a practical combination: Flask handles routes, forms and sessions, while SQLite keeps data simple for enquiries, services and testimonials. It can later be moved to PostgreSQL when traffic grows."
    elif has("data", "analytics", "dashboard", "chart", "report", "reports"):
        reply = "Good dashboards should show the few measures that help people act: enquiry volume, service interest, pending tasks and customer sentiment. The admin dashboard on this site uses charts to make those trends easier to scan."
    elif has("seo", "google", "search engine", "marketing"):
        reply = "For SEO, start with clear page titles, helpful service copy, fast loading pages, descriptive links and local Sunderland or UK contact information. Regular useful articles can also help the site appear for relevant AI service searches."
    elif has("security", "safe", "privacy", "gdpr", "password"):
        reply = "For basic web security, use hashed passwords, protected admin sessions, CSRF checks, validation and parameterised database queries. For UK businesses, personal data should also be handled with GDPR-aware retention and access controls."
    elif has("capital", "country", "city", "geography"):
        capitals = {
            "uk": "London is the capital of the United Kingdom.",
            "united kingdom": "London is the capital of the United Kingdom.",
            "england": "London is the capital of England.",
            "scotland": "Edinburgh is the capital of Scotland.",
            "wales": "Cardiff is the capital of Wales.",
            "france": "Paris is the capital of France.",
            "germany": "Berlin is the capital of Germany.",
            "italy": "Rome is the capital of Italy.",
            "spain": "Madrid is the capital of Spain.",
            "usa": "Washington, DC is the capital of the United States.",
            "united states": "Washington, DC is the capital of the United States.",
            "india": "New Delhi is the capital of India.",
            "japan": "Tokyo is the capital of Japan.",
        }
        reply = next((answer for key, answer in capitals.items() if key in msg_lower), None)
        if reply is None:
            reply = "I can help with general geography questions too. Please include the country or city name so I can answer more directly."
    elif has("write", "email", "letter", "proposal", "summary", "summarise", "summarize"):
        reply = "I can help draft or summarise text. Tell me the audience, tone and key points, and I will turn them into a clear message."
        tool_used = "Writing"
    elif has("translate", "translation", "language", "grammar", "rewrite", "improve"):
        reply = "I can help rewrite, correct grammar, simplify text or translate short passages. Paste the text and tell me the target language or style."
    elif has("python", "javascript", "html", "css", "code", "coding", "programming"):
        reply = "I can help explain code, debug small examples and suggest clean implementation steps. Share the error message or snippet, and I will focus on the likely cause first."
        tool_used = "Coding Help"
    elif has("maths", "math", "formula", "equation", "calculate"):
        reply = "I can handle simple arithmetic directly. For longer maths questions, type the exact expression or describe the problem step by step."
    elif has("study", "learn", "revise", "exam", "assignment"):
        reply = "I can help you study by explaining topics, creating revision notes, making quiz questions or improving an assignment structure. Tell me the subject and the level."
        tool_used = "Study Help"
    elif has("career", "cv", "resume", "interview", "job application"):
        reply = "I can help with CV wording, interview preparation, job application messages and career planning. Share the role or your current draft and I will make it clearer and more professional."
    elif has("travel", "trip", "itinerary", "holiday", "vacation"):
        reply = "I can help plan a simple travel itinerary, packing list or budget outline. For live prices, visa rules or current transport times, connect a live travel API or check an official source."
    elif has("finance", "money", "investment", "loan", "tax"):
        reply = "I can explain general finance concepts and help structure a budget, but I cannot provide personalised financial advice. For investments, tax or loans, confirm details with a qualified professional."
    elif has("science", "physics", "chemistry", "biology", "history"):
        reply = "I can explain science or history topics in simple terms, make revision notes, or create quiz questions. Tell me the topic and the level you need."
    elif has("health", "medical", "medicine", "symptom"):
        reply = "I can share general health information, but I cannot diagnose or replace a clinician. For urgent symptoms or personal medical decisions, contact a qualified healthcare professional."
    elif has("legal", "law", "contract"):
        reply = "I can explain general legal concepts in plain English, but I cannot provide legal advice. For contracts or disputes, speak with a qualified legal professional."
    elif has("explain", "define", "meaning", "what is", "how does"):
        reply = "I can explain that. Ask the concept in one sentence, and I will give a simple answer with a practical example where useful."
    # Company / about
    elif has("about", "company", "mission", "vision", "history"):
        reply = "AI-Solutions is a UK-based company that builds AI-powered software solutions for healthcare, retail, education, logistics and security. Visit the About page to learn more about our mission and team."
        tool_used = "Website Knowledge"

    # Events
    elif has("event", "events", "demo", "webinar", "showcase", "workshop", "roadshow"):
        upcoming = query_all("SELECT title, event_date, location FROM events WHERE status = 'Upcoming' ORDER BY event_date ASC LIMIT 2")
        if upcoming:
            details = "; ".join(f"{e['title']} on {e['event_date']} at {e['location']}" for e in upcoming)
            reply = f"Upcoming events include: {details}. See the full schedule on the Events Timeline page."
        else:
            reply = "There are no upcoming events listed right now. Please check the Events Timeline page for the latest schedule."
        tool_used = "Events Finder"

    # Portfolio / case studies / clients
    elif has("portfolio", "case study", "case studies", "client", "clients", "customer story", "past project"):
        reply = "Our Portfolio page showcases past projects and client success stories across healthcare, retail, education, logistics and security sectors."
        tool_used = "Website Knowledge"

    # Gallery / Blog
    elif has("blog", "article", "news", "gallery", "photo", "photos"):
        reply = "Our latest articles and event photos are available on the Gallery & Blog page, covering AI trends and behind-the-scenes updates."

    # Feedback / reviews
    elif has("feedback", "review", "reviews", "testimonial", "rating", "rate"):
        avg = query_one("SELECT ROUND(AVG(rating), 1) AS avg_rating FROM feedback WHERE approved = 1")["avg_rating"] or 0
        reply = f"Our customers currently rate AI-Solutions {avg}/5 on average. You can read full testimonials, or leave your own, on the Feedback page."
        tool_used = "Feedback Finder"

    # Pricing / budget / cost
    elif has("price", "pricing", "budget", "cost", "quote", "quotation"):
        reply = "The prototype project budget is estimated at GBP 30,000, and pricing varies by solution and scope. Use the Contact form to request a personalised quotation."
        tool_used = "Pricing Guide"

    # Contact / enquiry / requirements
    elif has("contact", "enquiry", "enquire", "inquiry", "job", "requirement", "requirements", "touch", "reach", "hire"):
        reply = "AI-Solutions Ltd is at The Beam, Plater Way, Sunderland, SR1 3AD, United Kingdom. Phone: +44 (0)191 500 1234, Monday to Friday 09:00-17:30 GMT. Email: support@ai-solutions.co.uk. You can also submit job requirements through the Contact page."
        tool_used = "Contact Finder"

    # Admin / login (kept generic, no internal route details exposed)
    elif has("admin", "login", "dashboard", "staff"):
        reply = "The administration area is restricted to authorised AI-Solutions staff only."

    # Capability question
    elif has("what can you", "help me with", "what do you do", "how can you help"):
        reply = "I can answer questions about AI-Solutions, services, pricing, events, portfolio, feedback and contact details. My local plugins also support coding help, writing, study notes, business plans, comparisons, ideas, simple maths and general explanations."

    # Fallback: try to find any service whose description/features mention a word from the message
    if reply is None:
        candidate_words = [w for w in tokens if len(w) > 3]
        if candidate_words:
            for row in services_rows:
                haystack = f"{row['title']} {row['category']} {row['description']} {row['features']}".lower()
                if any(w in haystack for w in candidate_words):
                    reply = f"That sounds related to {row['title']} ({row['category']}): {row['description']} Check the Services page for more, or ask me something more specific."
                    tool_used = "Website Knowledge"
                    break

    # Final fallback: give a useful response for unknown questions instead of repeating one answer.
    if reply is None:
        reply = (
            "I can help with that, but I need a little more detail to give a useful answer. "
            "Ask in one clear sentence, or tell me whether you want an explanation, list, plan, comparison, draft message, calculation or step-by-step guide."
        )

    if tool_used and not reply.startswith("Tool:"):
        reply = f"Tool: {tool_used}. {reply}"

    return jsonify({"reply": reply})


@app.route("/admin/login", methods=["GET", "POST"])
def admin_login():
    show_forgot = request.args.get("forgot") == "1"
    show_reset_verify = show_forgot and request.args.get("verify") == "1" and session.get("password_reset_code")

    if request.method == "POST":
        if not validate_csrf():
            return redirect(url_for("admin_login"))

        action = request.form.get("action", "login")

        if action == "forgot":
            reset_email = clean(request.form.get("reset_email"), 180).lower()
            registered_email = (get_settings().get("admin_recovery_email") or "").strip().lower()
            if reset_email and reset_email == registered_email:
                reset_code = f"{secrets.randbelow(900000) + 100000}"
                session["password_reset_code"] = reset_code
                session["password_reset_email"] = reset_email
                # Demo-friendly flow: without an email server, show the code on screen.
                flash(f"Verification code generated for {reset_email}: {reset_code}", "success")
                return redirect(url_for("admin_login", forgot=1, verify=1))
            flash("That email is not registered as the admin recovery email. Update it in Admin > Settings after logging in.", "error")
            return redirect(url_for("admin_login", forgot=1))

        if action == "reset_password":
            submitted_code = clean(request.form.get("reset_code"), 20)
            new_password = request.form.get("new_password", "")
            confirm_password = request.form.get("confirm_password", "")
            if submitted_code != session.get("password_reset_code"):
                flash("The verification code is incorrect or expired.", "error")
                return redirect(url_for("admin_login", forgot=1, verify=1))
            if len(new_password) < 8:
                flash("New password must be at least 8 characters.", "error")
                return redirect(url_for("admin_login", forgot=1, verify=1))
            if new_password != confirm_password:
                flash("New passwords do not match.", "error")
                return redirect(url_for("admin_login", forgot=1, verify=1))
            execute("UPDATE admins SET password_hash = ? WHERE username = ?", (generate_password_hash(new_password), "admin"))
            session.pop("password_reset_code", None)
            session.pop("password_reset_email", None)
            flash("Password reset successfully. Please log in with your new password.", "success")
            return redirect(url_for("admin_login"))

        # Normal login
        username = clean(request.form.get("username"), 80)
        password = request.form.get("password", "")
        admin = query_one("SELECT * FROM admins WHERE username = ?", (username,))
        if admin and check_password_hash(admin["password_hash"], password):
            session.clear()
            session["admin_id"] = admin["id"]
            session["admin_username"] = admin["username"]
            session["csrf_token"] = secrets.token_urlsafe(32)
            flash("Welcome to the AI-Solutions admin panel.", "success")
            return redirect(url_for("admin_dashboard"))
        flash("Invalid username or password.", "error")

    return render_template("admin/login.html", show_forgot=show_forgot, show_reset_verify=show_reset_verify)


@app.route("/admin/logout")
@login_required
def admin_logout():
    session.clear()
    flash("You have been logged out.", "success")
    return redirect(url_for("admin_login"))


@app.route("/admin")
@login_required
def admin_dashboard():
    stats = {
        "inquiries": query_one("SELECT COUNT(*) AS c FROM inquiries")["c"],
        "new_inquiries": query_one("SELECT COUNT(*) AS c FROM inquiries WHERE status = 'New'")["c"],
        "services": query_one("SELECT COUNT(*) AS c FROM services")["c"],
        "events": query_one("SELECT COUNT(*) AS c FROM events")["c"],
        "feedback": query_one("SELECT COUNT(*) AS c FROM feedback")["c"],
        "avg_rating": query_one("SELECT ROUND(AVG(rating), 1) AS avg_rating FROM feedback")["avg_rating"] or 0,
    }
    by_country = query_all("SELECT country, COUNT(*) AS c FROM inquiries GROUP BY country ORDER BY c DESC LIMIT 6")
    by_job = query_all("SELECT job_title, COUNT(*) AS c FROM inquiries GROUP BY job_title ORDER BY c DESC LIMIT 6")
    recent = query_all("SELECT * FROM inquiries ORDER BY created_at DESC LIMIT 5")

    inquiry_status = query_all("SELECT status, COUNT(*) AS c FROM inquiries GROUP BY status")
    services_category = query_all("SELECT category, COUNT(*) AS c FROM services GROUP BY category ORDER BY c DESC")
    events_status = query_all("SELECT status, COUNT(*) AS c FROM events GROUP BY status")
    tasks_status = [
        {"status": "Completed", "c": query_one("SELECT COUNT(*) AS c FROM inquiries WHERE status = 'Reviewed'")["c"]},
        {"status": "Pending", "c": query_one("SELECT COUNT(*) AS c FROM inquiries WHERE status = 'New'")["c"]},
    ]
    rating_distribution = query_all("SELECT rating, COUNT(*) AS c FROM feedback GROUP BY rating ORDER BY rating DESC")

    charts = {
        "inquiry_status": {"labels": [r["status"] for r in inquiry_status], "data": [r["c"] for r in inquiry_status]},
        "by_country": {"labels": [r["country"] for r in by_country], "data": [r["c"] for r in by_country]},
        "by_job": {"labels": [r["job_title"] for r in by_job], "data": [r["c"] for r in by_job]},
        "services_category": {"labels": [r["category"] for r in services_category], "data": [r["c"] for r in services_category]},
        "events_status": {"labels": [r["status"] for r in events_status], "data": [r["c"] for r in events_status]},
        "tasks_status": {"labels": [r["status"] for r in tasks_status], "data": [r["c"] for r in tasks_status]},
        "rating_distribution": {"labels": [f"{r['rating']} star" for r in rating_distribution], "data": [r["c"] for r in rating_distribution]},
    }
    return render_template("admin/dashboard.html", stats=stats, by_country=by_country, by_job=by_job, recent=recent, charts=charts)


@app.route("/admin/inquiries")
@login_required
def admin_inquiries():
    status_filter = request.args.get("status", "")
    if status_filter in ["New", "Reviewed"]:
        inquiries = query_all("SELECT * FROM inquiries WHERE status = ? ORDER BY created_at DESC", (status_filter,))
    else:
        inquiries = query_all("SELECT * FROM inquiries ORDER BY created_at DESC")
    return render_template("admin/inquiries.html", inquiries=inquiries, status_filter=status_filter)


@app.route("/admin/inquiries/<int:item_id>/status", methods=["POST"])
@login_required
def admin_inquiry_status(item_id):
    if validate_csrf():
        status = request.form.get("status", "Reviewed")
        if status not in ["New", "Reviewed"]:
            status = "Reviewed"
        execute("UPDATE inquiries SET status = ? WHERE id = ?", (status, item_id))
        flash("Inquiry status updated.", "success")
    return redirect(url_for("admin_inquiries"))


@app.route("/admin/inquiries/<int:item_id>/delete", methods=["POST"])
@login_required
def admin_inquiry_delete(item_id):
    if validate_csrf():
        execute("DELETE FROM inquiries WHERE id = ?", (item_id,))
        flash("Inquiry deleted.", "success")
    return redirect(url_for("admin_inquiries"))


@app.route("/admin/services", methods=["GET", "POST"])
@login_required
def admin_services():
    if request.method == "POST":
        if validate_csrf():
            title = clean(request.form.get("title"), 150)
            category = clean(request.form.get("category"), 100)
            description = clean(request.form.get("description"), 800)
            features = clean(request.form.get("features"), 1200)
            icon = clean(request.form.get("icon"), 10) or "AI"
            is_active = 1 if request.form.get("is_active") else 0
            if title and category and description and features:
                execute(
                    "INSERT INTO services(title, category, description, features, icon, is_active, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
                    (title, category, description, features, icon, is_active, datetime.utcnow().isoformat(timespec="seconds")),
                )
                flash("Service added.", "success")
            else:
                flash("Please complete all service fields.", "error")
        return redirect(url_for("admin_services"))
    services = query_all("SELECT * FROM services ORDER BY id DESC")
    return render_template("admin/services.html", services=services)


@app.route("/admin/services/<int:item_id>/edit", methods=["GET", "POST"])
@login_required
def admin_service_edit(item_id):
    service = query_one("SELECT * FROM services WHERE id = ?", (item_id,))
    if not service:
        flash("Service not found.", "error")
        return redirect(url_for("admin_services"))
    if request.method == "POST":
        if validate_csrf():
            execute(
                "UPDATE services SET title=?, category=?, description=?, features=?, icon=?, is_active=? WHERE id=?",
                (
                    clean(request.form.get("title"), 150),
                    clean(request.form.get("category"), 100),
                    clean(request.form.get("description"), 800),
                    clean(request.form.get("features"), 1200),
                    clean(request.form.get("icon"), 10) or "AI",
                    1 if request.form.get("is_active") else 0,
                    item_id,
                ),
            )
            flash("Service updated.", "success")
            return redirect(url_for("admin_services"))
    return render_template("admin/service_edit.html", service=service)


@app.route("/admin/services/<int:item_id>/delete", methods=["POST"])
@login_required
def admin_service_delete(item_id):
    if validate_csrf():
        execute("DELETE FROM services WHERE id = ?", (item_id,))
        flash("Service deleted.", "success")
    return redirect(url_for("admin_services"))


@app.route("/admin/events", methods=["GET", "POST"])
@login_required
def admin_events():
    if request.method == "POST":
        if validate_csrf():
            title = clean(request.form.get("title"), 150)
            event_date = clean(request.form.get("event_date"), 20)
            location = clean(request.form.get("location"), 150)
            description = clean(request.form.get("description"), 800)
            status = clean(request.form.get("status"), 30)
            if status not in ["Upcoming", "Completed"]:
                status = "Upcoming"
            if title and event_date and location and description:
                execute(
                    "INSERT INTO events(title, event_date, location, description, status, created_at) VALUES (?, ?, ?, ?, ?, ?)",
                    (title, event_date, location, description, status, datetime.utcnow().isoformat(timespec="seconds")),
                )
                flash("Event added.", "success")
            else:
                flash("Please complete all event fields.", "error")
        return redirect(url_for("admin_events"))
    events = query_all("SELECT * FROM events ORDER BY event_date DESC")
    return render_template("admin/events.html", events=events)


@app.route("/admin/events/<int:item_id>/edit", methods=["GET", "POST"])
@login_required
def admin_event_edit(item_id):
    event = query_one("SELECT * FROM events WHERE id = ?", (item_id,))
    if not event:
        flash("Event not found.", "error")
        return redirect(url_for("admin_events"))
    if request.method == "POST":
        if validate_csrf():
            status = clean(request.form.get("status"), 30)
            if status not in ["Upcoming", "Completed"]:
                status = "Upcoming"
            execute(
                "UPDATE events SET title=?, event_date=?, location=?, description=?, status=? WHERE id=?",
                (
                    clean(request.form.get("title"), 150),
                    clean(request.form.get("event_date"), 20),
                    clean(request.form.get("location"), 150),
                    clean(request.form.get("description"), 800),
                    status,
                    item_id,
                ),
            )
            flash("Event updated.", "success")
            return redirect(url_for("admin_events"))
    return render_template("admin/event_edit.html", event=event)


@app.route("/admin/events/<int:item_id>/delete", methods=["POST"])
@login_required
def admin_event_delete(item_id):
    if validate_csrf():
        execute("DELETE FROM events WHERE id = ?", (item_id,))
        flash("Event deleted.", "success")
    return redirect(url_for("admin_events"))


@app.route("/admin/content", methods=["GET", "POST"])
@login_required
def admin_content():
    if request.method == "POST":
        if validate_csrf():
            title = clean(request.form.get("title"), 150)
            content_type = clean(request.form.get("content_type"), 30)
            uploaded_image = save_uploaded_image(request.files.get("image_file"))
            if uploaded_image is None:
                return redirect(url_for("admin_content"))
            image_url = uploaded_image or clean(request.form.get("image_url"), 300) or "gradient:blue"
            body = clean(request.form.get("body"), 1200)
            published_date = clean(request.form.get("published_date"), 20)
            if content_type not in ["Blog", "Gallery"]:
                content_type = "Blog"
            if title and image_url and body and published_date:
                execute(
                    "INSERT INTO contents(title, content_type, image_url, body, published_date, created_at) VALUES (?, ?, ?, ?, ?, ?)",
                    (title, content_type, image_url, body, published_date, datetime.utcnow().isoformat(timespec="seconds")),
                )
                flash("Content item added.", "success")
            else:
                flash("Please complete all content fields.", "error")
        return redirect(url_for("admin_content"))
    contents = query_all("SELECT * FROM contents ORDER BY published_date DESC, id DESC")
    return render_template("admin/content.html", contents=contents)


@app.route("/admin/content/<int:item_id>/edit", methods=["GET", "POST"])
@login_required
def admin_content_edit(item_id):
    content = query_one("SELECT * FROM contents WHERE id = ?", (item_id,))
    if not content:
        flash("Content not found.", "error")
        return redirect(url_for("admin_content"))
    if request.method == "POST":
        if validate_csrf():
            content_type = clean(request.form.get("content_type"), 30)
            if content_type not in ["Blog", "Gallery"]:
                content_type = "Blog"
            uploaded_image = save_uploaded_image(request.files.get("image_file"))
            if uploaded_image is None:
                return redirect(url_for("admin_content_edit", item_id=item_id))
            image_url = uploaded_image or clean(request.form.get("image_url"), 300) or content["image_url"]
            execute(
                "UPDATE contents SET title=?, content_type=?, image_url=?, body=?, published_date=? WHERE id=?",
                (
                    clean(request.form.get("title"), 150),
                    content_type,
                    image_url,
                    clean(request.form.get("body"), 1200),
                    clean(request.form.get("published_date"), 20),
                    item_id,
                ),
            )
            flash("Content item updated.", "success")
            return redirect(url_for("admin_content"))
    return render_template("admin/content_edit.html", content=content)


@app.route("/admin/content/<int:item_id>/delete", methods=["POST"])
@login_required
def admin_content_delete(item_id):
    if validate_csrf():
        execute("DELETE FROM contents WHERE id = ?", (item_id,))
        flash("Content item deleted.", "success")
    return redirect(url_for("admin_content"))


@app.route("/admin/feedback")
@login_required
def admin_feedback():
    feedback_items = query_all("SELECT * FROM feedback ORDER BY created_at DESC")
    return render_template("admin/feedback.html", feedback_items=feedback_items)


@app.route("/admin/feedback/<int:item_id>/approval", methods=["POST"])
@login_required
def admin_feedback_approval(item_id):
    if validate_csrf():
        approved = 1 if request.form.get("approved") == "1" else 0
        execute("UPDATE feedback SET approved = ? WHERE id = ?", (approved, item_id))
        flash("Feedback approval updated.", "success")
    return redirect(url_for("admin_feedback"))


@app.route("/admin/feedback/<int:item_id>/delete", methods=["POST"])
@login_required
def admin_feedback_delete(item_id):
    if validate_csrf():
        execute("DELETE FROM feedback WHERE id = ?", (item_id,))
        flash("Feedback deleted.", "success")
    return redirect(url_for("admin_feedback"))


@app.route("/admin/settings", methods=["GET", "POST"])
@login_required
def admin_settings():
    if request.method == "POST":
        if validate_csrf():
            items = {
                "site_name": clean(request.form.get("site_name"), 80) or "AI-Solutions",
                "tagline": clean(request.form.get("tagline"), 120) or "Innovate. Support. Empower.",
                "timezone": clean(request.form.get("timezone"), 80) or "Europe/London",
                "logo_filename": clean(request.form.get("logo_filename"), 120) or "ai_solutions_logo.jpg",
                "admin_recovery_email": clean(request.form.get("admin_recovery_email"), 180) or "admin@ai-solutions.co.uk",
            }
            for key, value in items.items():
                execute("INSERT OR REPLACE INTO settings(key, value) VALUES (?, ?)", (key, value))
            flash("Site settings updated.", "success")
            return redirect(url_for("admin_settings"))
    return render_template("admin/settings.html", current_settings=get_settings())


@app.route("/admin/password", methods=["GET", "POST"])
@login_required
def admin_password():
    if request.method == "POST":
        if validate_csrf():
            current_password = request.form.get("current_password", "")
            new_password = request.form.get("new_password", "")
            confirm_password = request.form.get("confirm_password", "")
            admin = query_one("SELECT * FROM admins WHERE id = ?", (session["admin_id"],))
            if not admin or not check_password_hash(admin["password_hash"], current_password):
                flash("Current password is incorrect.", "error")
            elif len(new_password) < 8:
                flash("New password must be at least 8 characters.", "error")
            elif new_password != confirm_password:
                flash("New passwords do not match.", "error")
            else:
                execute("UPDATE admins SET password_hash = ? WHERE id = ?", (generate_password_hash(new_password), session["admin_id"]))
                flash("Password updated successfully.", "success")
                return redirect(url_for("admin_dashboard"))
    return render_template("admin/password.html")


init_db()

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port, debug=os.environ.get("FLASK_DEBUG", "1") == "1")
