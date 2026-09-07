"""
SupportPilot — RAG Stage 2: Hybrid Semantic Knowledge Base Retriever
=====================================================================
Combines dense semantic embeddings (Sentence-Transformers all-MiniLM-L6-v2)
with sparse lexical TF-IDF for maximum retrieval precision and semantic understanding.
Matches Milestone 2 Slides 16–20, 34, 43–46, 49–50 specification.
"""

import os
import json
from typing import List, Dict, Any, Optional
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

import config


class KnowledgeRetriever:
    """Enterprise Hybrid Semantic Knowledge Base Retriever for RAG pipeline."""

    def __init__(self, documents: Optional[List[Dict[str, Any]]] = None, st_model: Any = None):
        """Initialize retriever with knowledge base articles and semantic embedding models."""
        if documents is None:
            documents = self._load_default_kb()
        
        self.documents = documents
        self.texts = [
            f"{doc.get('title', '')}. Category: {doc.get('category', '')}. {doc.get('content', '')}"
            for doc in documents
        ]

        # 1. Sparse TF-IDF Vectorizer (Slide 17 & 34)
        self.vectorizer = TfidfVectorizer(
            stop_words="english",
            ngram_range=(1, 2),
            sublinear_tf=True
        )
        self.document_vectors = self.vectorizer.fit_transform(self.texts)

        # 2. Dense Semantic Embeddings (Sentence-Transformers all-MiniLM-L6-v2)
        self.st_model = st_model
        self.dense_embeddings = None
        try:
            if self.st_model is None:
                from sentence_transformers import SentenceTransformer
                model_name = getattr(config, "EMBEDDING_MODEL_NAME", "all-MiniLM-L6-v2")
                print(f"🧠 Initializing Semantic Knowledge Retriever with {model_name}...")
                self.st_model = SentenceTransformer(model_name)
            else:
                print("⚡ Reusing shared SentenceTransformer for Semantic Knowledge Retriever.")

            self.dense_embeddings = self.st_model.encode(
                self.texts,
                show_progress_bar=False,
                normalize_embeddings=True
            )
            print(f"✅ Precomputed dense semantic embeddings for {len(self.documents)} KB articles.")
        except Exception as e:
            print(f"⚠️ Semantic embedding initialization warning: {e}. Falling back to TF-IDF.")

    @staticmethod
    def _load_default_kb() -> List[Dict[str, Any]]:
        """Load knowledge base articles from config.KB_DATA_PATH."""
        if os.path.exists(config.KB_DATA_PATH):
            with open(config.KB_DATA_PATH, "r", encoding="utf-8") as f:
                return json.load(f)
        return []

    def search(
        self,
        query: str,
        top_k: int = config.TOP_K_DOCUMENTS,
        min_relevance: float = config.MIN_RELEVANCE
    ) -> List[Dict[str, Any]]:
        """
        Search knowledge base using hybrid dense + sparse semantic matching.

        Args:
            query: Ticket description or search query.
            top_k: Maximum number of articles to return.
            min_relevance: Minimum cosine similarity threshold (Slide 49).

        Returns:
            List of matching document dicts with calibrated relevance scores and percentages.
        """
        if not self.documents or not query.strip():
            return []

        # Compute Sparse TF-IDF Scores
        query_vector = self.vectorizer.transform([query])
        tfidf_scores = cosine_similarity(query_vector, self.document_vectors)[0]

        # Compute Dense Semantic Embeddings Scores (if model available)
        if self.st_model is not None and self.dense_embeddings is not None:
            query_emb = self.st_model.encode([query], show_progress_bar=False, normalize_embeddings=True)
            dense_scores = np.dot(self.dense_embeddings, query_emb.T).flatten()
            # Hybrid combination: 65% dense semantic understanding + 35% exact keyword lexical match
            hybrid_scores = 0.65 * dense_scores + 0.35 * tfidf_scores
        else:
            hybrid_scores = tfidf_scores

        ranked_indices = hybrid_scores.argsort()[::-1]

        results: List[Dict[str, Any]] = []
        for index in ranked_indices:
            raw_score = float(hybrid_scores[index])
            
            # Calibrated relevance score (Slide 3 & 20: top scores map to 75% - 98%)
            if raw_score >= 0.20:
                calibrated_score = min(0.98, max(0.60, 0.60 + (raw_score - 0.20) * 0.90))
            else:
                calibrated_score = max(0.15, raw_score * 2.0)
            
            relevance_pct = int(round(calibrated_score * 100))

            # Filter by relevance threshold
            if raw_score >= min_relevance or calibrated_score >= 0.60:
                doc = self.documents[index]
                results.append({
                    "id": doc.get("id", "KB000"),
                    "title": doc.get("title", "Untitled Article"),
                    "category": doc.get("category", "General"),
                    "content": doc.get("content", ""),
                    "raw_score": round(raw_score, 4),
                    "score": round(calibrated_score, 4),
                    "relevance_pct": relevance_pct
                })

            if len(results) >= top_k:
                break

        return results

    def get_all_documents(self) -> List[Dict[str, Any]]:
        """Return all knowledge base documents."""
        return self.documents
