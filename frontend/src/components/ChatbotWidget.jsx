import React, { useEffect, useState } from 'react';
import { apiRequest } from '../api.js';
import Icon from '../icons.jsx';

const LANG_LABELS = {
  auto: 'Auto-Detect',
  en: 'English',
  hi: 'Hindi',
  hinglish: 'Hinglish',
  es: 'Spanish',
  fr: 'French',
};

const QUICK_PROMPTS = [
  {
    label: 'Book Doctor 1 (10:30 AM)',
    query: 'Book an appointment with Doctor 1 at 10:30 AM for Rahul Sharma phone 9876543210',
    channel: 'support',
  },
  {
    label: 'Book Doctor 3 (Diabetes)',
    query: 'Book appointment with Doctor 3 at 11:00 AM for Priya Verma phone 9823012345',
    channel: 'support',
  },
  {
    label: 'Show All Doctors (1–8)',
    query: 'List all doctors and available OPD schedule',
    channel: 'support',
  },
  {
    label: 'Check Ref SSH-204801',
    query: 'Check appointment status for SSH-204801',
    channel: 'support',
  },
  {
    label: 'Visiting Hours & ICU',
    query: 'What are the hospital visiting hours and ICU rules?',
    channel: 'support',
  },
  {
    label: 'Glaucoma Symptoms',
    query: 'What are the symptoms of glaucoma?',
    channel: 'clinical',
  },
];

