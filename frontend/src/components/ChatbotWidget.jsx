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

export default function ChatbotWidget({ open, setOpen }) {
  const [channel, setChannel] = useState('support'); // 'support' | 'clinical'
  const [convId, setConvId] = useState('');
  const [prefLang, setPrefLang] = useState('auto');
  const [messages, setMessages] = useState([
    {
      role: 'assistant',
      content:
        'Welcome to SevenStar Hospital Digital Care Desk. Ask about visiting hours, appointments, device support, or clinical symptoms in English, Hindi, Hinglish, Spanish, or French.',
    },
  ]);
  const [input, setInput] = useState('');
  const [file, setFile] = useState(null);
  const [loading, setLoading] = useState(false);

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

  async function handleSend(e) {
    if (e) e.preventDefault();
    const q = input.trim();
    if (!q && !file) return;

    setMessages((prev) => [...prev, { role: 'user', content: q || 'Attached medical/device image' }]);
    setInput('');
    setLoading(true);

    try {
      if (channel === 'clinical' && !file) {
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

  async function rateReply(messageId, thumbs, csat) {
    try {
      await apiRequest('/feedback', {
        method: 'POST',
        body: { conversation_id: convId, message_id: messageId, thumbs, csat },
      });
    } catch {
      // ignore
    }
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
                <div style={{ fontWeight: 700, fontSize: '0.9rem' }}>24x7 Digital Care Desk</div>
                <div style={{ fontSize: '0.7rem', color: '#bae6fd' }}>
                  Multilingual Patient Support &amp; Clinical Triage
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
                Patient Helpdesk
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

          <div className="chat-drawer-body">
            {messages.map((m, idx) => (
              <div key={idx} className={`conv-row ${m.role}`}>
                <div className="conv-bubble" style={{ maxWidth: '88%', fontSize: '0.83rem' }}>
                  {m.emergency && (
                    <div className="callout callout-danger" style={{ marginBottom: 6 }}>
                      Emergency Alert: Call 108 / 0712-6699999 immediately.
                    </div>
                  )}
                  <div>{m.content}</div>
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
                        <span style={{ display: 'inline-flex', gap: 6 }}>
                          <button
                            type="button"
                            className="btn btn-sm"
                            style={{ padding: '2px 5px' }}
                            onClick={() => rateReply(m.messageId, 'up', 5)}
                            title="Helpful"
                          >
                            <Icon name="thumbUp" size={12} />
                          </button>
                          <button
                            type="button"
                            className="btn btn-sm"
                            style={{ padding: '2px 5px' }}
                            onClick={() => rateReply(m.messageId, 'down', 2)}
                            title="Not helpful"
                          >
                            <Icon name="thumbDown" size={12} />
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
                style={{ padding: '0.5rem 0.7rem', fontSize: '0.83rem' }}
                placeholder="Ask in English, Hindi, Spanish, French..."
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
