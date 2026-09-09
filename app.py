import os
import sys
from functools import wraps

# Set OpenMP, offline HF cache, and UTF-8 console output
os.environ["KMP_DUPLICATE_LIB_OK"] = "TRUE"
os.environ["HF_HUB_OFFLINE"] = "1"
os.environ["TRANSFORMERS_OFFLINE"] = "1"
if hasattr(sys.stdout, "reconfigure") and sys.stdout.encoding != "utf-8":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass

"""
SupportPilot — Enterprise AI Ticket Resolution Platform
=========================================================
Milestone 1: Ticket Intake, Text Preprocessing, Classification & Severity Engine
Milestone 2: Enterprise Knowledge Retrieval, 4-Stage RAG Pipeline & Resolution Generator
"""

from flask import Flask, render_template, request, jsonify, redirect, url_for, session
from flask_bcrypt import Bcrypt
from flask_jwt_extended import (
    JWTManager, create_access_token,
    jwt_required, get_jwt_identity,
    verify_jwt_in_request
)
from classifier import TicketClassifier
from database import (
    init_db,
    save_ticket,
    get_all_tickets,
    get_ticket_stats,
    create_user,
    authenticate_user,
    get_user_by_email,
    get_user_by_identity
)
from rag.pipeline import RAGPipeline
import config
from datetime import timedelta

app = Flask(__name__)
app.secret_key = config.SECRET_KEY
app.config["PERMANENT_SESSION_LIFETIME"] = timedelta(days=14)
app.config["TEMPLATES_AUTO_RELOAD"] = True

# JWT & Bcrypt Configuration (PDF Steps 1, 3, 4)
app.config["JWT_SECRET_KEY"] = config.JWT_SECRET_KEY
app.config["JWT_ACCESS_TOKEN_EXPIRES"] = config.JWT_ACCESS_TOKEN_EXPIRES
app.config["JWT_TOKEN_LOCATION"] = config.JWT_TOKEN_LOCATION

bcrypt = Bcrypt(app)
jwt = JWTManager(app)

# Initialize Database
init_db()

# Load Milestone 1 Classifier Engine
print("\n🚀 Initializing Milestone 1: AI Classification Agent...")
classifier = TicketClassifier()

# Load Milestone 2 RAG Pipeline Engine (sharing loaded embedding model)
print("🧠 Initializing Milestone 2: Enterprise RAG Knowledge Pipeline...")
rag_pipeline = RAGPipeline(st_model=getattr(classifier, "st_model", None))
print("✅ SupportPilot Platform initialized successfully!\n")


# ─────────────────────────────────────────────
# AUTHENTICATION HELPERS & JWT PROTECTED ROUTES
# ─────────────────────────────────────────────

def get_authenticated_user():
    """
    Resolve authenticated user across JWT Bearer tokens and session cookies.
    Returns user dict or None.
    """
    try:
        verify_jwt_in_request(optional=True)
        jwt_identity = get_jwt_identity()
        if jwt_identity:
            user = get_user_by_identity(jwt_identity)
            if user:
                return user
            return {
                "id": None,
                "name": jwt_identity,
                "email": jwt_identity if "@" in jwt_identity else f"{jwt_identity}@supportpilot.ai",
                "department": "IT Support"
            }
    except Exception:
        pass

    if "user" in session:
        return {
            "id": session.get("user_id"),
            "name": session.get("user_name", "Admin User"),
            "email": session.get("user_email", session.get("user")),
            "department": session.get("user_department", "IT Support")
        }
    return None


def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        user = get_authenticated_user()
        if not user:
            return redirect(url_for("login"))
        return f(*args, **kwargs)
    return decorated_function