export default function ChatbotWidget({ open, setOpen, onNavigate }) {
  const [channel, setChannel] = useState('support'); // 'support' | 'clinical'
  const [convId, setConvId] = useState('');
  const [prefLang, setPrefLang] = useState('auto');
  const [messages, setMessages] = useState([
    {
      role: 'assistant',
      content:
        'Welcome to Sumitra Hospital 24x7 Digital Care Desk!\n• Book OPD appointments with Doctor 1 to Doctor 8 directly in chat\n• Check appointment status (e.g. SSH-204801) or cancel/reschedule\n• Ask about visiting hours, clinical symptoms, or device support in English, Hindi, Hinglish, Spanish, or French.',
    },
  ]);
  const [input, setInput] = useState('');
  const [file, setFile] = useState(null);
  const [loading, setLoading] = useState(false);
  const [ratings, setRatings] = useState({});
  const [feedbackToast, setFeedbackToast] = useState('');

  useEffect(() => {
    async function init() {
      try {
        const res = await apiRequest('/conversations', { method: 'POST' });
        setConvId(res.conversation_id);
      } catch {
        setConvId('local-care-desk');
      }
    }
    init();
  }, []);

  async function sendQuery(queryText, forcedChannel = null) {
    const activeChannel = forcedChannel || channel;
    if (forcedChannel && forcedChannel !== channel) {
      setChannel(forcedChannel);
    }
    const q = (queryText ?? input).trim();
    if (!q && !file) return;

    setMessages((prev) => [...prev, { role: 'user', content: q || 'Attached medical/device image' }]);
    if (queryText === undefined || queryText === null) {
      setInput('');
    }
    setLoading(true);

    try {
      if (activeChannel === 'clinical' && !file) {
        const res = await apiRequest('/medical/ask', {
          method: 'POST',
          body: { question: q, mode: 'extractive', top_k: 3 },
        });
        setMessages((prev) => [
          ...prev,
          {
            role: 'assistant',
            content: res.answer,
            meta: `Clinical Reference · Intent: ${res.intent_label}`,
            emergency: res.mode === 'emergency',
            messageId: `med-${Date.now()}`,
          },
        ]);
      } else {
        const form = new FormData();
        form.append('conversation_id', convId || '');
        form.append('query', q);
        form.append('preferred_lang', prefLang);
        form.append('enable_sentiment', 'true');
        form.append('enable_multilingual', 'true');
        if (file) form.append('file', file);

        const res = await apiRequest('/multilingual/chat', {
          method: 'POST',
          body: form,
          isForm: true,
        });
        setFile(null);

        if (
          /Appointment Confirmed|Appointment Status|has been Cancelled|rescheduled to|Senior Consultants & OPD Schedule/i.test(
            res.answer || ''
          )
        ) {
          window.dispatchEvent(new CustomEvent('hospital-appointments-updated'));
        }

        const langTag = res.language?.primary ? res.language.primary.toUpperCase() : 'EN';
        const sentTag = res.sentiment?.label ? res.sentiment.label.toUpperCase() : 'NEUTRAL';
        setMessages((prev) => [
          ...prev,
          {
            role: 'assistant',
            content: res.answer,
            meta: `Care Desk (${langTag}) · Tone: ${sentTag}`,
            handoff: res.handoff_suggested,
            messageId: res.assistant_message_id,
            isAppointment: /Appointment Confirmed|Appointment Status/i.test(res.answer || ''),
          },
        ]);
      }
    } catch (err) {
      setMessages((prev) => [
        ...prev,
        { role: 'assistant', content: `Unable to reach hospital care service: ${err.message}` },
      ]);
    } finally {
      setLoading(false);
    }
  }

  function handleSend(e) {
    if (e) e.preventDefault();
    sendQuery();
  }

  async function rateReply(msgKey, messageId, thumbs, csat) {
    setRatings((prev) => ({ ...prev, [msgKey]: thumbs }));
    try {
      await apiRequest('/feedback', {
        method: 'POST',
        body: { conversation_id: convId || 'care-desk', message_id: messageId, thumbs, csat },
      });
      setFeedbackToast(thumbs === 'up' ? 'Thanks! Marked as helpful (5/5).' : 'Feedback logged. Escalation team notified.');
    } catch {
      setFeedbackToast(thumbs === 'up' ? 'Marked helpful.' : 'Feedback noted.');
    }
    setTimeout(() => setFeedbackToast(''), 2500);
  }

  return (
    <>
      {open && (
        <div className="chat-drawer" role="dialog" aria-label="Hospital Care Assistant">
          <div className="chat-drawer-header">
            <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
              <div className="hospital-emblem" style={{ width: 32, height: 32, fontSize: '0.85rem' }}>
                <Icon name="stethoscope" size={16} />
              </div>
              <div>
                <div style={{ fontWeight: 700, fontSize: '0.9rem' }}>24x7 Digital Care &amp; Booking Desk</div>
                <div style={{ fontSize: '0.7rem', color: '#bae6fd' }}>
                  Book Doctor 1–8 · Multilingual Support · Clinical Triage
                </div>
              </div>
            </div>
            <button
              className="collapse-btn"
              onClick={() => setOpen(false)}
              title="Close Care Assistant"
            >
              <Icon name="close" size={16} />
            </button>
          </div>

          <div
            style={{
              display: 'flex',
              justifyContent: 'space-between',
              alignItems: 'center',
              padding: '0.45rem 0.75rem',
              background: 'var(--bg-surface)',
              borderBottom: '1px solid var(--border)',
              gap: 6,
            }}
          >
            <div style={{ display: 'flex', gap: 4 }}>
              <button
                type="button"
                className={`btn btn-sm ${channel === 'support' ? 'btn-primary' : ''}`}
                onClick={() => setChannel('support')}
              >
                Appointments &amp; Helpdesk
              </button>
              <button
                type="button"
                className={`btn btn-sm ${channel === 'clinical' ? 'btn-teal' : ''}`}
                onClick={() => setChannel('clinical')}
              >
                Medical Q&amp;A
              </button>
            </div>
            <select
              className="select"
              style={{ width: 'auto', padding: '0.25rem 0.5rem', fontSize: '0.75rem' }}
              value={prefLang}
              onChange={(e) => setPrefLang(e.target.value)}
            >
              {Object.entries(LANG_LABELS).map(([k, v]) => (
                <option key={k} value={k}>
                  {v}
                </option>
              ))}
            </select>
          </div>

          <div
            style={{
              display: 'flex',
              gap: 5,
              overflowX: 'auto',
              padding: '0.4rem 0.75rem',
              background: 'var(--bg-muted)',
              borderBottom: '1px solid var(--border)',
            }}
          >
            {QUICK_PROMPTS.map((qp) => (
              <button
                key={qp.label}
                type="button"
                className="btn btn-sm"
                style={{ whiteSpace: 'nowrap', fontSize: '0.71rem', padding: '2px 8px' }}
                disabled={loading}
                onClick={() => sendQuery(qp.query, qp.channel)}
              >
                {qp.label}
              </button>
            ))}
          </div>

          <div className="chat-drawer-body">
            {messages.map((m, idx) => (
              <div key={idx} className={`conv-row ${m.role}`}>
                <div className="conv-bubble" style={{ maxWidth: '90%', fontSize: '0.82rem' }}>
                  {m.emergency && (
                    <div className="callout callout-danger" style={{ marginBottom: 6 }}>
                      Emergency Alert: Call 1800-000-0108 / 108 / 112 immediately.
                    </div>
                  )}
                  <div style={{ whiteSpace: 'pre-wrap' }}>{m.content}</div>
                  {m.isAppointment && onNavigate && (
                    <div style={{ marginTop: 8 }}>
                      <button
                        type="button"
                        className="btn btn-sm btn-teal"
                        onClick={() => onNavigate('doctors')}
                      >
                        <Icon name="calendar" size={12} />
                        <span>View in Live Appointments Registry</span>
                      </button>
                    </div>
                  )}
                  {m.meta && (
                    <div
                      style={{
                        marginTop: 6,
                        paddingTop: 4,
                        borderTop: '1px solid var(--border)',
                        fontSize: '0.68rem',
                        color: 'var(--text-muted)',
                        display: 'flex',
                        justifyContent: 'space-between',
                        alignItems: 'center',
                      }}
                    >
                      <span>{m.meta}</span>
                      {m.messageId && (
                        <span style={{ display: 'inline-flex', gap: 6, alignItems: 'center' }}>
                          <button
                            type="button"
                            className={`btn btn-sm ${ratings[idx] === 'up' ? 'btn-teal' : ''}`}
                            style={{ padding: '2px 6px' }}
                            onClick={() => rateReply(idx, m.messageId, 'up', 5)}
                            title="Helpful"
                            aria-pressed={ratings[idx] === 'up'}
                          >
                            <Icon name="thumbUp" size={12} />
                            {ratings[idx] === 'up' && <span style={{ fontSize: '0.66rem' }}>Liked</span>}
                          </button>
                          <button
                            type="button"
                            className={`btn btn-sm ${ratings[idx] === 'down' ? 'btn-primary' : ''}`}
                            style={{
                              padding: '2px 6px',
                              background: ratings[idx] === 'down' ? 'var(--brand-accent)' : undefined,
                              borderColor: ratings[idx] === 'down' ? 'var(--brand-accent)' : undefined,
                              color: ratings[idx] === 'down' ? '#fff' : undefined,
                            }}
                            onClick={() => rateReply(idx, m.messageId, 'down', 2)}
                            title="Not helpful"
                            aria-pressed={ratings[idx] === 'down'}
                          >
                            <Icon name="thumbDown" size={12} />
                            {ratings[idx] === 'down' && <span style={{ fontSize: '0.66rem' }}>Reported</span>}
                          </button>
                        </span>
                      )}
                    </div>
                  )}
                </div>
              </div>
            ))}
          </div>

          <form className="chat-drawer-footer" onSubmit={handleSend}>
            {feedbackToast && (
              <div style={{ fontSize: '0.72rem', color: 'var(--brand-secondary)', fontWeight: 600 }}>
                {feedbackToast}
              </div>
            )}
            {file && (
              <div style={{ fontSize: '0.72rem', color: 'var(--brand-primary)', display: 'flex', justifyContent: 'space-between' }}>
                <span>Attached: {file.name}</span>
                <button type="button" onClick={() => setFile(null)} style={{ background: 'none', border: 'none', color: 'var(--brand-accent)', cursor: 'pointer' }}>
                  Remove
                </button>
              </div>
            )}
            <div style={{ display: 'flex', gap: 6 }}>
              <label
                className="btn btn-sm"
                title="Attach device or report photo"
                style={{ cursor: 'pointer', flexShrink: 0 }}
              >
                <Icon name="upload" size={15} />
                <input
                  type="file"
                  accept="image/*"
                  style={{ display: 'none' }}
                  onChange={(e) => setFile(e.target.files?.[0] || null)}
                />
              </label>
              <input
                className="input"
                style={{ padding: '0.5rem 0.7rem', fontSize: '0.82rem' }}
                placeholder="e.g. Book appointment with Doctor 1 at 10:30 AM for Rahul..."
                value={input}
                onChange={(e) => setInput(e.target.value)}
              />
              <button className="btn btn-primary btn-sm" type="submit" disabled={loading}>
                <Icon name="send" size={15} />
              </button>
            </div>
          </form>
        </div>
      )}

      <button
        className="chat-fab"
        onClick={() => setOpen(!open)}
        title="Open 24x7 Care Assistant"
        aria-label="Open 24x7 Care Assistant"
      >
        <Icon name={open ? 'close' : 'chat'} size={24} />
      </button>
    </>
  );
}
