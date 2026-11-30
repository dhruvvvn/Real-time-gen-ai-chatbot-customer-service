import React, { useEffect, useState } from 'react';
import { apiRequest } from '../api.js';
import Icon from '../icons.jsx';

const COMMON_TOPICS = [
  'What are the hospital visiting hours and ICU rules?',
  'What is neuroplasticity and how can I boost BDNF naturally?',
  'What is a dopamine detox and what is the 7-day behavioral reset protocol?',
  'What is the difference between tonic baseline dopamine and phasic spikes?',
];

export default function HealthLibraryPage() {
  const [tab, setTab] = useState('ask');
  const [query, setQuery] = useState('');
  const [answerData, setAnswerData] = useState(null);
  const [passages, setPassages] = useState([]);
  const [sources, setSources] = useState([]);
  const [runs, setRuns] = useState([]);
  const [syncNotice, setSyncNotice] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  async function fetchRepositoryStatus() {
    try {
      const [srcList, runStatus] = await Promise.all([
        apiRequest('/ingestion/sources'),
        apiRequest('/ingestion/status?limit=8'),
      ]);
      setSources(srcList || []);
      setRuns(runStatus?.runs || []);
    } catch {
      // ignore if offline
    }
  }

  useEffect(() => {
    fetchRepositoryStatus();
  }, []);

  async function handleSearch(e, preset) {
    if (e) e.preventDefault();
    const q = (preset ?? query).trim();
    if (!q) return;
    setQuery(q);
    setLoading(true);
    setError('');
    try {
      if (tab === 'passages') {
        const res = await apiRequest('/knowledge/search', {
          method: 'POST',
          body: { query: q, top_k: 5 },
        });
        setPassages(res.results || []);
      } else {
        const res = await apiRequest('/knowledge/query', {
          method: 'POST',
          body: { query: q },
        });
        setAnswerData(res);
      }
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  async function syncDocuments() {
    setLoading(true);
    setSyncNotice('');
    setError('');
    try {
      const res = await apiRequest('/ingestion/trigger', { method: 'POST', body: {} });
      setSyncNotice(res.message || 'Hospital policy repository synchronized.');
      setTimeout(fetchRepositoryStatus, 1200);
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
          <h2>Hospital Policies, Neuroplasticity &amp; Patient Health Guides</h2>
          <p>Search verified hospital circulars, ICU visitation rules, neuroplasticity rehabilitation guides, and dopamine reset protocols.</p>
        </div>
        <button className="btn btn-primary" onClick={syncDocuments} disabled={loading}>
          <Icon name="refresh" size={15} />
          <span>Refresh Policy Repository</span>
        </button>
      </div>

      {syncNotice && <div className="callout">{syncNotice}</div>}
      {error && <div className="callout callout-danger">{error}</div>}

      <div className="subtabs">
        <button className={`subtab-btn ${tab === 'ask' ? 'active' : ''}`} onClick={() => setTab('ask')}>
          Policy &amp; Manual Q&amp;A
        </button>
        <button className={`subtab-btn ${tab === 'passages' ? 'active' : ''}`} onClick={() => setTab('passages')}>
          Document Passage Lookup
        </button>
        <button className={`subtab-btn ${tab === 'records' ? 'active' : ''}`} onClick={() => { setTab('records'); fetchRepositoryStatus(); }}>
          Document Sync &amp; Revision Log
        </button>
      </div>

      {tab !== 'records' ? (
        <div className="grid-main-aside">
          <div className="card">
            <form onSubmit={handleSearch} style={{ display: 'flex', gap: 10, marginBottom: 12 }}>
              <input
                className="input"
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                placeholder="Search hospital visiting hours, admission guidelines, or medical device manuals..."
              />
              <button className="btn btn-primary" type="submit" disabled={loading}>
                <Icon name="search" size={16} />
                <span>{loading ? 'Searching...' : 'Search'}</span>
              </button>
            </form>

            <div style={{ display: 'flex', flexWrap: 'wrap', gap: 6, marginBottom: 16 }}>
              {COMMON_TOPICS.map((t) => (
                <button key={t} type="button" className="btn btn-sm" onClick={() => handleSearch(null, t)}>
                  {t}
                </button>
              ))}
            </div>

            {tab === 'ask' && answerData && (
              <div>
                <div className="card" style={{ background: 'var(--bg-muted)', marginBottom: 12 }}>
                  <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: 8 }}>
                    <strong>Official Hospital &amp; Manual Guidance</strong>
                    <span className={`pill-badge ${answerData.has_sufficient_context ? 'pill-positive' : 'pill-warning'}`}>
                      {answerData.has_sufficient_context ? 'Verified Document Match' : 'General Guidance'}
                    </span>
                  </div>
                  <div style={{ whiteSpace: 'pre-wrap', fontSize: '0.9rem' }}>{answerData.answer}</div>
                </div>

                {answerData.sources?.length > 0 && (
                  <div className="grid-2">
                    {answerData.sources.map((s, i) => (
                      <div key={i} className="card" style={{ padding: '0.75rem 1rem' }}>
                        <div style={{ fontWeight: 700, fontSize: '0.86rem' }}>{s.title}</div>
                        <div style={{ fontSize: '0.75rem', color: 'var(--text-muted)' }}>
                          Repository: {s.source_name} · Section #{s.chunk_id}
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            )}

            {tab === 'passages' && passages.length > 0 && (
              <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
                {passages.map((p) => (
                  <div key={p.chunk_id} className="card" style={{ background: 'var(--bg-muted)' }}>
                    <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: 6 }}>
                      <strong>{p.document_title}</strong>
                      <span className="pill-badge">Relevance: {(p.score * 100).toFixed(1)}%</span>
                    </div>
                    <p style={{ fontSize: '0.85rem', color: 'var(--text-secondary)', whiteSpace: 'pre-wrap' }}>{p.content}</p>
                  </div>
                ))}
              </div>
            )}
          </div>

          <div className="card">
            <h3 style={{ fontSize: '1rem', marginBottom: 8 }}>Document Governance</h3>
            <p style={{ fontSize: '0.83rem', color: 'var(--text-secondary)', marginBottom: 10 }}>
              Hospital circulars, standard operating procedures (SOPs), and home-care equipment guides are version-controlled
              automatically so patients and staff always read the latest approved revision.
            </p>
            <div className="callout" style={{ margin: 0 }}>
              <strong>Emergency Helpline:</strong> For urgent admission or ambulance dispatch, call 1800-000-0108 or 108 / 112.
            </div>
          </div>
        </div>
      ) : (
        <div className="grid-main-aside">
          <div className="card">
            <h3 style={{ fontSize: '1rem', marginBottom: 10 }}>Repository Synchronization History</h3>
            <table className="hosp-table">
              <thead>
                <tr>
                  <th>Sync ID</th>
                  <th>Status</th>
                  <th>Scanned</th>
                  <th>Added</th>
                  <th>Updated</th>
                  <th>Archived</th>
                  <th>Unchanged</th>
                </tr>
              </thead>
              <tbody>
                {runs.length === 0 ? (
                  <tr><td colSpan="7">No synchronization logs recorded yet.</td></tr>
                ) : (
                  runs.map((r) => (
                    <tr key={r.id}>
                      <td>#{r.id}</td>
                      <td><span className="pill-badge pill-positive">{r.status}</span></td>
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
            <h3 style={{ fontSize: '1rem', marginBottom: 10 }}>Active Document Repositories</h3>
            {sources.map((s) => (
              <div key={s.id} className="card" style={{ background: 'var(--bg-muted)', marginBottom: 8 }}>
                <div style={{ fontWeight: 700 }}>{s.name}</div>
                <div style={{ fontSize: '0.78rem', color: 'var(--text-muted)' }}>
                  Active Documents: {s.document_count} · Indexed Sections: {s.chunk_count}
                </div>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