@app.route("/login", methods=["GET", "POST"])
def login():
    """
    Login Endpoint (PDF Steps 7 & 11).
    Generates JWT Access Token. Supports both JSON API and Web Form POST.
    """
    if request.method == "POST":
        data = request.get_json(silent=True)
        is_json_request = bool(data) or request.is_json or (request.content_type and "application/json" in request.content_type)

        if is_json_request and data:
            username = (data.get("username") or data.get("email") or "").strip()
            password = (data.get("password") or "").strip()

            if not username or not password:
                return jsonify({"error": "Username and password are required"}), 400

            user = authenticate_user(username, password)
            if user:
                token_identity = username if "@" not in username and user.get("name") else user["email"]
                token = create_access_token(identity=token_identity)
                return jsonify({
                    "token": token,
                    "message": "Login successful",
                    "user": {
                        "id": user.get("id"),
                        "username": user.get("name"),
                        "email": user.get("email"),
                        "department": user.get("department")
                    }
                }), 200
            else:
                return jsonify({"error": "Invalid credentials"}), 401

        # Web Form POST
        username = (request.form.get("username") or request.form.get("email") or "").strip()
        password = request.form.get("password", "").strip()

        user = authenticate_user(username, password)
        if user:
            session.permanent = True
            session["user"] = user["email"]
            session["user_name"] = user["name"]
            session["user_email"] = user["email"]
            session["user_department"] = user["department"]
            token = create_access_token(identity=user["email"])
            session["jwt_token"] = token
            return redirect(url_for("loading"))
        else:
            return render_template(
                "login.html",
                error="Invalid email/username or password. Please verify your credentials and try again.",
                active_tab="signin"
            )

    # If already logged in, go straight to dashboard
    if "user" in session:
        return redirect(url_for("index"))

    return render_template("login.html", active_tab="signin")


@app.route("/register", methods=["GET", "POST"])
def register():
    """
    User Registration Endpoint (PDF Steps 6 & 10).
    Supports both JSON API (Postman/cURL) and Web Form POST.
    """
    if request.method == "POST":
        data = request.get_json(silent=True)
        is_json_request = bool(data) or request.is_json or (request.content_type and "application/json" in request.content_type)

        if is_json_request and data:
            username = (data.get("username") or data.get("name") or "").strip()
            email = (data.get("email") or "").strip()
            password = (data.get("password") or "").strip()
            department = (data.get("department") or "IT Support").strip()

            if not username and not email:
                return jsonify({"error": "Username and password are required"}), 400
            if not password:
                return jsonify({"error": "Username and password are required"}), 400

            success, result = create_user(
                name=username or email,
                email=email or (username if "@" in username else None),
                department=department,
                password=password
            )
            if success:
                token_identity = username if username else result["email"]
                token = create_access_token(identity=token_identity)
                return jsonify({
                    "message": "User registered successfully",
                    "token": token,
                    "user": {
                        "id": result["id"],
                        "username": result["name"],
                        "email": result["email"],
                        "department": result["department"]
                    }
                }), 201
            else:
                return jsonify({"error": result}), 409

        # Web Form POST
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip()
        department = request.form.get("department", "IT Support").strip()
        password = request.form.get("password", "").strip()
        confirm_password = request.form.get("confirm_password", "").strip()

        if password != confirm_password:
            return render_template(
                "login.html",
                error="Passwords do not match. Please ensure both passwords match.",
                active_tab="register"
            )

        success, result = create_user(name=name, email=email, department=department, password=password)
        if success:
            session.permanent = True
            session["user"] = result["email"]
            session["user_name"] = result["name"]
            session["user_email"] = result["email"]
            session["user_department"] = result["department"]
            token = create_access_token(identity=result["email"])
            session["jwt_token"] = token
            return redirect(url_for("loading"))
        else:
            return render_template(
                "login.html",
                error=result,
                active_tab="register"
            )

    return render_template("login.html", active_tab="register")


@app.route("/profile", methods=["GET"])
@jwt_required()
def profile():
    """
    Protected Route (PDF Steps 8 & 12).
    Requires Authorization: Bearer <token>.
    Returns {"logged_in_as": "<identity>"}.
    """
    current_user = get_jwt_identity()
    user_info = get_user_by_identity(current_user)
    return jsonify({
        "logged_in_as": current_user,
        "user": user_info
    }), 200


