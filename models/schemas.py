"""
SupportPilot — Data Models & Schemas
=====================================
Structured data definitions for RAG pipeline, knowledge retrieval, and tickets.
"""

from dataclasses import dataclass, field, asdict
from typing import List, Dict, Optional, Any


@dataclass
class KBArticle:
    id: str
    title: str
    category: str
    content: str

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class TicketInput:
    title: str
    description: str
    id: Optional[str] = None
    category: Optional[str] = None
    priority: Optional[str] = "Medium"
    employee_name: Optional[str] = "Employee"
    department: Optional[str] = "General"

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class AnalysisResult:
    ticket_id: str
    category: Optional[str]
    priority: Optional[str]
    keywords: List[str]
    query: str

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class RetrievalResult:
    id: str
    title: str
    category: str
    content: str
    score: float
    relevance_pct: int = 0

    def to_dict(self) -> Dict[str, Any]:
        d = asdict(self)
        d["relevance_pct"] = int(round(self.score * 100))
        return d


@dataclass
class RAGResponse:
    ticket: Dict[str, Any]
    analysis: Dict[str, Any]
    retrieved_documents: List[Dict[str, Any]]
    context: str
    resolution: str
    workflow: Dict[str, str]
    metrics: Dict[str, Any]
    status: str = "SUCCESS"

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class SystemMetrics:
    retrieval_accuracy: float = 0.92  # Target 92% (Slide 55-57)
    resolution_rate: float = 0.78     # Target 78% (Slide 55, 58)
    average_response_time: float = 3.2 # Target 3.2s (Slide 55, 59)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)
