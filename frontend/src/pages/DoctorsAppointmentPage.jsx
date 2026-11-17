import React, { useState } from 'react';
import Icon from '../icons.jsx';

const DOCTORS = [
  {
    name: 'Dr. Rajeshwari Deshmukh, MD, DM (Cardiology)',
    dept: 'Cardiac Sciences',
    exp: '22+ Years Experience',
    timings: 'Mon – Sat · 10:00 AM – 4:00 PM',
  },
  {
    name: 'Dr. Vikramaditya Kulkarni, MS, MCh (Neurosurgery)',
    dept: 'Neuro Sciences',
    exp: '19+ Years Experience',
    timings: 'Mon – Sat · 11:00 AM – 5:00 PM',
  },
  {
    name: 'Dr. Ananya Chitnis, MD (Internal Medicine & Diabetology)',
    dept: 'Internal Medicine',
    exp: '15+ Years Experience',
    timings: 'Mon – Sat · 9:30 AM – 3:30 PM',
  },
  {
    name: 'Dr. Siddharth Patwardhan, MS (Ortho), Fellowship (Germany)',
    dept: 'Orthopaedics & Joint Replacement',
    exp: '18+ Years Experience',
    timings: 'Mon – Sat · 12:00 PM – 6:00 PM',
  },
];

export default function DoctorsAppointmentPage() {
  const [selectedDoc, setSelectedDoc] = useState(DOCTORS[0].name);
  const [patientName, setPatientName] = useState('');
  const [phone, setPhone] = useState('');
  const [date, setDate] = useState('');
  const [notes, setNotes] = useState('');
  const [confirmed, setConfirmed] = useState(null);

  function submitBooking(e) {
    e.preventDefault();
    if (!patientName.trim() || !phone.trim()) return;
    setConfirmed({
      ref: `SSH-${Math.floor(100000 + Math.random() * 900000)}`,
      doctor: selectedDoc,
      patient: patientName,
      date: date || 'Next Available OPD Slot',
    });
  }

  return (
    <div className="grid-main-aside">
      <div>
        <div className="section-heading">
          <div>
            <h2>Senior Consultants &amp; Specialists</h2>
            <p>Schedule an outpatient consultation or second opinion with our department heads.</p>
          </div>
        </div>

        <div className="grid-2">
          {DOCTORS.map((d) => (
            <div key={d.name} className="card" style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
              <span className="pill-badge" style={{ alignSelf: 'flex-start' }}>{d.dept}</span>
              <h3 style={{ fontSize: '0.98rem', fontWeight: 700 }}>{d.name}</h3>
              <div style={{ fontSize: '0.82rem', color: 'var(--text-secondary)' }}>{d.exp}</div>
              <div style={{ fontSize: '0.8rem', color: 'var(--text-muted)' }}>OPD: {d.timings}</div>
              <button
                className="btn btn-sm btn-primary"
                style={{ marginTop: 6, alignSelf: 'flex-start' }}
                onClick={() => setSelectedDoc(d.name)}
              >
                Select for Appointment
              </button>
            </div>
          ))}
        </div>
      </div>

      <div className="card">
        <h3 style={{ fontSize: '1.05rem', marginBottom: 6 }}>Book an OPD Appointment</h3>
        <p style={{ fontSize: '0.82rem', color: 'var(--text-muted)', marginBottom: 14 }}>
          Instant confirmation via Hospital OPD Desk.
        </p>

        {confirmed && (
          <div className="callout" style={{ marginBottom: 12 }}>
            <strong>Appointment Confirmed ({confirmed.ref})</strong>
            <div>Patient: {confirmed.patient}</div>
            <div>Consultant: {confirmed.doctor}</div>
            <div>Slot: {confirmed.date}</div>
          </div>
        )}

        <form onSubmit={submitBooking} style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
          <div>
            <label style={{ fontSize: '0.78rem', fontWeight: 600 }}>Consultant</label>
            <select className="select" value={selectedDoc} onChange={(e) => setSelectedDoc(e.target.value)}>
              {DOCTORS.map((d) => (
                <option key={d.name} value={d.name}>{d.name}</option>
              ))}
            </select>
          </div>
          <div>
            <label style={{ fontSize: '0.78rem', fontWeight: 600 }}>Patient Full Name</label>
            <input className="input" required value={patientName} onChange={(e) => setPatientName(e.target.value)} placeholder="Enter full name" />
          </div>
          <div>
            <label style={{ fontSize: '0.78rem', fontWeight: 600 }}>Mobile Number</label>
            <input className="input" required value={phone} onChange={(e) => setPhone(e.target.value)} placeholder="+91 98XXXXXXXX" />
          </div>
          <div>
            <label style={{ fontSize: '0.78rem', fontWeight: 600 }}>Preferred Date</label>
            <input type="date" className="input" value={date} onChange={(e) => setDate(e.target.value)} />
          </div>
          <div>
            <label style={{ fontSize: '0.78rem', fontWeight: 600 }}>Clinical Notes / Symptoms</label>
            <textarea className="textarea" rows={3} value={notes} onChange={(e) => setNotes(e.target.value)} placeholder="Brief reason for visit..." />
          </div>
          <button className="btn btn-teal" type="submit">
            <Icon name="check" size={16} />
            <span>Confirm Appointment</span>
          </button>
        </form>
      </div>
    </div>
  );
}
