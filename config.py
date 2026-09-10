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

from datetime import timedelta
from dotenv import load_dotenv

# Load environment variables from .env
load_dotenv(os.path.join(BASE_DIR, ".env"))

# Authentication & Session
SECRET_KEY = os.environ.get("SECRET_KEY", "supportpilot-milestone2-secret-token-key-2026")
DEFAULT_USERNAME = "admin@supportpilot.ai"
DEFAULT_PASSWORD = "admin123"

# JWT Authentication & Authorization (Requirement 1 & 13)
def parse_time_delta(val: str, default: timedelta) -> timedelta:
    if not val:
        return default
    val = val.strip().lower()
    if val.endswith("m"):
        return timedelta(minutes=int(val[:-1]))
    elif val.endswith("h"):
        return timedelta(hours=int(val[:-1]))
    elif val.endswith("d"):
        return timedelta(days=int(val[:-1]))
    elif val.endswith("s"):
        return timedelta(seconds=int(val[:-1]))
    try:
        return timedelta(seconds=int(val))
    except ValueError:
        return default

JWT_SECRET_KEY = os.environ.get("JWT_SECRET_KEY", "").strip()
if not JWT_SECRET_KEY:
    # Fail-safe warning if environment variable is missing
    raise ValueError("CRITICAL SECURITY ERROR: JWT_SECRET_KEY environment variable is not set. Please define it in .env")

JWT_ACCESS_TOKEN_EXPIRES = parse_time_delta(os.environ.get("JWT_ACCESS_TOKEN_EXPIRES"), timedelta(minutes=15))
JWT_REFRESH_TOKEN_EXPIRES = parse_time_delta(os.environ.get("JWT_REFRESH_TOKEN_EXPIRES"), timedelta(days=7))
JWT_ALGORITHM = "HS256"

# Database
DB_PATH = os.path.join(BASE_DIR, "tickets.db")
