import os
import json
import datetime
import uuid
import math
from pathlib import Path
from typing import List, Dict, Optional

from jarvis.config import ROOT
from jarvis.logger import get_logger

logger = get_logger(__name__)

# File-based JSON fallback memory store
FALLBACK_MEM_PATH = ROOT / "memory_db" / "memory_fallback.json"
FALLBACK_MEM_PATH.parent.mkdir(parents=True, exist_ok=True)

_collection = None
_chroma_failed = False


def _get_chroma_collection():
    global _collection, _chroma_failed
    if _chroma_failed:
        return None
    if _collection is not None:
        return _collection
    
    try:
        import chromadb
        db_path = ROOT / "memory_db"
        client = chromadb.PersistentClient(path=str(db_path))
        _collection = client.get_or_create_collection(name="jarvis_memory")
        logger.info("ChromaDB memory initialized at %s", db_path)
        return _collection
    except Exception as e:
        logger.warning("ChromaDB initialization failed (will use JSON memory fallback): %s", e)
        _chroma_failed = True
        return None


def _load_fallback_memories() -> List[Dict]:
    if not FALLBACK_MEM_PATH.exists():
        return []
    try:
        with open(FALLBACK_MEM_PATH, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return []


def _save_fallback_memories(memories: List[Dict]) -> None:
    try:
        with open(FALLBACK_MEM_PATH, "w", encoding="utf-8") as f:
            json.dump(memories, f, indent=2, ensure_ascii=False)
    except Exception as e:
        logger.error("Failed to save fallback memory: %s", e)


def add_memory(user_input: str, ai_response: str) -> bool:
    """Saves a conversation turn or discovered fact into the semantic memory."""
    if not user_input or not ai_response:
        return False

    timestamp = datetime.datetime.now().isoformat()
    doc_id = str(uuid.uuid4())
    document = f"User: {user_input}\nJarvis: {ai_response}"

    # Try ChromaDB first
    collection = _get_chroma_collection()
    if collection is not None:
        try:
            collection.add(
                documents=[document],
                metadatas=[{"timestamp": timestamp, "type": "conversation"}],
                ids=[doc_id]
            )
            return True
        except Exception as e:
            logger.warning("ChromaDB add failed, falling back to JSON store: %s", e)

    # Fallback to local JSON store
    try:
        memories = _load_fallback_memories()
        memories.append({
            "id": doc_id,
            "timestamp": timestamp,
            "user": user_input,
            "response": ai_response,
            "text": document
        })
        # Keep last 500 records
        if len(memories) > 500:
            memories = memories[-500:]
        _save_fallback_memories(memories)
        return True
    except Exception as e:
        logger.error("Failed to save memory to JSON fallback: %s", e)
        return False


def query_memory(query: str, n_results: int = 3) -> str:
    """Searches past memory for relevant context using vector similarity or keyword matching."""
    if not query:
        return ""

    # 1. Try ChromaDB
    collection = _get_chroma_collection()
    if collection is not None:
        try:
            results = collection.query(
                query_texts=[query],
                n_results=min(n_results, 5)
            )
            documents = results.get("documents", [[]])[0]
            if documents:
                context = "\n---\n".join(documents)
                return f"\n[Relevant Past Context from Memory:]\n{context}\n[End of Memory Context]\n"
        except Exception as e:
            logger.warning("ChromaDB query failed: %s", e)

    # 2. Fallback search
    memories = _load_fallback_memories()
    if not memories:
        return ""

    # Simple word overlap scoring
    query_words = set(query.lower().split())
    scored = []
    for mem in memories:
        doc_words = set(mem.get("text", "").lower().split())
        overlap = len(query_words.intersection(doc_words))
        if overlap > 0:
            scored.append((overlap, mem.get("text", "")))

    scored.sort(key=lambda x: x[0], reverse=True)
    top_docs = [doc for _, doc in scored[:n_results]]

    if top_docs:
        context = "\n---\n".join(top_docs)
        return f"\n[Relevant Past Context from Memory:]\n{context}\n[End of Memory Context]\n"
    
    return ""
