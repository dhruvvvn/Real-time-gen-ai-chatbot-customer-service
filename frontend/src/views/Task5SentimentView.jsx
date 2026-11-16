import React, { useEffect, useState } from 'react';
import { apiRequest } from '../api.js';

const SCENARIOS = [
  { label: '😊 Positive Gratitude', text: 'Thank you so much, charging the SmartWidget Pro for 30 minutes worked great!' },
  { label: '🤔 Confused Customer', text: "I don't understand how to turn on the SmartWidget Pro, where is the light?" },
  { label: '😠 Frustrated Turn 1', text: 'My SmartWidget Pro is still not working, this is broken and frustrating!' },
  { label: '🚨 Escalation Turn 2', text: 'This is the 3rd time it failed today! Terrible product, nothing works!' },
  { label: '🙃 Sarcasm Guard', text: 'Great, it broke again right after charging!' },
];

export default function Task5SentimentView() {
  const [convId, setConvId] = useState('');
  const [sentimentMode, setSentimentMode] = useState(true);
  const [messages, setMessages] = useState([]);
  const [input, setInput] = useState('');
  const [trend, setTrend] = useState({ history: [], labels: [], negative_streak: 0, trend: 'stable', rolling: 0 });
  const [sandboxText, setSandboxText] = useState('Great, it broke again right after the update!');
  const [sandboxRes, setSandboxRes] = useState(null);
  const [feedbackToast, setFeedbackToast] = useState('');
  const [loading, setLoading] = useState(false);

  async function initSession() {
    try {
      const res = await apiRequest('/conversations', { method: 'POST' });
      setConvId(res.conversation_id);
      setMessages([]);
      setTrend({ history: [], labels: [], negative_streak: 0, trend: 'stable', rolling: 0 });
    } catch {
      setConvId('local-t5');
    }
  }

  useEffect(() => {
    initSession();
  }, []);

  async function sendTurn(e, customText) {
    if (e) e.preventDefault();
    const q = (customText ?? input).trim();
    if (!q) return;
    setInput('');
    setLoading(true);
    try {
      const form = new FormData();
      form.append('conversation_id', convId || '');
      form.append('query', q);
      form.append('enable_sentiment', String(sentimentMode));
      form.append('enable_multilingual', 'false');

      const data = await apiRequest('/multilingual/chat', {
        method: 'POST',
        body: form,
        isForm: true,
      });

      setMessages((prev) => [
        ...prev,
        { role: 'user', content: q, sentiment: data.sentiment },
        {
          role: 'assistant',
          content: data.answer,
          tone: data.tone,
          handoff: data.handoff_suggested,
          messageId: data.assistant_message_id,
        },
      ]);
      if (data.trend) setTrend(data.trend);
    } catch (err) {
      setMessages((prev) => [...prev, { role: 'assistant', content: `Error: ${err.message}` }]);
    } finally {
      setLoading(false);
    }
  }

  async function submitCsat(messageId, thumbs, csat) {
    try {
      await apiRequest('/feedback', {
        method: 'POST',
        body: { conversation_id: convId, message_id: messageId, thumbs, csat },
      });
      setFeedbackToast(`Recorded ${thumbs === 'up' ? '👍' : '👎'} (CSAT ${csat}/5)`);
      setTimeout(() => setFeedbackToast(''), 2500);
    } catch {
      // ignore
    }
  }

  async function runSandbox(e) {
    if (e) e.preventDefault();
    if (!sandboxText.trim()) return;
    const res = await apiRequest('/sentiment/analyze', {
      method: 'POST',
      body: { text: sandboxText },
    });
    setSandboxRes(res);
  }

  function renderTimelineSvg() {
    const hist = trend.history || [];
    if (!hist.length) {
      return (
        <div style={{ padding: '1.5rem', textAlign: 'center', color: 'var(--text-muted)', fontSize: '0.82rem' }}>
          Send messages to plot real-time EWMA sentiment polarity (-1.0 to +1.0).
        </div>
      );
    }
    const pts = hist.map((val, idx) => {
      const x = hist.length === 1 ? 140 : 25 + (idx / (hist.length - 1)) * 230;
      const y = 75 - val * 55;
      return `${x},${y}`;
    });
    return (
      <svg viewBox="0 0 280 150" style={{ width: '100%', height: 150, background: 'var(--bg-subtle)', borderRadius: 10, border: '1px solid var(--border-color)' }}>
        <line x1="20" y1="75" x2="260" y2="75" stroke="#94a3b8" strokeDasharray="4 4" strokeWidth="1" />
        <polyline fill="none" stroke="#0284c7" strokeWidth="2.5" points={pts.join(' ')} />
        {hist.map((val, idx) => {
          const cx = hist.length === 1 ? 140 : 25 + (idx / (hist.length - 1)) * 230;
          const cy = 75 - val * 55;
          const col = val > 0.15 ? '#059669' : val < -0.15 ? '#dc2626' : '#64748b';
          return <circle key={idx} cx={cx} cy={cy} r="5" fill={col} stroke="#fff" strokeWidth="1.5" />;
        })}
      </svg>
    );
  }

  return (
    <div>
      <div className="hero-banner">
        <div>
          <span className="badge" style={{ background: 'rgba(255,255,255,0.2)', color: '#fff', marginBottom: 6 }}>
            Task 5 · Sentiment-Aware Customer Support Chatbot
          </span>
          <h1>Real-Time Emotion Detection, EWMA Trajectory &amp; Auto-Escalation</h1>
          <p>
            Detects positive, neutral, and negative polarity plus customer-service emotions (frustration, anger, confusion,
            urgency, gratitude) and sarcasm, adapting tone across 7 strategies and escalating persistent frustration.
          </p>
        </div>
        <div style={{ display: 'flex', gap: 8, alignItems: 'center' }}>
          <button
            className="btn"
            style={{ background: sentimentMode ? '#fff' : 'rgba(255,255,255,0.16)', color: sentimentMode ? '#0369a1' : '#fff', border: 'none' }}
            onClick={() => setSentimentMode(!sentimentMode)}
          >
            {sentimentMode ? '✅ Sentiment Mode: ON' : '⏸️ Sentiment Mode: OFF (A/B)'}
          </button>
          <button className="btn" style={{ background: 'rgba(255,255,255,0.16)', color: '#fff', border: 'none' }} onClick={initSession}>
            🆕 Reset
          </button>
        </div>
      </div>

      {feedbackToast && <div className="alert">{feedbackToast}</div>}

      <div className="grid-main-side">
        <div className="card">
          <div className="chip-row" style={{ marginBottom: 10 }}>
            {SCENARIOS.map((s) => (
              <button key={s.label} className="chip" type="button" onClick={() => sendTurn(null, s.text)}>
                <strong>{s.label}</strong>
              </button>
            ))}
          </div>

          <div className="chat-window">
            {messages.length === 0 && (
              <div style={{ color: 'var(--text-muted)', textAlign: 'center', marginTop: '4rem' }}>
                Click any emotion scenario chip above (try clicking <strong>Frustrated Turn 1</strong> then <strong>Escalation Turn 2</strong>!).
              </div>
            )}
            {messages.map((m, i) => (
              <div key={i} className={`chat-msg ${m.role}`}>
                <div className="chat-avatar">{m.role === 'user' ? '🧑' : '🤖'}</div>
                <div className="chat-bubble">
                  <div>{m.content}</div>
                  {m.sentiment && (
                    <div style={{ marginTop: 8, display: 'flex', gap: 6, flexWrap: 'wrap' }}>
                      <span className={`badge badge-${m.sentiment.label}`}>
                        {m.sentiment.label.toUpperCase()} ({(m.sentiment.score * 100).toFixed(0)}%) · Intensity {(m.sentiment.intensity * 100).toFixed(0)}%
                      </span>
                      {(m.sentiment.emotions || []).map((em) => (
                        <span key={em} className="badge badge-warning">{em}</span>
                      ))}
                      {m.sentiment.overridden && (
                        <span className="badge mono">Rule override: {m.sentiment.overridden}</span>
                      )}
                    </div>
                  )}
                  {m.handoff && (
                    <div className="alert alert-danger" style={{ marginTop: 8 }}>
                      🚨 Human Support Escalation Triggered (Streak ≥ 2)
                    </div>
                  )}
                  {m.role === 'assistant' && m.tone && (
                    <div style={{ marginTop: 8, display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: 8, borderTop: '1px solid var(--border-color)', paddingTop: 6 }}>
                      <span className="mono" style={{ fontSize: '0.73rem', color: 'var(--text-muted)' }}>
                        Tone Strategy: <strong>{m.tone.strategy}</strong>
                      </span>
                      {m.messageId && (
                        <div style={{ display: 'flex', gap: 6 }}>
                          <button className="btn btn-sm" onClick={() => submitCsat(m.messageId, 'up', 5)}>👍 5★</button>
                          <button className="btn btn-sm" onClick={() => submitCsat(m.messageId, 'down', 2)}>👎 2★</button>
                        </div>
                      )}
                    </div>
                  )}
                </div>
              </div>
            ))}
          </div>

          <form className="chat-composer" onSubmit={sendTurn}>
            <input
              className="input"
              placeholder="Type a customer message to test sentiment & tone adaptation..."
              value={input}
              onChange={(e) => setInput(e.target.value)}
            />
            <button className="btn btn-primary" type="submit" disabled={loading}>
              {loading ? 'Analyzing...' : 'Send'}
            </button>
          </form>
        </div>

        <div style={{ display: 'flex', flexDirection: 'column', gap: '1.25rem' }}>
          <div className="card">
            <div className="card-title" style={{ marginBottom: 10 }}>📈 Conversation Sentiment Trajectory</div>
            <div className="grid-3" style={{ marginBottom: 10 }}>
              <div className="kpi-card" style={{ padding: '0.6rem 0.8rem' }}>
                <div className="kpi-label">Streak</div>
                <div className="kpi-value" style={{ fontSize: '1.25rem' }}>{trend.negative_streak}</div>
              </div>
              <div className="kpi-card" style={{ padding: '0.6rem 0.8rem' }}>
                <div className="kpi-label">Trend</div>
                <div className="kpi-value" style={{ fontSize: '1.05rem', textTransform: 'capitalize' }}>{trend.trend}</div>
              </div>
              <div className="kpi-card" style={{ padding: '0.6rem 0.8rem' }}>
                <div className="kpi-label">Rolling</div>
                <div className="kpi-value" style={{ fontSize: '1.25rem' }}>{Number(trend.rolling || 0).toFixed(2)}</div>
              </div>
            </div>
            {renderTimelineSvg()}
          </div>

          <div className="card">
            <div className="card-title" style={{ marginBottom: 8 }}>🔬 Direct Sentiment &amp; Sarcasm Sandbox</div>
            <form onSubmit={runSandbox} style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
              <input
                className="input"
                value={sandboxText}
                onChange={(e) => setSandboxText(e.target.value)}
                placeholder="Test any sentence (negation, sarcasm, Hindi/Spanish/French)..."
              />
              <button className="btn btn-sm btn-primary" type="submit">Inspect Classifier Output</button>
            </form>
            {sandboxRes && (
              <div className="alert" style={{ marginTop: 10, fontSize: '0.8rem' }}>
                <div><strong>Label:</strong> {sandboxRes.label.toUpperCase()} ({(sandboxRes.score * 100).toFixed(1)}%)</div>
                <div><strong>Polarity:</strong> {sandboxRes.polarity} · <strong>Intensity:</strong> {sandboxRes.intensity}</div>
                <div><strong>Emotions:</strong> {(sandboxRes.emotions || []).join(', ') || 'none'}</div>
                {sandboxRes.overridden && <div><strong>Override:</strong> {sandboxRes.overridden}</div>}
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
