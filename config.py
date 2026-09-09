"""
SupportPilot — Milestone 2 Configuration
=========================================
Settings for RAG pipeline, knowledge retrieval, authentication, and database.
"""

import os
import sys

os.environ["KMP_DUPLICATE_LIB_OK"] = "TRUE"
if hasattr(sys.stdout, "reconfigure") and sys.stdout.encoding != "utf-8":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# Data & Knowledge Base
DATA_DIR = os.path.join(BASE_DIR, "data")
KB_DATA_PATH = os.path.join(DATA_DIR, "knowledge_base.json")

# RAG & Retrieval Thresholds (per Milestone 2 specification)
MIN_RELEVANCE = 0.30       # Minimum cosine similarity threshold (Slide 49)
TOP_K_DOCUMENTS = 3        # Default number of documents to retrieve (Slide 18, 34)
EMBEDDING_MODEL_NAME = "all-MiniLM-L6-v2"
EMBEDDING_MODEL = EMBEDDING_MODEL_NAME

# Authentication, Session & JWT Settings (PDF Step 4)
SECRET_KEY = os.environ.get("SECRET_KEY", "supportpilot-milestone2-secret-token-key-2026")
JWT_SECRET_KEY = os.environ.get("JWT_SECRET_KEY", "supportpilot-jwt-super-secret-key-2026-auth")
from datetime import timedelta
JWT_ACCESS_TOKEN_EXPIRES = timedelta(hours=24)
JWT_TOKEN_LOCATION = ["headers"]
DEFAULT_USERNAME = "admin@supportpilot.ai"
DEFAULT_PASSWORD = "admin123"

# Database
DB_PATH = os.path.join(BASE_DIR, "tickets.db")
