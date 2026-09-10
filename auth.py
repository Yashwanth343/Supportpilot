"""
SupportPilot — JWT Authentication & Authorization Blueprint
============================================================
Implements:
- User Registration: POST /api/auth/register (bcrypt hashing, duplicate prevention, no public admin)
- Login: POST /api/auth/login (access token, refresh token, minimal claims)
- Current User: GET /api/auth/me (@jwt_required, get_jwt_identity)
- Token Refresh: POST /api/auth/refresh (@jwt_required(refresh=True))
- Logout / Revocation: POST /api/auth/logout (JTI blocklist persistence)
- Role-Based Authorization: @role_required("admin"), @role_required("support_agent", "admin")
- Role-protected endpoints: customer-only, support-only, admin-only
"""

from functools import wraps
from flask import Blueprint, request, jsonify
from flask_jwt_extended import (
    create_access_token,
    create_refresh_token,
    jwt_required,
    get_jwt_identity,
    get_jwt,
)
from database import (
    create_user,
    authenticate_user,
    get_user_by_id,
    get_user_by_email,
    add_token_to_blocklist,
    is_token_revoked,
)

auth_bp = Blueprint("auth", __name__, url_prefix="/api/auth")


# ─────────────────────────────────────────────
# ROLE-BASED ACCESS CONTROL (RBAC) DECORATOR
# ─────────────────────────────────────────────

def role_required(*allowed_roles):
    """
    Reusable role-based authorization decorator.
    Enforces JWT authentication and verifies that the token contains one of the required roles.

    Returns:
        403 Forbidden with {"success": False, "error": "Insufficient permissions"} if role unauthorized.
    """
    def decorator(fn):
        @wraps(fn)
        @jwt_required()
        def wrapper(*args, **kwargs):
            jwt_payload = get_jwt()
            user_role = jwt_payload.get("role")
            if not user_role or user_role not in allowed_roles:
                return jsonify({
                    "success": False,
                    "error": "Insufficient permissions"
                }), 403
            return fn(*args, **kwargs)
        return wrapper
    return decorator


# ─────────────────────────────────────────────
# AUTHENTICATION ENDPOINTS
# ─────────────────────────────────────────────

@auth_bp.route("/register", methods=["POST"])
def register():
    """
    POST /api/auth/register
    Register a new customer account using bcrypt hashing.
    Public callers are strictly assigned the 'customer' role.
    """
    data = request.get_json() or {}
    name = (data.get("name") or "").strip()
    email = (data.get("email") or "").strip().lower()
    password = (data.get("password") or "").strip()
    department = (data.get("department") or "General").strip()

    # Validate required fields
    if not name or not email or not password:
        return jsonify({
            "success": False,
            "error": "Name, email, and password are required"
        }), 400

    if "@" not in email or "." not in email:
        return jsonify({
            "success": False,
            "error": "Please provide a valid email address"
        }), 400

    if len(password) < 4:
        return jsonify({
            "success": False,
            "error": "Password must be at least 4 characters long"
        }), 400

    # Public registration must NEVER allow registering as admin (Requirement 2 & 10)
    assigned_role = "customer"

    success, result = create_user(
        name=name,
        email=email,
        department=department,
        password=password,
        role=assigned_role
    )

    if not success:
        return jsonify({
            "success": False,
            "error": result
        }), 409

    return jsonify({
        "success": True,
        "message": "User registered successfully",
        "user": {
            "id": result["id"],
            "name": result["name"],
            "email": result["email"],
            "role": result["role"],
            "department": result["department"]
        }
    }), 201


