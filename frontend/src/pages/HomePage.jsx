import React from 'react';
import Icon from '../icons.jsx';

const FEATURED_DEPARTMENTS = [
  {
    title: 'Cardiac Sciences & Cath Lab',
    image: '/images/dept_cardiology.jpg',
    desc: '24x7 Primary Angioplasty, CABG, Electrophysiology, Structural Heart Interventions, and Dedicated Coronary Care Unit (CCU).',
    target: 'departments',
  },
  {
    title: 'Radiology, Imaging & Tele-Diagnostics',
    image: '/images/dept_imaging.jpg',
    desc: '3T Silent MRI, 128-Slice Cardiac CT, Digital Mammography, and AI-Assisted Visual Device & Report Triage.',
    target: 'diagnostics',
  },
  {
    title: 'Academic Research & Clinical Trials',
    image: '/images/dept_research.jpg',
    desc: 'Evidence-based clinical knowledge base indexing over 76,000 NIH medical references and peer-reviewed research publications.',
    target: 'research',
  },
];

const HOSPITAL_STATS = [
  { value: '300+', label: 'Super-Specialty Beds & Modular ICUs' },
  { value: '85+', label: 'Senior Full-Time Consultants' },
  { value: '24x7', label: 'Level-1 Trauma, Cardiac & Stroke Care' },
  { value: '50+', label: 'Cashless Insurance & TPA Partners' },
];

export default function HomePage({ onNavigate, onOpenChat }) {
  return (
    <div>
      <section className="hosp-hero">
        <div className="hosp-hero-content">
          <span className="hero-kicker">NABH Accredited Multispecialty Tertiary Care</span>
          <h1>Compassionate Clinical Excellence Powered by Advanced Medical Technology</h1>
          <p>
            SevenStar Multispecialty Hospital &amp; Research Centre brings together world-renowned clinicians,
            modular operation theatres, 24x7 critical care, and multilingual patient assistance under one roof.
          </p>
          <div className="hero-cta-row">
            <button className="btn btn-teal" onClick={() => onNavigate('doctors')}>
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
              <span>24x7 Digital Care Desk</span>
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
            <h4>Find a Specialist</h4>
            <p>Consult 85+ senior specialists across 24 clinical departments.</p>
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
                <button className="btn btn-sm btn-primary" onClick={() => onNavigate(dept.target)}>
                  <span>Explore Department</span>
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
              <p>Comprehensive annual screening tailored for every age group.</p>
            </div>
          </div>
          <table className="hosp-table">
            <thead>
              <tr>
                <th>Package Name</th>
                <th>Key Investigations</th>
                <th>Booking</th>
              </tr>
            </thead>
            <tbody>
              <tr>
                <td><strong>Executive Heart Check</strong></td>
                <td>2D Echo, TMT, Lipid Profile, HbA1c, Cardiologist Consult</td>
                <td><button className="btn btn-sm" onClick={() => onNavigate('doctors')}>Book</button></td>
              </tr>
              <tr>
                <td><strong>Comprehensive Whole Body</strong></td>
                <td>CBC, Liver &amp; Renal Panel, USG Abdomen, Chest X-Ray, Physician</td>
                <td><button className="btn btn-sm" onClick={() => onNavigate('doctors')}>Book</button></td>
              </tr>
              <tr>
                <td><strong>Senior Citizen Wellness</strong></td>
                <td>Bone Densitometry, Vitamin D/B12, ECG, Ophthalmology, Physiotherapy</td>
                <td><button className="btn btn-sm" onClick={() => onNavigate('doctors')}>Book</button></td>
              </tr>
            </tbody>
          </table>
        </div>

        <div className="card">
          <div className="section-heading" style={{ marginBottom: 10 }}>
            <div>
              <h3 style={{ fontSize: '1.08rem' }}>Visiting Hours &amp; Patient Support</h3>
              <p>Designed to ensure patient rest, infection control, and seamless family updates.</p>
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
              <strong>24x7 Pharmacy, Blood Bank &amp; Trauma:</strong> Gate No. 1, Ground Floor — Direct Helpline: 0712-6699999.
            </div>
          </div>
        </div>
      </section>
    </div>
  );
}
