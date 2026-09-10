"""
SupportPilot — JWT Authentication & Authorization Comprehensive Test Suite
==========================================================================
Tests all 15 requirements specified in Requirement 16:
1.  test_successful_registration
2.  test_duplicate_registration
3.  test_prevent_public_admin_registration
4.  test_successful_login
5.  test_incorrect_password
6.  test_valid_jwt_access
7.  test_missing_jwt
8.  test_invalid_jwt
9.  test_expired_jwt
10. test_refresh_token
11. test_logout_and_revoked_jwt
12. test_customer_role_access
13. test_support_agent_role_access
14. test_admin_role_access
15. test_unauthorized_role_access_forbidden_403
"""

import os
import sys
import unittest
import json
import time
from datetime import timedelta

# Ensure project root is in sys.path
PROJECT_ROOT = os.path.dirname(os.path.abspath(__file__))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from app import app
from database import init_db, get_connection, create_user, hash_password
from flask_jwt_extended import create_access_token


class TestJWTAuthAndRBAC(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        app.config["TESTING"] = True
        app.config["PROPAGATE_EXCEPTIONS"] = False
        cls.client = app.test_client()
        init_db()

        # Ensure known test accounts exist in database
        # 1. Admin account: admin@supportpilot.ai / admin123 (role=admin)
        # 2. Support Agent account: agent.smith@supportpilot.ai / AgentSecret123! (role=support_agent)
        conn = get_connection()
        c = conn.cursor()
        c.execute("SELECT id FROM users WHERE email = 'agent.smith@supportpilot.ai'")
        if not c.fetchone():
            c.execute("""
                INSERT INTO users (name, email, department, password_hash, role, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
            """, (
                "Agent Smith",
                "agent.smith@supportpilot.ai",
                "Tier 2 Support",
                hash_password("AgentSecret123!"),
                "support_agent",
                "2026-09-09T00:00:00"
            ))
            conn.commit()
        conn.close()

    def setUp(self):
        self.client = app.test_client()

    # ─────────────────────────────────────────────────────────
    # 1. SUCCESSFUL REGISTRATION
    # ─────────────────────────────────────────────────────────
    def test_01_successful_registration(self):
        unique_email = f"cust_{int(time.time() * 1000)}@example.com"
        res = self.client.post("/api/auth/register", json={
            "name": "Alice Customer",
            "email": unique_email,
            "password": "SecurePassword123!",
            "department": "Customer Accounts"
        })
        self.assertEqual(res.status_code, 201)
        data = res.get_json()
        self.assertTrue(data.get("success"))
        self.assertEqual(data.get("message"), "User registered successfully")
        user = data.get("user")
        self.assertIsNotNone(user)
        self.assertEqual(user["email"], unique_email)
        self.assertEqual(user["role"], "customer")
        # Ensure password or hash is never returned
        self.assertNotIn("password", user)
        self.assertNotIn("password_hash", user)

    # ─────────────────────────────────────────────────────────
    # 2. DUPLICATE REGISTRATION
    # ─────────────────────────────────────────────────────────
    def test_02_duplicate_registration(self):
        duplicate_email = f"dup_{int(time.time() * 1000)}@example.com"
        # First registration
        res1 = self.client.post("/api/auth/register", json={
            "name": "First User",
            "email": duplicate_email,
            "password": "Password123!"
        })
        self.assertEqual(res1.status_code, 201)

        # Attempt duplicate registration with same email
        res2 = self.client.post("/api/auth/register", json={
            "name": "Second User",
            "email": duplicate_email,
            "password": "DifferentPassword456!"
        })
        self.assertEqual(res2.status_code, 409)
        data = res2.get_json()
        self.assertFalse(data.get("success"))
        self.assertIn("already exists", data.get("error", "").lower())

    # ─────────────────────────────────────────────────────────
    # 3. PREVENT PUBLIC ADMIN REGISTRATION
    # ─────────────────────────────────────────────────────────
    def test_03_prevent_public_admin_registration(self):
        email = f"attacker_{int(time.time() * 1000)}@example.com"
        res = self.client.post("/api/auth/register", json={
            "name": "Privilege Escalation Attempt",
            "email": email,
            "password": "HackerPassword123!",
            "role": "admin"  # Attempt to inject admin role
        })
        self.assertEqual(res.status_code, 201)
        data = res.get_json()
        # Role must be forced to customer
        self.assertEqual(data["user"]["role"], "customer")

    # ─────────────────────────────────────────────────────────
    # 4. SUCCESSFUL LOGIN
    # ─────────────────────────────────────────────────────────
    def test_04_successful_login(self):
        # Register fresh user
        email = f"login_test_{int(time.time() * 1000)}@example.com"
        self.client.post("/api/auth/register", json={
            "name": "Login Tester",
            "email": email,
            "password": "CorrectPassword123!"
        })

        # Login with correct credentials
        res = self.client.post("/api/auth/login", json={
            "email": email,
            "password": "CorrectPassword123!"
        })
        self.assertEqual(res.status_code, 200)
        data = res.get_json()
        self.assertTrue(data.get("success"))
        self.assertIn("access_token", data)
        self.assertIn("refresh_token", data)
        self.assertEqual(data.get("token_type"), "Bearer")
        self.assertEqual(data["user"]["email"], email)
        self.assertEqual(data["user"]["role"], "customer")

    # ─────────────────────────────────────────────────────────
    # 5. INCORRECT PASSWORD
    # ─────────────────────────────────────────────────────────
    def test_05_incorrect_password(self):
        email = f"wrong_pwd_{int(time.time() * 1000)}@example.com"
        self.client.post("/api/auth/register", json={
            "name": "Wrong Pwd User",
            "email": email,
            "password": "RealPassword123!"
        })

        res = self.client.post("/api/auth/login", json={
            "email": email,
            "password": "WRONG_PASSWORD!"
        })
        self.assertEqual(res.status_code, 401)
        data = res.get_json()
        self.assertFalse(data.get("success"))
        self.assertEqual(data.get("error"), "Invalid credentials")

    # ─────────────────────────────────────────────────────────
    # 6. VALID JWT ACCESS (GET /api/auth/me)
    # ─────────────────────────────────────────────────────────
    def test_06_valid_jwt_access(self):
        email = f"valid_jwt_{int(time.time() * 1000)}@example.com"
        self.client.post("/api/auth/register", json={
            "name": "Valid JWT User",
            "email": email,
            "password": "SecretPassword123!"
        })
        login_res = self.client.post("/api/auth/login", json={
            "email": email,
            "password": "SecretPassword123!"
        })
        token = login_res.get_json()["access_token"]

        # Call protected endpoint
        res = self.client.get("/api/auth/me", headers={
            "Authorization": f"Bearer {token}"
        })
        self.assertEqual(res.status_code, 200)
        data = res.get_json()
        self.assertTrue(data.get("success"))
        user = data.get("user")
        self.assertEqual(user["email"], email)
        self.assertEqual(user["name"], "Valid JWT User")
        self.assertEqual(user["role"], "customer")

    # ─────────────────────────────────────────────────────────
    # 7. MISSING JWT
    # ─────────────────────────────────────────────────────────
    def test_07_missing_jwt(self):
        res = self.client.get("/api/auth/me")
        self.assertEqual(res.status_code, 401)
        data = res.get_json()
        self.assertFalse(data.get("success"))
        self.assertEqual(data.get("error"), "Unauthorized")

    # ─────────────────────────────────────────────────────────
    # 8. INVALID JWT
    # ─────────────────────────────────────────────────────────
    def test_08_invalid_jwt(self):
        res = self.client.get("/api/auth/me", headers={
            "Authorization": "Bearer invalid.malformed.token"
        })
        self.assertEqual(res.status_code, 401)
        data = res.get_json()
        self.assertFalse(data.get("success"))
        self.assertEqual(data.get("error"), "Unauthorized")

    # ─────────────────────────────────────────────────────────
    # 9. EXPIRED JWT
    # ─────────────────────────────────────────────────────────
    def test_09_expired_jwt(self):
        with app.app_context():
            # Generate token expired in the past
            expired_token = create_access_token(
                identity="1",
                expires_delta=timedelta(seconds=-10),
                additional_claims={"role": "admin"}
            )

        res = self.client.get("/api/auth/me", headers={
            "Authorization": f"Bearer {expired_token}"
        })
        self.assertEqual(res.status_code, 401)
        data = res.get_json()
        self.assertFalse(data.get("success"))
        self.assertEqual(data.get("error"), "Unauthorized")
        self.assertIn("expired", data.get("message", "").lower())

    # ─────────────────────────────────────────────────────────
    # 10. REFRESH TOKEN LIFECYCLE
    # ─────────────────────────────────────────────────────────
    def test_10_refresh_token(self):
        email = f"refresh_user_{int(time.time() * 1000)}@example.com"
        self.client.post("/api/auth/register", json={
            "name": "Refresh User",
            "email": email,
            "password": "Password123!"
        })
        login_res = self.client.post("/api/auth/login", json={
            "email": email,
            "password": "Password123!"
        })
        refresh_tok = login_res.get_json()["refresh_token"]

        # Call /api/auth/refresh with refresh token
        res = self.client.post("/api/auth/refresh", headers={
            "Authorization": f"Bearer {refresh_tok}"
        })
        self.assertEqual(res.status_code, 200)
        data = res.get_json()
        self.assertTrue(data.get("success"))
        new_access_token = data.get("access_token")
        self.assertIsNotNone(new_access_token)

        # Verify newly generated access token works on /api/auth/me
        me_res = self.client.get("/api/auth/me", headers={
            "Authorization": f"Bearer {new_access_token}"
        })
        self.assertEqual(me_res.status_code, 200)
        self.assertEqual(me_res.get_json()["user"]["email"], email)

    # ─────────────────────────────────────────────────────────
    # 11. LOGOUT & TOKEN REVOCATION
    # ─────────────────────────────────────────────────────────
    def test_11_logout_and_revoked_jwt(self):
        email = f"logout_user_{int(time.time() * 1000)}@example.com"
        self.client.post("/api/auth/register", json={
            "name": "Logout User",
            "email": email,
            "password": "Password123!"
        })
        login_res = self.client.post("/api/auth/login", json={
            "email": email,
            "password": "Password123!"
        })
        token = login_res.get_json()["access_token"]

        # Verify token works before logout
        before_res = self.client.get("/api/auth/me", headers={
            "Authorization": f"Bearer {token}"
        })
        self.assertEqual(before_res.status_code, 200)

        # Logout / revoke token
        logout_res = self.client.post("/api/auth/logout", headers={
            "Authorization": f"Bearer {token}"
        })
        self.assertEqual(logout_res.status_code, 200)
        self.assertTrue(logout_res.get_json().get("success"))

        # Verify token is now REJECTED as revoked (401 Unauthorized)
        after_res = self.client.get("/api/auth/me", headers={
            "Authorization": f"Bearer {token}"
        })
        self.assertEqual(after_res.status_code, 401)
        data = after_res.get_json()
        self.assertFalse(data.get("success"))
        self.assertEqual(data.get("error"), "Unauthorized")
        self.assertIn("revoked", data.get("message", "").lower())

    # ─────────────────────────────────────────────────────────
    # 12. CUSTOMER ROLE ACCESS
    # ─────────────────────────────────────────────────────────
    def test_12_customer_role_access(self):
        email = f"cust_role_{int(time.time() * 1000)}@example.com"
        self.client.post("/api/auth/register", json={
            "name": "Customer Role Tester",
            "email": email,
            "password": "Password123!"
        })
        login_res = self.client.post("/api/auth/login", json={
            "email": email,
            "password": "Password123!"
        })
        token = login_res.get_json()["access_token"]

        res = self.client.get("/api/auth/customer-only", headers={
            "Authorization": f"Bearer {token}"
        })
        self.assertEqual(res.status_code, 200)
        self.assertTrue(res.get_json().get("success"))

    # ─────────────────────────────────────────────────────────
    # 13. SUPPORT AGENT ROLE ACCESS
    # ─────────────────────────────────────────────────────────
    def test_13_support_agent_role_access(self):
        login_res = self.client.post("/api/auth/login", json={
            "email": "agent.smith@supportpilot.ai",
            "password": "AgentSecret123!"
        })
        self.assertEqual(login_res.status_code, 200)
        token = login_res.get_json()["access_token"]

        res = self.client.get("/api/auth/support-only", headers={
            "Authorization": f"Bearer {token}"
        })
        self.assertEqual(res.status_code, 200)
        self.assertTrue(res.get_json().get("success"))

    # ─────────────────────────────────────────────────────────
    # 14. ADMIN ROLE ACCESS
    # ─────────────────────────────────────────────────────────
    def test_14_admin_role_access(self):
        login_res = self.client.post("/api/auth/login", json={
            "email": "admin@supportpilot.ai",
            "password": "admin123"
        })
        self.assertEqual(login_res.status_code, 200)
        token = login_res.get_json()["access_token"]

        res = self.client.get("/api/auth/admin-only", headers={
            "Authorization": f"Bearer {token}"
        })
        self.assertEqual(res.status_code, 200)
        self.assertTrue(res.get_json().get("success"))

    # ─────────────────────────────────────────────────────────
    # 15. UNAUTHORIZED ROLE ACCESS (FORBIDDEN 403)
    # ─────────────────────────────────────────────────────────
    def test_15_unauthorized_role_access_forbidden_403(self):
        # 1. Customer attempting to access Admin endpoint -> 403
        email = f"unauth_cust_{int(time.time() * 1000)}@example.com"
        self.client.post("/api/auth/register", json={
            "name": "Regular Customer",
            "email": email,
            "password": "Password123!"
        })
        login_cust = self.client.post("/api/auth/login", json={
            "email": email,
            "password": "Password123!"
        })
        cust_token = login_cust.get_json()["access_token"]

        res_cust_admin = self.client.get("/api/auth/admin-only", headers={
            "Authorization": f"Bearer {cust_token}"
        })
        self.assertEqual(res_cust_admin.status_code, 403)
        self.assertFalse(res_cust_admin.get_json().get("success"))
        self.assertEqual(res_cust_admin.get_json().get("error"), "Insufficient permissions")

        # 2. Customer attempting to access Support Agent endpoint -> 403
        res_cust_supp = self.client.get("/api/auth/support-only", headers={
            "Authorization": f"Bearer {cust_token}"
        })
        self.assertEqual(res_cust_supp.status_code, 403)
        self.assertFalse(res_cust_supp.get_json().get("success"))
        self.assertEqual(res_cust_supp.get_json().get("error"), "Insufficient permissions")

        # 3. Support Agent attempting to access Admin endpoint -> 403
        login_agent = self.client.post("/api/auth/login", json={
            "email": "agent.smith@supportpilot.ai",
            "password": "AgentSecret123!"
        })
        agent_token = login_agent.get_json()["access_token"]

        res_agent_admin = self.client.get("/api/auth/admin-only", headers={
            "Authorization": f"Bearer {agent_token}"
        })
        self.assertEqual(res_agent_admin.status_code, 403)
        self.assertFalse(res_agent_admin.get_json().get("success"))
        self.assertEqual(res_agent_admin.get_json().get("error"), "Insufficient permissions")


if __name__ == "__main__":
    unittest.main(verbosity=2)
