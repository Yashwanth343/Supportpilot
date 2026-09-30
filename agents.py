"""
SupportPilot — Milestone 3: Multi-Agent Resolution Framework
=============================================================
Coordinates specialized independent AI agents for:
1. Diagnosis (DiagnosisAgent)
2. Knowledge Retrieval (RetrievalAgent)
3. Step-by-Step Resolution (ResolutionAgent)
4. Confidence Validation & Scoring (ValidationAgent)
5. Decision & Escalation (EscalationAgent)
Coordinated by the Multi-Agent Orchestrator (SupportPilot).
Matches Milestone 3 Presentation specification (Slides 11–28, 70–75).
"""

import os
import json
import re
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

# =========================================================
# KNOWLEDGE BASE (Milestone 3 PDF Pages 10-11)
# =========================================================
KB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "knowledge_base", "knowledge.json")
if os.path.exists(KB_PATH):
    with open(KB_PATH, "r", encoding="utf-8") as file:
        KNOWLEDGE_BASE = json.load(file)
else:
    KNOWLEDGE_BASE = []


# =========================================================
# 1. DIAGNOSIS AGENT
# =========================================================
class DiagnosisAgent:
    """Analyzes ticket content and classifies category with confidence."""

    def analyze(self, ticket: str):
        text = str(ticket).lower()

        if any(word in text for word in ["vpn", "network", "internet", "connection", "wifi", "gateway", "dns", "router"]):
            category = "Network / VPN"
        elif any(word in text for word in ["password", "login", "authentication", "lock", "locked", "credential", "sso", "2fa", "mfa"]):
            category = "Authentication"
        elif any(word in text for word in ["email", "outlook", "mailbox", "smtp", "imap", "exchange", "inbox"]):
            category = "Email"
        elif any(word in text for word in ["printer", "printing", "print", "spooler", "paper", "toner"]):
            category = "Printer"
        elif any(word in text for word in ["slow", "performance", "cpu", "memory", "ram", "freeze", "lag", "hang"]):
            category = "Performance"
        elif any(word in text for word in ["hardware", "display", "monitor", "screen", "keyboard", "mouse", "laptop", "battery"]):
            category = "Hardware"
        elif any(word in text for word in ["software", "install", "installation", "crash", "crashes", "license", "application", "app"]):
            category = "Software"
        elif any(word in text for word in ["security", "breach", "hack", "compromised", "unauthorized", "cyberattack"]):
            category = "Security"
        elif any(word in text for word in ["payment", "charge", "billing", "refund", "deducted", "invoice", "transaction"]):
            category = "Billing / Payment"
        else:
            category = "General IT Issue"

        return {
            "category": category,
            "diagnosis": f"Ticket classified as {category}",
            "confidence": 0.80
        }


# =========================================================
# 2. RETRIEVAL AGENT
# =========================================================
class RetrievalAgent:
    """Searches knowledge base using TF-IDF and Cosine Similarity."""

    def __init__(self, knowledge_base=None):
        self.kb = knowledge_base if knowledge_base is not None else KNOWLEDGE_BASE
        self.documents = [
            item["title"] + " " + item["content"]
            for item in self.kb
        ]
        self.vectorizer = TfidfVectorizer(
            stop_words="english"
        )
        if self.documents:
            self.matrix = self.vectorizer.fit_transform(self.documents)
        else:
            self.matrix = None

    def search(self, query: str):
        if not self.documents or self.matrix is None:
            return {
                "article": {"id": 0, "title": "No Knowledge Available", "content": "Knowledge base empty."},
                "similarity": 0.0
            }

        query_vector = self.vectorizer.transform([query])
        scores = cosine_similarity(query_vector, self.matrix)[0]
        best_index = int(scores.argmax())
        return {
            "article": self.kb[best_index],
            "similarity": float(scores[best_index])
        }


