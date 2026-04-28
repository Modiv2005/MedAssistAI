"use client";
import { useState, useRef, useEffect } from 'react';
import VoiceInput from './VoiceInput';

const API_URL = 'http://localhost:8000';

const SUGGESTIONS = [
  "Is my hemoglobin normal?",
  "Summarize my report",
  "What does the impression say?",
  "Are there any abnormal values?",
  "What is my cholesterol level?",
  "Compare my test results",
];

export default function ChatInterface() {
  const [query, setQuery] = useState('');
  const [messages, setMessages] = useState([
    {
      role: 'assistant',
      content: 'Hello! I\'m your **Medical Report Assistant**. Upload a medical report and ask me anything about it.\n\nI answer **only** from your uploaded documents — no guessing, no hallucination.',
      sources: null,
    }
  ]);
  const [loading, setLoading] = useState(false);
  const [showSuggestions, setShowSuggestions] = useState(true);
  const messagesEndRef = useRef(null);

  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  };

  useEffect(() => { scrollToBottom(); }, [messages]);

  const handleQuery = async (q) => {
    const question = q || query;
    if (!question.trim()) return;

    setShowSuggestions(false);
    const userMessage = { role: 'user', content: question };
    setMessages(prev => [...prev, userMessage]);
    setQuery('');
    setLoading(true);

    try {
      const res = await fetch(`${API_URL}/query`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ query: question }),
      });

      if (!res.ok) throw new Error('Failed to get answer');

      const data = await res.json();

      setMessages(prev => [...prev, {
        role: 'assistant',
        content: data.answer,
        sources: data.sources?.length > 0 ? data.sources : null,
      }]);
    } catch (error) {
      setMessages(prev => [...prev, {
        role: 'assistant',
        content: `Connection error: ${error.message}. Make sure the backend is running on port 8000.`,
      }]);
    } finally {
      setLoading(false);
    }
  };

  const handleSubmit = (e) => {
    e.preventDefault();
    handleQuery();
  };

  const renderContent = (text) => {
    // Simple markdown-like rendering for bold
    return text.split('\n').map((line, i) => (
      <div key={i} style={{ minHeight: line.trim() === '' ? '0.5rem' : 'auto' }}>
        {line.split(/(\*\*.*?\*\*)/).map((part, j) => {
          if (part.startsWith('**') && part.endsWith('**')) {
            return <strong key={j}>{part.slice(2, -2)}</strong>;
          }
          return <span key={j}>{part}</span>;
        })}
      </div>
    ));
  };

  return (
    <>
      <div className="chat-messages">
        {messages.map((msg, idx) => (
          <div key={idx} className={`message ${msg.role}`}>
            <div>{renderContent(msg.content)}</div>

            {msg.role === 'assistant' && msg.sources && (
              <div className="source-box">
                <strong>📎 Sources:</strong>
                <ul style={{ marginLeft: '1.25rem', marginTop: '0.4rem', listStyle: 'none' }}>
                  {msg.sources.map((src, i) => (
                    <li key={i} style={{ marginBottom: '0.3rem' }}>
                      <span style={{ color: 'var(--primary)' }}>{src.source}</span>
                      {src.report_type && (
                        <span className="badge badge-normal" style={{ marginLeft: '0.5rem' }}>
                          {src.report_type}
                        </span>
                      )}
                      <div style={{ fontSize: '0.72rem', color: 'var(--text-dim)', marginTop: '2px' }}>
                        {src.text?.substring(0, 120)}...
                      </div>
                    </li>
                  ))}
                </ul>
              </div>
            )}
          </div>
        ))}

        {loading && (
          <div className="typing-indicator">
            <div className="typing-dot"></div>
            <div className="typing-dot"></div>
            <div className="typing-dot"></div>
          </div>
        )}
        <div ref={messagesEndRef} />
      </div>

      {showSuggestions && (
        <div className="suggestions">
          {SUGGESTIONS.map((s, i) => (
            <button key={i} className="suggestion-chip" onClick={() => handleQuery(s)}>
              {s}
            </button>
          ))}
        </div>
      )}

      <form className="chat-input-area" onSubmit={handleSubmit}>
        <VoiceInput onTranscript={(t) => setQuery(t)} />
        <input
          type="text"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          placeholder="Ask about your medical reports..."
          disabled={loading}
          id="chat-input"
        />
        <button type="submit" className="btn-primary" disabled={loading || !query.trim()}>
          Send
        </button>
      </form>
    </>
  );
}
