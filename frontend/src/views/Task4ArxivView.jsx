import React, { useState } from 'react';
import { apiRequest } from '../api.js';

const ARXIV_SAMPLES = [
  'How does retrieval-augmented generation reduce hallucinations?',
  'Compare graph neural networks and transformers for molecular property prediction',
  'Summarize the first paper',
];

const CAT_COLORS = {
  'cs.CL': '#0284c7',
  'cs.LG': '#4f46e5',
  'cs.CV': '#059669',
  'cs.AI': '#d97706',
  'cs.IR': '#dc2626',
  'cs.NE': '#7c3aed',
};

export default function Task4ArxivView() {
  const [tab, setTab] = useState('chat');
  const [level, setLevel] = useState('intermediate');
  const [sessionId, setSessionId] = useState(null);
  const [chatInput, setChatInput] = useState('');
  const [chatHistory, setChatHistory] = useState([]);
  const [searchQuery, setSearchQuery] = useState('retrieval augmented generation');
  const [papers, setPapers] = useState([]);
  const [selectedSummary, setSelectedSummary] = useState(null);
  const [mapPoints, setMapPoints] = useState([]);
  const [graphData, setGraphData] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  async function sendChat(e, customMsg) {
    if (e) e.preventDefault();
    const msg = (customMsg ?? chatInput).trim();
    if (!msg) return;
    setChatInput('');
    setChatHistory((prev) => [...prev, { role: 'user', content: msg }]);
    setLoading(true);
    setError('');
    try {
      const res = await apiRequest('/arxiv/chat', {
        method: 'POST',
        body: { message: msg, session_id: sessionId, level, top_k: 4 },
      });
      setSessionId(res.session_id);
      setChatHistory((prev) => [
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

  async function runPaperSearch(e) {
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

  async function loadPaperSummary(arxivId) {
    setLoading(true);
    try {
      const res = await apiRequest(`/arxiv/paper/${encodeURIComponent(arxivId)}/summary?level=${level}`);
      setSelectedSummary(res);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  async function loadVisualizations(e) {
    if (e) e.preventDefault();
    setLoading(true);
    setError('');
    try {
      const [mapRes, grpRes] = await Promise.all([
        apiRequest('/arxiv/map', { method: 'POST', body: { query: searchQuery, top_k: 60 } }),
        apiRequest('/arxiv/concepts/graph', { method: 'POST', body: { query: searchQuery, top_k: 40 } }),
      ]);
      setMapPoints(mapRes.points || []);
      setGraphData(grpRes);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  // Normalize 2D t-SNE coordinates to SVG viewBox (0..600, 0..340)
  function renderTsneSvg() {
    if (!mapPoints.length) return null;
    const xs = mapPoints.map((p) => p.x);
    const ys = mapPoints.map((p) => p.y);
    const minX = Math.min(...xs), maxX = Math.max(...xs) || 1;
    const minY = Math.min(...ys), maxY = Math.max(...ys) || 1;
    return (
      <svg viewBox="0 0 640 340" style={{ width: '100%', height: 320, background: 'var(--bg-subtle)', borderRadius: 12, border: '1px solid var(--border-color)' }}>
        {mapPoints.map((pt, idx) => {
          const cx = 40 + ((pt.x - minX) / (maxX - minX || 1)) * 560;
          const cy = 30 + ((pt.y - minY) / (maxY - minY || 1)) * 280;
          const color = CAT_COLORS[pt.primary_category] || '#0284c7';
          return (
            <g key={idx}>
              <circle cx={cx} cy={cy} r={6} fill={color} fillOpacity={0.82} stroke="#fff" strokeWidth={1.5}>
                <title>{`[${pt.id}] ${pt.title} (${pt.primary_category}, ${pt.year})`}</title>
              </circle>
            </g>
          );
        })}
      </svg>
    );
  }

  return (
    <div>
      <div className="hero-banner">
        <div>
          <span className="badge" style={{ background: 'rgba(255,255,255,0.2)', color: '#fff', marginBottom: 6 }}>
            Task 4 · arXiv Computer Science Expert (60,000 Papers)
          </span>
          <h1>Adaptive Research Synthesis, KeyBERT-MMR &amp; 2D t-SNE Maps</h1>
          <p>
            Streams 60,000 CS papers (cs.AI, cs.CL, cs.LG, cs.CV, cs.IR, cs.NE), resolves ordinal &amp; pronoun follow-ups,
            extracts contributions/datasets/metrics, and projects 384-D embeddings into 2D t-SNE clusters.
          </p>
        </div>
        <div style={{ display: 'flex', gap: 6 }}>
          {['beginner', 'intermediate', 'expert'].map((lvl) => (
            <button
              key={lvl}
              className="btn btn-sm"
              style={{
                background: level === lvl ? '#fff' : 'rgba(255,255,255,0.16)',
                color: level === lvl ? '#0369a1' : '#fff',
                border: 'none',
                textTransform: 'capitalize',
              }}
              onClick={() => setLevel(lvl)}
            >
              {lvl}
            </button>
          ))}
        </div>
      </div>

      {error && <div className="alert alert-danger">{error}</div>}

      <div className="tab-bar">
        <button className={`tab-pill ${tab === 'chat' ? 'active' : ''}`} onClick={() => setTab('chat')}>
          💬 Expert Research Chat
        </button>
        <button className={`tab-pill ${tab === 'search' ? 'active' : ''}`} onClick={() => { setTab('search'); if (!papers.length) runPaperSearch(); }}>
          📄 Paper Search &amp; KeyBERT-MMR
        </button>
        <button className={`tab-pill ${tab === 'viz' ? 'active' : ''}`} onClick={() => { setTab('viz'); if (!mapPoints.length) loadVisualizations(); }}>
          🕸️ 2D t-SNE Cluster Map &amp; Concept Graph
        </button>
      </div>

      {tab === 'chat' && (
        <div className="grid-main-side">
          <div className="card">
            <div className="chip-row" style={{ marginBottom: 10 }}>
              {ARXIV_SAMPLES.map((s) => (
                <button key={s} className="chip" type="button" onClick={() => sendChat(null, s)}>
                  {s}
                </button>
              ))}
            </div>

            <div className="chat-window">
              {chatHistory.length === 0 && (
                <div style={{ color: 'var(--text-muted)', textAlign: 'center', marginTop: '4rem' }}>
                  Ask any CS research question. Try switching explanation depth (Beginner / Intermediate / Expert) in the banner above!
                </div>
              )}
              {chatHistory.map((m, i) => (
                <div key={i} className={`chat-msg ${m.role}`}>
                  <div className="chat-avatar">{m.role === 'user' ? '🧑' : '🔬'}</div>
                  <div className="chat-bubble">
                    {m.rewritten && m.rewritten !== m.content && (
                      <div className="mono" style={{ fontSize: '0.73rem', color: 'var(--primary)', marginBottom: 6 }}>
                        🔄 Rewritten Follow-up: &quot;{m.rewritten}&quot;
                      </div>
                    )}
                    <div>{m.content}</div>
                    {m.papers?.length > 0 && (
                      <div style={{ marginTop: 10, borderTop: '1px solid var(--border-color)', paddingTop: 8, fontSize: '0.78rem' }}>
                        <strong>📚 Focused Papers in Session:</strong>
                        {m.papers.map((p, idx) => (
                          <div key={p.id} style={{ marginTop: 3 }}>
                            [{idx + 1}] <code>arXiv:{p.id}</code> — {p.title} ({p.year})
                          </div>
                        ))}
                      </div>
                    )}
                  </div>
                </div>
              ))}
            </div>

            <form className="chat-composer" onSubmit={sendChat}>
              <input
                className="input"
                placeholder="Ask a research question or follow up (e.g., 'Summarize the second paper')..."
                value={chatInput}
                onChange={(e) => setChatInput(e.target.value)}
              />
              <button className="btn btn-primary" type="submit" disabled={loading}>
                {loading ? 'Synthesizing...' : 'Ask Expert'}
              </button>
            </form>
          </div>

          <div className="card">
            <div className="card-title" style={{ marginBottom: 8 }}>🎓 Adaptive Explanation Levels</div>
            <p style={{ fontSize: '0.84rem', color: 'var(--text-secondary)', marginBottom: 10 }}>
              Currently active: <strong style={{ textTransform: 'capitalize' }}>{level}</strong>
            </p>
            <ul style={{ fontSize: '0.82rem', color: 'var(--text-secondary)', paddingLeft: 18, display: 'flex', flexDirection: 'column', gap: 6 }}>
              <li><strong>Beginner:</strong> Intuition-first, everyday analogies, no dense math.</li>
              <li><strong>Intermediate:</strong> Core mechanisms, conceptual equations, architectural trade-offs.</li>
              <li><strong>Expert:</strong> Formal assumptions, complexity comparisons, and open problems.</li>
            </ul>
          </div>
        </div>
      )}

      {tab === 'search' && (
        <div className="grid-main-side">
          <div className="card">
            <form onSubmit={runPaperSearch} style={{ display: 'flex', gap: 10, marginBottom: 14 }}>
              <input
                className="input"
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                placeholder="Search 60,000 arXiv CS papers..."
              />
              <button className="btn btn-primary" type="submit" disabled={loading}>
                {loading ? 'Searching...' : 'Hybrid Search'}
              </button>
            </form>

            <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
              {papers.map((p) => (
                <div key={p.id} className="card" style={{ background: 'var(--bg-subtle)' }}>
                  <div className="card-header" style={{ marginBottom: 6 }}>
                    <strong>{p.title}</strong>
                    <span className="badge mono">arXiv:{p.id} · {p.primary_category} · {p.year}</span>
                  </div>
                  <p style={{ fontSize: '0.83rem', color: 'var(--text-secondary)', marginBottom: 8 }}>
                    {p.abstract?.slice(0, 280)}...
                  </p>
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: 6 }}>
                    <div className="chip-row" style={{ margin: 0 }}>
                      {(p.concepts || []).slice(0, 5).map((c) => (
                        <span key={c} className="badge" style={{ fontSize: '0.7rem' }}>{c}</span>
                      ))}
                    </div>
                    <button className="btn btn-sm" onClick={() => loadPaperSummary(p.id)}>
                      🧠 Extract KeyBERT-MMR &amp; Summary
                    </button>
                  </div>
                </div>
              ))}
            </div>
          </div>

          <div className="card">
            <div className="card-title" style={{ marginBottom: 10 }}>🔬 Paper Information Extraction</div>
            {selectedSummary ? (
              <div style={{ fontSize: '0.85rem' }}>
                <div style={{ fontWeight: 700, marginBottom: 6 }}>{selectedSummary.paper?.title}</div>
                <div className="alert" style={{ marginBottom: 10 }}>
                  {selectedSummary.summary}
                </div>
                <div style={{ marginBottom: 8 }}>
                  <strong>KeyBERT-MMR Keyphrases:</strong>
                  <div className="chip-row">
                    {(selectedSummary.keyphrases_mmr || []).map((k) => (
                      <span key={k} className="badge">{k}</span>
                    ))}
                  </div>
                </div>
                {selectedSummary.extracted?.datasets?.length > 0 && (
                  <div style={{ marginBottom: 6 }}>
                    <strong>Datasets:</strong> {selectedSummary.extracted.datasets.join(', ')}
                  </div>
                )}
                {selectedSummary.extracted?.models_methods?.length > 0 && (
                  <div style={{ marginBottom: 6 }}>
                    <strong>Models/Methods:</strong> {selectedSummary.extracted.models_methods.slice(0, 8).join(', ')}
                  </div>
                )}
                {selectedSummary.extracted?.metrics?.length > 0 && (
                  <div>
                    <strong>Reported Metrics:</strong> {selectedSummary.extracted.metrics.join(', ')}
                  </div>
                )}
              </div>
            ) : (
              <p style={{ fontSize: '0.84rem', color: 'var(--text-muted)' }}>
                Click <strong>Extract KeyBERT-MMR &amp; Summary</strong> on any paper to inspect its extracted keyphrases, datasets, models, and metrics.
              </p>
            )}
          </div>
        </div>
      )}

      {tab === 'viz' && (
        <div>
          <form onSubmit={loadVisualizations} style={{ display: 'flex', gap: 10, marginBottom: 14 }}>
            <input
              className="input"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              placeholder="Topic for 2D t-SNE projection & concept co-occurrence..."
            />
            <button className="btn btn-primary" type="submit" disabled={loading}>
              {loading ? 'Projecting PCA → t-SNE...' : 'Generate Map & Graph'}
            </button>
          </form>

          <div className="grid-2">
            <div className="card">
              <div className="card-header">
                <span className="card-title">🗺️ 2D PCA → t-SNE Paper Cluster Projection ({mapPoints.length} papers)</span>
                <span className="mono" style={{ fontSize: '0.73rem', color: 'var(--text-muted)' }}>Hover dots for paper title</span>
              </div>
              {renderTsneSvg()}
              <div className="chip-row" style={{ marginTop: 10 }}>
                {Object.entries(CAT_COLORS).map(([cat, col]) => (
                  <span key={cat} className="badge" style={{ background: col, color: '#fff' }}>{cat}</span>
                ))}
              </div>
            </div>

            <div className="card">
              <div className="card-header">
                <span className="card-title">🕸️ Top Co-Occurring Research Concepts</span>
              </div>
              {graphData?.nodes?.length > 0 ? (
                <table className="data-table">
                  <thead>
                    <tr>
                      <th>Concept</th>
                      <th>Paper Count</th>
                      <th>Connected Concepts</th>
                    </tr>
                  </thead>
                  <tbody>
                    {graphData.nodes.slice(0, 10).map((n) => {
                      const neighbors = (graphData.edges || [])
                        .filter((e) => e.source === n.id || e.target === n.id)
                        .map((e) => (e.source === n.id ? e.target : e.source))
                        .slice(0, 4);
                      return (
                        <tr key={n.id}>
                          <td><strong>{n.id}</strong></td>
                          <td className="mono">{n.count}</td>
                          <td style={{ fontSize: '0.8rem', color: 'var(--text-secondary)' }}>{neighbors.join(', ')}</td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              ) : (
                <p style={{ fontSize: '0.85rem', color: 'var(--text-muted)' }}>Click Generate Map &amp; Graph above.</p>
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
