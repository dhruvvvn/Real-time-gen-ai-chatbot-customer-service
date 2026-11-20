import React from 'react';
import Icon from '../icons.jsx';

const FEATURED_DEPARTMENTS = [
  {
    title: 'Cardiac Sciences & Cath Lab (Doctor 1)',
    image: '/images/dept_cardiology.jpg',
    desc: '24x7 Primary Angioplasty, CABG, Electrophysiology, Structural Heart Interventions, and Dedicated Coronary Care Unit (CCU) led by Doctor 1 (Dr. Rajeshwari Deshmukh).',
    target: 'doctors',
    preset: { doctorId: 'Doctor 1', reason: 'Cardiac Sciences Consultation' },
  },
  {
    title: 'Radiology, Imaging & Tele-Diagnostics',
    image: '/images/dept_imaging.jpg',
    desc: '3T Silent MRI, 128-Slice Cardiac CT, Digital Mammography, and AI-Assisted Visual Device & Report Triage.',
    target: 'diagnostics',
    preset: null,
  },
  {
    title: 'Academic Research & Clinical Trials',
    image: '/images/dept_research.jpg',
    desc: 'Evidence-based clinical knowledge base indexing over 76,000 NIH medical references and peer-reviewed research publications.',
    target: 'research',
    preset: null,
  },
];

const HOSPITAL_STATS = [
  { value: '300+', label: 'Super-Specialty Beds & Modular ICUs' },
  { value: 'Doctor 1–8', label: 'Senior Full-Time Department Heads' },
  { value: '24x7', label: 'Level-1 Trauma, Cardiac & Stroke Care' },
  { value: '50+', label: 'Cashless Insurance & TPA Partners' },
];

const CHECKUP_PACKAGES = [
  {
    name: 'Executive Heart Check',
    price: 'Rs. 3,499',
    investigations: '2D Echo, TMT, Lipid Profile, HbA1c, 12-Lead ECG, Cardiologist Consult (Doctor 1)',
    doctorId: 'Doctor 1',
    slot: '10:00 AM',
  },
  {
    name: 'Comprehensive Whole Body',
    price: 'Rs. 2,999',
    investigations: 'CBC, Liver & Renal Panel, Thyroid Profile, USG Abdomen, Chest X-Ray, Physician (Doctor 3)',
    doctorId: 'Doctor 3',
    slot: '09:30 AM',
  },
  {
    name: 'Senior Citizen Wellness',
    price: 'Rs. 2,799',
    investigations: 'DEXA Bone Densitometry, Vitamin D/B12, ECG, Ophthalmology, Orthopaedic Consult (Doctor 4)',
    doctorId: 'Doctor 4',
    slot: '11:30 AM',
  },
];

