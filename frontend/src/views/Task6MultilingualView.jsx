import React, { useEffect, useState } from 'react';
import { apiRequest } from '../api.js';

const FLAGS = {
  en: '🇬🇧 English',
  hi: '🇮🇳 Hindi',
  hinglish: '🇮🇳 Hinglish',
  es: '🇪🇸 Spanish',
  fr: '🇫🇷 French',
};

const DEMO_SEQUENCE = [
  'What is the warranty for SmartWidget Pro?',
  'मेरा SmartWidget Pro चालू नहीं हो रहा, मुझे क्या करना चाहिए?',
  'Mera device restart nahi ho raha, what should I do?',
  '¿Y cuánto tiempo debo cargarlo?',
  'Merci ! Et comment puis-je le retourner ?',
];

export default function Task6MultilingualView() {
  const [convId, setConvId] = useState('');
  const [preferredLang, setPreferredLang] = useState('auto');
  const [messages, setMessages] = useState([]);
  const [input, setInput] = useState('');
  const [detectInput, setDetectInput] = useState('Mera SmartWidget Pro restart nahi ho raha, what should I do?');
  const [detectResult, setDetectResult] = useState(null);
  const [loading, setLoading] = useState(false);

  async function initSession() {
    try {
      const res = await apiRequest('/conversations', { method: 'POST' });
      setConvId(res.conversation_id);
      setMessages([]);
    } catch {
      setConvId('local-t6');
    }
  }

  useEffect(() => {
    initSession();
  }, []);

  async function sendTurn(textToSend, currentConvId = convId) {
    const form = new FormData();
    form.append('conversation_id', currentConvId || '');
    form.append('query', textToSend);
    form.append('preferred_lang', preferredLang);
    form.append('enable_sentiment', 'true');
    form.append('enable_multilingual', 'true');

    const data = await apiRequest('/multilingual/chat', {
      method: 'POST',
      body: form,
      isForm: true,
    });

    setMessages((prev) => [
      ...prev,
      {
        role: 'user',
        content: textToSend,
        language: data.language,
        sentiment: data.sentiment,
        pivotQuery: data.pivot_query,
        rewrittenQuery: data.rewritten_query,
        wasRewritten: data.was_rewritten,
      },
      {
        role: 'assistant',
        content: data.answer,
        targetLang: data.target_lang,
        activeEntities: data.active_entities || [],
        sources: data.sources || [],
        handoff: data.handoff_suggested,
      },
    ]);
  }

  async function handleSubmit(e, customText) {
    if (e) e.preventDefault();
    const q = (customText ?? input).trim();
    if (!q) return;
    setInput('');
    setLoading(true);
    try {
      await sendTurn(q);
    } catch (err) {
      setMessages((prev) => [...prev, { role: 'assistant', content: `Error: ${err.message}` }]);
    } finally {
      setLoading(false);
    }
  }

  async function runFiveTurnSwitchDemo() {
    setLoading(true);
    try {
      const res = await apiRequest('/conversations', { method: 'POST' });
      const cid = res.conversation_id;
      setConvId(cid);
      setMessages([]);
      for (const turnText of DEMO_SEQUENCE) {
        await sendTurn(turnText, cid);
      }
    } catch (err) {
      setMessages((prev) => [...prev, { role: 'assistant', content: `Demo error: ${err.message}` }]);
    } finally {
      setLoading(false);
    }
  }

  async function runDetectorSandbox(e) {
    if (e) e.preventDefault();
    if (!detectInput.trim()) return;
    const res = await apiRequest('/multilingual/detect', {
      method: 'POST',
      body: { text: detectInput, prior_langs: [] },
    });
    setDetectResult(res);
  }

  return (
    <div>
      <div className="hero-banner">
        <div>
          <span className="badge" style={{ background: 'rgba(255,255,255,0.2)', color: '#fff', marginBottom: 6 }}>
            Task 6 · Multilingual &amp; Cross-Lingual Conversational Assistant
          </span>
          <h1>5-Language Auto-Detection, Hinglish Code-Mixing &amp; Pivot RAG</h1>
          <p>
            Automatically identifies English, Hindi, Hinglish, Spanish, and French, masks product names during translation,
            resolves short ambiguous replies via a 3-turn Bayesian prior, and retains context across language switches.
          </p>
        </div>
        <div style={{ display: 'flex', gap: 8, alignItems: 'center', flexWrap: 'wrap' }}>
          <button
            className="btn"
            style={{ background: '#fff', color: '#0369a1', border: 'none' }}
            onClick={runFiveTurnSwitchDemo}
            disabled={loading}
          >
            ▶️ Run 5-Language Switch Demo
          </button>
          <button className="btn" style={{ background: 'rgba(255,255,255,0.16)', color: '#fff', border: 'none' }} onClick={initSession}>
            🆕 Reset
          </button>
        </div>
      </div>

      <div className="grid-main-side">
        <div className="card">
          <div className="card-header">
            <span className="card-title">Cross-Lingual Conversation Stream</span>
            <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
              <span style={{ fontSize: '0.8rem', color: 'var(--text-muted)' }}>Reply Language:</span>
              <select
                className="select"
                style={{ width: 'auto', padding: '0.35rem 0.7rem', fontSize: '0.82rem' }}
                value={preferredLang}
                onChange={(e) => setPreferredLang(e.target.value)}
              >
                <option value="auto">Auto (Match User)</option>
                <option value="en">🇬🇧 English</option>
                <option value="hi">🇮🇳 Hindi</option>
                <option value="hinglish">🇮🇳 Hinglish</option>
                <option value="es">🇪🇸 Spanish</option>
                <option value="fr">🇫🇷 French</option>
              </select>
            </div>
          </div>

          <div className="chip-row" style={{ marginBottom: 10 }}>
            {DEMO_SEQUENCE.map((t, idx) => (
              <button key={idx} className="chip" type="button" onClick={() => handleSubmit(null, t)}>
                {t}
              </button>
            ))}
          </div>

          <div className="chat-window">
            {messages.length === 0 && (
              <div style={{ color: 'var(--text-muted)', textAlign: 'center', marginTop: '4rem' }}>
                Click <strong>▶️ Run 5-Language Switch Demo</strong> in the banner above to watch the assistant switch
                EN → HI → Hinglish → ES → FR while keeping <code>SmartWidget Pro</code> in context!
              </div>
            )}
            {messages.map((m, i) => (
              <div key={i} className={`chat-msg ${m.role}`}>
                <div className="chat-avatar">{m.role === 'user' ? '🧑' : '🌐'}</div>
                <div className="chat-bubble">
                  <div>{m.content}</div>
                  {m.role === 'user' && m.language && (
                    <div style={{ marginTop: 8, background: 'rgba(0,0,0,0.18)', padding: '6px 10px', borderRadius: 8, fontSize: '0.76rem' }}>
                      <div>
                        <strong>{FLAGS[m.language.primary] || m.language.primary}</strong> ({(m.language.confidence * 100).toFixed(0)}%)
                        {m.language.is_mixed && ' · ⚡ CODE-MIXED'}
                        {m.sentiment && ` · Sentiment: ${m.sentiment.label.toUpperCase()}`}
                      </div>
                      <div className="mono" style={{ marginTop: 3, opacity: 0.92 }}>
                        Pivot (EN): &quot;{m.pivotQuery}&quot;
                      </div>
                      {m.wasRewritten && (
                        <div className="mono" style={{ marginTop: 2, color: '#bae6fd' }}>
                          🔄 Cross-Lingual Pronoun Rewrite: &quot;{m.rewrittenQuery}&quot;
                        </div>
                      )}
                    </div>
                  )}
                  {m.role === 'assistant' && (
                    <div style={{ marginTop: 8, borderTop: '1px solid var(--border-color)', paddingTop: 6, fontSize: '0.75rem', color: 'var(--text-muted)', display: 'flex', justifyContent: 'space-between', flexWrap: 'wrap', gap: 6 }}>
                      <span>Target: <strong>{FLAGS[m.targetLang] || m.targetLang}</strong></span>
                      {m.activeEntities?.length > 0 && (
                        <span className="mono">Active Entity Retained: <strong>{m.activeEntities.join(', ')}</strong></span>
                      )}
                    </div>
                  )}
                </div>
              </div>
            ))}
          </div>

          <form className="chat-composer" onSubmit={handleSubmit}>
            <input
              className="input"
              placeholder="Write in English, हिंदी, Hinglish, Español, or Français..."
              value={input}
              onChange={(e) => setInput(e.target.value)}
            />
            <button className="btn btn-primary" type="submit" disabled={loading}>
              {loading ? 'Translating & Reasoning...' : 'Send'}
            </button>
          </form>
        </div>

        <div style={{ display: 'flex', flexDirection: 'column', gap: '1.25rem' }}>
          <div className="card">
            <div className="card-title" style={{ marginBottom: 8 }}>🔍 Language &amp; Code-Mix Inspector</div>
            <form onSubmit={runDetectorSandbox} style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
              <textarea
                className="textarea"
                rows={3}
                value={detectInput}
                onChange={(e) => setDetectInput(e.target.value)}
              />
              <button className="btn btn-sm btn-primary" type="submit">Detect Language &amp; Segments</button>
            </form>
            {detectResult && (
              <div className="alert" style={{ marginTop: 10, fontSize: '0.8rem' }}>
                <div><strong>Primary:</strong> {FLAGS[detectResult.primary] || detectResult.primary} ({(detectResult.confidence * 100).toFixed(0)}%)</div>
                <div><strong>Script:</strong> {detectResult.script} · <strong>Mixed:</strong> {String(detectResult.is_mixed)}</div>
                <div style={{ marginTop: 6 }}>
                  <strong>Segments:</strong>
                  <div className="chip-row">
                    {(detectResult.segments || []).map((s, idx) => (
                      <span key={idx} className="badge mono">[{s.lang}] {s.text}</span>
                    ))}
                  </div>
                </div>
              </div>
            )}
          </div>

          <div className="card">
            <div className="card-title" style={{ marginBottom: 8 }}>🛡️ Cross-Lingual Architecture</div>
            <ul style={{ fontSize: '0.82rem', color: 'var(--text-secondary)', paddingLeft: 18, display: 'flex', flexDirection: 'column', gap: 6 }}>
              <li><strong>Protected Spans:</strong> Product names (<code>SmartWidget Pro</code>) and model codes (<code>SW-200</code>) are masked as <code>__SPAN_0__</code> before translation.</li>
              <li><strong>3-Turn Bayesian Prior:</strong> Short ambiguous tokens (<code>&quot;no&quot;</code>, <code>&quot;ok&quot;</code>, <code>&quot;si&quot;</code>) inherit prior weights from the last 3 turns.</li>
              <li><strong>English Pivot Memory:</strong> Every turn stores <code>pivot_en</code> in PostgreSQL <code>JSONB</code> so pronoun rewriting works seamlessly across language switches.</li>
            </ul>
          </div>
        </div>
      </div>
    </div>
  );
}
