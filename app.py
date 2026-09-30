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
from flask_jwt_extended import JWTManager
from flask_bcrypt import Bcrypt
from classifier import TicketClassifier
from database import (
    init_db,
    save_ticket,
    get_all_tickets,
    get_ticket_stats,
    create_user,
    authenticate_user,
    get_user_by_email,
    is_token_revoked,
    update_ticket_status
)
from rag.pipeline import RAGPipeline
import config
from datetime import timedelta
from auth import auth_bp
import milestone4_engine as m4_engine

app = Flask(__name__)
app.secret_key = config.SECRET_KEY
app.config["PERMANENT_SESSION_LIFETIME"] = timedelta(days=14)
app.config["TEMPLATES_AUTO_RELOAD"] = True

# JWT Configuration (Requirement 1, 7, 8, 13, 14, 15)
app.config["JWT_SECRET_KEY"] = config.JWT_SECRET_KEY
app.config["JWT_ACCESS_TOKEN_EXPIRES"] = config.JWT_ACCESS_TOKEN_EXPIRES
app.config["JWT_REFRESH_TOKEN_EXPIRES"] = config.JWT_REFRESH_TOKEN_EXPIRES
app.config["JWT_ALGORITHM"] = config.JWT_ALGORITHM

# Initialize Extensions
bcrypt = Bcrypt(app)
jwt = JWTManager(app)

# JWT Token Revocation Loader (Requirement 9 & 14)
@jwt.token_in_blocklist_loader
def check_if_token_revoked(jwt_header, jwt_payload):
    jti = jwt_payload.get("jti")
    return is_token_revoked(jti) if jti else False

# Consistent HTTP Error Handling for JWT (Requirement 11)
@jwt.unauthorized_loader
def custom_unauthorized_response(err_str):
    return jsonify({
        "success": False,
        "error": "Unauthorized",
        "message": "Missing or missing Bearer token in Authorization header"
    }), 401

@jwt.invalid_token_loader
def custom_invalid_token_response(err_str):
    return jsonify({
        "success": False,
        "error": "Unauthorized",
        "message": "Invalid token"
    }), 401

@jwt.expired_token_loader
def custom_expired_token_response(jwt_header, jwt_payload):
    return jsonify({
        "success": False,
        "error": "Unauthorized",
        "message": "Token has expired"
    }), 401

@jwt.revoked_token_loader
def custom_revoked_token_response(jwt_header, jwt_payload):
    return jsonify({
        "success": False,
        "error": "Unauthorized",
        "message": "Token has been revoked"
    }), 401

# Register Authentication & Authorization Blueprint
app.register_blueprint(auth_bp)

# Initialize Database
init_db()

# Load Milestone 1 Classifier Engine
print("\n🚀 Initializing Milestone 1: AI Classification Agent...")
classifier = TicketClassifier()

# Load Milestone 2 RAG Pipeline Engine (sharing loaded embedding model)
print("🧠 Initializing Milestone 2: Enterprise RAG Knowledge Pipeline...")
rag_pipeline = RAGPipeline(st_model=getattr(classifier, "st_model", None))

# Load Milestone 3 Multi-Agent Framework & Enterprise Integrations
print("🤖 Initializing Milestone 3: Multi-Agent Resolution Framework...")
from agents import SupportPilot
from jira_service import JiraService
from email_service import EmailService, build_modern_email_html

support_pilot = SupportPilot()
jira_service = JiraService()
email_service = EmailService()
print("✅ SupportPilot Multi-Agent Platform initialized successfully!\n")


# ─────────────────────────────────────────────
# AUTHENTICATION DECORATOR & ROUTES
# ─────────────────────────────────────────────

def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if "user" not in session:
            return redirect(url_for("login"))
        return f(*args, **kwargs)
    return decorated_function


@app.route("/login", methods=["GET", "POST"])
def login():
    """Login page featuring registration tab and uploaded AI Robot illustration."""
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "").strip()

        user = authenticate_user(username, password)
        if user:
            session.permanent = True
            session["user"] = user["email"]
            session["user_name"] = user["name"]
            session["user_email"] = user["email"]
            session["user_department"] = user["department"]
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
    """Register new user account and automatically establish authenticated session."""
    if request.method == "POST":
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

        success, result = create_user(name, email, department, password)
        if success:
            # Automatically establish authenticated session for the newly registered user
            session.permanent = True
            session["user"] = result["email"]
            session["user_name"] = result["name"]
            session["user_email"] = result["email"]
            session["user_department"] = result["department"]
            return redirect(url_for("loading"))
        else:
            return render_template(
                "login.html",
                error=result,
                active_tab="register"
            )

    return render_template("login.html", active_tab="register")


