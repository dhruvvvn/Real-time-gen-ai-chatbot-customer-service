import React, { useEffect, useState } from 'react';
import { apiRequest } from '../api.js';
import Icon from '../icons.jsx';

const LANGUAGES = {
  auto: 'Auto-Detect Language',
  en: 'English',
  hi: 'Hindi (Devanagari)',
  hinglish: 'Hinglish',
  es: 'Spanish (Espanol)',
  fr: 'French (Francais)',
};

const PATIENT_INQUIRIES = [
  'Book an appointment with Doctor 1 at 10:30 AM for Rahul Sharma phone 9876543210',
  'What is neuroplasticity and how does sleep help brain rewiring?',
  'डोपामिन डिटॉक्स क्या है और 7-दिन का प्रोटोकॉल क्या है?',
  'Mera dopamine detox kaise shuru karu, screen addiction bahut badh gaya hai?',
  '¿Cuáles son los horarios de visita del hospital y las reglas de la UCI?',
  'Merci ! Et comment puis-je améliorer la neuroplasticité naturellement ?',
];

export default function PatientRelationsPage() {
  const [convId, setConvId] = useState('');
  const [prefLang, setPrefLang] = useState('auto');
  const [empatheticMode, setEmpatheticMode] = useState(true);
  const [messages, setMessages] = useState([]);
  const [input, setInput] = useState('');
  const [trend, setTrend] = useState({ history: [], negative_streak: 0, trend: 'stable', rolling: 0 });
  const [feedbackNotice, setFeedbackNotice] = useState('');
  const [ratings, setRatings] = useState({});
  const [loading, setLoading] = useState(false);

  async function resetDesk() {
    try {
      const r = await apiRequest('/conversations', { method: 'POST' });
      setConvId(r.conversation_id);
      setMessages([]);
      setTrend({ history: [], negative_streak: 0, trend: 'stable', rolling: 0 });
    } catch {
      setConvId('local-relations');
    }
  }

  useEffect(() => {
    resetDesk();
  }, []);

  async function sendInquiry(textToSend, cid = convId) {
    const form = new FormData();
    form.append('conversation_id', cid || '');
    form.append('query', textToSend);
    form.append('preferred_lang', prefLang);
    form.append('enable_sentiment', String(empatheticMode));
    form.append('enable_multilingual', 'true');

    const data = await apiRequest('/multilingual/chat', {
      method: 'POST',
      body: form,
      isForm: true,
    });

    setMessages((prev) => [
      ...prev,
      {
        role: 'user',
        content: textToSend,
        language: data.language,
        sentiment: data.sentiment,
        pivotQuery: data.pivot_query,
        rewrittenQuery: data.rewritten_query,
        wasRewritten: data.was_rewritten,
      },
      {
        role: 'assistant',
        content: data.answer,
        targetLang: data.target_lang,
        tone: data.tone,
        handoff: data.handoff_suggested,
        activeEntities: data.active_entities || [],
        messageId: data.assistant_message_id,
      },
    ]);
    if (data.trend) setTrend(data.trend);
  }

  async function handleSubmit(e, preset) {
    if (e) e.preventDefault();
    const q = (preset ?? input).trim();
    if (!q) return;
    setInput('');
    setLoading(true);
    try {
      await sendInquiry(q);
    } catch (err) {
      setMessages((prev) => [...prev, { role: 'assistant', content: `Service error: ${err.message}` }]);
    } finally {
      setLoading(false);
    }
  }

  async function runMultilingualWalkthrough() {
    setLoading(true);
    try {
      const r = await apiRequest('/conversations', { method: 'POST' });
      const cid = r.conversation_id;
      setConvId(cid);
      setMessages([]);
      for (const item of PATIENT_INQUIRIES) {
        await sendInquiry(item, cid);
      }
    } catch (err) {
      setMessages((prev) => [...prev, { role: 'assistant', content: `Error: ${err.message}` }]);
    } finally {
      setLoading(false);
    }
  }

  async function recordSatisfaction(msgIdx, messageId, thumbs, csat) {
    setRatings((prev) => ({ ...prev, [msgIdx]: thumbs }));
    try {
      await apiRequest('/feedback', {
        method: 'POST',
        body: { conversation_id: convId || 'relations-desk', message_id: messageId, thumbs, csat },
      });
      setFeedbackNotice(
        thumbs === 'up'
          ? `Thank you! Patient satisfaction rating recorded (${csat}/5).`
          : `Escalation feedback logged (${csat}/5). A Patient Relations Officer has been alerted.`
      );
    } catch (err) {
      setFeedbackNotice(`Feedback saved locally (${err.message}).`);
    }
    setTimeout(() => setFeedbackNotice(''), 3000);
  }

  return (
    <div>
      <div className="section-heading">
        <div>
          <h2>International Patient Desk &amp; Patient Relations</h2>
          <p>Multilingual assistance (English, Hindi, Hinglish, Spanish, French) with empathetic escalation support.</p>
        </div>
        <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
          <button className="btn btn-teal" onClick={runMultilingualWalkthrough} disabled={loading}>
            <Icon name="globe" size={16} />
            <span>Simulate 5-Language Patient Walkthrough</span>
          </button>
          <button className="btn" onClick={() => setEmpatheticMode(!empatheticMode)}>
            <span>Empathetic Tone Routing: {empatheticMode ? 'ON' : 'OFF'}</span>
          </button>
          <button className="btn" onClick={resetDesk}>
            <Icon name="refresh" size={15} />
            <span>New Session</span>
          </button>
        </div>
      </div>

      {feedbackNotice && <div className="callout">{feedbackNotice}</div>}

      <div className="grid-main-aside">
        <div className="card">
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 10 }}>
            <strong>Patient Relations Live Desk</strong>
            <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
              <span style={{ fontSize: '0.78rem', color: 'var(--text-muted)' }}>Preferred Response Language:</span>
              <select
                className="select"
                style={{ width: 'auto', padding: '0.32rem 0.65rem', fontSize: '0.8rem' }}
                value={prefLang}
                onChange={(e) => setPrefLang(e.target.value)}
              >
                {Object.entries(LANGUAGES).map(([k, v]) => (
                  <option key={k} value={k}>{v}</option>
                ))}
              </select>
            </div>
          </div>

          <div style={{ display: 'flex', flexWrap: 'wrap', gap: 6, marginBottom: 12 }}>
            {PATIENT_INQUIRIES.map((q, idx) => (
              <button key={idx} type="button" className="btn btn-sm" onClick={() => handleSubmit(null, q)}>
                {q}
              </button>
            ))}
          </div>

          <div className="conv-stream">
            {messages.length === 0 && (
              <div style={{ textAlign: 'center', color: 'var(--text-muted)', marginTop: '3.5rem', fontSize: '0.88rem' }}>
                Write in English, Hindi, Hinglish, Spanish, or French, or click a sample inquiry above.
              </div>
            )}
            {messages.map((m, i) => (
              <div key={i} className={`conv-row ${m.role}`}>
                <div className="conv-bubble">
                  <div>{m.content}</div>
                  {m.role === 'user' && (m.language || m.sentiment) && (
                    <div style={{ marginTop: 8, paddingTop: 6, borderTop: '1px solid rgba(255,255,255,0.22)', fontSize: '0.74rem' }}>
                      <div>
                        Language: <strong>{(m.language?.primary || 'en').toUpperCase()}</strong> ({((m.language?.confidence || 1) * 100).toFixed(0)}%)
                        {m.language?.is_mixed ? ' · Mixed Input' : ''}
                        {m.sentiment ? ` · Patient Tone: ${m.sentiment.label.toUpperCase()}` : ''}
                      </div>
                      {m.wasRewritten && (
                        <div style={{ marginTop: 2, opacity: 0.9 }}>
                          Resolved Context: &quot;{m.rewrittenQuery}&quot;
                        </div>
                      )}
                    </div>
                  )}
                  {m.handoff && (
                    <div className="callout callout-danger" style={{ marginTop: 8 }}>
                      Priority Escalation: Patient Relations Officer notified.
                    </div>
                  )}
                  {m.role === 'assistant' && (
                    <div style={{ marginTop: 8, paddingTop: 6, borderTop: '1px solid var(--border)', fontSize: '0.74rem', color: 'var(--text-muted)', display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                      <span>
                        Response Language: <strong>{(m.targetLang || 'en').toUpperCase()}</strong>
                        {m.tone?.strategy ? ` · Care Policy: ${m.tone.strategy}` : ''}
                      </span>
                      {m.messageId && (
                        <span style={{ display: 'inline-flex', gap: 6 }}>
                          <button
                            type="button"
                            className={`btn btn-sm ${ratings[i] === 'up' ? 'btn-teal' : ''}`}
                            onClick={() => recordSatisfaction(i, m.messageId, 'up', 5)}
                            aria-pressed={ratings[i] === 'up'}
                          >
                            <Icon name="thumbUp" size={12} />
                            <span>{ratings[i] === 'up' ? 'Liked (5/5)' : 'Helpful'}</span>
                          </button>
                          <button
                            type="button"
                            className="btn btn-sm"
                            style={{
                              background: ratings[i] === 'down' ? 'var(--brand-accent)' : undefined,
                              borderColor: ratings[i] === 'down' ? 'var(--brand-accent)' : undefined,
                              color: ratings[i] === 'down' ? '#fff' : undefined,
                            }}
                            onClick={() => recordSatisfaction(i, m.messageId, 'down', 2)}
                            aria-pressed={ratings[i] === 'down'}
                          >
                            <Icon name="thumbDown" size={12} />
                            <span>{ratings[i] === 'down' ? 'Escalated' : 'Escalate'}</span>
                          </button>
                        </span>
                      )}
                    </div>
                  )}
                </div>
              </div>
            ))}
          </div>

          <form onSubmit={handleSubmit} style={{ display: 'flex', gap: 8 }}>
            <input
              className="input"
              value={input}
              onChange={(e) => setInput(e.target.value)}
              placeholder="Write your question or concern in any supported language..."
            />
            <button className="btn btn-primary" type="submit" disabled={loading}>
              <Icon name="send" size={16} />
              <span>Send</span>
            </button>
          </form>
        </div>

        <div style={{ display: 'flex', flexDirection: 'column', gap: '1.2rem' }}>
          <div className="card">
            <h3 style={{ fontSize: '1rem', marginBottom: 8 }}>Patient Experience Telemetry</h3>
            <div className="grid-3" style={{ marginBottom: 10 }}>
              <div className="card" style={{ padding: '0.6rem', textAlign: 'center', background: 'var(--bg-muted)' }}>
                <div style={{ fontSize: '0.7rem', color: 'var(--text-muted)' }}>Escalation Streak</div>
                <div style={{ fontSize: '1.2rem', fontWeight: 800 }}>{trend.negative_streak}</div>
              </div>
              <div className="card" style={{ padding: '0.6rem', textAlign: 'center', background: 'var(--bg-muted)' }}>
                <div style={{ fontSize: '0.7rem', color: 'var(--text-muted)' }}>Trajectory</div>
                <div style={{ fontSize: '0.95rem', fontWeight: 700, textTransform: 'capitalize' }}>{trend.trend}</div>
              </div>
              <div className="card" style={{ padding: '0.6rem', textAlign: 'center', background: 'var(--bg-muted)' }}>
                <div style={{ fontSize: '0.7rem', color: 'var(--text-muted)' }}>Satisfaction Index</div>
                <div style={{ fontSize: '1.1rem', fontWeight: 800 }}>{Number(trend.rolling || 0).toFixed(2)}</div>
              </div>
            </div>
            <p style={{ fontSize: '0.81rem', color: 'var(--text-secondary)' }}>
              Repeated unresolved concerns automatically generate a Priority Patient Relations reference number for immediate human intervention.
            </p>
          </div>

          <div className="card">
            <h3 style={{ fontSize: '1rem', marginBottom: 8 }}>International Patient Services</h3>
            <ul style={{ fontSize: '0.82rem', color: 'var(--text-secondary)', paddingLeft: 18, display: 'flex', flexDirection: 'column', gap: 6 }}>
              <li>Medical Visa Invitation Letters &amp; Airport Transfers</li>
              <li>Cross-Lingual Case Summary &amp; Discharge Translation</li>
              <li>Cashless International Insurance Coordination</li>
              <li>Dedicated Guest House &amp; Interpreter Desk</li>
            </ul>
          </div>
        </div>
      </div>
    </div>
  );
}
