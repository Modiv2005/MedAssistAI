"""
Medical Report RAG Assistant — FastAPI Application.
API server for document ingestion, querying, analysis, and report management.
"""

import os
import logging
from typing import Optional
from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
import uvicorn
from dotenv import load_dotenv
import io

load_dotenv()

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

import rag_pipeline
import report_analyzer
import pdf_exporter

app = FastAPI(
    title="Medical Report RAG Assistant",
    description="AI-powered assistant for analyzing medical reports using Retrieval-Augmented Generation",
    version="1.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ─── Request/Response Models ─────────────────────────────────────────────────

class QueryRequest(BaseModel):
    query: str
    report_id: Optional[str] = None

class QueryResponse(BaseModel):
    answer: str
    sources: list
    has_context: bool
    structured_results: Optional[dict] = None

class CompareRequest(BaseModel):
    report_ids: list

class TrendRequest(BaseModel):
    test_name: str
    report_ids: list

# ─── API Endpoints ───────────────────────────────────────────────────────────

@app.get("/")
async def root():
    return {
        "message": "Medical Report RAG Assistant API",
        "version": "1.0.0",
        "endpoints": ["/upload-report", "/query", "/analyze-report", "/reports"]
    }


@app.post("/upload-report")
async def upload_report(file: UploadFile = File(...)):
    """Upload a medical report for analysis and indexing."""
    allowed_extensions = {'pdf', 'docx', 'doc', 'txt', 'jpg', 'jpeg', 'png', 'tiff', 'bmp'}
    ext = file.filename.rsplit('.', 1)[-1].lower() if '.' in file.filename else ''
    
    if ext not in allowed_extensions:
        raise HTTPException(status_code=400, detail=f"Unsupported file type: .{ext}. Supported: {', '.join(allowed_extensions)}")
    
    try:
        contents = await file.read()
        result = rag_pipeline.ingest_document(contents, file.filename)
        
        report_data = rag_pipeline.get_report(result['report_id'])
        
        return {
            "message": f"Successfully processed {file.filename}",
            "report_id": result['report_id'],
            "num_chunks": result['num_chunks'],
            "report_type": result['parsed_report']['report_type_label'],
            "total_tests": result['parsed_report']['total_tests'],
            "abnormal_count": result['parsed_report']['abnormal_count'],
            "has_critical_values": result['parsed_report']['has_critical_values'],
            "critical_tests": result['parsed_report']['critical_tests'],
            "tests": result['parsed_report']['tests'],
            "ocr_used": result['ocr_used'],
            "extraction_method": result['extraction_method'],
        }
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"Upload error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/query", response_model=QueryResponse)
async def query_assistant(request: QueryRequest):
    """Ask a question about uploaded medical reports."""
    try:
        context_chunks = rag_pipeline.retrieve_context(
            request.query,
            report_id=request.report_id
        )
        
        sources = []
        for chunk in context_chunks:
            sources.append({
                "source": chunk["metadata"]["source"],
                "text": chunk["metadata"]["text"][:300],
                "score": chunk["score"],
                "report_id": chunk["metadata"].get("report_id"),
                "report_type": chunk["metadata"].get("report_type"),
            })
        
        result = rag_pipeline.generate_answer(request.query, context_chunks)
        
        return QueryResponse(
            answer=result['answer'],
            sources=sources,
            has_context=result['has_context'],
            structured_results=result.get('structured_results'),
        )
    except Exception as e:
        logger.error(f"Query error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/analyze-report")
async def analyze_report(report_id: str):
    """Get full analysis of a specific report."""
    report = rag_pipeline.get_report(report_id)
    if not report:
        raise HTTPException(status_code=404, detail="Report not found")
    
    try:
        summary = report_analyzer.auto_summarize(report)
        emergency_flags = report_analyzer.get_emergency_flags(report)
        
        return {
            "report_id": report_id,
            "report": report,
            "summary": summary,
            "emergency_flags": emergency_flags,
        }
    except Exception as e:
        logger.error(f"Analysis error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/reports")
async def list_reports():
    """List all uploaded reports with metadata."""
    reports = rag_pipeline.get_all_reports()
    return {"reports": reports, "total": len(reports)}


@app.get("/report/{report_id}")
async def get_report(report_id: str):
    """Get detailed data for a single report."""
    report = rag_pipeline.get_report(report_id)
    if not report:
        raise HTTPException(status_code=404, detail="Report not found")
    return report


@app.delete("/report/{report_id}")
async def delete_report(report_id: str):
    """Delete a report and its vectors."""
    success = rag_pipeline.delete_report(report_id)
    if not success:
        raise HTTPException(status_code=404, detail="Report not found")
    return {"message": f"Report {report_id} deleted successfully"}


@app.post("/compare-reports")
async def compare_reports(request: CompareRequest):
    """Compare multiple reports side-by-side."""
    if len(request.report_ids) < 2:
        raise HTTPException(status_code=400, detail="At least 2 report IDs required")
    
    reports = []
    for rid in request.report_ids:
        report = rag_pipeline.get_report(rid)
        if not report:
            raise HTTPException(status_code=404, detail=f"Report {rid} not found")
        reports.append(report)
    
    comparison = report_analyzer.compare_reports(reports)
    return comparison


@app.post("/trend-analysis")
async def trend_analysis(request: TrendRequest):
    """Get trend data for a specific test across reports."""
    reports = []
    for rid in request.report_ids:
        report = rag_pipeline.get_report(rid)
        if not report:
            raise HTTPException(status_code=404, detail=f"Report {rid} not found")
        reports.append(report)
    
    # Sort by date
    reports.sort(key=lambda r: r.get('date', '') or '')
    
    trend = report_analyzer.analyze_trends(request.test_name, reports)
    return trend


@app.get("/export-pdf/{report_id}")
async def export_pdf(report_id: str):
    """Download PDF summary of a report."""
    report = rag_pipeline.get_report(report_id)
    if not report:
        raise HTTPException(status_code=404, detail="Report not found")
    
    try:
        summary = report_analyzer.auto_summarize(report)
        pdf_bytes = pdf_exporter.export_report_summary(report, summary)
        
        return StreamingResponse(
            io.BytesIO(pdf_bytes),
            media_type="application/pdf",
            headers={"Content-Disposition": f"attachment; filename=report_{report_id}_summary.pdf"}
        )
    except Exception as e:
        logger.error(f"PDF export error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


if __name__ == "__main__":
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
