import React from 'react';
import Icon from '../icons.jsx';

const SPECIALTIES = [
  {
    icon: 'heart',
    name: 'Cardiac Sciences',
    lead: 'Interventional Cardiology & Cardiothoracic Surgery',
    services: '24x7 Primary Angioplasty, Complex Coronary Stenting, Beating-Heart CABG, Valve Repair, Pacemaker & ICD Implantation.',
  },
  {
    icon: 'brain',
    name: 'Neuro Sciences',
    lead: 'Neurology, Stroke ICU & Minimal Access Neurosurgery',
    services: 'Golden-Hour Thrombolysis, Mechanical Thrombectomy, Brain Tumor Navigation Surgery, Spine Microsurgery, Epilepsy Clinic.',
  },
  {
    icon: 'bone',
    name: 'Orthopaedics & Joint Replacement',
    lead: 'Robotic Knee, Hip & Sports Medicine Institute',
    services: 'Computer-Assisted Total Knee & Hip Replacement, Arthroscopic Ligament Reconstruction, Complex Poly-Trauma Fixation.',
  },
  {
    icon: 'activity',
    name: 'Critical Care & Emergency Medicine',
    lead: '65-Bed Modular Intensive Care & Level-1 Trauma',
    services: 'ECMO, CRRT Renal Support, Invasive Hemodynamic Monitoring, Dedicated Stroke & Cardiac Life-Support Ambulances.',
  },
  {
    icon: 'stethoscope',
    name: 'Internal Medicine & Endocrinology',
    lead: 'Chronic Disease, Diabetes & Infectious Diseases',
    services: 'Type 1 & 2 Diabetes Reversal & Management, Thyroid & Metabolic Disorders, Adult Immunization, Geriatric Care.',
  },
  {
    icon: 'baby',
    name: 'Mother & Child Care',
    lead: 'High-Risk Obstetrics, Gynaecology & Level-III NICU',
    services: 'Painless Labour Suites, Fetal Medicine, Laparoscopic Gynaecology, Pediatric Intensive Care, Neonatal Ventilation.',
  },
];

export default function DepartmentsPage({ onNavigate }) {
  return (
    <div>
      <div className="section-heading">
        <div>
          <h2>Centres of Excellence &amp; Clinical Specialties</h2>
          <p>Multi-disciplinary teams backed by evidence-based clinical protocols and 24x7 diagnostic support.</p>
        </div>
        <button className="btn btn-primary" onClick={() => onNavigate('doctors')}>
          <Icon name="calendar" size={16} />
          <span>Book Specialist Consultation</span>
        </button>
      </div>

      <div className="grid-3" style={{ marginBottom: '2rem' }}>
        {SPECIALTIES.map((sp) => (
          <div key={sp.name} className="card" style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: 12 }}>
              <div className="quick-icon">
                <Icon name={sp.icon} size={20} />
              </div>
              <div>
                <h3 style={{ fontSize: '1.02rem', fontWeight: 700 }}>{sp.name}</h3>
                <div style={{ fontSize: '0.75rem', color: 'var(--brand-secondary)', fontWeight: 600 }}>{sp.lead}</div>
              </div>
            </div>
            <p style={{ fontSize: '0.84rem', color: 'var(--text-secondary)', flex: 1 }}>{sp.services}</p>
            <div style={{ display: 'flex', gap: 8, paddingTop: 8, borderTop: '1px solid var(--border)' }}>
              <button className="btn btn-sm btn-primary" onClick={() => onNavigate('doctors')}>
                Consult Doctor
              </button>
              <button className="btn btn-sm" onClick={() => onNavigate('diagnostics')}>
                Clinical Encyclopedia
              </button>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