@app.route("/loading")
@login_required
def loading():
    """System initialization & milestone verification loading page before dashboard."""
    user = get_authenticated_user()
    user_name = user["name"] if user else session.get("user_name", "Admin User")
    user_email = user["email"] if user else session.get("user_email", "admin@supportpilot.ai")
    user_department = user["department"] if user else session.get("user_department", "IT Support")
    jwt_token = session.get("jwt_token") or create_access_token(identity=user_email)
    return render_template(
        "loading.html",
        user_name=user_name,
        user_email=user_email,
        user_department=user_department,
        jwt_token=jwt_token
    )


@app.route("/logout")
def logout():
    """Clear session and redirect to login."""
    session.clear()
    return redirect(url_for("login"))


# ─────────────────────────────────────────────
# CORE DASHBOARD
# ─────────────────────────────────────────────

@app.route("/")
@login_required
def index():
    """SupportPilot Unified Portal: Milestone 1 Intake + Milestone 2 RAG."""
    user = get_authenticated_user()
    user_name = user["name"] if user else session.get("user_name", "Admin User")
    user_email = user["email"] if user else session.get("user_email", "admin@supportpilot.ai")
    user_department = user["department"] if user else session.get("user_department", "IT Support")

    jwt_token = session.get("jwt_token") or create_access_token(identity=user_email)

    tickets = get_all_tickets(limit=50, current_user_name=user_name, current_dept=user_department, user_email=user_email)
    stats = get_ticket_stats(user_email=user_email)
    model_info = classifier.get_model_info()
    rag_metrics = rag_pipeline.get_metrics()

    return render_template(
        "index.html",
        tickets=tickets,
        stats=stats,
        model_info=model_info,
        rag_metrics=rag_metrics,
        user_name=user_name,
        user_email=user_email,
        user_department=user_department,
        user=session.get("user", user_email),
        jwt_token=jwt_token
    )


# ─────────────────────────────────────────────
# MILESTONE 2: RAG API ROUTES
# ─────────────────────────────────────────────

@app.route("/api/rag/resolve", methods=["POST"])
def api_rag_resolve():
    """
    Execute 4-stage RAG Pipeline on incoming ticket (Slide 27–29, 37–39).
    Accepts JSON: { "id": "...", "title": "...", "description": "...", "query": "..." }
    """
    data = request.get_json() or {}
    ticket = {
        "id": data.get("id") or "T-2023-4521",
        "title": data.get("title") or "VPN Connection Failure",
        "description": data.get("description") or data.get("message") or "",
        "query": data.get("query"),
        "category": data.get("category") or "Network Connectivity",
        "priority": data.get("priority") or "High Priority"
    }

    # Execute end-to-end RAG workflow
    result = rag_pipeline.run_pipeline(
        ticket=ticket,
        top_k=config.TOP_K_DOCUMENTS,
        min_relevance=config.MIN_RELEVANCE
    )

    return jsonify(result)


@app.route("/api/rag/kb", methods=["GET"])
def api_rag_kb():
    """Return all enterprise knowledge base articles."""
    return jsonify(rag_pipeline.retriever.get_all_documents())


@app.route("/api/rag/metrics", methods=["GET"])
def api_rag_metrics():
    """Return real-time system metrics (Slide 55–59)."""
    return jsonify(rag_pipeline.get_metrics())


# ─────────────────────────────────────────────
# MILESTONE 1: INTAKE & CLASSIFICATION ROUTES
# ─────────────────────────────────────────────

@app.route("/classify", methods=["POST"])
def classify_ticket():
    """Milestone 1 ticket intake classification and persistence."""
    data = request.get_json()
    if not data:
        return jsonify({"error": "No JSON payload provided"}), 400

    message = (data.get("message") or data.get("description") or "").strip()
    if not message:
        return jsonify({"error": "Empty message/description"}), 400

    result = classifier.classify(message)

    # Reflect credentials from JWT Bearer token or session
    user = get_authenticated_user()
    employee_name = data.get("employee_name") or (user["name"] if user else session.get("user_name", "Employee"))
    email = data.get("email") or (user["email"] if user else session.get("user_email", "user@company.com"))
    department = data.get("department") or (user["department"] if user else session.get("user_department", "General"))
    title = data.get("title") or message[:50]

    ticket_data = {
        "employee_name": employee_name,
        "email": email,
        "title": title,
        "customer_message": message,
        "department": department,
        "category": result["category"],
        "subcategory": result["subcategory"],
        "intent": result["intent"],
        "severity": result["severity"],
        "priority": result["priority"],
        "priority_code": result["priority_code"],
        "sentiment": result["sentiment"],
        "confidence_category": result["confidence_category"],
        "confidence_subcategory": result["confidence_subcategory"],
        "confidence_priority": result["confidence_priority"],
        "confidence_sentiment": result["confidence_sentiment"],
        "confidence": result["confidence"],
        "overall_confidence": result["overall_confidence"],
        "ticket_status": result["ticket_status"],
    }
    ticket_id = save_ticket(ticket_data)

    result["ticket_id"] = ticket_id
    result["employee_name"] = employee_name
    result["email"] = email
    result["title"] = title
    result["department"] = department
    return jsonify(result)


