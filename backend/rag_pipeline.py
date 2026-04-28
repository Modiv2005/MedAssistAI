"""
RAG Pipeline for the Medical Report Assistant.
Handles document ingestion, FAISS vector storage, retrieval, and LLM-based answer generation.
Uses safe RAG principles — answers ONLY from uploaded report data, never hallucinates.
"""

import os
import io
import json
import uuid
import logging
from datetime import datetime
from typing import Optional

import faiss
import numpy as np
from sentence_transformers import SentenceTransformer
from langchain_text_splitters import RecursiveCharacterTextSplitter
from openai import OpenAI
from dotenv import load_dotenv

from ocr_engine import extract_text_smart
from medical_parser import parse_medical_report, format_tests_for_context

load_dotenv()
logger = logging.getLogger(__name__)

# ─── Configuration ────────────────────────────────────────────────────────────
EMBEDDING_MODEL = os.getenv('EMBEDDING_MODEL', 'all-MiniLM-L6-v2')
VECTOR_DIMENSION = int(os.getenv('VECTOR_DIMENSION', '384'))
CHUNK_SIZE = int(os.getenv('CHUNK_SIZE', '800'))
CHUNK_OVERLAP = int(os.getenv('CHUNK_OVERLAP', '100'))
TOP_K_RESULTS = int(os.getenv('TOP_K_RESULTS', '5'))
LLM_MODEL = os.getenv('LLM_MODEL', 'gpt-3.5-turbo')

DATA_DIR = os.path.join(os.path.dirname(__file__), 'data')
INDEX_FILE = os.path.join(DATA_DIR, 'faiss_index.bin')
METADATA_FILE = os.path.join(DATA_DIR, 'faiss_metadata.json')
REPORTS_FILE = os.path.join(DATA_DIR, 'reports_registry.json')

os.makedirs(DATA_DIR, exist_ok=True)

# ─── Initialize Models ───────────────────────────────────────────────────────
logger.info(f"Loading embedding model: {EMBEDDING_MODEL}")
embedder = SentenceTransformer(EMBEDDING_MODEL)

# ─── In-Memory Stores ────────────────────────────────────────────────────────
index: Optional[faiss.IndexFlatL2] = None
chunks_metadata: list = []
reports_registry: dict = {}


def init_index():
    """Initialize or load FAISS index and metadata from disk."""
    global index, chunks_metadata, reports_registry
    
    if os.path.exists(INDEX_FILE) and os.path.exists(METADATA_FILE):
        index = faiss.read_index(INDEX_FILE)
        with open(METADATA_FILE, 'r') as f:
            chunks_metadata = json.load(f)
        logger.info(f"Loaded FAISS index with {index.ntotal} vectors")
    else:
        index = faiss.IndexFlatL2(VECTOR_DIMENSION)
        chunks_metadata = []
        logger.info("Created new FAISS index")
    
    if os.path.exists(REPORTS_FILE):
        with open(REPORTS_FILE, 'r') as f:
            reports_registry = json.load(f)
    else:
        reports_registry = {}


# Initialize on module load
init_index()


def save_index():
    """Persist FAISS index and metadata to disk."""
    faiss.write_index(index, INDEX_FILE)
    with open(METADATA_FILE, 'w') as f:
        json.dump(chunks_metadata, f, indent=2)
    with open(REPORTS_FILE, 'w') as f:
        json.dump(reports_registry, f, indent=2)
    logger.info(f"Saved FAISS index with {index.ntotal} vectors")


def create_medical_chunks(text: str, parsed_report: dict) -> list:
    """
    Create intelligent chunks from medical report text.
    
    For lab reports: Creates test-wise chunks + section chunks.
    For narrative reports: Creates section-wise chunks.
    
    Args:
        text: Full report text.
        parsed_report: Structured data from medical_parser.
        
    Returns:
        List of chunk strings, each enriched with structured context.
    """
    chunks = []
    
    # Add structured test data as a dedicated chunk if available
    if parsed_report['tests']:
        structured_chunk = format_tests_for_context(parsed_report['tests'])
        chunks.append(structured_chunk)
        
        # Create individual chunks for each test (improves retrieval for specific test queries)
        for test in parsed_report['tests']:
            range_str = f"Reference Range: {test['range_low']}-{test['range_high']}" if test['range_low'] is not None else ""
            test_chunk = (
                f"Test: {test['name']}\n"
                f"Value: {test['value']} {test['unit']}\n"
                f"{range_str}\n"
                f"Status: {test['status']}\n"
                f"Report: {parsed_report['filename']}"
            )
            chunks.append(test_chunk)
    
    # Chunk the raw text with section-aware splitting
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=CHUNK_SIZE,
        chunk_overlap=CHUNK_OVERLAP,
        separators=[
            "\n\n\n",       # Major sections
            "\n\n",         # Paragraphs
            "\n",           # Lines
            ". ",           # Sentences
            " ",            # Words
            ""              # Characters
        ]
    )
    text_chunks = splitter.split_text(text)
    chunks.extend(text_chunks)
    
    return chunks


