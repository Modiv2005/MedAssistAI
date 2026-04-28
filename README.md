# 🩺 MedAssist AI — Medical Report RAG Assistant

AI-powered Retrieval-Augmented Generation (RAG) assistant for analyzing and answering queries based on medical reports. Upload lab reports, prescriptions, MRI reports, and more — get accurate, document-grounded answers with zero hallucination.

![Tech Stack](https://img.shields.io/badge/Stack-FastAPI%20%7C%20Next.js%20%7C%20FAISS%20%7C%20GPT-blue)

## ✨ Features

- **📄 Document Ingestion** — Upload PDF, DOCX, TXT, and scanned images with OCR support
- **🔬 Medical Entity Extraction** — Auto-detect test names, values, units, and reference ranges
- **⚠️ Abnormality Detection** — Flag HIGH/LOW/CRITICAL values with visual indicators
- **💬 RAG Chat** — Ask questions answered strictly from uploaded documents
- **📊 Trend Analysis** — Track test values across multiple reports with Chart.js graphs
- **📈 Multi-Report Comparison** — Side-by-side comparison with delta indicators
- **🤖 AI Summary** — Auto-generate plain-English report summaries
- **🚨 Emergency Flags** — Critical value detection with pulse animations
- **🎤 Voice Input** — Voice-based queries using Web Speech API
- **📥 PDF Export** — Download formatted analysis summaries
- **🔒 Privacy-First** — No external data sharing, local vector storage

## 🛠 Tech Stack

| Layer | Technology |
|-------|-----------|
| Frontend | Next.js 15, React, Chart.js |
| Backend | Python, FastAPI |
| Vector DB | FAISS (local) |
| LLM | OpenAI GPT-3.5-turbo / GPT-4 |
| Embeddings | sentence-transformers (all-MiniLM-L6-v2) |
| OCR | Tesseract, pdf2image |
| PDF Export | ReportLab |

## 🚀 Setup

### Prerequisites
- Python 3.9+
- Node.js 18+
- OpenAI API key
- (Optional) Tesseract OCR for scanned document support

### Backend Setup

```bash
cd backend

# Create virtual environment
python -m venv venv
source venv/bin/activate  # macOS/Linux

# Install dependencies
pip install -r requirements.txt

# Configure environment
cp .env.example .env
# Edit .env and add your OPENAI_API_KEY

# Start server
python main.py
```

Backend runs at: http://localhost:8000

### Frontend Setup

```bash
cd frontend

# Install dependencies
npm install

# Start dev server
npm run dev
```

Frontend runs at: http://localhost:3000

### (Optional) Install Tesseract OCR

```bash
# macOS
brew install tesseract

# Ubuntu/Debian
sudo apt-get install tesseract-ocr

# Windows
# Download from: https://github.com/tesseract-ocr/tesseract
```

## 📡 API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/upload-report` | Upload medical document |
| POST | `/query` | Ask a question |
| POST | `/analyze-report` | Get AI analysis |
| GET | `/reports` | List all reports |
| GET | `/report/{id}` | Get report details |
| DELETE | `/report/{id}` | Delete a report |
| POST | `/compare-reports` | Compare multiple reports |
| POST | `/trend-analysis` | Trend data for a test |
| GET | `/export-pdf/{id}` | Download PDF summary |

## 🧪 Test Cases

1. **Upload blood report** → Ask: "Is my hemoglobin normal?" → Should reference specific value and range
2. **Upload MRI report** → Ask: "What does the impression say?" → Should quote impression section
3. **Ask unrelated question** → "What's the weather?" → Should return "not available in uploaded reports"
4. **Upload 2 blood reports** → Compare trends → Should show delta values

## 📁 Project Structure

```
medical-rag-assistant/
├── backend/
│   ├── main.py              # FastAPI server
│   ├── rag_pipeline.py      # Core RAG engine
│   ├── medical_parser.py    # Medical entity extraction
│   ├── ocr_engine.py        # OCR for scanned docs
│   ├── report_analyzer.py   # Comparison & trends
│   ├── pdf_exporter.py      # PDF generation
│   ├── requirements.txt
│   └── .env.example
├── frontend/
│   └── src/
│       ├── app/              # Next.js pages
│       └── components/       # React components
└── sample_data/              # Test medical reports
```

## ⚠️ Disclaimer

This system is for **informational purposes only**. It does not provide medical advice, diagnosis, or treatment recommendations. Always consult a qualified healthcare provider for medical decisions.
# MedAssistAI