@auth_bp.route("/login", methods=["POST"])
def login():
    """
    POST /api/auth/login
    Authenticate user via email and password.
    Issues short-lived access token (15m) and refresh token (7d) with minimal claims:
    - sub: user_id (string)
    - role: user role ("customer", "support_agent", "admin")
    """
    data = request.get_json() or {}
    email_or_username = (data.get("email") or data.get("username") or "").strip()
    password = (data.get("password") or "").strip()

    if not email_or_username or not password:
        return jsonify({
            "success": False,
            "error": "Email and password are required"
        }), 400

    user = authenticate_user(email_or_username, password)
    if not user:
        return jsonify({
            "success": False,
            "error": "Invalid credentials"
        }), 401

    user_id_str = str(user["id"])
    user_role = user.get("role", "customer")

    # Minimal JWT claims: sub, role (iat, exp, jti added automatically)
    additional_claims = {
        "role": user_role
    }

    access_token = create_access_token(
        identity=user_id_str,
        additional_claims=additional_claims
    )
    refresh_token = create_refresh_token(
        identity=user_id_str,
        additional_claims=additional_claims
    )

    return jsonify({
        "success": True,
        "access_token": access_token,
        "refresh_token": refresh_token,
        "token_type": "Bearer",
        "user": {
            "id": user["id"],
            "name": user["name"],
            "email": user["email"],
            "role": user_role
        }
    }), 200


@auth_bp.route("/me", methods=["GET"])
@jwt_required()
def get_current_user():
    """
    GET /api/auth/me
    Protected route: returns the authenticated user's ID, name, email, and role.
    Obtains the authenticated identity strictly from the JWT via get_jwt_identity().
    Never trusts user ID supplied by the client.
    """
    user_id = get_jwt_identity()
    user = get_user_by_id(user_id)
    if not user:
        return jsonify({
            "success": False,
            "error": "User not found"
        }), 404

    return jsonify({
        "success": True,
        "user": {
            "id": user["id"],
            "name": user["name"],
            "email": user["email"],
            "role": user["role"],
            "department": user.get("department", "General")
        }
    }), 200


@auth_bp.route("/refresh", methods=["POST"])
@jwt_required(refresh=True)
def refresh_token():
    """
    POST /api/auth/refresh
    Accepts a valid refresh token and generates a new short-lived access token.
    """
    user_id = get_jwt_identity()
    user = get_user_by_id(user_id)
    if not user:
        return jsonify({
            "success": False,
            "error": "User not found"
        }), 401

    new_access_token = create_access_token(
        identity=str(user["id"]),
        additional_claims={"role": user["role"]}
    )

    return jsonify({
        "success": True,
        "access_token": new_access_token,
        "token_type": "Bearer"
    }), 200


@auth_bp.route("/logout", methods=["POST"])
@jwt_required(verify_type=False)
def logout():
    """
    POST /api/auth/logout
    Invalidates the presented token (access or refresh) by recording its JTI into the blocklist.
    """
    jwt_payload = get_jwt()
    jti = jwt_payload["jti"]
    token_type = jwt_payload.get("type", "access")
    user_id = get_jwt_identity()
    exp_timestamp = jwt_payload.get("exp")

    add_token_to_blocklist(
        jti=jti,
        token_type=token_type,
        user_id=user_id,
        expires_at=exp_timestamp
    )

    return jsonify({
        "success": True,
        "message": f"Successfully logged out. {token_type.capitalize()} token revoked."
    }), 200


# ─────────────────────────────────────────────
# ROLE-PROTECTED TEST & VERIFICATION ROUTES
# ─────────────────────────────────────────────

@auth_bp.route("/customer-only", methods=["GET"])
@role_required("customer", "support_agent", "admin")
def customer_access():
    """Endpoint accessible by all authenticated roles (customer baseline)."""
    user_id = get_jwt_identity()
    return jsonify({
        "success": True,
        "message": "Customer access granted",
        "user_id": user_id,
        "role": get_jwt().get("role")
    }), 200


@auth_bp.route("/support-only", methods=["GET"])
@role_required("support_agent", "admin")
def support_access():
    """Endpoint accessible only by support agents and administrators."""
    user_id = get_jwt_identity()
    return jsonify({
        "success": True,
        "message": "Support agent access granted",
        "user_id": user_id,
        "role": get_jwt().get("role")
    }), 200


@auth_bp.route("/admin-only", methods=["GET"])
@role_required("admin")
def admin_access():
    """Endpoint accessible strictly by administrators."""
    user_id = get_jwt_identity()
    return jsonify({
        "success": True,
        "message": "Admin access granted",
        "user_id": user_id,
        "role": get_jwt().get("role")
    }), 200
