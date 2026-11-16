import React, { useEffect, useState } from 'react';
import { apiRequest } from '../api.js';

const SAMPLE_QUESTIONS = [
  'What is the warranty policy for the SmartWidget Pro?',
  'How do I turn on the SmartWidget Pro if the light does not turn on?',
  'What is the return window for unused SmartWidget Pro units?',
  'What are the hospital visiting hours and ICU rules?',
];

export default function Task1KnowledgeView() {
  const [subTab, setSubTab] = useState('qa');
  const [query, setQuery] = useState('');
  const [qaResult, setQaResult] = useState(null);
  const [searchResults, setSearchResults] = useState([]);
  const [sources, setSources] = useState([]);
  const [runs, setRuns] = useState([]);
  const [loading, setLoading] = useState(false);
  const [syncMessage, setSyncMessage] = useState('');
  const [error, setError] = useState('');

  async function loadIngestionMeta() {
    try {
      const [srcRes, statusRes] = await Promise.all([
        apiRequest('/ingestion/sources'),
        apiRequest('/ingestion/status?limit=8'),
      ]);
      setSources(srcRes || []);
      setRuns(statusRes?.runs || []);
    } catch {
      // ignore when DB offline
    }
  }

  useEffect(() => {
    loadIngestionMeta();
  }, []);

  async function handleAsk(e, customQuery) {
    if (e) e.preventDefault();
    const q = (customQuery ?? query).trim();
    if (!q) return;
    setQuery(q);
    setLoading(true);
    setError('');
    try {
      if (subTab === 'search') {
        const data = await apiRequest('/knowledge/search', {
          method: 'POST',
          body: { query: q, top_k: 5 },
        });
        setSearchResults(data.results || []);
      } else {
        const data = await apiRequest('/knowledge/query', {
          method: 'POST',
          body: { query: q },
        });
        setQaResult(data);
      }
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  async function triggerIngestion() {
    setLoading(true);
    setSyncMessage('');
    setError('');
    try {
      const res = await apiRequest('/ingestion/trigger', {
        method: 'POST',
        body: {},
      });
      setSyncMessage(res.message || 'Incremental sync triggered.');
      setTimeout(loadIngestionMeta, 1200);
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
            Task 1 · Dynamic Knowledge Base
          </span>
          <h1>Incremental SHA-256 Ingestion &amp; Grounded RAG</h1>
          <p>
            Automatically detects New, Modified, Unchanged, and Deleted files, updates PostgreSQL document versions
            and FAISS IndexIDMap vectors without downtime, and answers questions with chunk-level citations.
          </p>
        </div>
        <button className="btn" style={{ background: '#fff', color: '#0369a1', border: 'none' }} onClick={triggerIngestion} disabled={loading}>
          ⚡ Trigger Incremental Sync
        </button>
      </div>

      {syncMessage && <div className="alert">{syncMessage}</div>}
      {error && <div className="alert alert-danger">{error}</div>}

      <div className="tab-bar">
        <button className={`tab-pill ${subTab === 'qa' ? 'active' : ''}`} onClick={() => setSubTab('qa')}>
          💬 Grounded RAG Q&amp;A
        </button>
        <button className={`tab-pill ${subTab === 'search' ? 'active' : ''}`} onClick={() => setSubTab('search')}>
          🔍 Dense Vector Search Inspector
        </button>
        <button className={`tab-pill ${subTab === 'ingestion' ? 'active' : ''}`} onClick={() => { setSubTab('ingestion'); loadIngestionMeta(); }}>
          🔄 Incremental Sync &amp; Audit History
        </button>
      </div>

      {subTab !== 'ingestion' ? (
        <div className="grid-main-side">
          <div className="card">
            <form onSubmit={handleAsk} style={{ display: 'flex', gap: 10, marginBottom: '1rem' }}>
              <input
                className="input"
                placeholder="Ask about SmartWidget Pro warranty, charging, returns, or hospital rules..."
                value={query}
                onChange={(e) => setQuery(e.target.value)}
              />
              <button className="btn btn-primary" type="submit" disabled={loading}>
                {loading ? 'Searching...' : subTab === 'qa' ? 'Ask KB' : 'Vector Search'}
              </button>
            </form>

            <div className="chip-row" style={{ marginBottom: '1rem' }}>
              {SAMPLE_QUESTIONS.map((sq) => (
                <button key={sq} className="chip" type="button" onClick={() => handleAsk(null, sq)}>
                  {sq}
                </button>
              ))}
            </div>

            {subTab === 'qa' && qaResult && (
              <div>
                <div className="card" style={{ background: 'var(--bg-subtle)', marginBottom: '1rem' }}>
                  <div className="card-header">
                    <span className="card-title">Grounded Answer</span>
                    <span className={`badge ${qaResult.has_sufficient_context ? 'badge-positive' : 'badge-warning'}`}>
                      {qaResult.has_sufficient_context ? 'Grounded in KB' : 'No Matching Context'}
                    </span>
                  </div>
                  <div style={{ whiteSpace: 'pre-wrap', fontSize: '0.93rem' }}>{qaResult.answer}</div>
                </div>

                {qaResult.sources?.length > 0 && (
                  <div>
                    <h4 style={{ fontSize: '0.85rem', marginBottom: 8, color: 'var(--text-muted)' }}>
                      📑 Retrieved Citations ({qaResult.sources.length})
                    </h4>
                    <div className="grid-2">
                      {qaResult.sources.map((s, idx) => (
                        <div key={idx} className="card" style={{ padding: '0.75rem 1rem' }}>
                          <div style={{ fontWeight: 700, fontSize: '0.88rem' }}>{s.title}</div>
                          <div className="mono" style={{ fontSize: '0.75rem', color: 'var(--text-muted)' }}>
                            Source: {s.source_name} · Chunk ID #{s.chunk_id}
                          </div>
                        </div>
                      ))}
                    </div>
                  </div>
                )}
              </div>
            )}

            {subTab === 'search' && searchResults.length > 0 && (
              <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
                {searchResults.map((r) => (
                  <div key={r.chunk_id} className="card">
                    <div className="card-header">
                      <strong>{r.document_title}</strong>
                      <span className="badge mono">Cosine: {(r.score * 100).toFixed(1)}% · Chunk #{r.chunk_id}</span>
                    </div>
                    <p style={{ fontSize: '0.86rem', color: 'var(--text-secondary)', whiteSpace: 'pre-wrap' }}>
                      {r.content}
                    </p>
                  </div>
                ))}
              </div>
            )}
          </div>

          <div className="card">
            <div className="card-title" style={{ marginBottom: 8 }}>⚙️ How Incremental Sync Works</div>
            <p style={{ fontSize: '0.84rem', color: 'var(--text-secondary)', marginBottom: 10 }}>
              Every ingestion run computes SHA-256 content hashes and reconciles file state against PostgreSQL:
            </p>
            <ul style={{ fontSize: '0.83rem', color: 'var(--text-secondary)', paddingLeft: 18, display: 'flex', flexDirection: 'column', gap: 6 }}>
              <li><strong>New:</strong> Chunked (1000 chars / 200 overlap), embedded via MiniLM-L6, added to FAISS.</li>
              <li><strong>Unchanged:</strong> Hash matches active record → skipped in 0ms.</li>
              <li><strong>Modified:</strong> Old version marked <code>superseded</code>, old IDs pruned from FAISS, version N+1 inserted.</li>
              <li><strong>Deleted:</strong> Marked <code>deleted</code> and vectors removed from FAISS.</li>
            </ul>
          </div>
        </div>
      ) : (
        <div className="grid-main-side">
          <div className="card">
            <div className="card-header">
              <div className="card-title">📋 Ingestion Audit Run History</div>
              <button className="btn btn-sm" onClick={loadIngestionMeta}>🔄 Refresh</button>
            </div>
            <table className="data-table">
              <thead>
                <tr>
                  <th>Run ID</th>
                  <th>Status</th>
                  <th>Found</th>
                  <th>New</th>
                  <th>Modified</th>
                  <th>Deleted</th>
                  <th>Unchanged</th>
                </tr>
              </thead>
              <tbody>
                {runs.length === 0 ? (
                  <tr><td colSpan="7">No runs recorded yet. Click Trigger Incremental Sync above.</td></tr>
                ) : (
                  runs.map((r) => (
                    <tr key={r.id}>
                      <td className="mono">#{r.id}</td>
                      <td>
                        <span className={`badge ${r.status === 'completed' ? 'badge-positive' : 'badge-warning'}`}>
                          {r.status}
                        </span>
                      </td>
                      <td>{r.docs_found}</td>
                      <td>{r.docs_new}</td>
                      <td>{r.docs_modified}</td>
                      <td>{r.docs_deleted}</td>
                      <td>{r.docs_unchanged}</td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>

          <div className="card">
            <div className="card-title" style={{ marginBottom: 10 }}>🗂️ Registered Sources</div>
            {sources.map((s) => (
              <div key={s.id} className="card" style={{ marginBottom: 8, background: 'var(--bg-subtle)' }}>
                <div style={{ fontWeight: 700 }}>{s.name}</div>
                <div className="mono" style={{ fontSize: '0.76rem', color: 'var(--text-muted)' }}>
                  Type: {s.type} · Active Docs: {s.document_count} · Active Chunks: {s.chunk_count}
                </div>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
