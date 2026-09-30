"""
SupportPilot — Milestone 3 Automated Test Suite
================================================
Comprehensive test suite verifying:
1. DiagnosisAgent classification & confidence
2. RetrievalAgent TF-IDF & similarity scoring
3. ResolutionAgent SOP steps generation
4. ValidationAgent weighted confidence formula & decision logic
5. EscalationAgent escalation evaluation
6. SupportPilot Orchestrator end-to-end execution
7. JiraService issue creation & fallback
8. EmailService notification dispatch & fallback
9. Flask API Endpoints: /health, /dashboard, and /api/ticket (Auto-Resolve & Escalate)
"""

import unittest
import json
import os
import sys

# Ensure project root is in sys.path
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from agents import (
    DiagnosisAgent,
    RetrievalAgent,
    ResolutionAgent,
    ValidationAgent,
    EscalationAgent,
    SupportPilot
)
from jira_service import JiraService
from email_service import EmailService
from app import app


class TestMilestone3MultiAgent(unittest.TestCase):
    """Test suite for Milestone 3 Multi-Agent Framework and Enterprise Integrations."""

    def setUp(self):
        self.app = app
        self.app.config["TESTING"] = True
        self.client = self.app.test_client()

        self.diagnosis_agent = DiagnosisAgent()
        self.retrieval_agent = RetrievalAgent()
        self.resolution_agent = ResolutionAgent()
        self.validation_agent = ValidationAgent()
        self.escalation_agent = EscalationAgent()
        self.orchestrator = SupportPilot()
        self.jira = JiraService()
        self.email = EmailService()

    # 1. DIAGNOSIS AGENT TESTS
    def test_01_diagnosis_vpn(self):
        result = self.diagnosis_agent.analyze("My VPN is not connecting to the company network.")
        self.assertEqual(result["category"], "Network / VPN")
        self.assertEqual(result["confidence"], 0.80)
        self.assertIn("Network / VPN", result["diagnosis"])

    def test_02_diagnosis_password(self):
        result = self.diagnosis_agent.analyze("I forgot my password and cannot complete login.")
        self.assertEqual(result["category"], "Authentication")
        self.assertEqual(result["confidence"], 0.80)

    def test_03_diagnosis_email(self):
        result = self.diagnosis_agent.analyze("My Outlook email mailbox is not loading.")
        self.assertEqual(result["category"], "Email")
        self.assertEqual(result["confidence"], 0.80)

    def test_04_diagnosis_printer(self):
        result = self.diagnosis_agent.analyze("The office printer is not printing documents.")
        self.assertEqual(result["category"], "Printer")
        self.assertEqual(result["confidence"], 0.80)

    def test_05_diagnosis_performance(self):
        result = self.diagnosis_agent.analyze("My computer is running very slow with high memory and cpu usage.")
        self.assertEqual(result["category"], "Performance")
        self.assertEqual(result["confidence"], 0.80)

    def test_06_diagnosis_general(self):
        result = self.diagnosis_agent.analyze("Something unexpected occurred.")
        self.assertEqual(result["category"], "General IT Issue")
        self.assertEqual(result["confidence"], 0.80)

    # 2. RETRIEVAL AGENT TESTS
    def test_07_retrieval_vpn(self):
        result = self.retrieval_agent.search("VPN connection failure")
        self.assertIn("article", result)
        self.assertIn("similarity", result)
        self.assertEqual(result["article"]["id"], 1)
        self.assertGreater(result["similarity"], 0.3)

    def test_08_retrieval_password(self):
        result = self.retrieval_agent.search("reset password company portal")
        self.assertEqual(result["article"]["id"], 2)
        self.assertGreater(result["similarity"], 0.3)

    # 3. RESOLUTION AGENT TESTS
    def test_09_resolution_steps(self):
        diag = {"category": "Network / VPN", "diagnosis": "Ticket classified as Network / VPN", "confidence": 0.80}
        art = {"id": 1, "title": "VPN Troubleshooting", "content": "Sample content"}
        res = self.resolution_agent.generate(diag, art)
        self.assertIn("response", res)
        self.assertIn("steps", res)
        self.assertGreaterEqual(len(res["steps"]), 5)
        self.assertIn("VPN", res["response"])

    # 4. VALIDATION AGENT & FORMULA TESTS
    def test_10_validation_calculation_and_decision(self):
        # Sample numbers matching Slide 28 and Slide 70:
        # diag = 0.80, retrieval = 0.82, steps = 6
        # confidence = 0.80 * 0.40 + 0.82 * 0.40 + 1.0 * 0.20 = 0.32 + 0.328 + 0.20 = 0.848 -> 84.8%
        res = self.validation_agent.validate(
            diagnosis_confidence=0.80,
            retrieval_similarity=0.82,
            number_of_steps=6
        )
        self.assertEqual(res["confidence"], 84.8)
        self.assertEqual(res["status"], "AUTO_RESOLVE")

    def test_11_validation_escalate_decision(self):
        # Low similarity test: diag = 0.80, retrieval = 0.10, steps = 1
        # confidence = 0.80 * 0.40 + 0.10 * 0.40 + (1/6) * 0.20 = 0.32 + 0.04 + 0.033 = 0.393 -> 39.3%
        res = self.validation_agent.validate(
            diagnosis_confidence=0.80,
            retrieval_similarity=0.10,
            number_of_steps=1
        )
        self.assertLess(res["confidence"], 70.0)
        self.assertEqual(res["status"], "ESCALATE")

    # 5. ESCALATION AGENT TESTS
    def test_12_escalation_agent(self):
        self.assertTrue(self.escalation_agent.should_escalate({"status": "ESCALATE"}))
        self.assertFalse(self.escalation_agent.should_escalate({"status": "AUTO_RESOLVE"}))

    # 6. MULTI-AGENT ORCHESTRATOR TESTS
    def test_13_orchestrator_process_ticket(self):
        out = self.orchestrator.process_ticket("My VPN is not connecting to the company network.")
        self.assertIn("diagnosis", out)
        self.assertIn("retrieval", out)
        self.assertIn("resolution", out)
        self.assertIn("validation", out)
        self.assertIn("escalation", out)
        self.assertEqual(out["diagnosis"]["category"], "Network / VPN")
        self.assertGreaterEqual(out["validation"]["confidence"], 70)
        self.assertEqual(out["validation"]["status"], "AUTO_RESOLVE")
        self.assertFalse(out["escalation"])

    # 7. JIRA & EMAIL INTEGRATION TESTS
    def test_14_jira_service_ticket_creation(self):
        res = self.jira.create_ticket(
            summary="VPN connection problem",
            description="Ticket description and AI diagnostic data",
            priority="High",
            simulate_fallback=True
        )
        self.assertTrue(res["success"])
        self.assertIn("ticket_id", res)
        self.assertEqual(res["status"], "In Progress")
        self.assertEqual(res["assignee"], "Network Team")

    def test_15_email_service_dispatch(self):
        res = self.email.send_email(
            recipient="testuser@company.com",
            subject="Support Ticket Resolution",
            body="Resolution steps text",
            simulate_fallback=True
        )
        self.assertTrue(res["success"])
        self.assertEqual(res["recipient"], "testuser@company.com")

    # 8. FLASK API ENDPOINTS
    def test_16_health_endpoint(self):
        response = self.client.get("/health")
        self.assertEqual(response.status_code, 200)
        data = response.get_json()
        self.assertEqual(data["status"], "running")
        self.assertEqual(data["service"], "SupportPilot AI")

    def test_17_dashboard_page(self):
        response = self.client.get("/dashboard")
        self.assertEqual(response.status_code, 200)
        text = response.get_data(as_text=True)
        self.assertIn("SupportPilot", text)
        self.assertIn("Dashboard", text)
        self.assertIn("Automatic Escalation", text)
        self.assertIn("Support Analytics", text)

    def test_18_api_ticket_auto_resolve(self):
        payload = {
            "ticket": "My VPN is not connecting to the company network.",
            "email": "user@example.com"
        }
        response = self.client.post("/api/ticket", json=payload)
        self.assertEqual(response.status_code, 200)
        data = response.get_json()
        self.assertTrue(data["success"])
        self.assertEqual(data["status"], "AUTO_RESOLVE")
        self.assertGreaterEqual(data["confidence"], 70.0)
        self.assertIn("email", data)
        self.assertTrue(data["email"]["success"])

    def test_19_api_ticket_escalate(self):
        # A ticket with obscure / ambiguous text that yields low similarity
        payload = {
            "ticket": "random obscure xyz nonmatching artifact with zero context",
            "email": "user@example.com"
        }
        response = self.client.post("/api/ticket", json=payload)
        self.assertEqual(response.status_code, 200)
        data = response.get_json()
        self.assertTrue(data["success"])
        self.assertEqual(data["status"], "ESCALATE")
        self.assertLess(data["confidence"], 70.0)
        self.assertIn("jira", data)
        self.assertTrue(data["jira"]["success"])
        self.assertIn("ticket_id", data["jira"])

    def test_20_api_ticket_missing_description(self):
        response = self.client.post("/api/ticket", json={"ticket": "", "email": "user@example.com"})
        self.assertEqual(response.status_code, 400)
        data = response.get_json()
        self.assertFalse(data["success"])
        self.assertEqual(data["message"], "Ticket description required")


if __name__ == "__main__":
    unittest.main(verbosity=2)
