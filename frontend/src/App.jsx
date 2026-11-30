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

const NAV_ITEMS = [
  { id: 'home', icon: 'home', label: 'Hospital Home' },
  { id: 'departments', icon: 'heart', label: 'Specialties' },
  { id: 'doctors', icon: 'stethoscope', label: 'Doctors & Appointments' },
  { id: 'diagnostics', icon: 'activity', label: 'Clinical & Scan Triage' },
  { id: 'library', icon: 'book', label: 'Policies & Guides' },
  { id: 'research', icon: 'flask', label: 'Research Institute' },
  { id: 'relations', icon: 'globe', label: 'Multilingual Desk' },
];

export default function App() {
  const [activePage, setActivePage] = useState('home');
  const [bookingPreset, setBookingPreset] = useState(null);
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

  function navigateTo(page, preset = null) {
    if (preset) {
      setBookingPreset({ ...preset, ts: Date.now() });
    }
    setActivePage(page);
    window.scrollTo({ top: 0, behavior: 'smooth' });
  }

  return (
    <div className="hospital-layout-nosidebar">
      <div className="emergency-ribbon">
        <div className="ribbon-group">
          <span className="emergency-pill">
            <Icon name="ambulance" size={13} />
            <span>24x7 Emergency &amp; Trauma: 1800-000-0108 / 108</span>
          </span>
          <span className="ribbon-item">
            <Icon name="shield" size={13} />
            <span>24x7 Tertiary Multispecialty Care · Digital Hospital Portal</span>
          </span>
        </div>
        <div className="ribbon-group">
          <span className="ribbon-item">
            <Icon name="clock" size={13} />
            <span>OPD: Mon – Sat, 9:00 AM – 7:00 PM (Doctors 1–8)</span>
          </span>
          <span className="ribbon-item">
            <Icon name="activity" size={13} />
            <span>Clinical AI Services: {health?.status === 'ok' ? 'Online' : 'Active'}</span>
          </span>
          <button
            type="button"
            className="ribbon-theme-btn"
            onClick={() => setTheme(theme === 'light' ? 'dark' : 'light')}
            title={theme === 'light' ? 'Switch to Dark Mode' : 'Switch to Light Mode'}
          >
            <Icon name={theme === 'light' ? 'moon' : 'sun'} size={13} />
            <span>{theme === 'light' ? 'Dark Mode' : 'Light Mode'}</span>
          </button>
        </div>
      </div>

      <header className="hospital-topnav">
        <div className="topnav-upper">
          <div
            className="topnav-brand"
            onClick={() => navigateTo('home')}
            style={{ cursor: 'pointer' }}
          >
            <div className="hospital-emblem">+</div>
            <div>
              <div className="topnav-title">SUMITRA MULTISPECIALTY HOSPITAL</div>
              <div className="topnav-subtitle">
                &amp; Research Centre · NABH &amp; NABL Accredited Tertiary Care
              </div>
            </div>
          </div>

          <div className="header-actions">
            <span className="accreditation-badge">
              <Icon name="shield" size={14} />
              <span>NABH &amp; NABL Accredited</span>
            </span>
            <button
              className="btn btn-sm btn-primary"
              onClick={() => navigateTo('doctors', { doctorId: 'Doctor 1' })}
            >
              <Icon name="calendar" size={14} />
              <span>Book OPD Appointment</span>
            </button>
            <button className="btn btn-sm btn-teal" onClick={() => setChatOpen(true)}>
              <Icon name="chat" size={14} />
              <span>24x7 Hospital Chatbot</span>
            </button>
          </div>
        </div>

        <nav className="topnav-bar" aria-label="Main Hospital Navigation">
          {NAV_ITEMS.map((item) => (
            <button
              key={item.id}
              type="button"
              className={`topnav-link ${activePage === item.id ? 'active' : ''}`}
              onClick={() => navigateTo(item.id)}
            >
              <Icon name={item.icon} size={16} />
              <span>{item.label}</span>
            </button>
          ))}
        </nav>
      </header>

      <main className="page-body">
        {activePage === 'home' && (
          <HomePage
            onNavigate={navigateTo}
            onOpenChat={() => setChatOpen(true)}
          />
        )}
        {activePage === 'departments' && <DepartmentsPage onNavigate={navigateTo} />}
        {activePage === 'doctors' && (
          <DoctorsAppointmentPage
            preset={bookingPreset}
            onOpenChat={() => setChatOpen(true)}
          />
        )}
        {activePage === 'diagnostics' && <DiagnosticsTriagePage />}
        {activePage === 'library' && <HealthLibraryPage />}
        {activePage === 'research' && <MedicalResearchPage />}
        {activePage === 'relations' && <PatientRelationsPage />}
      </main>

      <footer className="hosp-footer">
        <div style={{ display: 'flex', justifyContent: 'space-between', flexWrap: 'wrap', gap: 16 }}>
          <div>
            <strong style={{ color: '#ffffff' }}>Sumitra Multispecialty Hospital &amp; Research Centre</strong>
            <div>24x7 Cardiac, Neuro, Ortho, Mother &amp; Child, Critical Care &amp; AI-Assisted Triage</div>
          </div>
          <div>
            Emergency Helpline: 1800-000-0108 · Ambulance: 108 / 112 · Consultants: Doctor 1 – Doctor 8
          </div>
        </div>
      </footer>

      <ChatbotWidget
        open={chatOpen}
        setOpen={setChatOpen}
        onNavigate={navigateTo}
      />
    </div>
  );
}
