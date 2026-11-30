import React, { useEffect, useState } from 'react';
import { apiRequest } from '../api.js';
import Icon from '../icons.jsx';

const CLINICAL_QUERIES = [
  'What are the symptoms of glaucoma?',
  'How is type 2 diabetes treated and what tests are recommended?',
  'What causes high blood pressure and how can it be prevented?',
  'Is Huntington disease inherited?',
];

function highlightEntities(text, entities = []) {
  if (!entities || !entities.length) return text;
  const sorted = [...entities].sort((a, b) => a.start - b.start);
  const out = [];
  let pos = 0;
  sorted.forEach((e, i) => {
    if (e.start < pos) return;
    if (e.start > pos) out.push(<span key={`t-${i}`}>{text.slice(pos, e.start)}</span>);
    out.push(
      <span key={`e-${i}`} className={`ner-tag ner-${e.label}`}>
        {text.slice(e.start, e.end)}
        <small>{e.label}</small>
      </span>
    );
    pos = e.end;
  });
  if (pos < text.length) out.push(<span key="end">{text.slice(pos)}</span>);
  return out;
}

export default function DiagnosticsTriagePage() {
  const [section, setSection] = useState('encyclopedia'); // 'encyclopedia' | 'visual'
  const [question, setQuestion] = useState('');
  const [mode, setMode] = useState('extractive');
  const [medResult, setMedResult] = useState(null);
  const [convId, setConvId] = useState('');
  const [visualTurns, setVisualTurns] = useState([]);
  const [visualInput, setVisualInput] = useState('');
  const [file, setFile] = useState(null);
  const [preview, setPreview] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  useEffect(() => {
    apiRequest('/conversations', { method: 'POST' })
      .then((r) => setConvId(r.conversation_id))
      .catch(() => setConvId('local-diag'));
  }, []);

  async function askEncyclopedia(e, preset) {
    if (e) e.preventDefault();
    const q = (preset ?? question).trim();
    if (!q) return;
    setQuestion(q);
    setLoading(true);
    setError('');
    try {
      const data = await apiRequest('/medical/ask', {
        method: 'POST',
        body: { question: q, mode, top_k: 5 },
      });
      setMedResult(data);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  async function sendVisualQuery(e, preset) {
    if (e) e.preventDefault();
    const q = (preset ?? visualInput).trim();
    if (!q && !file) return;
    setVisualTurns((prev) => [...prev, { role: 'user', content: q || 'Uploaded image for inspection', preview }]);
    setVisualInput('');
    setLoading(true);
    setError('');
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

      setVisualTurns((prev) => [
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
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  return (
    <div>
      <div className="section-heading">
        <div>
          <h2>Clinical Symptom Encyclopedia &amp; Visual Device Inspection</h2>
          <p>Evidence-based NIH clinical reference answers and visual medical device/label verification.</p>
        </div>
      </div>

      {error && <div className="callout callout-danger">{error}</div>}

      <div className="subtabs">
        <button className={`subtab-btn ${section === 'encyclopedia' ? 'active' : ''}`} onClick={() => setSection('encyclopedia')}>
          Clinical Medical Encyclopedia (NIH Reference)
        </button>
        <button className={`subtab-btn ${section === 'visual' ? 'active' : ''}`} onClick={() => setSection('visual')}>
          Visual Device &amp; Label Inspection Desk
        </button>
      </div>

      {section === 'encyclopedia' ? (
        <div className="grid-main-aside">
          <div className="card">
            <form onSubmit={askEncyclopedia} style={{ display: 'flex', gap: 10, marginBottom: 12 }}>
              <input
                className="input"
                value={question}
                onChange={(e) => setQuestion(e.target.value)}
                placeholder="Enter a disease, symptom, diagnostic test, or treatment question..."
              />
              <button className="btn btn-primary" type="submit" disabled={loading}>
                <Icon name="search" size={16} />
                <span>{loading ? 'Consulting...' : 'Search Clinical Reference'}</span>
              </button>
            </form>

            <div style={{ display: 'flex', flexWrap: 'wrap', gap: 6, marginBottom: 14 }}>
              {CLINICAL_QUERIES.map((cq) => (
                <button key={cq} type="button" className="btn btn-sm" onClick={() => askEncyclopedia(null, cq)}>
                  {cq}
                </button>
              ))}
            </div>

            {medResult && (
              <div>
                {medResult.mode === 'emergency' && (
                  <div className="callout callout-danger">
                    CRITICAL MEDICAL ALERT: Please contact Emergency Helpline 1800-000-0108 or 108 / 112 immediately.
                  </div>
                )}

                <div className="card" style={{ background: 'var(--bg-muted)', marginBottom: 12 }}>
                  <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: 6 }}>
                    <strong>Detected Clinical Terms &amp; Question Category</strong>
                    <span className="pill-badge">Category: {medResult.intent_label}</span>
                  </div>
                  <div style={{ fontSize: '0.94rem' }}>{highlightEntities(question, medResult.entities)}</div>
                </div>

                <div className="card" style={{ marginBottom: 12 }}>
                  <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: 8 }}>
                    <strong>Authoritative Clinical Information</strong>
                    <span className="pill-badge pill-positive">Match Confidence: {(medResult.confidence * 100).toFixed(1)}%</span>
                  </div>
                  <div style={{ whiteSpace: 'pre-wrap', fontSize: '0.9rem' }}>{medResult.answer}</div>
                  <div className="callout" style={{ marginTop: 12, fontSize: '0.78rem' }}>
                    <strong>Medical Disclaimer:</strong> {medResult.disclaimer}
                  </div>
                </div>

                {medResult.sources?.length > 0 && (
                  <div>
                    <h4 style={{ fontSize: '0.84rem', marginBottom: 8, color: 'var(--text-muted)' }}>
                      Referenced NIH Clinical Sources ({medResult.sources.length})
                    </h4>
                    <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
                      {medResult.sources.map((s) => (
                        <div key={s.id} className="card" style={{ background: 'var(--bg-muted)', padding: '0.85rem 1rem' }}>
                          <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: 4 }}>
                            <strong>{s.question}</strong>
                            <span className="pill-badge">{s.source_name}</span>
                          </div>
                          <p style={{ fontSize: '0.82rem', color: 'var(--text-secondary)' }}>{s.answer_preview}</p>
                        </div>
                      ))}
                    </div>
                  </div>
                )}
              </div>
            )}
          </div>

          <div className="card">
            <h3 style={{ fontSize: '1rem', marginBottom: 10 }}>Clinical Term Highlighting</h3>
            <div style={{ display: 'flex', flexWrap: 'wrap', gap: 6, marginBottom: 12 }}>
              <span className="ner-tag ner-DISEASE">DISEASE</span>
              <span className="ner-tag ner-SYMPTOM">SYMPTOM</span>
              <span className="ner-tag ner-TREATMENT">TREATMENT</span>
              <span className="ner-tag ner-TEST">TEST</span>
            </div>
            <p style={{ fontSize: '0.83rem', color: 'var(--text-secondary)', marginBottom: 12 }}>
              Questions are cross-checked against 16,407 National Institutes of Health (NIH) records and 29,000+ UMLS
              medical concepts.
            </p>
            <div style={{ display: 'flex', gap: 6 }}>
              <button className={`btn btn-sm ${mode === 'extractive' ? 'btn-primary' : ''}`} onClick={() => setMode('extractive')}>
                Verbatim NIH Mode
              </button>
              <button className={`btn btn-sm ${mode === 'generative' ? 'btn-primary' : ''}`} onClick={() => setMode('generative')}>
                Summarized Mode
              </button>
            </div>
          </div>
        </div>
      ) : (
        <div className="grid-main-aside">
          <div className="card">
            <div className="conv-stream">
              {visualTurns.length === 0 && (
                <div style={{ textAlign: 'center', color: 'var(--text-muted)', marginTop: '3.5rem', fontSize: '0.88rem' }}>
                  Upload a photo of a medical device, label, or equipment indicator on the right and ask a question.
                </div>
              )}
              {visualTurns.map((m, idx) => (
                <div key={idx} className={`conv-row ${m.role}`}>
                  <div className="conv-bubble">
                    {m.preview && (
                      <img src={m.preview} alt="Uploaded" style={{ maxWidth: 160, borderRadius: 6, marginBottom: 6, display: 'block' }} />
                    )}
                    <div>{m.content}</div>
                    {m.imageDesc && (
                      <div className="callout" style={{ marginTop: 8 }}>
                        <strong>Visual Inspection Summary:</strong> {m.imageDesc}
                      </div>
                    )}
                    {m.clarification && (
                      <div className="callout callout-danger" style={{ marginTop: 8 }}>
                        Clarification Required: Please provide a clearer, well-lit image.
                      </div>
                    )}
                  </div>
                </div>
              ))}
            </div>

            <form onSubmit={sendVisualQuery} style={{ display: 'flex', gap: 8 }}>
              <input
                className="input"
                value={visualInput}
                onChange={(e) => setVisualInput(e.target.value)}
                placeholder="Ask about the uploaded equipment photo or follow up..."
              />
              <button className="btn btn-primary" type="submit" disabled={loading}>
                <Icon name="send" size={16} />
                <span>Send</span>
              </button>
            </form>
          </div>

          <div className="card">
            <h3 style={{ fontSize: '1rem', marginBottom: 10 }}>Attach Device / Label Photo</h3>
            <input
              type="file"
              accept="image/*"
              className="input"
              style={{ marginBottom: 10 }}
              onChange={(e) => {
                const f = e.target.files?.[0] || null;
                setFile(f);
                setPreview(f ? URL.createObjectURL(f) : '');
              }}
            />
            {preview && (
              <div style={{ textAlign: 'center' }}>
                <img src={preview} alt="Preview" style={{ width: '100%', maxHeight: 210, objectFit: 'contain', borderRadius: 8 }} />
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