@app.route("/ticket", methods=["POST"])
def ticket_endpoint():
    """Direct REST API endpoint matching Milestone 1 Slide 48 specification."""
    data = request.get_json() or {}
    message = (data.get("description") or data.get("ticket") or data.get("message") or "").strip()
    if not message:
        return jsonify({"error": "Missing 'description' field"}), 400

    result = classifier.classify(message)

    user = get_authenticated_user()
    employee_name = data.get("employee") or data.get("employee_name") or (user["name"] if user else session.get("user_name", "Arun"))
    email = data.get("email") or (user["email"] if user else session.get("user_email", "employee@company.com"))
    department = data.get("department") or (user["department"] if user else session.get("user_department", "IT"))

    ticket_data = {
        "employee_name": employee_name,
        "email": email,
        "title": data.get("title", message[:40]),
        "customer_message": message,
        "department": department,
        "category": result["category"],
        "subcategory": result["subcategory"],
        "intent": result["intent"],
        "severity": result["severity"],
        "priority": result["priority"],
        "priority_code": result["priority_code"],
        "sentiment": result["sentiment"],
        "confidence": result["confidence"],
        "ticket_status": "Open"
    }
    ticket_id = save_ticket(ticket_data)

    return jsonify({
        "ticket_id": ticket_id,
        "ticket": message,
        "category": result["category"],
        "subcategory": result["subcategory"],
        "severity": result["severity"],
        "priority": result["priority_code"],
        "priority_level": result["priority"],
        "priority_title": result.get("priority_title"),
        "priority_keyword": result.get("priority_keyword"),
        "priority_reason": result.get("priority_reason"),
        "activities": result.get("incident_activities"),
        "activities_flow": result.get("activities_flow"),
        "confidence": f"{int(result['confidence'] * 100)}%",
        "status": "Open"
    })


@app.route("/api/tickets")
def api_tickets():
    """Return user's tickets as JSON (Supports JWT Bearer token or session)."""
    user = get_authenticated_user()
    user_name = user["name"] if user else session.get("user_name")
    user_email = user["email"] if user else session.get("user_email")
    user_dept = user["department"] if user else session.get("user_department")
    tickets = get_all_tickets(limit=100, current_user_name=user_name, current_dept=user_dept, user_email=user_email)
    return jsonify(tickets)


@app.route("/api/stats")
def api_stats():
    """Return dashboard statistics for logged-in user (Supports JWT Bearer token or session)."""
    user = get_authenticated_user()
    user_email = user["email"] if user else session.get("user_email")
    stats = get_ticket_stats(user_email=user_email)
    return jsonify(stats)


@app.route("/api/model-info")
def api_model_info():
    """Return model performance information."""
    return jsonify(classifier.get_model_info())


# ─────────────────────────────────────────────
# MAIN
# ─────────────────────────────────────────────
if __name__ == "__main__":
    print("\n" + "=" * 55)
    print("  🎯 SupportPilot Platform is Running!")
    print("  📍 Login / Register: http://127.0.0.1:5000/login")
    print("  📍 Dashboard:        http://127.0.0.1:5000/")
    print("  📍 RAG API:          http://127.0.0.1:5000/api/rag/resolve")
    print("=" * 55 + "\n")
    app.run(debug=False, host="127.0.0.1", port=5000)
