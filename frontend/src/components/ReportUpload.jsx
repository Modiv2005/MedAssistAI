"use client";
import { useState, useRef } from 'react';

const API_URL = 'http://localhost:8000';

export default function ReportUpload() {
  const [reports, setReports] = useState([]);
  const [uploading, setUploading] = useState(false);
  const [uploadProgress, setUploadProgress] = useState(0);
  const [statusMsg, setStatusMsg] = useState(null);
  const [dragOver, setDragOver] = useState(false);
  const fileInputRef = useRef(null);

  const fetchReports = async () => {
    try {
      const res = await fetch(`${API_URL}/reports`);
      if (res.ok) {
        const data = await res.json();
        setReports(data.reports || []);
      }
    } catch (e) { /* server not running */ }
  };

  useState(() => { fetchReports(); }, []);

  const handleUpload = async (file) => {
    if (!file) return;
    const allowed = ['pdf','docx','doc','txt','jpg','jpeg','png','tiff','bmp'];
    const ext = file.name.split('.').pop().toLowerCase();
    if (!allowed.includes(ext)) {
      setStatusMsg({ type: 'error', text: `Unsupported format: .${ext}` });
      return;
    }

    setUploading(true);
    setUploadProgress(20);
    setStatusMsg(null);

    const formData = new FormData();
    formData.append('file', file);

    try {
      setUploadProgress(50);
      const res = await fetch(`${API_URL}/upload-report`, { method: 'POST', body: formData });
      setUploadProgress(80);

      if (!res.ok) {
        const err = await res.json();
        throw new Error(err.detail || 'Upload failed');
      }

      const data = await res.json();
      setUploadProgress(100);

      let msg = `✓ ${file.name} processed — ${data.num_chunks} chunks, ${data.total_tests} tests found`;
      if (data.has_critical_values) msg += ' ⚠️ CRITICAL VALUES DETECTED';
      setStatusMsg({ type: 'success', text: msg });

      await fetchReports();
    } catch (error) {
      setStatusMsg({ type: 'error', text: error.message });
    } finally {
      setUploading(false);
      setTimeout(() => setUploadProgress(0), 1500);
    }
  };

  const handleDelete = async (reportId) => {
    try {
      const res = await fetch(`${API_URL}/report/${reportId}`, { method: 'DELETE' });
      if (res.ok) {
        setReports(prev => prev.filter(r => r.report_id !== reportId));
        setStatusMsg({ type: 'success', text: 'Report deleted' });
      }
    } catch (e) {
      setStatusMsg({ type: 'error', text: 'Delete failed' });
    }
  };

  const handleExportPDF = (reportId) => {
    window.open(`${API_URL}/export-pdf/${reportId}`, '_blank');
  };

  const getReportIcon = (type) => {
    if (type?.includes('blood') || type?.includes('cbc')) return { emoji: '🩸', cls: 'blood' };
    if (type?.includes('mri') || type?.includes('ct')) return { emoji: '🧠', cls: 'mri' };
    if (type?.includes('lipid')) return { emoji: '💉', cls: 'blood' };
    return { emoji: '📋', cls: 'default' };
  };

  return (
    <>
      <div className="section-title">📤 Upload Reports</div>
      <div
        className={`upload-zone ${dragOver ? 'drag-over' : ''}`}
        onDragOver={(e) => { e.preventDefault(); setDragOver(true); }}
        onDragLeave={() => setDragOver(false)}
        onDrop={(e) => { e.preventDefault(); setDragOver(false); handleUpload(e.dataTransfer.files[0]); }}
      >
        <input
          ref={fileInputRef}
          type="file"
          accept=".pdf,.docx,.doc,.txt,.jpg,.jpeg,.png,.tiff,.bmp"
          onChange={(e) => handleUpload(e.target.files[0])}
          disabled={uploading}
        />
        <div className="upload-icon">{uploading ? '⏳' : '📂'}</div>
        <div className="upload-text">
          {uploading ? 'Processing document...' : <>Drop files here or <strong>browse</strong></>}
        </div>
        <div className="upload-formats">PDF, DOCX, TXT, JPG, PNG</div>

        {uploadProgress > 0 && (
          <div className="upload-progress">
            <div className="progress-bar">
              <div className="progress-fill" style={{ width: `${uploadProgress}%` }}></div>
            </div>
          </div>
        )}
      </div>

      {statusMsg && (
        <div style={{
          padding: '0.6rem 0.75rem', borderRadius: '8px', fontSize: '0.78rem', marginTop: '0.5rem',
          background: statusMsg.type === 'success' ? 'var(--success-bg)' : 'var(--error-bg)',
          color: statusMsg.type === 'success' ? 'var(--success)' : 'var(--error)',
          border: `1px solid ${statusMsg.type === 'success' ? 'rgba(16,185,129,0.2)' : 'rgba(239,68,68,0.2)'}`,
        }}>
          {statusMsg.text}
        </div>
      )}

      <div className="section-title" style={{ marginTop: '1rem' }}>📁 Reports ({reports.length})</div>

      {reports.length === 0 ? (
        <div className="empty-state">
          <div className="icon">📄</div>
          <div className="title">No reports yet</div>
          <div className="desc">Upload a medical report to get started</div>
        </div>
      ) : (
        <div style={{ display: 'flex', flexDirection: 'column', gap: '0.35rem' }}>
          {reports.map((r) => {
            const icon = getReportIcon(r.report_type);
            return (
              <div key={r.report_id} className="report-item">
                <div className={`report-icon ${icon.cls}`}>{icon.emoji}</div>
                <div className="report-info">
                  <div className="report-name">{r.filename}</div>
                  <div className="report-meta">
                    {r.report_type_label} • {r.total_tests} tests
                    {r.abnormal_count > 0 && <span style={{ color: 'var(--warning)' }}> • {r.abnormal_count} abnormal</span>}
                    {r.has_critical_values && <span style={{ color: 'var(--error)' }}> ⚠️</span>}
                  </div>
                </div>
                <div style={{ display: 'flex', gap: '4px' }}>
                  <button className="btn-ghost" onClick={() => handleExportPDF(r.report_id)} title="Export PDF" style={{ padding: '4px 6px', fontSize: '0.85rem' }}>📥</button>
                  <button className="btn-danger" onClick={() => handleDelete(r.report_id)} title="Delete" style={{ padding: '4px 6px', fontSize: '0.85rem' }}>✕</button>
                </div>
              </div>
            );
          })}
        </div>
      )}
    </>
  );
}