def ingest_document(file_bytes: bytes, filename: str) -> dict:
    """
    Full document ingestion pipeline.
    
    1. Extract text (with OCR fallback for scanned docs)
    2. Parse medical entities
    3. Create intelligent chunks
    4. Generate embeddings
    5. Store in FAISS with metadata
    6. Register report
    
    Args:
        file_bytes: Raw bytes of the uploaded file.
        filename: Original filename.
        
    Returns:
        Dict with report_id, num_chunks, parsed_report, extraction_info.
    """
    global index, chunks_metadata, reports_registry
    
    # 1. Extract text
    extraction = extract_text_smart(file_bytes, filename)
    text = extraction['text']
    
    if not text.strip():
        raise ValueError("No text could be extracted from the document. If this is a scanned document, ensure Tesseract OCR is installed.")
    
    # 2. Parse medical entities
    parsed_report = parse_medical_report(text, filename)
    
    # 3. Generate a unique report ID
    report_id = str(uuid.uuid4())[:8]
    
    # 4. Create intelligent chunks
    chunks = create_medical_chunks(text, parsed_report)
    
    if not chunks:
        raise ValueError("Could not create any text chunks from the document.")
    
    # 5. Generate embeddings
    embeddings = embedder.encode(chunks, convert_to_numpy=True)
    
    # 6. Store in FAISS
    index.add(embeddings)
    
    # 7. Store chunk metadata
    for i, chunk in enumerate(chunks):
        chunks_metadata.append({
            'report_id': report_id,
            'source': filename,
            'text': chunk,
            'chunk_index': i,
            'report_type': parsed_report['report_type'],
            'date': parsed_report['date'],
            'patient_id': parsed_report['patient_id'],
        })
    
    # 8. Register report
    reports_registry[report_id] = {
        'report_id': report_id,
        'filename': filename,
        'report_type': parsed_report['report_type'],
        'report_type_label': parsed_report['report_type_label'],
        'date': parsed_report['date'],
        'patient_id': parsed_report['patient_id'],
        'total_tests': parsed_report['total_tests'],
        'abnormal_count': parsed_report['abnormal_count'],
        'has_critical_values': parsed_report['has_critical_values'],
        'tests': parsed_report['tests'],
        'critical_tests': parsed_report['critical_tests'],
        'num_chunks': len(chunks),
        'ocr_used': extraction['ocr_used'],
        'extraction_method': extraction['method'],
        'uploaded_at': datetime.now().isoformat(),
    }
    
    # 9. Persist
    save_index()
    
    return {
        'report_id': report_id,
        'num_chunks': len(chunks),
        'parsed_report': parsed_report,
        'extraction_method': extraction['method'],
        'ocr_used': extraction['ocr_used'],
    }


def retrieve_context(query: str, top_k: int = None, report_id: str = None) -> list:
    """
    Retrieve the most relevant chunks for a user query.
    
    Uses hybrid retrieval: semantic similarity + keyword boosting for medical terms.
    
    Args:
        query: User's question.
        top_k: Number of results to return (default from config).
        report_id: Optional filter to search within a specific report.
        
    Returns:
        List of dicts with score, metadata, and text.
    """
    if top_k is None:
        top_k = TOP_K_RESULTS
    
    if index.ntotal == 0:
        return []
    
    # Generate query embedding
    query_embedding = embedder.encode([query], convert_to_numpy=True)
    
    # Search with higher k to allow for filtering and re-ranking
    search_k = min(top_k * 3, index.ntotal)
    distances, indices = index.search(query_embedding, search_k)
    
    results = []
    query_lower = query.lower()
    
    for dist, idx in zip(distances[0], indices[0]):
        if idx == -1 or idx >= len(chunks_metadata):
            continue
        
        meta = chunks_metadata[idx]
        
        # Filter by report_id if specified
        if report_id and meta.get('report_id') != report_id:
            continue
        
        # Calculate a combined score with keyword boosting
        semantic_score = float(dist)
        keyword_boost = 0.0
        
        # Boost score if query terms appear in the chunk text
        chunk_text_lower = meta['text'].lower()
        query_words = query_lower.split()
        for word in query_words:
            if len(word) > 3 and word in chunk_text_lower:
                keyword_boost -= 0.5  # Lower distance = better match in L2
        
        combined_score = semantic_score + keyword_boost
        
        results.append({
            'score': combined_score,
            'semantic_score': semantic_score,
            'metadata': meta
        })
    
    # Sort by combined score (lower is better for L2 distance)
    results.sort(key=lambda x: x['score'])
    
    return results[:top_k]


