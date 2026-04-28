"use client";
import { useState, useEffect } from 'react';
import TrendChart from './TrendChart';

const API_URL = 'http://localhost:8000';

export default function ReportViewer() {
  const [reports, setReports] = useState([]);
  const [selectedReport, setSelectedReport] = useState(null);
  const [reportDetail, setReportDetail] = useState(null);
  const [summary, setSummary] = useState('');
  const [activeTab, setActiveTab] = useState('results');
  const [trendData, setTrendData] = useState(null);
  const [comparisonData, setComparisonData] = useState(null);
  const [loadingAnalysis, setLoadingAnalysis] = useState(false);

  useEffect(() => {
    const interval = setInterval(async () => {
      try {
        const res = await fetch(`${API_URL}/reports`);
        if (res.ok) {
          const data = await res.json();
          setReports(data.reports || []);
          if (!selectedReport && data.reports?.length > 0) {
            setSelectedReport(data.reports[data.reports.length - 1].report_id);
          }
        }
      } catch (e) { /* server not running */ }
    }, 3000);
    return () => clearInterval(interval);
  }, [selectedReport]);

  useEffect(() => {
    if (!selectedReport) return;
    const r = reports.find(r => r.report_id === selectedReport);
    setReportDetail(r || null);
  }, [selectedReport, reports]);

  const handleAnalyze = async () => {
    if (!selectedReport) return;
    setLoadingAnalysis(true);
    try {
      const res = await fetch(`${API_URL}/analyze-report?report_id=${selectedReport}`, { method: 'POST' });
      if (res.ok) {
        const data = await res.json();
        setSummary(data.summary || '');
      }
    } catch (e) { setSummary('Analysis failed — check backend.'); }
    finally { setLoadingAnalysis(false); }
  };

  const handleCompare = async () => {
    if (reports.length < 2) return;
    try {
      const ids = reports.slice(-3).map(r => r.report_id);
      const res = await fetch(`${API_URL}/compare-reports`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ report_ids: ids }),
      });
      if (res.ok) {
        const data = await res.json();
        setComparisonData(data);
        setActiveTab('compare');
      }
    } catch (e) { /* ignore */ }
  };

  const handleTrend = async (testName) => {
    if (reports.length < 2) return;
    try {
      const ids = reports.map(r => r.report_id);
      const res = await fetch(`${API_URL}/trend-analysis`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ test_name: testName, report_ids: ids }),
      });
      if (res.ok) {
        const data = await res.json();
        setTrendData(data);
        setActiveTab('trends');
      }
    } catch (e) { /* ignore */ }
  };

  const getStatusBadge = (status) => {
    if (!status) return null;
    if (status.includes('CRITICAL')) return <span className="badge badge-critical">⚠ {status}</span>;
    if (status === 'HIGH') return <span className="badge badge-high">↑ High</span>;
    if (status === 'LOW') return <span className="badge badge-low">↓ Low</span>;
    return <span className="badge badge-normal">✓ Normal</span>;
  };

  if (reports.length === 0) {
    return (
      <div className="empty-state" style={{ marginTop: '3rem' }}>
        <div className="icon">📊</div>
        <div className="title">Report Analysis</div>
        <div className="desc">Upload a report to see structured results here</div>
      </div>
    );
  }

  return (
    <>
      <div className="section-title">📊 Report Analysis</div>

      {/* Report Selector */}
      <select
        value={selectedReport || ''}
        onChange={(e) => setSelectedReport(e.target.value)}
        style={{
          width: '100%', padding: '0.5rem', marginBottom: '0.75rem',
          background: 'rgba(0,0,0,0.3)', border: '1px solid var(--glass-border)',
          borderRadius: '8px', color: 'var(--text-main)', fontFamily: 'inherit', fontSize: '0.8rem'
        }}
      >
        {reports.map(r => (
          <option key={r.report_id} value={r.report_id}>{r.filename} — {r.report_type_label}</option>
        ))}
      </select>

      {/* Action Buttons */}
      <div style={{ display: 'flex', gap: '0.5rem', marginBottom: '0.75rem', flexWrap: 'wrap' }}>
        <button className="btn-ghost" onClick={handleAnalyze} disabled={loadingAnalysis}>
          {loadingAnalysis ? '⏳' : '🤖'} AI Summary
        </button>
        {reports.length >= 2 && (
          <button className="btn-ghost" onClick={handleCompare}>📊 Compare</button>
        )}
      </div>

      {/* Tabs */}
      <div className="tabs">
        <button className={`tab ${activeTab === 'results' ? 'active' : ''}`} onClick={() => setActiveTab('results')}>Results</button>
        <button className={`tab ${activeTab === 'trends' ? 'active' : ''}`} onClick={() => setActiveTab('trends')}>Trends</button>
        <button className={`tab ${activeTab === 'compare' ? 'active' : ''}`} onClick={() => setActiveTab('compare')}>Compare</button>
        <button className={`tab ${activeTab === 'summary' ? 'active' : ''}`} onClick={() => setActiveTab('summary')}>Summary</button>
      </div>

      {/* Critical Alert */}
      {reportDetail?.has_critical_values && (
        <div className="emergency-banner">
          <div className="title">⚠️ Critical Values Detected</div>
          {reportDetail.critical_tests?.map((t, i) => (
            <div key={i} className="detail">
              {t.name}: {t.value} {t.unit} — {t.status}
            </div>
          ))}
        </div>
      )}

      {/* Tab: Results */}
      {activeTab === 'results' && reportDetail?.tests?.length > 0 && (
        <div style={{ overflowX: 'auto' }}>
          <table className="test-table">
            <thead>
              <tr><th>Test</th><th>Value</th><th>Range</th><th>Status</th></tr>
            </thead>
            <tbody>
              {reportDetail.tests.map((t, i) => (
                <tr key={i} style={{ cursor: reports.length >= 2 ? 'pointer' : 'default' }}
                    onClick={() => reports.length >= 2 && handleTrend(t.name)}>
                  <td style={{ fontWeight: 500 }}>{t.name}</td>
                  <td>{t.value} <span style={{ color: 'var(--text-dim)', fontSize: '0.72rem' }}>{t.unit}</span></td>
                  <td style={{ color: 'var(--text-dim)' }}>
                    {t.range_low != null ? `${t.range_low}–${t.range_high}` : '—'}
                  </td>
                  <td>{getStatusBadge(t.status)}</td>
                </tr>
              ))}
            </tbody>
          </table>
          {reports.length >= 2 && (
            <div style={{ fontSize: '0.7rem', color: 'var(--text-dim)', marginTop: '0.5rem', textAlign: 'center' }}>
              Click a test name to see trends across reports
            </div>
          )}
        </div>
      )}

      {/* Tab: Trends */}
      {activeTab === 'trends' && (
        trendData ? <TrendChart data={trendData} /> : (
          <div className="empty-state">
            <div className="icon">📈</div>
            <div className="title">No trend data</div>
            <div className="desc">Click a test in Results to see its trend</div>
          </div>
        )
      )}

      {/* Tab: Compare */}
      {activeTab === 'compare' && (
        comparisonData ? (
          <div style={{ overflowX: 'auto' }}>
            <table className="comparison-table">
              <thead>
                <tr>
                  <th>Test</th>
                  {comparisonData.reports?.map((r, i) => (
                    <th key={i}>{r.filename?.split('.')[0]}<br/><span style={{fontWeight:400}}>{r.date}</span></th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {comparisonData.comparisons?.map((row, i) => (
                  <tr key={i}>
                    <td style={{ textAlign: 'left', fontWeight: 500 }}>{row.test_name}</td>
                    {row.values?.map((v, j) => (
                      <td key={j}>
                        {v.value != null ? (
                          <>
                            {v.value} {v.unit && <span style={{fontSize:'0.65rem',color:'var(--text-dim)'}}>{v.unit}</span>}
                            {v.direction && v.direction !== '—' && (
                              <span className={v.direction === '↑' ? 'delta-up' : v.direction === '↓' ? 'delta-down' : 'delta-stable'}>
                                {' '}{v.direction}
                              </span>
                            )}
                          </>
                        ) : '—'}
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          <div className="empty-state">
            <div className="icon">📊</div>
            <div className="title">No comparison data</div>
            <div className="desc">Upload 2+ reports and click Compare</div>
          </div>
        )
      )}

      {/* Tab: Summary */}
      {activeTab === 'summary' && (
        summary ? (
          <div className="glass-panel" style={{ fontSize: '0.85rem', lineHeight: 1.7, color: 'var(--text-muted)' }}>
            {summary.split('\n').map((line, i) => <p key={i} style={{ marginBottom: '0.4rem' }}>{line}</p>)}
          </div>
        ) : (
          <div className="empty-state">
            <div className="icon">🤖</div>
            <div className="title">No summary yet</div>
            <div className="desc">Click "AI Summary" to generate</div>
          </div>
        )
      )}
    </>
  );
}