# =========================================================
# 3. RESOLUTION AGENT
# =========================================================
class ResolutionAgent:
    """Generates structured, step-by-step resolution workflows and user responses."""

    def generate(self, diagnosis: dict, article: dict):
        category = diagnosis.get("category", "General IT Issue")

        if category == "Network / VPN":
            steps = [
                "Check internet connectivity.",
                "Restart the VPN client.",
                "Verify username and password.",
                "Clear the VPN cache.",
                "Restart the computer.",
                "Check firewall and network configuration."
            ]
        elif category == "Authentication":
            steps = [
                "Open the company password portal.",
                "Select 'Forgot Password'.",
                "Verify employee identity.",
                "Create a new password.",
                "Confirm the new password.",
                "Login again."
            ]
        elif category == "Email":
            steps = [
                "Check internet connectivity.",
                "Verify mailbox storage.",
                "Restart Outlook.",
                "Remove and re-add the email account.",
                "Verify email server settings.",
                "Perform test message delivery."
            ]
        elif category == "Printer":
            steps = [
                "Check printer power and network connection.",
                "Verify printer status.",
                "Clear the print queue.",
                "Restart the print spooler.",
                "Reinstall the printer driver if required.",
                "Print test page to verify spooler."
            ]
        elif category == "Performance":
            steps = [
                "Restart the computer.",
                "Check CPU and memory usage.",
                "Close unnecessary applications.",
                "Remove temporary files.",
                "Check available disk space.",
                "Run antivirus scanning."
            ]
        elif category == "Hardware":
            steps = [
                "Check physical cable connections and reseat cables.",
                "Verify device power and external power adapter.",
                "Test peripheral on an alternate certified USB / video port.",
                "Run system diagnostic tests from manufacturer UEFI / BIOS.",
                "Check Device Manager for missing hardware drivers.",
                "Submit hardware replacement request to IT Depot if defective."
            ]
        elif category == "Software":
            steps = [
                "Verify current operating system compatibility and minimum requirements.",
                "Clear application cache and temporary installation files.",
                "Ensure active local administrative permissions during deployment.",
                "Run software repair wizard via corporate software portal.",
                "Confirm valid enterprise license key assignment.",
                "Reinstall application from official Company Portal."
            ]
        elif category == "Security":
            steps = [
                "Immediately isolate workstation from corporate network.",
                "Revoke active user sessions and reset SSO credentials.",
                "Run comprehensive endpoint anti-malware scan.",
                "Review system authorization and sign-in audit logs.",
                "Apply security policy enforcement patches.",
                "Report incident to Security Operations Center (SOC)."
            ]
        elif category == "Billing / Payment":
            steps = [
                "Verify invoice number and billing transaction reference.",
                "Check payment gateway authorization status.",
                "Validate active subscription tier and billing cycle.",
                "Cross-reference bank statement with accounting ledger.",
                "Issue invoice adjustment or process refund authorization.",
                "Notify account holder with transaction confirmation receipt."
            ]
        else:
            # Convert knowledge article into basic steps
            raw_content = article.get("content", "")
            sentences = re.split(r"\. ", raw_content)
            steps = [
                sentence.strip().rstrip(".") + "."
                for sentence in sentences
                if sentence.strip()
            ]
            if not steps or len(steps) < 3:
                steps = [
                    "Verify user permissions and local environment settings.",
                    "Review standard operating procedure in the Knowledge Base.",
                    "Clear application caches and reboot workstation.",
                    "Verify corporate network gateway access.",
                    "Check system audit and event logs for error codes.",
                    "Escalate to Tier 2 specialist if issue persists."
                ]

        response = (
            f"We identified the issue as {category}. "
            "Please follow these troubleshooting steps:"
        )

        return {
            "response": response,
            "steps": steps
        }


# =========================================================
# 4. VALIDATION AGENT
# =========================================================
class ValidationAgent:
    """Validates resolution completeness and calculates weighted confidence score."""

    def validate(self, diagnosis_confidence: float, retrieval_similarity: float, number_of_steps: int):
        # Weighted confidence calculation (Slides 18, 28, 70)
        confidence = (
            diagnosis_confidence * 0.40
            + retrieval_similarity * 0.40
            + min(number_of_steps / 6, 1) * 0.20
        )
        confidence = round(confidence * 100, 2)

        if confidence >= 70:
            status = "AUTO_RESOLVE"
        else:
            status = "ESCALATE"

        return {
            "confidence": confidence,
            "status": status
        }


# =========================================================
# 5. ESCALATION AGENT
# =========================================================
class EscalationAgent:
    """Evaluates whether ticket must be escalated to Jira and IT engineering."""

    def should_escalate(self, validation: dict):
        return validation.get("status") == "ESCALATE"


# =========================================================
# MULTI-AGENT ORCHESTRATOR
# =========================================================
class SupportPilot:
    """Multi-Agent Orchestrator coordinating the resolution workflow."""

    def __init__(self):
        self.diagnosis_agent = DiagnosisAgent()
        self.retrieval_agent = RetrievalAgent()
        self.resolution_agent = ResolutionAgent()
        self.validation_agent = ValidationAgent()
        self.escalation_agent = EscalationAgent()

    def process_ticket(self, ticket: str):
        # STEP 1: DIAGNOSIS
        diagnosis = self.diagnosis_agent.analyze(ticket)

        # STEP 2: KNOWLEDGE RETRIEVAL
        retrieval = self.retrieval_agent.search(ticket)

        # STEP 3: RESOLUTION GENERATION
        resolution = self.resolution_agent.generate(
            diagnosis,
            retrieval["article"]
        )

        # STEP 4: VALIDATION
        validation = self.validation_agent.validate(
            diagnosis["confidence"],
            retrieval["similarity"],
            len(resolution["steps"])
        )

        # STEP 5: ESCALATION
        escalation = self.escalation_agent.should_escalate(
            validation
        )

        return {
            "diagnosis": diagnosis,
            "retrieval": retrieval,
            "resolution": resolution,
            "validation": validation,
            "escalation": escalation
        }
