import React, { useState } from 'react';
import { apiRequest } from '../api.js';
import Icon from '../icons.jsx';

const RESEARCH_TOPICS = [
  'How does retrieval-augmented generation reduce hallucinations in clinical decision support?',
  'Compare graph neural networks and transformers for molecular property prediction',
  'Summarize the first paper',
];

const CATEGORY_COLORS = {
  'cs.CL': '#0066a2',
  'cs.LG': '#00897b',
  'cs.CV': '#2563eb',
  'cs.AI': '#d97706',
  'cs.IR': '#dc2626',
  'cs.NE': '#7c3aed',
};

export default function MedicalResearchPage() {
  const [tab, setTab] = useState('dialogue');
  const [depth, setDepth] = useState('intermediate');
  const [sessionId, setSessionId] = useState(null);
  const [input, setInput] = useState('');
  const [turns, setTurns] = useState([]);
  const [searchQuery, setSearchQuery] = useState('medical imaging deep learning');
  const [papers, setPapers] = useState([]);
  const [selectedPaper, setSelectedPaper] = useState(null);
  const [mapPoints, setMapPoints] = useState([]);
  const [graphNodes, setGraphNodes] = useState([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  async function askResearchBot(e, preset) {
    if (e) e.preventDefault();
    const msg = (preset ?? input).trim();
    if (!msg) return;
    setInput('');
    setTurns((prev) => [...prev, { role: 'user', content: msg }]);
    setLoading(true);
    setError('');
    try {
      const res = await apiRequest('/arxiv/chat', {
        method: 'POST',
        body: { message: msg, session_id: sessionId, level: depth, top_k: 4 },
      });
      setSessionId(res.session_id);
      setTurns((prev) => [
        ...prev,
        {
          role: 'assistant',
          content: res.answer,
          rewritten: res.rewritten_query,
          papers: res.papers || [],
        },
      ]);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  async function searchLiterature(e) {
    if (e) e.preventDefault();
    if (!searchQuery.trim()) return;
    setLoading(true);
    setError('');
    try {
      const res = await apiRequest('/arxiv/search', {
        method: 'POST',
        body: { query: searchQuery, top_k: 8 },
      });
      setPapers(res.results || []);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  async function inspectPaper(arxivId, forcedDepth = null) {
    setLoading(true);
    try {
      const res = await apiRequest(`/arxiv/paper/${encodeURIComponent(arxivId)}/summary?level=${forcedDepth || depth}`);
      setSelectedPaper(res);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  async function loadClusterMap(e) {
    if (e) e.preventDefault();
    setLoading(true);
    setError('');
    try {
      const [mRes, gRes] = await Promise.all([
        apiRequest('/arxiv/map', { method: 'POST', body: { query: searchQuery, top_k: 60 } }),
        apiRequest('/arxiv/concepts/graph', { method: 'POST', body: { query: searchQuery, top_k: 40 } }),
      ]);
      setMapPoints(mRes.points || []);
      setGraphNodes(gRes.nodes || []);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  function renderClusterSvg() {
    if (!mapPoints.length) return null;
    const xs = mapPoints.map((p) => p.x);
    const ys = mapPoints.map((p) => p.y);
    const minX = Math.min(...xs), maxX = Math.max(...xs) || 1;
    const minY = Math.min(...ys), maxY = Math.max(...ys) || 1;
    return (
      <svg viewBox="0 0 640 320" style={{ width: '100%', height: 300, background: 'var(--bg-muted)', borderRadius: 10, border: '1px solid var(--border)' }}>
        {mapPoints.map((pt, idx) => {
          const cx = 35 + ((pt.x - minX) / (maxX - minX || 1)) * 570;
          const cy = 25 + ((pt.y - minY) / (maxY - minY || 1)) * 270;
          const cat = pt.primary_category || pt.category || 'cs.AI';
          const color = CATEGORY_COLORS[cat] || '#0066a2';
          return (
            <circle key={idx} cx={cx} cy={cy} r={6} fill={color} fillOpacity={0.82} stroke="#fff" strokeWidth={1.4}>
              <title>{`[${pt.id}] ${pt.title} (${cat}, ${pt.year})`}</title>
            </circle>
          );
        })}
      </svg>
    );
  }

  return (
    <div>
      <div className="section-heading">
        <div>
          <h2>Sumitra Institute of Medical &amp; Computational Research</h2>
          <p>Search 60,000 peer-reviewed scientific preprints, extract study metrics, and explore topic clusters.</p>
        </div>
        <div style={{ display: 'flex', gap: 6 }}>
          {['beginner', 'intermediate', 'expert'].map((lvl) => (
            <button
              key={lvl}
              className={`btn btn-sm ${depth === lvl ? 'btn-primary' : ''}`}
              style={{ textTransform: 'capitalize' }}
              onClick={() => {
                setDepth(lvl);
                if (selectedPaper?.arxiv_id || selectedPaper?.id) {
                  inspectPaper(selectedPaper.arxiv_id || selectedPaper.id, lvl);
                }
              }}
            >
              {lvl} View
            </button>
          ))}
        </div>
      </div>

      {error && <div className="callout callout-danger">{error}</div>}

      <div className="subtabs">
        <button className={`subtab-btn ${tab === 'dialogue' ? 'active' : ''}`} onClick={() => setTab('dialogue')}>
          Research Literature Assistant
        </button>
        <button className={`subtab-btn ${tab === 'archive' ? 'active' : ''}`} onClick={() => { setTab('archive'); if (!papers.length) searchLiterature(); }}>
          Publication Archive &amp; Findings Extractor
        </button>
        <button className={`subtab-btn ${tab === 'clusters' ? 'active' : ''}`} onClick={() => { setTab('clusters'); if (!mapPoints.length) loadClusterMap(); }}>
          Research Topic Cluster Map
        </button>
      </div>

      {tab === 'dialogue' && (
        <div className="grid-main-aside">
          <div className="card">
            <div style={{ display: 'flex', flexWrap: 'wrap', gap: 6, marginBottom: 12 }}>
              {RESEARCH_TOPICS.map((t) => (
                <button key={t} type="button" className="btn btn-sm" onClick={() => askResearchBot(null, t)}>
                  {t}
                </button>
              ))}
            </div>

            <div className="conv-stream">
              {turns.length === 0 && (
                <div style={{ textAlign: 'center', color: 'var(--text-muted)', marginTop: '3.5rem', fontSize: '0.88rem' }}>
                  Ask a scientific or biomedical computing question above.
                </div>
              )}
              {turns.map((m, i) => (
                <div key={i} className={`conv-row ${m.role}`}>
                  <div className="conv-bubble">
                    <div>{m.content}</div>
                    {m.papers?.length > 0 && (
                      <div style={{ marginTop: 8, paddingTop: 6, borderTop: '1px solid var(--border)', fontSize: '0.76rem' }}>
                        <strong>Referenced Publications:</strong>
                        {m.papers.map((p, idx) => (
                          <div key={p.id}>[{idx + 1}] ID:{p.id} — {p.title} ({p.year})</div>
                        ))}
                      </div>
                    )}
                  </div>
                </div>
              ))}
            </div>

            <form onSubmit={askResearchBot} style={{ display: 'flex', gap: 8 }}>
              <input
                className="input"
                value={input}
                onChange={(e) => setInput(e.target.value)}
                placeholder="Ask about study methodologies, datasets, or follow-up questions..."
              />
              <button className="btn btn-primary" type="submit" disabled={loading}>
                <Icon name="send" size={16} />
                <span>Ask</span>
              </button>
            </form>
          </div>

          <div className="card">
            <h3 style={{ fontSize: '1rem', marginBottom: 8 }}>Academic Synthesis Depth</h3>
            <p style={{ fontSize: '0.83rem', color: 'var(--text-secondary)' }}>
              Switch between <strong>Beginner</strong> (patient/student overview), <strong>Intermediate</strong> (clinical resident summary),
              and <strong>Expert</strong> (principal investigator technical critique).
            </p>
          </div>
        </div>
      )}

      {tab === 'archive' && (
        <div className="grid-main-aside">
          <div className="card">
            <form onSubmit={searchLiterature} style={{ display: 'flex', gap: 10, marginBottom: 14 }}>
              <input className="input" value={searchQuery} onChange={(e) => setSearchQuery(e.target.value)} />
              <button className="btn btn-primary" type="submit" disabled={loading}>
                <Icon name="search" size={16} />
                <span>Search Publications</span>
              </button>
            </form>

            <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
              {papers.map((p) => (
                <div key={p.id} className="card" style={{ background: 'var(--bg-muted)' }}>
                  <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: 4 }}>
                    <strong>{p.title}</strong>
                    <span className="pill-badge">ID:{p.id} · {p.year}</span>
                  </div>
                  <p style={{ fontSize: '0.82rem', color: 'var(--text-secondary)', marginBottom: 8 }}>
                    {p.abstract?.slice(0, 260)}...
                  </p>
                  <button className="btn btn-sm btn-primary" onClick={() => inspectPaper(p.id)}>
                    Extract Study Summary &amp; Metrics
                  </button>
                </div>
              ))}
            </div>
          </div>

          <div className="card">
            <h3 style={{ fontSize: '1rem', marginBottom: 8 }}>Structured Study Summary</h3>
            {selectedPaper ? (
              <div style={{ fontSize: '0.84rem' }}>
                <div style={{ fontWeight: 700, marginBottom: 6 }}>{selectedPaper.paper?.title || selectedPaper.title}</div>
                <div className="callout" style={{ whiteSpace: 'pre-wrap' }}>
                  {selectedPaper.summary || selectedPaper.llm_summary || (selectedPaper.extractive_summary || []).join(' ')}
                </div>
                <div style={{ marginTop: 8 }}>
                  <strong>Core Concepts:</strong>{' '}
                  {(
                    selectedPaper.keyphrases_mmr ||
                    (selectedPaper.keyphrases || []).map((k) => (Array.isArray(k) ? k[0] : k))
                  ).join(', ')}
                </div>
                {selectedPaper.extracted?.datasets?.length > 0 && (
                  <div style={{ marginTop: 6 }}>
                    <strong>Datasets:</strong> {selectedPaper.extracted.datasets.join(', ')}
                  </div>
                )}
                {selectedPaper.extracted?.metrics?.length > 0 && (
                  <div style={{ marginTop: 6 }}>
                    <strong>Reported Metrics:</strong> {selectedPaper.extracted.metrics.join(', ')}
                  </div>
                )}
              </div>
            ) : (
              <p style={{ fontSize: '0.83rem', color: 'var(--text-muted)' }}>
                Select any publication on the left to extract its structured findings, datasets, and benchmarks.
              </p>
            )}
          </div>
        </div>
      )}

      {tab === 'clusters' && (
        <div className="grid-2">
          <div className="card">
            <h3 style={{ fontSize: '1rem', marginBottom: 10 }}>2D Literature Cluster Map ({mapPoints.length} studies)</h3>
            {renderClusterSvg()}
          </div>
          <div className="card">
            <h3 style={{ fontSize: '1rem', marginBottom: 10 }}>Co-Occurring Research Concepts</h3>
            <table className="hosp-table">
              <thead>
                <tr>
                  <th>Concept</th>
                  <th>Publication Count</th>
                </tr>
              </thead>
              <tbody>
                {graphNodes.slice(0, 10).map((n) => (
                  <tr key={n.id}>
                    <td><strong>{n.id}</strong></td>
                    <td>{n.count}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
}
