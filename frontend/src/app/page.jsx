import ReportUpload from '../components/ReportUpload';
import ChatInterface from '../components/ChatInterface';
import ReportViewer from '../components/ReportViewer';

export default function Home() {
  return (
    <div className="app-shell">
      <header className="app-header">
        <div className="logo">
          <div className="logo-icon">🩺</div>
          <div>
            <h1>MedAssist AI</h1>
            <span className="subtitle">Medical Report Intelligence</span>
          </div>
        </div>
        <div style={{ display: 'flex', gap: '0.5rem', alignItems: 'center' }}>
          <span style={{ fontSize: '0.75rem', color: 'var(--text-dim)' }}>Powered by RAG</span>
          <div style={{ width: 8, height: 8, borderRadius: '50%', background: 'var(--success)' }}></div>
        </div>
      </header>

      <aside className="sidebar">
        <ReportUpload />
      </aside>

      <main className="chat-area">
        <ChatInterface />
      </main>

      <aside className="right-panel">
        <ReportViewer />
      </aside>
    </div>
  );
}
