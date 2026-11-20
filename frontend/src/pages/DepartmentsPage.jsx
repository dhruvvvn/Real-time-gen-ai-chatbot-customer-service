import React from 'react';
import Icon from '../icons.jsx';

const SPECIALTIES = [
  {
    icon: 'heart',
    name: 'Cardiac Sciences',
    doctorId: 'Doctor 1',
    doctorLabel: 'Doctor 1 — Dr. Rajeshwari Deshmukh, MD, DM (Cardiology)',
    lead: 'Interventional Cardiology & Cardiothoracic Surgery',
    services: '24x7 Primary Angioplasty, Complex Coronary Stenting, Beating-Heart CABG, Valve Repair, Pacemaker & ICD Implantation.',
  },
  {
    icon: 'brain',
    name: 'Neuro Sciences',
    doctorId: 'Doctor 2',
    doctorLabel: 'Doctor 2 — Dr. Vikramaditya Kulkarni, MS, MCh (Neurosurgery)',
    lead: 'Neurology, Stroke ICU & Minimal Access Neurosurgery',
    services: 'Golden-Hour Thrombolysis, Mechanical Thrombectomy, Brain Tumor Navigation Surgery, Spine Microsurgery, Epilepsy Clinic.',
  },
  {
    icon: 'stethoscope',
    name: 'Internal Medicine & Endocrinology',
    doctorId: 'Doctor 3',
    doctorLabel: 'Doctor 3 — Dr. Ananya Chitnis, MD (Internal Medicine & Diabetology)',
    lead: 'Chronic Disease, Diabetes & Infectious Diseases',
    services: 'Type 1 & 2 Diabetes Reversal & Management, Thyroid & Metabolic Disorders, Adult Immunization, Geriatric Care.',
  },
  {
    icon: 'bone',
    name: 'Orthopaedics & Joint Replacement',
    doctorId: 'Doctor 4',
    doctorLabel: 'Doctor 4 — Dr. Siddharth Patwardhan, MS (Ortho)',
    lead: 'Robotic Knee, Hip & Sports Medicine Institute',
    services: 'Computer-Assisted Total Knee & Hip Replacement, Arthroscopic Ligament Reconstruction, Complex Poly-Trauma Fixation.',
  },
  {
    icon: 'baby',
    name: 'Mother & Child Care',
    doctorId: 'Doctor 5',
    doctorLabel: 'Doctor 5 — Dr. Meera Subramanian, MD, DGO',
    lead: 'High-Risk Obstetrics, Gynaecology & Level-III NICU',
    services: 'Painless Labour Suites, Fetal Medicine, Laparoscopic Gynaecology, Pediatric Intensive Care, Neonatal Ventilation.',
  },
  {
    icon: 'activity',
    name: 'Gastroenterology & Hepatology',
    doctorId: 'Doctor 6',
    doctorLabel: 'Doctor 6 — Dr. Arvind Sengupta, MD, DM (Gastro)',
    lead: 'Endoscopy, Hepatobiliary & Digestive Sciences',
    services: 'Diagnostic & Therapeutic Endoscopy, Colonoscopy, ERCP, Fatty Liver Clinic, Inflammatory Bowel Disease Management.',
  },
  {
    icon: 'shield',
    name: 'Critical Care & Pulmonology',
    doctorId: 'Doctor 7',
    doctorLabel: 'Doctor 7 — Dr. Kavanagh Rao, MD, FCCP',
    lead: '65-Bed Modular Intensive Care, Asthma & Sleep Lab',
    services: 'Bronchoscopy, Pulmonary Function Testing (Spirometry), BiPAP/CPAP Titration, ECMO, CRRT & Respiratory ICU.',
  },
  {
    icon: 'user',
    name: 'Dermatology & Clinical Cosmetology',
    doctorId: 'Doctor 8',
    doctorLabel: 'Doctor 8 — Dr. Prerna Joshi, MD (Dermatology)',
    lead: 'Medical Dermatology, Allergy & Dermatosurgery',
    services: 'Allergy Patch Testing, Psoriasis & Eczema Biologics, Dermoscopy, Acne & Scar Revision, Pediatric Dermatology.',
  },
];

export default function DepartmentsPage({ onNavigate }) {
  return (
    <div>
      <div className="section-heading">
        <div>
          <h2>Centres of Excellence &amp; Department Heads (Doctor 1 – Doctor 8)</h2>
          <p>Click Consult on any department to pre-select its lead specialist on the appointment booking desk.</p>
        </div>
        <button className="btn btn-primary" onClick={() => onNavigate('doctors', { doctorId: 'Doctor 1' })}>
          <Icon name="calendar" size={16} />
          <span>Open Full Appointment Desk</span>
        </button>
      </div>

      <div className="grid-2" style={{ marginBottom: '2rem' }}>
        {SPECIALTIES.map((sp) => (
          <div key={sp.name} className="card" style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
            <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: 12 }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: 12 }}>
                <div className="quick-icon">
                  <Icon name={sp.icon} size={20} />
                </div>
                <div>
                  <h3 style={{ fontSize: '1.02rem', fontWeight: 700 }}>{sp.name}</h3>
                  <div style={{ fontSize: '0.75rem', color: 'var(--brand-secondary)', fontWeight: 600 }}>{sp.lead}</div>
                </div>
              </div>
              <span className="pill-badge">{sp.doctorId}</span>
            </div>
            <div style={{ fontSize: '0.82rem', fontWeight: 600, color: 'var(--brand-primary)' }}>
              Lead Consultant: {sp.doctorLabel}
            </div>
            <p style={{ fontSize: '0.84rem', color: 'var(--text-secondary)', flex: 1 }}>{sp.services}</p>
            <div style={{ display: 'flex', gap: 8, paddingTop: 8, borderTop: '1px solid var(--border)' }}>
              <button
                className="btn btn-sm btn-primary"
                onClick={() =>
                  onNavigate('doctors', {
                    doctorId: sp.doctorId,
                    reason: `${sp.name} Consultation with ${sp.doctorId}`,
                  })
                }
              >
                <Icon name="calendar" size={14} />
                <span>Consult {sp.doctorId}</span>
              </button>
              <button className="btn btn-sm" onClick={() => onNavigate('diagnostics')}>
                <span>Clinical Encyclopedia</span>
              </button>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
