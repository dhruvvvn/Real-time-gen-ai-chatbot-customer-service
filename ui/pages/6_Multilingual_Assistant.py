"""Task 6 Streamlit Page - Multilingual & Cross-Lingual Customer Assistant."""
import os
import sys
import httpx
import streamlit as st

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from common import API_BASE, setup  # noqa: E402

setup(
    "Multilingual Customer Assistant",
    "Task 6 · Auto Language ID (EN/HI/ES/FR/Hinglish) · Mixed-language & cross-lingual context retention",
    "🌐",
    "#1d4ed8",
    "#4f46e5",
)

FLAGS = {
    "en": "🇬🇧 EN",
    "hi": "🇮🇳 HI",
    "es": "🇪🇸 ES",
    "fr": "🇫🇷 FR",
    "hinglish": "🇮🇳 Hinglish",
}

DEMO_TURNS = [
    "What is the warranty for SmartWidget Pro?",
    "मेरा SmartWidget Pro चालू नहीं हो रहा, मुझे क्या करना चाहिए?",
    "¿Y cuánto tiempo debo cargarlo?",
    "Merci ! Et comment puis-je le retourner si ça ne marche pas ?",
]

if "t6_messages" not in st.session_state:
    st.session_state.t6_messages = []
if "t6_conv_id" not in st.session_state:
    try:
        r = httpx.post(f"{API_BASE}/conversations", timeout=10)
        st.session_state.t6_conv_id = r.json().get("conversation_id")
    except Exception:
        st.session_state.t6_conv_id = None


def _send_turn(text: str, preferred_lang: str):
    if not st.session_state.t6_conv_id:
        r = httpx.post(f"{API_BASE}/conversations", timeout=10)
        st.session_state.t6_conv_id = r.json().get("conversation_id")
    resp = httpx.post(
        f"{API_BASE}/multilingual/chat",
        data={
            "conversation_id": st.session_state.t6_conv_id,
            "query": text,
            "preferred_lang": preferred_lang,
            "enable_sentiment": "true",
            "enable_multilingual": "true",
        },
        timeout=180.0,
    )
    if resp.status_code == 200:
        data = resp.json()
        st.session_state.t6_messages.append({
            "role": "user",
            "content": text,
            "language": data.get("language"),
            "sentiment": data.get("sentiment"),
            "pivot_query": data.get("pivot_query"),
            "rewritten_query": data.get("rewritten_query"),
            "was_rewritten": data.get("was_rewritten"),
        })
        st.session_state.t6_messages.append({
            "role": "assistant",
            "content": data.get("answer", ""),
            "target_lang": data.get("target_lang", "en"),
            "sources": data.get("sources", []),
            "active_entities": data.get("active_entities", []),
            "handoff": data.get("handoff_suggested", False),
        })
    else:
        st.error(f"Error {resp.status_code}: {resp.text}")


with st.sidebar:
    st.header("🌐 Language Settings")
    pref_lang = st.selectbox(
        "Reply Language",
        options=["auto", "en", "hi", "es", "fr", "hinglish"],
        format_func=lambda k: "Auto (match user)" if k == "auto" else FLAGS.get(k, k),
    )
    st.caption(f"Session: `{st.session_state.t6_conv_id or 'Offline'}`")
    if st.button("🆕 New Conversation", use_container_width=True):
        r = httpx.post(f"{API_BASE}/conversations", timeout=10)
        st.session_state.t6_conv_id = r.json().get("conversation_id")
        st.session_state.t6_messages = []
        st.rerun()

    st.divider()
    if st.button("▶️ Run 4-Language Switch Demo", use_container_width=True):
        with st.spinner("Running EN → HI → ES → FR cross-lingual demo..."):
            for t in DEMO_TURNS:
                _send_turn(t, pref_lang)
        st.rerun()

for msg in st.session_state.t6_messages:
    with st.chat_message(msg["role"], avatar="🧑" if msg["role"] == "user" else "🤖"):
        st.markdown(msg["content"])
        if msg["role"] == "user" and msg.get("language"):
            lang = msg["language"]
            flag = FLAGS.get(lang.get("primary", "en"), lang.get("primary", "en"))
            mixed = " · MIXED" if lang.get("is_mixed") else ""
            sent = msg.get("sentiment") or {}
            sent_txt = f" · {sent.get('label', '').upper()}" if sent else ""
            st.caption(f"{flag} ({lang.get('confidence', 0):.0%}{mixed}){sent_txt}")
            with st.expander("🔍 Cross-Lingual Debug", expanded=False):
                st.write(f"**Pivot (EN):** {msg.get('pivot_query')}")
                if msg.get("was_rewritten"):
                    st.write(f"**Rewritten Query:** {msg.get('rewritten_query')}")
                st.json(lang)
        if msg["role"] == "assistant":
            flag = FLAGS.get(msg.get("target_lang", "en"), msg.get("target_lang", "en"))
            ents = ", ".join(msg.get("active_entities") or [])
            st.caption(f"Replied in {flag}" + (f" · Active entity: `{ents}`" if ents else ""))
            if msg.get("handoff"):
                st.warning("Human hand-off suggested.")
            if msg.get("sources"):
                with st.expander(f"📑 Sources ({len(msg['sources'])})", expanded=False):
                    for s in msg["sources"]:
                        st.caption(f"• {s.get('title')} (Chunk `{s.get('chunk_id')}`)")

prompt = st.chat_input("Write in English, Hindi, Hinglish, Spanish, or French...")
if prompt:
    with st.spinner("Detecting language, translating pivot, and generating reply..."):
        _send_turn(prompt, pref_lang)
    st.rerun()
