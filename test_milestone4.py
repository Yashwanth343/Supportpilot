"""
SupportPilot — Milestone 4 Automated Test Suite
================================================
Comprehensive test suite verifying:
1. Automatic Escalation Rules (Slides 10, 18, 35)
2. Milestone 4 9 Core Dashboard KPI Metrics (Slides 8, 9, 19, 20)
3. Human Intervention Monitor & Warnings (Slides 27–29, 32–33)
4. Distribution Chart Data (Slides 24–27)
5. Flask API Endpoints:
   - GET /api/milestone4/metrics
   - GET /api/milestone4/escalated
   - POST /api/milestone4/evaluate
6. Email Bounce Protection & Dummy Domain Filtering
"""

import unittest
import json
import os
import sys

# Ensure project root is in sys.path
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

import milestone4_engine as m4
from email_service import EmailService, is_dummy_recipient
from app import app


class TestMilestone4DashboardAndOptimization(unittest.TestCase):
    """Test suite for Milestone 4 (Weeks 7–8): Dashboard & Optimization."""

    def setUp(self):
        self.app = app
        self.app.config["TESTING"] = True
        self.client = self.app.test_client()
        self.email_service = EmailService()

    # 1. AUTOMATIC ESCALATION RULES (Slides 10, 18, 35)
    def test_01_escalation_rule_critical_priority(self):
        """Rule 1: IF priority = 'Critical' -> Escalate"""
        ticket = {
            "priority": "Critical",
            "ai_confidence": 0.95,
            "resolution_success": True,
            "customer_requested_human": False
        }
        self.assertEqual(m4.check_escalation(ticket), "Escalate")

    def test_02_escalation_rule_low_confidence(self):
        """Rule 2: IF AI confidence < 0.70 -> Escalate"""
        ticket = {
            "priority": "Medium",
            "ai_confidence": 0.65,
            "resolution_success": True,
            "customer_requested_human": False
        }
        self.assertEqual(m4.check_escalation(ticket), "Escalate")

    def test_03_escalation_rule_resolution_failed(self):
        """Rule 3: IF resolution_success = False -> Escalate"""
        ticket = {
            "priority": "Low",
            "ai_confidence": 0.92,
            "resolution_success": False,
            "customer_requested_human": False
        }
        self.assertEqual(m4.check_escalation(ticket), "Escalate")

    def test_04_escalation_rule_customer_requested_human(self):
        """Rule 4: IF customer_requested_human = True -> Escalate"""
        ticket = {
            "priority": "Low",
            "ai_confidence": 0.95,
            "resolution_success": True,
            "customer_requested_human": True
        }
        self.assertEqual(m4.check_escalation(ticket), "Escalate")

    def test_05_escalation_rule_repeated_attempts(self):
        """Rule 5: IF repeated_attempts >= 3 -> Escalate"""
        ticket = {
            "priority": "Low",
            "ai_confidence": 0.95,
            "resolution_success": True,
            "customer_requested_human": False,
            "repeated_attempts": 3
        }
        self.assertEqual(m4.check_escalation(ticket), "Escalate")

    def test_06_ai_resolved_clean_ticket(self):
        """All checks pass -> AI Resolved"""
        ticket = {
            "priority": "High",
            "ai_confidence": 0.88,
            "resolution_success": True,
            "customer_requested_human": False,
            "repeated_attempts": 1
        }
        self.assertEqual(m4.check_escalation(ticket), "AI Resolved")

    # 2. CORE DASHBOARD METRICS (Slides 8, 9, 19, 20, 32)
    def test_07_benchmark_metrics_calculation(self):
        """Verify the 9 core dashboard metrics against presentation Slide 32 benchmark."""
        df = m4.get_dataframe(use_database=False)
        metrics = m4.calculate_metrics(df)

        self.assertEqual(metrics["total_tickets"], 10)
        self.assertEqual(metrics["ai_resolved"], 7)
        self.assertAlmostEqual(metrics["ai_resolution_rate"], 70.0, places=1)
        self.assertAlmostEqual(metrics["average_resolution_time"], 9.9, places=1)
        self.assertAlmostEqual(metrics["customer_satisfaction"], 3.9, places=1)
        self.assertAlmostEqual(metrics["classification_accuracy"], 90.0, places=1)
        self.assertAlmostEqual(metrics["resolution_success_rate"], 70.0, places=1)
        self.assertAlmostEqual(metrics["kb_coverage"], 70.0, places=1)
        self.assertEqual(metrics["system_uptime"], 99.7)
        self.assertGreater(metrics["average_ai_response_time"], 0.0)

    # 3. HUMAN INTERVENTION MONITOR (Slides 27–29, 33)
    def test_08_escalated_records_and_warnings(self):
        """Verify escalated tickets and warning alerts."""
        df = m4.get_dataframe(use_database=False)
        escalated = m4.get_escalated_records(df)

        self.assertEqual(len(escalated), 3)
        escalated_ids = [e["ticket_id"] for e in escalated]
        self.assertEqual(escalated_ids, ["T003", "T006", "T008"])

        for record in escalated:
            self.assertEqual(record["status"], "Escalate")
            self.assertIn("requires human support", record["warning"])
            self.assertIn(f"Ticket {record['ticket_id']}", record["warning"])

    # 4. CHART DATA FORMAT (Slides 24–27)
    def test_09_chart_data_structure(self):
        """Verify category, status, and priority chart series."""
        df = m4.get_dataframe(use_database=False)
        charts = m4.get_chart_data(df)

        self.assertIn("category", charts)
        self.assertIn("status", charts)
        self.assertIn("priority", charts)

        self.assertIn("VPN", charts["category"]["labels"])
        self.assertIn("AI Resolved", charts["status"]["labels"])
        self.assertIn("Escalate", charts["status"]["labels"])
        self.assertEqual(sum(charts["status"]["values"]), 10)

    # 5. REST API ENDPOINTS
    def test_10_api_metrics_endpoint(self):
        """GET /api/milestone4/metrics"""
        resp = self.client.get("/api/milestone4/metrics?source=benchmark")
        self.assertEqual(resp.status_code, 200)
        data = resp.get_json()
        self.assertTrue(data["success"])
        self.assertIn("metrics", data)
        self.assertEqual(data["metrics"]["total_tickets"], 10)
        self.assertIn("charts", data)
        self.assertEqual(data["escalated_count"], 3)

    def test_11_api_escalated_endpoint(self):
        """GET /api/milestone4/escalated"""
        resp = self.client.get("/api/milestone4/escalated?source=benchmark")
        self.assertEqual(resp.status_code, 200)
        data = resp.get_json()
        self.assertTrue(data["success"])
        self.assertEqual(data["count"], 3)
        self.assertEqual(len(data["tickets"]), 3)

    def test_12_api_evaluate_endpoint_escalate(self):
        """POST /api/milestone4/evaluate -> Escalate"""
        payload = {
            "priority": "Critical",
            "ai_confidence": 0.50,
            "resolution_success": False
        }
        resp = self.client.post("/api/milestone4/evaluate", json=payload)
        self.assertEqual(resp.status_code, 200)
        data = resp.get_json()
        self.assertTrue(data["success"])
        self.assertEqual(data["status"], "Escalate")
        self.assertTrue(data["escalated"])
        self.assertGreater(len(data["reasons"]), 0)

    def test_13_api_evaluate_endpoint_ai_resolved(self):
        """POST /api/milestone4/evaluate -> AI Resolved"""
        payload = {
            "priority": "Medium",
            "ai_confidence": 0.88,
            "resolution_success": True,
            "customer_requested_human": False,
            "repeated_attempts": 1
        }
        resp = self.client.post("/api/milestone4/evaluate", json=payload)
        self.assertEqual(resp.status_code, 200)
        data = resp.get_json()
        self.assertTrue(data["success"])
        self.assertEqual(data["status"], "AI Resolved")
        self.assertFalse(data["escalated"])

    # 6. EMAIL BOUNCE PROTECTION & DUMMY DOMAIN FILTERING
    def test_14_dummy_domain_detection(self):
        """Verify detection of dummy/synthetic email addresses to prevent Google Mailer-Daemon delay bounces."""
        self.assertTrue(is_dummy_recipient("testuser@company.com"))
        self.assertTrue(is_dummy_recipient("user@example.com"))
        self.assertTrue(is_dummy_recipient("dummy@test.com"))
        self.assertTrue(is_dummy_recipient("fake@placeholder.com"))
        self.assertTrue(is_dummy_recipient("invalid-email"))
        self.assertFalse(is_dummy_recipient("yashwanthaagunuri15@gmail.com"))
        self.assertFalse(is_dummy_recipient("supportpilot@gmail.com"))

    def test_15_send_email_simulates_dummy_domain(self):
        """Verify that sending to a dummy domain simulates safely without live SMTP network calls."""
        res = self.email_service.send_email(
            recipient="testuser@company.com",
            subject="Test Notification",
            body="Test body"
        )
        self.assertTrue(res["success"])
        self.assertTrue(res.get("simulated", False))
        self.assertEqual(res["recipient"], "testuser@company.com")


if __name__ == "__main__":
    unittest.main()
