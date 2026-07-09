"""
RAG Pipeline — College Admission Agent
Handles: document ingestion, ChromaDB storage, retrieval, watsonx.ai generation
"""

import os
import json
import logging
import traceback
from pathlib import Path
from datetime import datetime, timezone
from typing import Optional

from dotenv import load_dotenv
from langchain_community.document_loaders import (
    TextLoader, PyPDFLoader, UnstructuredWordDocumentLoader
)
from langchain.text_splitter import RecursiveCharacterTextSplitter
from langchain_community.embeddings import HuggingFaceEmbeddings
from langchain_chroma import Chroma
from ibm_watsonx_ai import Credentials
from ibm_watsonx_ai.foundation_models import ModelInference
from ibm_watsonx_ai.metanames import GenTextParamsMetaNames as GenParams

from agent_config import AGENT_INSTRUCTIONS as AI

load_dotenv()
logging.basicConfig(level=logging.INFO, format="%(levelname)s  %(message)s")
log = logging.getLogger(__name__)

# ─── Constants ────────────────────────────────────────────────────────────────
CHROMA_DIR   = os.getenv("CHROMA_PERSIST_DIR", "./chroma_db")
KB_DIR       = os.getenv("KNOWLEDGE_BASE_DIR", "./knowledge_base")
EMBED_MODEL  = os.getenv("EMBEDDING_MODEL", "all-MiniLM-L6-v2")
TOP_K        = int(os.getenv("TOP_K_RESULTS", AI["top_k"]))
USAGE_FILE   = os.getenv("USAGE_LOG_FILE", "./usage_log.json")
COLLECTION   = "admission_kb"

# ─── Embeddings (local — no API cost) ─────────────────────────────────────────
_embeddings: Optional[HuggingFaceEmbeddings] = None

def get_embeddings() -> HuggingFaceEmbeddings:
    global _embeddings
    if _embeddings is None:
        log.info("Loading embedding model: %s", EMBED_MODEL)
        _embeddings = HuggingFaceEmbeddings(
            model_name=EMBED_MODEL,
            model_kwargs={"device": "cpu"},
            encode_kwargs={"normalize_embeddings": True},
        )
    return _embeddings


# ─── ChromaDB vector store ─────────────────────────────────────────────────────
_vectorstore: Optional[Chroma] = None

def get_vectorstore() -> Chroma:
    global _vectorstore
    if _vectorstore is None:
        _vectorstore = Chroma(
            collection_name=COLLECTION,
            embedding_function=get_embeddings(),
            persist_directory=CHROMA_DIR,
        )
    return _vectorstore


# ─── Document ingestion ────────────────────────────────────────────────────────
def _load_file(path: Path):
    suffix = path.suffix.lower()
    if suffix == ".pdf":
        return PyPDFLoader(str(path)).load()
    if suffix in (".docx", ".doc"):
        return UnstructuredWordDocumentLoader(str(path)).load()
    return TextLoader(str(path), encoding="utf-8").load()


def ingest_knowledge_base(force: bool = False) -> dict:
    """
    Walk knowledge_base/ directory, chunk documents, and store in ChromaDB.
    Skip ingestion if collection already has documents (unless force=True).
    Returns: {"status": "ok", "docs_ingested": N}
    """
    vs = get_vectorstore()

    existing = vs._collection.count()
    if existing > 0 and not force:
        log.info("Vector store already has %d chunks — skipping ingestion.", existing)
        return {"status": "already_loaded", "chunks": existing}

    splitter = RecursiveCharacterTextSplitter(
        chunk_size=AI["chunk_size"],
        chunk_overlap=AI["chunk_overlap"],
        separators=["\n\n", "\n", ".", " "],
    )

    all_docs = []
    kb_path  = Path(KB_DIR)

    for category_dir in sorted(kb_path.iterdir()):
        if not category_dir.is_dir():
            continue
        for file_path in sorted(category_dir.rglob("*")):
            if file_path.suffix.lower() not in (".txt", ".pdf", ".docx", ".md"):
                continue
            try:
                raw_docs = _load_file(file_path)
                for doc in raw_docs:
                    doc.metadata.update({
                        "source": file_path.name,
                        "category": category_dir.name,
                        "full_path": str(file_path),
                    })
                chunks = splitter.split_documents(raw_docs)
                all_docs.extend(chunks)
                log.info("Loaded  %s  →  %d chunks", file_path.name, len(chunks))
            except Exception as exc:
                log.warning("Could not load %s: %s", file_path, exc)

    if not all_docs:
        log.warning("No documents found in knowledge base!")
        return {"status": "empty", "chunks": 0}

    if existing > 0 and force:
        vs._collection.delete(where={"category": {"$ne": "___never___"}})

    vs.add_documents(all_docs)
    log.info("Ingested %d chunks into ChromaDB.", len(all_docs))
    return {"status": "ok", "chunks": len(all_docs)}


# ─── Retrieval ─────────────────────────────────────────────────────────────────
def retrieve_context(query: str, top_k: int = TOP_K) -> list[dict]:
    """Return top-k relevant chunks with metadata."""
    vs = get_vectorstore()
    results = vs.similarity_search_with_relevance_scores(query, k=top_k)
    chunks = []
    for doc, score in results:
        if score >= AI["similarity_threshold"]:
            chunks.append({
                "content":  doc.page_content,
                "source":   doc.metadata.get("source", "unknown"),
                "category": doc.metadata.get("category", "general"),
                "score":    round(score, 3),
            })
    return chunks


# ─── IBM watsonx.ai client ─────────────────────────────────────────────────────
_wx_model: Optional[ModelInference] = None

