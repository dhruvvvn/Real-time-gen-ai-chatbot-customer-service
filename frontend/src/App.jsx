import React, { useEffect, useState } from 'react';
import { fetchHealth } from './api.js';
import OverviewView from './views/OverviewView.jsx';
import Task1KnowledgeView from './views/Task1KnowledgeView.jsx';
import Task2MultimodalView from './views/Task2MultimodalView.jsx';
import Task3MedicalView from './views/Task3MedicalView.jsx';
import Task4ArxivView from './views/Task4ArxivView.jsx';
import Task5SentimentView from './views/Task5SentimentView.jsx';
import Task6MultilingualView from './views/Task6MultilingualView.jsx';

const NAV_ITEMS = [
  { id: 'overview', icon: '🏥', label: 'Executive Overview', badge: 'Hub' },
  { id: 'task1', icon: '📚', label: 'Dynamic Knowledge Base', badge: 'Task 1' },
  { id: 'task2', icon: '🖼️', label: 'Multimodal Vision AI', badge: 'Task 2' },
  { id: 'task3', icon: '🩺', label: 'Clinical Q&A (MedQuAD)', badge: 'Task 3' },
  { id: 'task4', icon: '🔬', label: 'arXiv CS Research Expert', badge: 'Task 4' },
  { id: 'task5', icon: '💬', label: 'Sentiment Support Chat', badge: 'Task 5' },
  { id: 'task6', icon: '🌐', label: 'Multilingual Assistant', badge: 'Task 6' },
];

export default function App() {
  const [activeView, setActiveView] = useState('overview');
  const [theme, setTheme] = useState('light');
  const [health, setHealth] = useState(null);

  useEffect(() => {
    document.documentElement.setAttribute('data-theme', theme);
  }, [theme]);

  useEffect(() => {
    let mounted = true;
    async function poll() {
      const h = await fetchHealth();
      if (mounted) setHealth(h);
    }
    poll();
    const id = setInterval(poll, 12000);
    return () => {
      mounted = false;
      clearInterval(id);
    };
  }, []);

  const currentNav = NAV_ITEMS.find((item) => item.id === activeView) || NAV_ITEMS[0];
  const statusClass = health?.status === 'ok' ? 'ok' : health?.status === 'degraded' ? 'degraded' : 'offline';

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <div className="brand-box">
          <div className="brand-logo">+</div>
          <div>
            <div className="brand-title">St. Luke&apos;s GenAI Hub</div>
            <div className="brand-subtitle">Enterprise RAG · Tasks 1–6</div>
          </div>
        </div>

        <div className="nav-section-label">Platform Modules</div>
        <div className="nav-list">
          {NAV_ITEMS.map((item) => (
            <button
              key={item.id}
              className={`nav-btn ${activeView === item.id ? 'active' : ''}`}
              onClick={() => setActiveView(item.id)}
            >
              <span>{item.icon}</span>
              <span>{item.label}</span>
              <span className="nav-badge">{item.badge}</span>
            </button>
          ))}
        </div>

        <div className="sidebar-footer">
          <div style={{ fontWeight: 600, color: '#e2e8f0', marginBottom: 4 }}>
            Architecture Stack
          </div>
          <div>FastAPI · PostgreSQL · FAISS</div>
          <div>Okapi BM25 · RRF · XLM-R · NLLB</div>
          <div style={{ marginTop: 8, opacity: 0.75 }}>48/48 Automated Tests Passing</div>
        </div>
      </aside>

      <div className="main-area">
        <header className="topbar">
          <div className="topbar-left">
            <span style={{ fontSize: '1.2rem' }}>{currentNav.icon}</span>
            <strong style={{ fontSize: '0.98rem' }}>{currentNav.label}</strong>
            <span className="badge mono">{currentNav.badge}</span>
          </div>

          <div className="topbar-right">
            <div className="badge" style={{ gap: 7, padding: '4px 12px' }}>
              <span className={`status-dot ${statusClass}`} />
              <span>
                API: {health?.status ? health.status.toUpperCase() : 'CONNECTING'} · DB: {health?.database || '—'}
              </span>
            </div>
            <button
              className="btn btn-sm"
              onClick={() => setTheme(theme === 'light' ? 'dark' : 'light')}
            >
              {theme === 'light' ? '🌙 Dark Mode' : '☀️ Light Mode'}
            </button>
          </div>
        </header>

        <main className="page-container">
          {activeView === 'overview' && <OverviewView health={health} onNavigate={setActiveView} />}
          {activeView === 'task1' && <Task1KnowledgeView />}
          {activeView === 'task2' && <Task2MultimodalView />}
          {activeView === 'task3' && <Task3MedicalView />}
          {activeView === 'task4' && <Task4ArxivView />}
          {activeView === 'task5' && <Task5SentimentView />}
          {activeView === 'task6' && <Task6MultilingualView />}
        </main>
      </div>
    </div>
  );
}