def generate_answer(query: str, context_chunks: list) -> dict:
    """
    Generate an answer using the LLM with retrieved context.
    
    Uses safe RAG principles:
    - Only answers from provided context
    - Never hallucinates
    - Returns structured data when applicable
    
    Args:
        query: User's question.
        context_chunks: Retrieved context chunks from FAISS.
        
    Returns:
        Dict with 'answer', 'has_context', and optional 'structured_results'.
    """
    openai_key = os.getenv('OPENAI_API_KEY')
    
    if not openai_key:
        return {
            'answer': "[SYSTEM ERROR]: OPENAI_API_KEY environment variable is not set. Please set it in the .env file to enable answer generation.",
            'has_context': False,
            'structured_results': None
        }
    
    client = OpenAI(api_key=openai_key)
    
    if not context_chunks:
        return {
            'answer': "The requested information is not available in the uploaded medical reports.",
            'has_context': False,
            'structured_results': None
        }
    
    # Build context string
    context_parts = []
    for c in context_chunks:
        source = c['metadata']['source']
        text = c['metadata']['text']
        context_parts.append(f"--- Source: {source} ---\n{text}")
    
    context_text = "\n\n".join(context_parts)
    
    # Safe RAG prompt
    prompt = f"""You are a medical report assistant.
Explain information clearly in simple terms.
Do NOT give medical advice or treatment suggestions.
Answer ONLY from the provided report data.
If the information is not present in the context, say: "The requested information is not available in the uploaded medical reports."

When showing test results, format them clearly with:
- Test Name
- Value with unit
- Normal Range (if available)
- Status (Normal / High / Low)

Context:
{context_text}

User Question:
{query}

Answer:"""
    
    try:
        response = client.chat.completions.create(
            model=LLM_MODEL,
            messages=[
                {
                    "role": "system",
                    "content": (
                        "You are a strict, document-grounded medical report assistant. "
                        "You ONLY provide information from the uploaded medical reports. "
                        "You never provide medical advice, diagnosis, or treatment recommendations. "
                        "You explain medical terms in simple, easy-to-understand language. "
                        "If information is not in the provided context, say it is not available."
                    )
                },
                {"role": "user", "content": prompt}
            ],
            temperature=0.0,
            max_tokens=1000,
        )
        
        answer = response.choices[0].message.content
        
        return {
            'answer': answer,
            'has_context': True,
            'structured_results': None
        }
        
    except Exception as e:
        logger.error(f"LLM generation error: {e}")
        return {
            'answer': f"Error communicating with LLM: {str(e)}",
            'has_context': False,
            'structured_results': None
        }


def get_all_reports() -> list:
    """Get list of all uploaded reports with metadata."""
    return list(reports_registry.values())


def get_report(report_id: str) -> Optional[dict]:
    """Get detailed data for a specific report."""
    return reports_registry.get(report_id)


def delete_report(report_id: str) -> bool:
    """
    Delete a report and its associated vectors from FAISS.
    
    Note: FAISS doesn't support efficient deletion, so we rebuild the index
    excluding the deleted report's chunks.
    """
    global index, chunks_metadata, reports_registry
    
    if report_id not in reports_registry:
        return False
    
    # Filter out chunks belonging to this report
    new_metadata = [m for m in chunks_metadata if m.get('report_id') != report_id]
    
    if len(new_metadata) == len(chunks_metadata):
        # No chunks found for this report
        del reports_registry[report_id]
        save_index()
        return True
    
    # Rebuild FAISS index without deleted chunks
    if new_metadata:
        texts = [m['text'] for m in new_metadata]
        embeddings = embedder.encode(texts, convert_to_numpy=True)
        new_index = faiss.IndexFlatL2(VECTOR_DIMENSION)
        new_index.add(embeddings)
        index = new_index
    else:
        index = faiss.IndexFlatL2(VECTOR_DIMENSION)
    
    chunks_metadata = new_metadata
    del reports_registry[report_id]
    
    save_index()
    return True
