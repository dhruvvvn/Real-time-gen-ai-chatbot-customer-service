import React, { useEffect, useState } from 'react';
import { fetchHealth } from './api.js';
import ChatbotWidget from './components/ChatbotWidget.jsx';
import Icon from './icons.jsx';
import DepartmentsPage from './pages/DepartmentsPage.jsx';
import DiagnosticsTriagePage from './pages/DiagnosticsTriagePage.jsx';
import DoctorsAppointmentPage from './pages/DoctorsAppointmentPage.jsx';
import HealthLibraryPage from './pages/HealthLibraryPage.jsx';
import HomePage from './pages/HomePage.jsx';
import MedicalResearchPage from './pages/MedicalResearchPage.jsx';
import PatientRelationsPage from './pages/PatientRelationsPage.jsx';

const SIDEBAR_ITEMS = [
  { id: 'home', icon: 'home', label: 'Hospital Home' },
  { id: 'departments', icon: 'heart', label: 'Centres of Excellence' },
  { id: 'doctors', icon: 'stethoscope', label: 'Doctors & Appointments' },
  { id: 'diagnostics', icon: 'activity', label: 'Clinical & Visual Triage' },
  { id: 'library', icon: 'book', label: 'Patient Guides & Policies' },
  { id: 'research', icon: 'flask', label: 'Medical Research Institute' },
  { id: 'relations', icon: 'globe', label: 'International & Patient Care' },
];

export default function App() {
  const [activePage, setActivePage] = useState('home');
  const [collapsed, setCollapsed] = useState(false);
  const [theme, setTheme] = useState('light');
  const [chatOpen, setChatOpen] = useState(false);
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
    const id = setInterval(poll, 15000);
    return () => {
      mounted = false;
      clearInterval(id);
    };
  }, []);

  const currentItem = SIDEBAR_ITEMS.find((item) => item.id === activePage) || SIDEBAR_ITEMS[0];

  return (
    <div className="hospital-layout">
      <aside className={`hosp-sidebar ${collapsed ? 'collapsed' : ''}`}>
        <div className="sidebar-top">
          <div className="sidebar-brand">
            <div className="hospital-emblem">+</div>
            {!collapsed && (
              <div className="brand-text-wrap">
                <span className="brand-name">SEVENSTAR</span>
                <span className="brand-tagline">Multispecialty Hospital</span>
              </div>
            )}
          </div>
          <button
            className="collapse-btn"
            onClick={() => setCollapsed(!collapsed)}
            title={collapsed ? 'Expand Sidebar' : 'Collapse Sidebar'}
            aria-label={collapsed ? 'Expand Sidebar' : 'Collapse Sidebar'}
          >
            <Icon name={collapsed ? 'chevronRight' : 'chevronLeft'} size={16} />
          </button>
        </div>

        <nav className="sidebar-nav">
          <div className="sidebar-section-title">Hospital Navigation</div>
          {SIDEBAR_ITEMS.map((item) => (
            <button
              key={item.id}
              className={`sidebar-link ${activePage === item.id ? 'active' : ''}`}
              onClick={() => setActivePage(item.id)}
              title={item.label}
            >
              <Icon name={item.icon} size={18} />
              <span>{item.label}</span>
            </button>
          ))}
        </nav>

        <div className="sidebar-bottom">
          <button
            className="theme-toggle-btn"
            onClick={() => setTheme(theme === 'light' ? 'dark' : 'light')}
            title={theme === 'light' ? 'Switch to Dark Mode' : 'Switch to Light Mode'}
          >
            <Icon name={theme === 'light' ? 'moon' : 'sun'} size={17} />
            <span>{theme === 'light' ? 'Dark Appearance' : 'Light Appearance'}</span>
          </button>
        </div>
      </aside>

      <div className="hospital-main">
        <div className="emergency-ribbon">
          <div className="ribbon-group">
            <span className="emergency-pill">
              <Icon name="ambulance" size={13} />
              <span>24x7 Emergency &amp; Trauma: 0712-6699999 / 108</span>
            </span>
            <span className="ribbon-item">
              <Icon name="pin" size={13} />
              <span>Great Nag Road, Jagnade Square, Nagpur</span>
            </span>
          </div>
          <div className="ribbon-group">
            <span className="ribbon-item">
              <Icon name="clock" size={13} />
              <span>OPD: Mon – Sat, 9:00 AM – 7:00 PM</span>
            </span>
            <span className="ribbon-item">
              <Icon name="shield" size={13} />
              <span>Clinical Services: {health?.status === 'ok' ? 'Online' : 'Active'}</span>
            </span>
          </div>
        </div>

        <header className="hospital-header">
          <div className="header-title-block">
            <h2>{currentItem.label}</h2>
            <p>SevenStar Multispecialty Hospital &amp; Research Centre · NABH Accredited Tertiary Care</p>
          </div>
          <div className="header-actions">
            <span className="accreditation-badge">
              <Icon name="shield" size={14} />
              <span>NABH &amp; NABL Accredited</span>
            </span>
            <button className="btn btn-sm btn-primary" onClick={() => setActivePage('doctors')}>
              <Icon name="calendar" size={14} />
              <span>Book Appointment</span>
            </button>
            <button className="btn btn-sm btn-teal" onClick={() => setChatOpen(true)}>
              <Icon name="chat" size={14} />
              <span>Care Assistant</span>
            </button>
          </div>
        </header>

        <main className="page-body">
          {activePage === 'home' && <HomePage onNavigate={setActivePage} onOpenChat={() => setChatOpen(true)} />}
          {activePage === 'departments' && <DepartmentsPage onNavigate={setActivePage} />}
          {activePage === 'doctors' && <DoctorsAppointmentPage />}
          {activePage === 'diagnostics' && <DiagnosticsTriagePage />}
          {activePage === 'library' && <HealthLibraryPage />}
          {activePage === 'research' && <MedicalResearchPage />}
          {activePage === 'relations' && <PatientRelationsPage />}
        </main>

        <footer className="hosp-footer">
          <div style={{ display: 'flex', justifyContent: 'space-between', flexWrap: 'wrap', gap: 16 }}>
            <div>
              <strong style={{ color: '#ffffff' }}>SevenStar Multispecialty Hospital &amp; Research Centre</strong>
              <div>24x7 Cardiac, Neuro, Trauma, Critical Care &amp; Diagnostic Services</div>
            </div>
            <div>
              Emergency Helpline: 0712-6699999 · Ambulance: 108 · All Clinical Information Verified by NIH &amp; Hospital Protocols
            </div>
          </div>
        </footer>
      </div>

      <ChatbotWidget open={chatOpen} setOpen={setChatOpen} />
    </div>
  );
}