@app.route("/loading")
@login_required
def loading():
    """System initialization & milestone verification loading page before dashboard."""
    user_name = session.get("user_name", "Admin User")
    user_email = session.get("user_email", "admin@supportpilot.ai")
    user_department = session.get("user_department", "IT Support")
    return render_template(
        "loading.html",
        user_name=user_name,
        user_email=user_email,
        user_department=user_department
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
    # Logged-in user information to prefill intake form & profile
    user_name = session.get("user_name", "Admin User")
    user_email = session.get("user_email", "admin@supportpilot.ai")
    user_department = session.get("user_department", "IT Support")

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
        user=session.get("user", user_email)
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

    # Reflect credentials from session if not explicitly provided
    employee_name = data.get("employee_name") or session.get("user_name", "Employee")
    email = data.get("email") or session.get("user_email", "user@company.com")
    department = data.get("department") or session.get("user_department", "General")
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

    employee_name = data.get("employee") or data.get("employee_name") or session.get("user_name", "Arun")
    email = data.get("email") or session.get("user_email", "employee@company.com")
    department = data.get("department") or session.get("user_department", "IT")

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
    """Return user's tickets as JSON."""
    user_name = session.get("user_name")
    user_email = session.get("user_email")
    user_dept = session.get("user_department")
    tickets = get_all_tickets(limit=100, current_user_name=user_name, current_dept=user_dept, user_email=user_email)
    return jsonify(tickets)


@app.route("/api/stats")
def api_stats():
    """Return dashboard statistics for logged-in user."""
    user_email = session.get("user_email")
    stats = get_ticket_stats(user_email=user_email)
    return jsonify(stats)


@app.route("/api/model-info")
def api_model_info():
    """Return model performance information."""
    return jsonify(classifier.get_model_info())


# ─────────────────────────────────────────────
# MILESTONE 3: MULTI-AGENT WORKFLOWS & INTEGRATIONS
# ─────────────────────────────────────────────

@app.route("/dashboard")
def dashboard_view():
    """Milestone 3 Dedicated Multi-Agent Workflows & Integrations Dashboard."""
    user_email = session.get("user_email", "user@company.com")
    return render_template("dashboard.html", user_email=user_email)


@app.route("/health")
def health():
    """System Health Check endpoint (Milestone 3 Slide 49)."""
    return jsonify({
        "status": "running",
        "service": "SupportPilot AI"
    }), 200


@app.route("/api/ticket", methods=["POST"])
def process_ticket():
    """
    Process incoming support ticket through the Multi-Agent Resolution Framework (Slides 43–48).
    Executes:
    1. DiagnosisAgent
    2. RetrievalAgent
    3. ResolutionAgent
    4. ValidationAgent (Weighted Confidence)
    5. EscalationAgent
    Triggers EmailService on AUTO_RESOLVE or JiraService on ESCALATE.
    """
    data = request.get_json() or {}
    ticket = str(data.get("ticket", "")).strip()
    user_email = str(data.get("email", "")).strip() or os.getenv("SMTP_EMAIL", "yashwanthaagunuri15@gmail.com")

    if not ticket:
        return jsonify({
            "success": False,
            "message": "Ticket description required"
        }), 400

    # MULTI-AGENT PROCESSING
    result = support_pilot.process_ticket(ticket)
    confidence = result["validation"]["confidence"]
    status = result["validation"]["status"]

    ticket_id = data.get("ticket_id")
    if ticket_id:
        new_db_status = "Resolved" if status == "AUTO_RESOLVE" else "Escalated"
        try:
            update_ticket_status(ticket_id, new_db_status, round(confidence / 100.0, 2))
        except Exception as e:
            print(f"⚠️ Failed to update DB ticket status: {e}")

    # AUTO RESOLUTION (Slides 45-46)
    if status == "AUTO_RESOLVE":
        email_result = None
        if user_email:
            plain_body = (
                result["resolution"]["response"]
                + "\n\n"
                + "\n".join(
                    f"{i + 1}. {step}"
                    for i, step in enumerate(result["resolution"]["steps"])
                )
                + f"\n\nResolution confidence: {confidence}%"
            )
            html_body = build_modern_email_html(
                ticket_id=ticket_id or "IT-AUTO",
                category=result["diagnosis"].get("category", "General IT Support"),
                status="AUTO_RESOLVE",
                confidence=confidence,
                summary=result["diagnosis"]["diagnosis"],
                steps=result["resolution"]["steps"],
                recipient_email=user_email
            )
            email_result = email_service.send_email(
                user_email,
                f"Support Ticket Resolution [Auto-Resolved {confidence}%]",
                plain_body,
                html_body=html_body
            )

        return jsonify({
            "success": True,
            "status": "AUTO_RESOLVE",
            "confidence": confidence,
            "result": result,
            "email": email_result
        }), 200

    # ESCALATION TO JIRA (Slides 47-48) & NOTIFICATION EMAIL (Score < 70)
    jira_result = jira_service.create_ticket(
        summary=result["diagnosis"]["diagnosis"],
        description=(
            ticket
            + "\n\nAI Diagnosis: "
            + result["diagnosis"]["diagnosis"]
            + "\n\nAI Resolution:\n"
            + "\n".join(result["resolution"]["steps"])
            + f"\n\nConfidence: {confidence}%"
        ),
        priority="High"
    )

    email_result = None
    if user_email:
        jira_id = jira_result.get("ticket_id", "IT-2023-4521")
        plain_body = (
            f"Your support ticket has been escalated to IT Engineering Tier-2 (Confidence: {confidence}% < 70%).\n\n"
            f"Jira Ticket ID: {jira_id}\n"
            f"Assigned Team: {jira_result.get('assignee', 'Network Engineering Team')}\n"
            f"Priority: {jira_result.get('priority', 'High')}\n\n"
            f"Diagnosis: {result['diagnosis']['diagnosis']}\n"
            "An engineer has been assigned and will follow up with you shortly."
        )
        html_body = build_modern_email_html(
            ticket_id=ticket_id or jira_id,
            category=result["diagnosis"].get("category", "General IT Support"),
            status="ESCALATE",
            confidence=confidence,
            summary=result["diagnosis"]["diagnosis"],
            steps=result["resolution"]["steps"],
            jira_data=jira_result,
            recipient_email=user_email
        )
        email_result = email_service.send_email(
            user_email,
            f"Support Ticket Escalated to Tier-2 [#{jira_id}]",
            plain_body,
            html_body=html_body
        )

    return jsonify({
        "success": True,
        "status": "ESCALATE",
        "confidence": confidence,
        "result": result,
        "jira": jira_result,
        "email": email_result
    }), 200


# ─────────────────────────────────────────────
# MILESTONE 4: SUPPORT ANALYTICS & AUTOMATIC ESCALATION (WEEKS 7–8)
# ─────────────────────────────────────────────

@app.route("/api/milestone4/metrics", methods=["GET"])
def milestone4_metrics():
    """Return Milestone 4 Support Analytics KPIs and distribution chart data (Slides 8, 9, 19–27)."""
    source = request.args.get("source", "benchmark").lower()
    use_db = (source == "database")
    user_email = session.get("user_email")
    df = m4_engine.get_dataframe(use_database=use_db, user_email=user_email)
    metrics = m4_engine.calculate_metrics(df)
    charts = m4_engine.get_chart_data(df)
    escalated = m4_engine.get_escalated_records(df)
    user_stats = get_ticket_stats(user_email=user_email) if user_email else get_ticket_stats()
    return jsonify({
        "success": True,
        "metrics": metrics,
        "charts": charts,
        "user_stats": user_stats,
        "escalated_count": len(escalated),
        "source": source
    }), 200


@app.route("/api/milestone4/escalated", methods=["GET"])
def milestone4_escalated():
    """Return tickets requiring human intervention with warning logs (Slides 27–29)."""
    source = request.args.get("source", "benchmark").lower()
    use_db = (source == "database")
    user_email = session.get("user_email")
    df = m4_engine.get_dataframe(use_database=use_db, user_email=user_email)
    escalated = m4_engine.get_escalated_records(df)
    return jsonify({
        "success": True,
        "count": len(escalated),
        "tickets": escalated
    }), 200


@app.route("/api/milestone4/evaluate", methods=["POST"])
def milestone4_evaluate():
    """Evaluate an individual ticket against the 5 automatic escalation rules (Slides 10, 18, 35)."""
    data = request.get_json() or {}
    decision = m4_engine.check_escalation(data)
    reasons = []
    if data.get("priority") == "Critical":
        reasons.append("Priority is Critical")
    if float(data.get("ai_confidence", 1.0)) < 0.70:
        reasons.append(f"AI Confidence {data.get('ai_confidence')} < 0.70 threshold")
    if not data.get("resolution_success", True):
        reasons.append("Resolution was not successful")
    if data.get("customer_requested_human", False):
        reasons.append("Customer explicitly requested human agent")
    if int(data.get("repeated_attempts", 1)) >= 3:
        reasons.append("Repeated troubleshooting attempts >= 3")

    return jsonify({
        "success": True,
        "status": decision,
        "escalated": (decision == "Escalate"),
        "reasons": reasons if decision == "Escalate" else ["Passed all AI resolution checks"]
    }), 200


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
