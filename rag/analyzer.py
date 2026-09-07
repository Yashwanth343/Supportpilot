"""
SupportPilot — RAG Stage 1: Ticket Analysis
=============================================
Analyzes incoming ticket, extracts domain keywords, and formulates the search query.
Matches Milestone 2 Slides 11–15 & 33 specification.
"""

from typing import Dict, Any, List

POSSIBLE_KEYWORDS = [
    "vpn", "network", "firewall", "authentication", "timeout", "connection",
    "dns", "password", "reset", "login", "software", "install", "license",
    "hardware", "monitor", "display", "docking", "cable",
    "payment", "charged", "refund", "billing", "duplicate",
    "order", "delivery", "tracking", "cancel", "shipment",
    "crash", "slow", "error", "latency", "freeze", "account", "locked"
]


def analyze_ticket(ticket: Dict[str, Any]) -> Dict[str, Any]:
    """
    Analyze ticket text and extract domain keywords and search query.

    Args:
        ticket: Dict containing 'id', 'title', 'description', 'category', 'priority'

    Returns:
        Dict with 'ticket_id', 'category', 'priority', 'keywords', and 'query'
    """
    title = str(ticket.get("title", "") or "").strip()
    description = str(ticket.get("description", "") or ticket.get("customer_message", "") or "").strip()
    full_text = f"{title} {description}".strip().lower()

    # Extract matching keywords
    keywords: List[str] = []
    for keyword in POSSIBLE_KEYWORDS:
        if keyword in full_text and keyword not in keywords:
            keywords.append(keyword)

    # Build search query
    query = full_text if full_text else "support inquiry"

    return {
        "ticket_id": ticket.get("id") or ticket.get("ticket_id") or "T-2023-4521",
        "title": title or "Support Ticket",
        "description": description,
        "category": ticket.get("category"),
        "priority": ticket.get("priority", "Medium"),
        "keywords": keywords,
        "query": query
    }