export default function HomePage({ onNavigate, onOpenChat }) {
  return (
    <div>
      <section className="hosp-hero">
        <div className="hosp-hero-content">
          <span className="hero-kicker">NABH Accredited Multispecialty Tertiary Care</span>
          <h1>Compassionate Clinical Excellence Powered by Advanced Medical Technology</h1>
          <p>
            Sumitra Multispecialty Hospital &amp; Research Centre brings together world-renowned clinicians
            (Doctor 1 – Doctor 8), modular operation theatres, 24x7 critical care, and instant AI chatbot
            appointment booking under one roof.
          </p>
          <div className="hero-cta-row">
            <button
              className="btn btn-teal"
              onClick={() => onNavigate('doctors', { doctorId: 'Doctor 1' })}
            >
              <Icon name="calendar" size={16} />
              <span>Book an Appointment</span>
            </button>
            <button
              className="btn"
              style={{ background: '#ffffff', color: '#0a2540', borderColor: '#ffffff' }}
              onClick={() => onNavigate('diagnostics')}
            >
              <Icon name="stethoscope" size={16} />
              <span>Clinical Symptom &amp; Scan Desk</span>
            </button>
            <button
              className="btn"
              style={{ background: 'rgba(255,255,255,0.14)', color: '#ffffff', borderColor: 'rgba(255,255,255,0.35)' }}
              onClick={onOpenChat}
            >
              <Icon name="chat" size={16} />
              <span>Book via 24x7 Care Chatbot</span>
            </button>
          </div>
        </div>
      </section>

      <section className="quick-strip">
        <div className="quick-box" onClick={() => onNavigate('doctors')}>
          <div className="quick-icon">
            <Icon name="user" size={20} />
          </div>
          <div>
            <h4>Book Doctor 1 – Doctor 8</h4>
            <p>View live OPD slots, book manually, or check existing hospital appointments.</p>
          </div>
        </div>

        <div className="quick-box" onClick={() => onNavigate('diagnostics')}>
          <div className="quick-icon" style={{ background: 'var(--teal-soft)', color: 'var(--brand-secondary)' }}>
            <Icon name="activity" size={20} />
          </div>
          <div>
            <h4>Symptom &amp; Report Triage</h4>
            <p>Check clinical guidance from NIH medical references or inspect device photos.</p>
          </div>
        </div>

        <div className="quick-box" onClick={() => onNavigate('relations')}>
          <div className="quick-icon" style={{ background: 'var(--danger-soft)', color: 'var(--brand-accent)' }}>
            <Icon name="globe" size={20} />
          </div>
          <div>
            <h4>International &amp; Multilingual Desk</h4>
            <p>Dedicated patient assistance in English, Hindi, Hinglish, Spanish, and French.</p>
          </div>
        </div>

        <div className="quick-box" onClick={() => onNavigate('library')}>
          <div className="quick-icon">
            <Icon name="book" size={20} />
          </div>
          <div>
            <h4>Patient Guidelines &amp; Policies</h4>
            <p>Visiting hours, ICU protocols, cashless insurance, and medical equipment guides.</p>
          </div>
        </div>
      </section>

      <section style={{ marginBottom: '2.25rem' }}>
        <div className="section-heading">
          <div>
            <h2>Centres of Clinical Excellence</h2>
            <p>Integrated multi-disciplinary institutes delivering tertiary and quaternary care.</p>
          </div>
          <button className="btn btn-sm" onClick={() => onNavigate('departments')}>
            <span>View All Specialties</span>
            <Icon name="arrowRight" size={14} />
          </button>
        </div>

        <div className="grid-3">
          {FEATURED_DEPARTMENTS.map((dept) => (
            <div key={dept.title} className="dept-photo-card">
              <img src={dept.image} alt={dept.title} />
              <div className="dept-photo-body">
                <h3>{dept.title}</h3>
                <p>{dept.desc}</p>
                <button
                  className="btn btn-sm btn-primary"
                  onClick={() => onNavigate(dept.target, dept.preset)}
                >
                  <span>{dept.target === 'doctors' ? 'Book Specialist' : 'Explore Workspace'}</span>
                  <Icon name="arrowRight" size={14} />
                </button>
              </div>
            </div>
          ))}
        </div>
      </section>

      <section className="grid-4" style={{ marginBottom: '2.25rem' }}>
        {HOSPITAL_STATS.map((st) => (
          <div key={st.label} className="card" style={{ textAlign: 'center', padding: '1.4rem 1rem' }}>
            <div style={{ fontSize: '1.85rem', fontWeight: 800, color: 'var(--brand-primary)' }}>{st.value}</div>
            <div style={{ fontSize: '0.82rem', color: 'var(--text-secondary)', marginTop: 4 }}>{st.label}</div>
          </div>
        ))}
      </section>

      <section className="grid-2">
        <div className="card">
          <div className="section-heading" style={{ marginBottom: 10 }}>
            <div>
              <h3 style={{ fontSize: '1.08rem' }}>Preventive Health Checkup Packages</h3>
              <p>Click Book to schedule directly with the package&apos;s lead consultant.</p>
            </div>
          </div>
          <table className="hosp-table">
            <thead>
              <tr>
                <th>Package Name</th>
                <th>Key Investigations &amp; Lead Doctor</th>
                <th>Fee</th>
                <th>Booking</th>
              </tr>
            </thead>
            <tbody>
              {CHECKUP_PACKAGES.map((pkg) => (
                <tr key={pkg.name}>
                  <td><strong>{pkg.name}</strong></td>
                  <td>{pkg.investigations}</td>
                  <td><strong>{pkg.price}</strong></td>
                  <td>
                    <button
                      className="btn btn-sm btn-primary"
                      onClick={() =>
                        onNavigate('doctors', {
                          doctorId: pkg.doctorId,
                          slot: pkg.slot,
                          reason: `${pkg.name} Package (${pkg.price})`,
                        })
                      }
                    >
                      Book
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        <div className="card">
          <div className="section-heading" style={{ marginBottom: 10 }}>
            <div>
              <h3 style={{ fontSize: '1.08rem' }}>Visiting Hours &amp; Quick Chatbot Actions</h3>
              <p>Designed to ensure patient rest, infection control, and instant digital booking.</p>
            </div>
          </div>
          <div style={{ display: 'flex', flexDirection: 'column', gap: 10, fontSize: '0.85rem', color: 'var(--text-secondary)' }}>
            <div className="callout" style={{ margin: 0 }}>
              <strong>In-Patient Wards:</strong> 11:00 AM – 1:00 PM &amp; 5:00 PM – 7:00 PM daily (maximum two visitors at a time).
            </div>
            <div className="callout" style={{ margin: 0 }}>
              <strong>Intensive Care Units (ICU / CCU / NICU):</strong> 12:00 PM – 12:30 PM &amp; 6:00 PM – 6:30 PM (one attendant pass).
            </div>
            <div className="callout" style={{ margin: 0 }}>
              <strong>Instant Chatbot Booking:</strong> Open the 24x7 Care Chatbot and type{' '}
              <code>&quot;Book appointment with Doctor 1 at 10:30 AM for Rahul Sharma&quot;</code> to book directly in chat.
            </div>
          </div>
        </div>
      </section>
    </div>
  );
}
