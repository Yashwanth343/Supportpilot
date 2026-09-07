"""
SupportPilot — RAG Package
===========================
Exports RAGPipeline, KnowledgeRetriever, analyze_ticket, build_context, and generate_resolution.
"""

from rag.pipeline import RAGPipeline
from rag.retriever import KnowledgeRetriever
from rag.analyzer import analyze_ticket
from rag.generator import build_context, create_prompt, generate_resolution

__all__ = [
    "RAGPipeline",
    "KnowledgeRetriever",
    "analyze_ticket",
    "build_context",
    "create_prompt",
    "generate_resolution"
]