def get_watsonx_model() -> ModelInference:
    global _wx_model
    if _wx_model is None:
        api_key    = os.getenv("IBM_API_KEY", "").strip()
        project_id = os.getenv("IBM_PROJECT_ID", "").strip()
        wx_url     = os.getenv("IBM_WATSONX_URL", "https://us-south.ml.cloud.ibm.com").strip()

        if not api_key:
            raise ValueError("IBM_API_KEY is not set in .env")
        if not project_id:
            raise ValueError("IBM_PROJECT_ID is not set in .env")

        creds = Credentials(api_key=api_key, url=wx_url)
        params = {
            GenParams.MAX_NEW_TOKENS:     AI["model_params"]["max_new_tokens"],
            GenParams.MIN_NEW_TOKENS:     AI["model_params"]["min_new_tokens"],
            GenParams.TEMPERATURE:        AI["model_params"]["temperature"],
            GenParams.TOP_P:              AI["model_params"]["top_p"],
            GenParams.REPETITION_PENALTY: AI["model_params"]["repetition_penalty"],
            GenParams.STOP_SEQUENCES:     AI["model_params"]["stop_sequences"],
        }
        # project_id belongs on ModelInference in ibm-watsonx-ai >= 1.x
        _wx_model = ModelInference(
            model_id=AI["model_id"],
            params=params,
            credentials=creds,
            project_id=project_id,
        )
        log.info("watsonx.ai model ready: %s  project: %s", AI["model_id"], project_id)
    return _wx_model


def _extract_answer(response) -> str:
    """
    ibm-watsonx-ai v1.x generate_text() can return:
      - a plain str  (when raw_response=False, older behaviour)
      - a dict like  {"results": [{"generated_text": "..."}]}
    Handle both gracefully.
    """
    if isinstance(response, str):
        return response.strip()
    if isinstance(response, dict):
        # Standard watsonx response envelope
        results = response.get("results") or []
        if results and isinstance(results[0], dict):
            return results[0].get("generated_text", "").strip()
        # Flat key fallback
        return str(response.get("generated_text") or response).strip()
    return str(response).strip()


# ─── Usage tracking (Lite plan guard) ─────────────────────────────────────────
def _load_usage() -> dict:
    if os.path.exists(USAGE_FILE):
        with open(USAGE_FILE) as f:
            return json.load(f)
    return {"month": datetime.now(timezone.utc).strftime("%Y-%m"), "tokens_used": 0, "queries": 0}


def _save_usage(data: dict):
    with open(USAGE_FILE, "w") as f:
        json.dump(data, f, indent=2)


def _track_usage(tokens: int) -> dict:
    usage = _load_usage()
    current_month = datetime.now(timezone.utc).strftime("%Y-%m")
    if usage.get("month") != current_month:
        usage = {"month": current_month, "tokens_used": 0, "queries": 0}
    usage["tokens_used"] += tokens
    usage["queries"]     += 1
    _save_usage(usage)
    budget   = AI["monthly_ru_budget"]
    used_pct = usage["tokens_used"] / max(budget, 1)
    warning  = used_pct >= AI["usage_warning_threshold"]
    return {**usage, "budget": budget, "used_pct": round(used_pct * 100, 1), "warning": warning}


# ─── Main RAG generate function ────────────────────────────────────────────────
def rag_generate(question: str) -> dict:
    """
    Full RAG pipeline:
      1. Retrieve relevant context chunks
      2. Build prompt using AGENT_INSTRUCTIONS
      3. Call watsonx.ai Granite model
      4. Return answer + sources + usage stats
    """
    chunks = retrieve_context(question)

    if not chunks:
        return {
            "answer": (
                "I don't have that specific information in my current knowledge base. "
                f"Please contact {AI['institution_name']} at {AI['admission_email']} "
                f"or call {AI['admission_phone']} for accurate details."
            ),
            "sources": [],
            "usage": None,
            "no_context": True,
        }

    context_text = "\n\n".join(
        f"[Source: {c['source']} | Category: {c['category']}]\n{c['content']}"
        for c in chunks
    )

    disclaimer = AI["disclaimer"].format(
        institution_website=AI["institution_website"],
        admission_email=AI["admission_email"],
    )

    prompt = AI["system_prompt"].format(
        institution_name=AI["institution_name"],
        institution_short=AI["institution_short"],
        admission_year=AI["admission_year"],
        tone=AI["tone"],
        language_instruction=AI["language_instruction"],
        admission_email=AI["admission_email"],
        admission_phone=AI["admission_phone"],
        disclaimer=disclaimer,
        context=context_text,
        question=question,
    )

    try:
        model  = get_watsonx_model()
        # Use chat API (generate_text is deprecated in ibm-watsonx-ai >= 1.5)
        response = model.chat(
            messages=[{"role": "user", "content": prompt}],
        )
        # Chat response envelope: choices[0].message.content
        if isinstance(response, dict):
            answer = (
                response.get("choices", [{}])[0]
                .get("message", {})
                .get("content", "")
                .strip()
            )
        else:
            answer = str(response).strip()

        if not answer:
            answer = "I received an empty response from the model. Please try again."
        # approximate token count: 1 token ≈ 4 chars
        token_est = len(prompt) // 4 + len(answer) // 4
        usage     = _track_usage(token_est)
    except Exception as exc:
        tb = traceback.format_exc()
        log.error("watsonx.ai error: %s\n%s", exc, tb)
        answer = (
            f"[DEBUG] watsonx.ai call failed — {type(exc).__name__}: {exc}\n\n"
            "Check your IBM_API_KEY and IBM_PROJECT_ID in the .env file, "
            "then restart the Flask server."
        )
        usage = None

    sources = [
        {"source": c["source"], "category": c["category"], "score": c["score"]}
        for c in chunks
    ]

    return {"answer": answer, "sources": sources, "usage": usage, "no_context": False}
