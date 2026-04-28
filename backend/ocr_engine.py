"""
OCR Engine for Medical RAG Assistant.
Handles text extraction from scanned images and scanned PDFs using Tesseract OCR.
Falls back gracefully if Tesseract is not installed.
"""

import io
import logging
from typing import Optional

try:
    import pytesseract
    from PIL import Image
    TESSERACT_AVAILABLE = True
except ImportError:
    TESSERACT_AVAILABLE = False

try:
    from pdf2image import convert_from_bytes
    PDF2IMAGE_AVAILABLE = True
except ImportError:
    PDF2IMAGE_AVAILABLE = False

from pdfminer.high_level import extract_text as pdfminer_extract_text

logger = logging.getLogger(__name__)


def is_tesseract_installed() -> bool:
    """Check if Tesseract OCR is available on the system."""
    if not TESSERACT_AVAILABLE:
        return False
    try:
        pytesseract.get_tesseract_version()
        return True
    except Exception:
        return False


def extract_text_from_image(image_bytes: bytes) -> str:
    """
    Extract text from an image file (JPG, PNG, etc.) using Tesseract OCR.
    
    Args:
        image_bytes: Raw bytes of the image file.
        
    Returns:
        Extracted text string.
    """
    if not TESSERACT_AVAILABLE:
        raise RuntimeError(
            "pytesseract is not installed. Install it with: pip install pytesseract Pillow"
        )
    
    if not is_tesseract_installed():
        raise RuntimeError(
            "Tesseract OCR is not installed on this system. "
            "Install with: brew install tesseract (macOS) or apt-get install tesseract-ocr (Linux)"
        )
    
    try:
        image = Image.open(io.BytesIO(image_bytes))
        # Use English language, with automatic page segmentation
        text = pytesseract.image_to_string(image, lang='eng', config='--psm 6')
        return text.strip()
    except Exception as e:
        logger.error(f"OCR image extraction failed: {e}")
        raise ValueError(f"Failed to extract text from image: {str(e)}")


def extract_text_from_scanned_pdf(pdf_bytes: bytes) -> str:
    """
    Extract text from a scanned PDF by converting each page to an image
    and running OCR.
    
    Args:
        pdf_bytes: Raw bytes of the PDF file.
        
    Returns:
        Extracted text from all pages combined.
    """
    if not PDF2IMAGE_AVAILABLE:
        raise RuntimeError(
            "pdf2image is not installed. Install it with: pip install pdf2image"
        )
    
    if not TESSERACT_AVAILABLE or not is_tesseract_installed():
        raise RuntimeError(
            "Tesseract OCR is required for scanned PDF processing but is not available."
        )
    
    try:
        images = convert_from_bytes(pdf_bytes, dpi=300)
        all_text = []
        
        for i, page_image in enumerate(images):
            logger.info(f"Processing scanned PDF page {i + 1}/{len(images)}")
            text = pytesseract.image_to_string(page_image, lang='eng', config='--psm 6')
            if text.strip():
                all_text.append(f"--- Page {i + 1} ---\n{text.strip()}")
        
        return "\n\n".join(all_text)
    except Exception as e:
        logger.error(f"Scanned PDF OCR failed: {e}")
        raise ValueError(f"Failed to extract text from scanned PDF: {str(e)}")


def is_scanned_pdf(pdf_bytes: bytes) -> bool:
    """
    Determine if a PDF is scanned (image-based) or has selectable text.
    
    A PDF is considered scanned if pdfminer extracts very little or no text.
    
    Args:
        pdf_bytes: Raw bytes of the PDF file.
        
    Returns:
        True if the PDF appears to be scanned (no selectable text).
    """
    try:
        text = pdfminer_extract_text(io.BytesIO(pdf_bytes))
        # If we get less than 50 characters of meaningful text, it's likely scanned
        cleaned = text.strip().replace('\n', '').replace(' ', '')
        return len(cleaned) < 50
    except Exception:
        return True


def extract_text_smart(file_bytes: bytes, filename: str) -> dict:
    """
    Smart text extraction that auto-detects the best method.
    
    For PDFs: Try digital extraction first, fall back to OCR if scanned.
    For images: Use OCR directly.
    For text/docx: Use standard extraction.
    
    Args:
        file_bytes: Raw bytes of the uploaded file.
        filename: Original filename with extension.
        
    Returns:
        Dict with keys: 'text', 'method' ('digital', 'ocr', 'text'), 'ocr_used'
    """
    ext = filename.rsplit('.', 1)[-1].lower() if '.' in filename else ''
    
    result = {
        'text': '',
        'method': 'unknown',
        'ocr_used': False,
        'pages_processed': 0
    }
    
    # Image files → OCR
    if ext in ['jpg', 'jpeg', 'png', 'tiff', 'bmp', 'gif']:
        result['text'] = extract_text_from_image(file_bytes)
        result['method'] = 'ocr'
        result['ocr_used'] = True
        result['pages_processed'] = 1
        return result
    
    # PDF files → Try digital first, fall back to OCR
    if ext == 'pdf':
        if is_scanned_pdf(file_bytes):
            logger.info(f"Detected scanned PDF: {filename}, using OCR")
            result['text'] = extract_text_from_scanned_pdf(file_bytes)
            result['method'] = 'ocr'
            result['ocr_used'] = True
        else:
            result['text'] = pdfminer_extract_text(io.BytesIO(file_bytes))
            result['method'] = 'digital'
        return result
    
    # DOCX files
    if ext in ['doc', 'docx']:
        from docx import Document
        doc = Document(io.BytesIO(file_bytes))
        paragraphs = [p.text for p in doc.paragraphs if p.text.strip()]
        
        # Also extract text from tables
        for table in doc.tables:
            for row in table.rows:
                row_text = '\t'.join(cell.text.strip() for cell in row.cells if cell.text.strip())
                if row_text:
                    paragraphs.append(row_text)
        
        result['text'] = '\n'.join(paragraphs)
        result['method'] = 'digital'
        return result
    
    # Plain text files
    if ext == 'txt':
        result['text'] = file_bytes.decode('utf-8', errors='replace')
        result['method'] = 'text'
        return result
    
    raise ValueError(f"Unsupported file format: .{ext}. Supported: PDF, DOCX, TXT, JPG, PNG")
