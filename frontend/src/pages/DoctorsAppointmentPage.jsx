import React, { useEffect, useState } from 'react';
import { apiRequest } from '../api.js';
import Icon from '../icons.jsx';

export default function DoctorsAppointmentPage({ preset, onOpenChat }) {
  const [doctors, setDoctors] = useState([]);
  const [appointments, setAppointments] = useState([]);
  const [selectedDocId, setSelectedDocId] = useState('Doctor 1');
  const [patientName, setPatientName] = useState('');
  const [phone, setPhone] = useState('');
  const [date, setDate] = useState(new Date().toISOString().slice(0, 10));
  const [slot, setSlot] = useState('10:30 AM');
  const [notes, setNotes] = useState('');
  const [confirmed, setConfirmed] = useState(null);
  const [filterDoc, setFilterDoc] = useState('ALL');
  const [searchTerm, setSearchTerm] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [rescheduleRef, setRescheduleRef] = useState(null);
  const [rescheduleDate, setRescheduleDate] = useState('');
  const [rescheduleSlot, setRescheduleSlot] = useState('');

  async function loadAll(targetDate = date) {
    setError('');
    try {
      const [docRes, apptRes] = await Promise.all([
        apiRequest(`/appointments/doctors?date=${encodeURIComponent(targetDate)}`),
        apiRequest('/appointments'),
      ]);
      const docs = docRes.doctors || [];
      setDoctors(docs);
      setAppointments(apptRes.appointments || []);
      const curDoc = docs.find((d) => d.doctor_id === selectedDocId) || docs[0];
      if (curDoc && curDoc.available_slots?.length && !curDoc.available_slots.includes(slot)) {
        setSlot(curDoc.available_slots[0]);
      }
    } catch (err) {
      setError(`Could not load appointment registry: ${err.message}`);
    }
  }

  useEffect(() => {
    loadAll(date);
    function onRefresh() {
      loadAll(date);
    }
    window.addEventListener('hospital-appointments-updated', onRefresh);
    return () => window.removeEventListener('hospital-appointments-updated', onRefresh);
  }, [date]);

  useEffect(() => {
    if (preset?.doctorId) {
      setSelectedDocId(preset.doctorId);
      if (preset.slot) setSlot(preset.slot);
      if (preset.reason) setNotes(preset.reason);
    }
  }, [preset]);

  const currentDoctor = doctors.find((d) => d.doctor_id === selectedDocId) || doctors[0];

  function selectDoctorForBooking(doc) {
    setSelectedDocId(doc.doctor_id);
    if (doc.available_slots?.length) {
      setSlot(doc.available_slots[0]);
    } else if (doc.slots?.length) {
      setSlot(doc.slots[0]);
    }
    setConfirmed(null);
  }

  async function submitBooking(e) {
    e.preventDefault();
    if (!patientName.trim() || !phone.trim()) return;
    setLoading(true);
    setError('');
    try {
      const res = await apiRequest('/appointments/book', {
        method: 'POST',
        body: {
          doctor_id: selectedDocId,
          patient_name: patientName.trim(),
          phone: phone.trim(),
          date,
          slot,
          reason: notes.trim() || `OPD Consultation with ${selectedDocId}`,
          booked_via: 'Web Portal',
        },
      });
      setConfirmed(res.appointment);
      setPatientName('');
      setPhone('');
      setNotes('');
      await loadAll(date);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  async function handleCancel(refId) {
    setLoading(true);
    setError('');
    try {
      await apiRequest(`/appointments/${encodeURIComponent(refId)}/cancel`, {
        method: 'POST',
      });
      await loadAll(date);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  function startReschedule(appt) {
    setRescheduleRef(appt.reference_id);
    setRescheduleDate(appt.date);
    setRescheduleSlot(appt.slot);
  }

  async function submitReschedule(refId) {
    setLoading(true);
    setError('');
    try {
      await apiRequest(`/appointments/${encodeURIComponent(refId)}/reschedule`, {
        method: 'POST',
        body: { date: rescheduleDate, slot: rescheduleSlot },
      });
      setRescheduleRef(null);
      await loadAll(date);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  const filteredAppointments = appointments.filter((a) => {
    if (filterDoc !== 'ALL' && a.doctor_id !== filterDoc) return false;
    if (searchTerm.trim()) {
      const q = searchTerm.toLowerCase();
      const hay = `${a.reference_id} ${a.patient_name} ${a.doctor_id} ${a.doctor_name} ${a.department} ${a.reason}`.toLowerCase();
      if (!hay.includes(q)) return false;
    }
    return true;
  });

  return (
    <div>
      <div className="section-heading">
        <div>
          <h2>Senior Consultants &amp; Live OPD Appointment Desk (Doctor 1 – Doctor 8)</h2>
          <p>
            Select a consultant and open time slot below, or book directly through the 24x7 Hospital Care Chatbot.
          </p>
        </div>
        <div style={{ display: 'flex', gap: 8 }}>
          <button className="btn btn-teal" onClick={onOpenChat}>
            <Icon name="chat" size={16} />
            <span>Book via AI Chatbot</span>
          </button>
          <button className="btn" onClick={() => loadAll(date)}>
            <Icon name="refresh" size={15} />
            <span>Refresh Schedule</span>
          </button>
        </div>
      </div>

      {error && <div className="callout callout-danger">{error}</div>}

      <div className="grid-main-aside" style={{ marginBottom: '2rem' }}>
        <div>
          <div className="grid-2">
            {doctors.map((d) => {
              const isSelected = d.doctor_id === selectedDocId;
              return (
                <div
                  key={d.doctor_id}
                  className="card"
                  style={{
                    display: 'flex',
                    flexDirection: 'column',
                    gap: 8,
                    borderColor: isSelected ? 'var(--brand-primary)' : 'var(--border)',
                    boxShadow: isSelected ? '0 0 0 2px rgba(0, 102, 162, 0.2)' : undefined,
                  }}
                >
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 8 }}>
                    <span className="pill-badge">{d.doctor_id} · {d.department}</span>
                    <span className="pill-badge pill-positive">Rs. {d.consultation_fee_inr}</span>
                  </div>
                  <h3 style={{ fontSize: '0.96rem', fontWeight: 700 }}>{d.name}</h3>
                  <div style={{ fontSize: '0.79rem', color: 'var(--text-secondary)' }}>
                    {d.qualification} · {d.experience}
                  </div>
                  <div style={{ fontSize: '0.78rem', color: 'var(--text-muted)' }}>
                    <strong>Location:</strong> {d.room}
                  </div>
                  <div style={{ fontSize: '0.78rem', color: 'var(--text-muted)' }}>
                    <strong>OPD Hours:</strong> {d.opd_days} · {d.timings}
                  </div>

                  <div style={{ marginTop: 4 }}>
                    <div style={{ fontSize: '0.73rem', fontWeight: 700, color: 'var(--text-secondary)', marginBottom: 4 }}>
                      Available Slots ({date}):
                    </div>
                    <div style={{ display: 'flex', flexWrap: 'wrap', gap: 5 }}>
                      {(d.slots || []).slice(0, 6).map((s) => {
                        const isBooked = (d.booked_slots || []).includes(s);
                        const isChosen = isSelected && slot === s;
                        return (
                          <button
                            key={s}
                            type="button"
                            disabled={isBooked}
                            onClick={() => {
                              setSelectedDocId(d.doctor_id);
                              setSlot(s);
                            }}
                            className={`btn btn-sm ${isChosen ? 'btn-primary' : ''}`}
                            style={{
                              padding: '2px 8px',
                              fontSize: '0.72rem',
                              textDecoration: isBooked ? 'line-through' : 'none',
                            }}
                            title={isBooked ? 'Slot already booked' : `Select ${s} with ${d.doctor_id}`}
                          >
                            {s}
                          </button>
                        );
                      })}
                    </div>
                  </div>

                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginTop: 6, paddingTop: 8, borderTop: '1px solid var(--border)' }}>
                    <span style={{ fontSize: '0.74rem', color: 'var(--text-muted)' }}>
                      {d.available_slots?.length || 0} open slots · {d.total_appointments || 0} scheduled
                    </span>
                    <button
                      type="button"
                      className={`btn btn-sm ${isSelected ? 'btn-teal' : 'btn-primary'}`}
                      onClick={() => selectDoctorForBooking(d)}
                    >
                      <Icon name="calendar" size={13} />
                      <span>{isSelected ? `Selected (${d.doctor_id})` : `Book ${d.doctor_id}`}</span>
                    </button>
                  </div>
                </div>
              );
            })}
          </div>
        </div>

        <div className="card" style={{ position: 'sticky', top: 105 }}>
          <h3 style={{ fontSize: '1.06rem', marginBottom: 4 }}>Book an OPD Appointment</h3>
          <p style={{ fontSize: '0.8rem', color: 'var(--text-muted)', marginBottom: 12 }}>
            Bookings are saved to the hospital registry and immediately accessible in the AI Chatbot.
          </p>

          {confirmed && (
            <div className="callout" style={{ marginBottom: 14, borderLeftColor: 'var(--brand-secondary)', background: 'var(--teal-soft)' }}>
              <div style={{ fontWeight: 800, color: 'var(--brand-secondary)', marginBottom: 4 }}>
                Appointment Confirmed — {confirmed.reference_id}
              </div>
              <div style={{ fontSize: '0.81rem' }}><strong>Consultant:</strong> {confirmed.doctor_name}</div>
              <div style={{ fontSize: '0.81rem' }}><strong>Location:</strong> {confirmed.room}</div>
              <div style={{ fontSize: '0.81rem' }}><strong>Patient:</strong> {confirmed.patient_name} ({confirmed.phone})</div>
              <div style={{ fontSize: '0.81rem' }}><strong>Date &amp; Slot:</strong> {confirmed.date} at <strong>{confirmed.slot}</strong></div>
              <div style={{ fontSize: '0.81rem' }}><strong>Consultation Fee:</strong> Rs. {confirmed.consultation_fee_inr}</div>
            </div>
          )}

          <form onSubmit={submitBooking} style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
            <div>
              <label style={{ fontSize: '0.78rem', fontWeight: 600 }}>Select Consultant (Doctor 1 – Doctor 8)</label>
              <select
                className="select"
                value={selectedDocId}
                onChange={(e) => {
                  const nextDoc = doctors.find((d) => d.doctor_id === e.target.value);
                  setSelectedDocId(e.target.value);
                  if (nextDoc?.available_slots?.length) setSlot(nextDoc.available_slots[0]);
                }}
              >
                {doctors.map((d) => (
                  <option key={d.doctor_id} value={d.doctor_id}>
                    {d.name} (Rs. {d.consultation_fee_inr})
                  </option>
                ))}
              </select>
            </div>

            <div className="grid-2" style={{ gap: 8 }}>
              <div>
                <label style={{ fontSize: '0.78rem', fontWeight: 600 }}>Appointment Date</label>
                <input
                  type="date"
                  className="input"
                  value={date}
                  onChange={(e) => setDate(e.target.value)}
                />
              </div>
              <div>
                <label style={{ fontSize: '0.78rem', fontWeight: 600 }}>Preferred Time Slot</label>
                <select className="select" value={slot} onChange={(e) => setSlot(e.target.value)}>
                  {(currentDoctor?.slots || ['09:30 AM', '10:00 AM', '10:30 AM', '11:00 AM', '02:00 PM']).map((s) => {
                    const taken = (currentDoctor?.booked_slots || []).includes(s);
                    return (
                      <option key={s} value={s}>
                        {s} {taken ? '(Booked - Auto-Next)' : '(Available)'}
                      </option>
                    );
                  })}
                </select>
              </div>
            </div>

            <div>
              <label style={{ fontSize: '0.78rem', fontWeight: 600 }}>Patient Full Name</label>
              <input
                className="input"
                required
                value={patientName}
                onChange={(e) => setPatientName(e.target.value)}
                placeholder="e.g. Rahul Sharma"
              />
            </div>

            <div>
              <label style={{ fontSize: '0.78rem', fontWeight: 600 }}>Mobile Number</label>
              <input
                className="input"
                required
                value={phone}
                onChange={(e) => setPhone(e.target.value)}
                placeholder="+91 9876543210"
              />
            </div>

            <div>
              <label style={{ fontSize: '0.78rem', fontWeight: 600 }}>Clinical Notes / Visit Reason</label>
              <textarea
                className="textarea"
                rows={2}
                value={notes}
                onChange={(e) => setNotes(e.target.value)}
                placeholder="Symptoms, checkup package, or follow-up reason..."
              />
            </div>

            <button className="btn btn-teal" type="submit" disabled={loading}>
              <Icon name="check" size={16} />
              <span>{loading ? 'Confirming...' : `Confirm Appointment with ${selectedDocId}`}</span>
            </button>
          </form>
        </div>
      </div>

      <div className="card">
        <div className="section-heading" style={{ marginBottom: 12 }}>
          <div>
            <h3 style={{ fontSize: '1.1rem' }}>
              Live Hospital OPD Appointments Registry ({filteredAppointments.length} Records)
            </h3>
            <p>
              Synchronized dataset of all appointments booked via the Web Portal and the 24x7 AI Care Chatbot.
            </p>
          </div>
          <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
            <select
              className="select"
              style={{ width: 'auto', padding: '0.4rem 0.7rem', fontSize: '0.8rem' }}
              value={filterDoc}
              onChange={(e) => setFilterDoc(e.target.value)}
            >
              <option value="ALL">All Consultants (Doctor 1–8)</option>
              {doctors.map((d) => (
                <option key={d.doctor_id} value={d.doctor_id}>
                  {d.doctor_id} — {d.specialist_name}
                </option>
              ))}
            </select>
            <input
              className="input"
              style={{ width: 240, padding: '0.4rem 0.75rem', fontSize: '0.8rem' }}
              placeholder="Search SSH-ID, patient, symptom..."
              value={searchTerm}
              onChange={(e) => setSearchTerm(e.target.value)}
            />
          </div>
        </div>

        <div style={{ overflowX: 'auto' }}>
          <table className="hosp-table">
            <thead>
              <tr>
                <th>Ref ID</th>
                <th>Consultant</th>
                <th>Department &amp; Room</th>
                <th>Patient Name</th>
                <th>Contact</th>
                <th>Date &amp; Slot</th>
                <th>Reason / Notes</th>
                <th>Source</th>
                <th>Status</th>
                <th>Action</th>
              </tr>
            </thead>
            <tbody>
              {filteredAppointments.map((a) => (
                <tr key={a.reference_id}>
                  <td><strong>{a.reference_id}</strong></td>
                  <td>
                    <strong>{a.doctor_id}</strong>
                    <div style={{ fontSize: '0.74rem', color: 'var(--text-muted)' }}>{a.doctor_name.replace(/^Doctor \d+ — /, '')}</div>
                  </td>
                  <td>
                    <div>{a.department}</div>
                    <div style={{ fontSize: '0.73rem', color: 'var(--text-muted)' }}>{a.room}</div>
                  </td>
                  <td><strong>{a.patient_name}</strong></td>
                  <td>{a.phone}</td>
                  <td>
                    <div><strong>{a.slot}</strong></div>
                    <div style={{ fontSize: '0.74rem', color: 'var(--text-muted)' }}>{a.date}</div>
                  </td>
                  <td style={{ maxWidth: 210 }}>{a.reason}</td>
                  <td>
                    <span className="pill-badge">{a.booked_via || 'Web Portal'}</span>
                  </td>
                  <td>
                    <span className={`pill-badge ${a.status === 'Cancelled' ? 'pill-negative' : 'pill-positive'}`}>
                      {a.status}
                    </span>
                  </td>
                  <td>
                    {a.status !== 'Cancelled' ? (
                      rescheduleRef === a.reference_id ? (
                        <div style={{ display: 'flex', flexDirection: 'column', gap: 4 }}>
                          <input
                            type="date"
                            className="input"
                            style={{ padding: '2px 6px', fontSize: '0.73rem' }}
                            value={rescheduleDate}
                            onChange={(e) => setRescheduleDate(e.target.value)}
                          />
                          <select
                            className="select"
                            style={{ padding: '2px 6px', fontSize: '0.73rem' }}
                            value={rescheduleSlot}
                            onChange={(e) => setRescheduleSlot(e.target.value)}
                          >
                            {(doctors.find((d) => d.doctor_id === a.doctor_id)?.slots || [
                              '09:30 AM', '10:00 AM', '10:30 AM', '11:00 AM', '02:00 PM', '03:00 PM',
                            ]).map((s) => (
                              <option key={s} value={s}>{s}</option>
                            ))}
                          </select>
                          <div style={{ display: 'flex', gap: 4 }}>
                            <button
                              type="button"
                              className="btn btn-sm btn-teal"
                              style={{ padding: '2px 6px', fontSize: '0.7rem' }}
                              onClick={() => submitReschedule(a.reference_id)}
                              disabled={loading}
                            >
                              Save
                            </button>
                            <button
                              type="button"
                              className="btn btn-sm"
                              style={{ padding: '2px 6px', fontSize: '0.7rem' }}
                              onClick={() => setRescheduleRef(null)}
                            >
                              Close
                            </button>
                          </div>
                        </div>
                      ) : (
                        <div style={{ display: 'flex', gap: 4, flexWrap: 'wrap' }}>
                          <button
                            type="button"
                            className="btn btn-sm"
                            onClick={() => startReschedule(a)}
                            disabled={loading}
                          >
                            Reschedule
                          </button>
                          <button
                            type="button"
                            className="btn btn-sm"
                            style={{ color: 'var(--brand-accent)' }}
                            onClick={() => handleCancel(a.reference_id)}
                            disabled={loading}
                          >
                            Cancel
                          </button>
                        </div>
                      )
                    ) : (
                      <span style={{ fontSize: '0.74rem', color: 'var(--text-muted)' }}>Released</span>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
