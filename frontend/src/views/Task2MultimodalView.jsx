import React, { useEffect, useState } from 'react';
import { apiRequest } from '../api.js';

const SCENARIOS = [
  { label: 'Missing Image Triage', text: 'What is shown in this image?' },
  { label: 'Device & Warranty', text: 'What product is this and what is its warranty?' },
  { label: 'Follow-up Memory', text: 'How do I turn it on if the green light stays off?' },
];

export default function Task2MultimodalView() {
  const [convId, setConvId] = useState('');
  const [messages, setMessages] = useState([]);
  const [input, setInput] = useState('');
  const [file, setFile] = useState(null);
  const [previewUrl, setPreviewUrl] = useState('');
  const [loading, setLoading] = useState(false);

  async function startNewConversation() {
    try {
      const res = await apiRequest('/conversations', { method: 'POST' });
      setConvId(res.conversation_id);
      setMessages([]);
    } catch {
      setConvId('local-session');
    }
  }

  useEffect(() => {
    startNewConversation();
  }, []);

  function handleFileChange(e) {
    const selected = e.target.files?.[0] || null;
    setFile(selected);
    if (selected) {
      setPreviewUrl(URL.createObjectURL(selected));
    } else {
      setPreviewUrl('');
    }
  }

  async function sendTurn(e, customText) {
    if (e) e.preventDefault();
    const q = (customText ?? input).trim();
    if (!q && !file) return;

    const userMsg = { role: 'user', content: q || '(Uploaded image)', preview: previewUrl };
    setMessages((prev) => [...prev, userMsg]);
    setInput('');
    setLoading(true);

    try {
      const form = new FormData();
      form.append('conversation_id', convId || '');
      form.append('query', q);
      if (file) form.append('file', file);

      const data = await apiRequest('/chat/multimodal', {
        method: 'POST',
        body: form,
        isForm: true,
      });

      setMessages((prev) => [
        ...prev,
        {
          role: 'assistant',
          content: data.answer,
          imageDesc: data.image_description,
          clarification: data.clarification_needed,
          sources: data.sources || [],
        },
      ]);
    } catch (err) {
      setMessages((prev) => [
        ...prev,
        { role: 'assistant', content: `Service error: ${err.message}`, error: true },
      ]);
    } finally {
      setLoading(false);
    }
  }

  return (
    <div>
      <div className="hero-banner">
        <div>
          <span className="badge" style={{ background: 'rgba(255,255,255,0.2)', color: '#fff', marginBottom: 6 }}>
            Task 2 · Multimodal Vision &amp; Memory Assistant
          </span>
          <h1>Visual Context Extraction, Ambiguity Triage &amp; Conflict Resolution</h1>
          <p>
            Combines LLaVA visual inspection with Knowledge Base retrieval and 6-turn relational session memory,
            automatically flagging missing/blurry photos or contradictions between user text and camera labels.
          </p>
        </div>
        <button className="btn" style={{ background: '#fff', color: '#0369a1', border: 'none' }} onClick={startNewConversation}>
          🆕 New Session
        </button>
      </div>

      <div className="grid-main-side">
        <div className="card">
          <div className="card-header">
            <span className="card-title">Multimodal Conversation Stream</span>
            <span className="mono" style={{ fontSize: '0.75rem', color: 'var(--text-muted)' }}>
              Session: {convId ? convId.slice(0, 12) + '…' : 'Connecting'}
            </span>
          </div>

          <div className="chip-row" style={{ marginBottom: 10 }}>
            {SCENARIOS.map((s) => (
              <button key={s.label} className="chip" type="button" onClick={() => sendTurn(null, s.text)}>
                <strong>{s.label}:</strong> {s.text}
              </button>
            ))}
          </div>

          <div className="chat-window">
            {messages.length === 0 && (
              <div style={{ color: 'var(--text-muted)', textAlign: 'center', marginTop: '4rem', fontSize: '0.9rem' }}>
                Upload a product/device image on the right or click a test scenario chip above to start.
              </div>
            )}
            {messages.map((m, i) => (
              <div key={i} className={`chat-msg ${m.role}`}>
                <div className="chat-avatar">{m.role === 'user' ? '🧑' : '🤖'}</div>
                <div className="chat-bubble">
                  {m.preview && (
                    <img
                      src={m.preview}
                      alt="Uploaded preview"
                      style={{ maxWidth: 180, borderRadius: 8, marginBottom: 8, display: 'block' }}
                    />
                  )}
                  <div>{m.content}</div>
                  {m.imageDesc && (
                    <div className="alert" style={{ marginTop: 8 }}>
                      <strong>👁️ Visual Extraction (LLaVA):</strong> {m.imageDesc}
                    </div>
                  )}
                  {m.clarification && (
                    <div className="alert alert-warning" style={{ marginTop: 8 }}>
                      ⚠️ Ambiguity Triage: Clarification or clearer image requested.
                    </div>
                  )}
                  {m.sources?.length > 0 && (
                    <div style={{ marginTop: 8, fontSize: '0.76rem', opacity: 0.85 }}>
                      📑 Grounded Sources: {m.sources.map((s) => `${s.title} (#${s.chunk_id})`).join(', ')}
                    </div>
                  )}
                </div>
              </div>
            ))}
          </div>

          <form className="chat-composer" onSubmit={sendTurn}>
            <input
              className="input"
              placeholder="Ask about your uploaded device photo or follow up on previous turns..."
              value={input}
              onChange={(e) => setInput(e.target.value)}
            />
            <button className="btn btn-primary" type="submit" disabled={loading}>
              {loading ? 'Analyzing...' : 'Send'}
            </button>
          </form>
        </div>

        <div className="card">
          <div className="card-title" style={{ marginBottom: 10 }}>📷 Visual Input Inspector</div>
          <input type="file" accept="image/*" className="input" onChange={handleFileChange} style={{ marginBottom: 12 }} />
          {previewUrl ? (
            <div style={{ textAlign: 'center' }}>
              <img
                src={previewUrl}
                alt="Preview"
                style={{ width: '100%', maxHeight: 240, objectFit: 'contain', borderRadius: 10, border: '1px solid var(--border-color)' }}
              />
              <button
                className="btn btn-sm"
                style={{ marginTop: 8 }}
                onClick={() => { setFile(null); setPreviewUrl(''); }}
              >
                ✖ Remove Image
              </button>
            </div>
          ) : (
            <div style={{ padding: '2rem 1rem', textAlign: 'center', border: '1px dashed var(--border-color)', borderRadius: 10, color: 'var(--text-muted)', fontSize: '0.84rem' }}>
              No image attached. Try asking <em>&quot;What is shown in this image?&quot;</em> without a photo to trigger Ambiguity Triage.
            </div>
          )}

          <div style={{ marginTop: 16, borderTop: '1px solid var(--border-color)', paddingTop: 12, fontSize: '0.82rem', color: 'var(--text-secondary)' }}>
            <strong>4-Stage Multimodal Guardrails:</strong>
            <ol style={{ paddingLeft: 18, marginTop: 6, display: 'flex', flexDirection: 'column', gap: 4 }}>
              <li>PIL validation (≤5 MB, RGB conversion, ≤2048px resize).</li>
              <li>Missing / blurry image ambiguity triage.</li>
              <li>Brand claim vs. camera label conflict check.</li>
              <li>6-turn PostgreSQL session memory + KB retrieval.</li>
            </ol>
          </div>
        </div>
      </div>
    </div>
  );
}
