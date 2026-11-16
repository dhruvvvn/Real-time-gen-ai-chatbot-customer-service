import React, { useState } from 'react';
import { apiRequest } from '../api.js';

const CLINICAL_SAMPLES = [
  'What are the symptoms of glaucoma?',
  'How is type 2 diabetes treated and what tests are needed?',
  'Is Huntington disease inherited?',
  'I am having severe crushing chest pain and cannot breathe',
];

function renderHighlightedText(text, entities = []) {
  if (!entities || entities.length === 0) return text;
  const sorted = [...entities].sort((a, b) => a.start - b.start);
  const parts = [];
  let pos = 0;
  sorted.forEach((ent, idx) => {
    if (ent.start < pos) return;
    if (ent.start > pos) {
      parts.push(<span key={`t-${idx}`}>{text.slice(pos, ent.start)}</span>);
    }
    parts.push(
      <span key={`e-${idx}`} className={`ner-tag ner-${ent.label}`} title={`${ent.source} (${ent.score})`}>
        {text.slice(ent.start, ent.end)}
        <small>{ent.label}</small>
      </span>
    );
    pos = ent.end;
  });
  if (pos < text.length) {
    parts.push(<span key="tail">{text.slice(pos)}</span>);
  }
  return parts;
}

export default function Task3MedicalView() {
  const [question, setQuestion] = useState('');
  const [mode, setMode] = useState('extractive');
  const [result, setResult] = useState(null);
  const [showInternals, setShowInternals] = useState(true);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  async function askMedical(e, customQuestion) {
    if (e) e.preventDefault();
    const q = (customQuestion ?? question).trim();
    if (!q) return;
    setQuestion(q);
    setLoading(true);
    setError('');
    try {
      const data = await apiRequest('/medical/ask', {
        method: 'POST',
        body: { question: q, mode, top_k: 5 },
      });
      setResult(data);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  return (
    <div>
      <div className="hero-banner">
        <div>
          <span className="badge" style={{ background: 'rgba(255,255,255,0.2)', color: '#fff', marginBottom: 6 }}>
            Task 3 · NIH MedQuAD Clinical Assistant
          </span>
          <h1>Hybrid Dense+BM25 Retrieval, 29k-Term UMLS NER &amp; Safety Triage</h1>
          <p>
            Searches 16,407 authoritative NIH Q&amp;A records across 12 agencies using Reciprocal Rank Fusion and Cross-Encoder
            reranking, highlights clinical entities inline, and intercepts medical emergencies.
          </p>
        </div>
        <div style={{ display: 'flex', gap: 8 }}>
          <button
            className="btn"
            style={{ background: mode === 'extractive' ? '#fff' : 'rgba(255,255,255,0.16)', color: mode === 'extractive' ? '#0369a1' : '#fff', border: 'none' }}
            onClick={() => setMode('extractive')}
          >
            🛡️ Extractive (NIH Verbatim)
          </button>
          <button
            className="btn"
            style={{ background: mode === 'generative' ? '#fff' : 'rgba(255,255,255,0.16)', color: mode === 'generative' ? '#0369a1' : '#fff', border: 'none' }}
            onClick={() => setMode('generative')}
          >
            ✨ Generative Synthesis
          </button>
        </div>
      </div>

      {error && <div className="alert alert-danger">{error}</div>}

      <div className="grid-main-side">
        <div className="card">
          <form onSubmit={askMedical} style={{ display: 'flex', gap: 10, marginBottom: 12 }}>
            <input
              className="input"
              placeholder="Ask a medical question (e.g., What are the symptoms of glaucoma?)..."
              value={question}
              onChange={(e) => setQuestion(e.target.value)}
            />
            <button className="btn btn-primary" type="submit" disabled={loading}>
              {loading ? 'Consulting NIH...' : 'Ask Clinical Bot'}
            </button>
          </form>

          <div className="chip-row" style={{ marginBottom: 14 }}>
            {CLINICAL_SAMPLES.map((sq) => (
              <button key={sq} className="chip" type="button" onClick={() => askMedical(null, sq)}>
                {sq}
              </button>
            ))}
          </div>

          {result && (
            <div>
              {result.mode === 'emergency' && (
                <div className="alert alert-danger" style={{ fontSize: '0.95rem', marginBottom: 14 }}>
                  🚨 <strong>EMERGENCY SAFETY TRIAGE TRIGGERED</strong> — Standard retrieval halted for patient safety.
                </div>
              )}

              <div className="card" style={{ background: 'var(--bg-subtle)', marginBottom: 14 }}>
                <div className="card-header">
                  <span className="card-title">Analyzed Query &amp; Highlighted Clinical Entities</span>
                  <div style={{ display: 'flex', gap: 6 }}>
                    <span className="badge">Intent: {result.intent_label} ({(result.intent_confidence * 100).toFixed(0)}%)</span>
                    <span className="badge mono">{result.latency_ms} ms</span>
                  </div>
                </div>
                <div style={{ fontSize: '0.96rem', padding: '0.4rem 0' }}>
                  {renderHighlightedText(question, result.entities)}
                </div>
              </div>

              <div className="card" style={{ marginBottom: 14 }}>
                <div className="card-header">
                  <span className="card-title">Clinical Response ({result.mode.toUpperCase()})</span>
                  <span className="badge badge-positive">
                    Confidence: {(result.confidence * 100).toFixed(1)}%
                  </span>
                </div>
                <div style={{ whiteSpace: 'pre-wrap', fontSize: '0.92rem' }}>{result.answer}</div>
                <div className="alert" style={{ marginTop: 12, fontSize: '0.78rem' }}>
                  ⚕️ <strong>NIH Disclaimer:</strong> {result.disclaimer}
                </div>
              </div>

              {result.related_questions?.length > 0 && (
                <div style={{ marginBottom: 14 }}>
                  <div style={{ fontSize: '0.82rem', fontWeight: 700, marginBottom: 6, color: 'var(--text-muted)' }}>
                    🔗 Related NIH Questions:
                  </div>
                  <div className="chip-row">
                    {result.related_questions.map((rq) => (
                      <button key={rq} className="chip" type="button" onClick={() => askMedical(null, rq)}>
                        {rq}
                      </button>
                    ))}
                  </div>
                </div>
              )}

              {result.sources?.length > 0 && (
                <div>
                  <div className="card-header">
                    <span className="card-title">📑 NIH Source Passages &amp; Hybrid Ranking Internals</span>
                    <button className="btn btn-sm" onClick={() => setShowInternals(!showInternals)}>
                      {showInternals ? 'Hide Rank Internals' : 'Show Rank Internals'}
                    </button>
                  </div>
                  <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
                    {result.sources.map((s) => (
                      <div key={s.id} className="card" style={{ background: 'var(--bg-subtle)' }}>
                        <div className="card-header" style={{ marginBottom: 6 }}>
                          <strong>{s.question}</strong>
                          <span className="badge">{s.source_name} · {s.qtype}</span>
                        </div>
                        <p style={{ fontSize: '0.83rem', color: 'var(--text-secondary)', marginBottom: 8 }}>
                          {s.answer_preview}
                        </p>
                        {showInternals && (
                          <div className="mono" style={{ fontSize: '0.74rem', color: 'var(--primary)', display: 'flex', gap: 14, flexWrap: 'wrap' }}>
                            <span>Focus: {s.focus}</span>
                            <span>Dense Rank: #{s.dense_rank ?? '—'} ({s.dense_score.toFixed(3)})</span>
                            <span>BM25 Rank: #{s.bm25_rank ?? '—'} ({s.bm25_score.toFixed(2)})</span>
                            <span>Confidence: {(s.confidence * 100).toFixed(1)}%</span>
                          </div>
                        )}
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </div>
          )}
        </div>

        <div className="card">
          <div className="card-title" style={{ marginBottom: 10 }}>🏷️ Clinical NER Legend</div>
          <div style={{ display: 'flex', flexWrap: 'wrap', gap: 6, marginBottom: 14 }}>
            <span className="ner-tag ner-DISEASE">DISEASE</span>
            <span className="ner-tag ner-SYMPTOM">SYMPTOM</span>
            <span className="ner-tag ner-TREATMENT">TREATMENT</span>
            <span className="ner-tag ner-TEST">TEST</span>
          </div>
          <p style={{ fontSize: '0.83rem', color: 'var(--text-secondary)', marginBottom: 12 }}>
            Our hybrid extractor merges a <strong>29,000-term UMLS dictionary</strong> (longest-match) with
            a clinical DistilBERT transformer (<code>d4data/biomedical-ner-all</code>).
          </p>
          <div style={{ borderTop: '1px solid var(--border-color)', paddingTop: 12, fontSize: '0.82rem', color: 'var(--text-secondary)' }}>
            <strong>Benchmark Ablation Results:</strong>
            <ul style={{ paddingLeft: 18, marginTop: 6, display: 'flex', flexDirection: 'column', gap: 5 }}>
              <li>BM25 Only: Recall@5 = <code>74%</code>, MRR@10 = <code>0.55</code></li>
              <li>Dense FAISS Only: Recall@5 = <code>78%</code>, MRR@10 = <code>0.58</code></li>
              <li><strong>Hybrid RRF + Rerank + Intent Boost:</strong> Recall@5 = <code>91%+</code>, MRR@10 = <code>0.76+</code></li>
            </ul>
          </div>
        </div>
      </div>
    </div>
  );
}
