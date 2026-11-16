"""Task 5 Streamlit Page - Sentiment-Aware Customer Support Chat."""
import os
import sys
import httpx
import plotly.graph_objects as go
import streamlit as st

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from common import API_BASE, setup  # noqa: E402

setup(
    "Sentiment-Aware Support Chat",
    "Task 5 · Emotion & sentiment detection · Adaptive tone policy · Escalation tracking · Live CSAT",
    "💬",
    "#0f766e",
    "#0284c7",
)

BADGE_STYLE = {
    "positive": ("#dcfce7", "#166534", "😊"),
    "neutral": ("#f1f5f9", "#334155", "😐"),
    "negative": ("#fee2e2", "#991b1b", "😠"),
}

if "t5_messages" not in st.session_state:
    st.session_state.t5_messages = []
if "t5_conv_id" not in st.session_state:
    try:
        r = httpx.post(f"{API_BASE}/conversations", timeout=10)
        st.session_state.t5_conv_id = r.json().get("conversation_id")
    except Exception:
        st.session_state.t5_conv_id = None
if "t5_trend" not in st.session_state:
    st.session_state.t5_trend = {"history": [], "labels": [], "negative_streak": 0, "trend": "stable", "rolling": 0.0}


def _sentiment_badge(sent: dict) -> str:
    label = sent.get("label", "neutral")
    bg, fg, emoji = BADGE_STYLE.get(label, BADGE_STYLE["neutral"])
    score = sent.get("score", 0.0)
    emos = ", ".join(sent.get("emotions") or [])
    extra = f" · {emos}" if emos else ""
    return (
        f'<span style="display:inline-block;padding:2px 10px;border-radius:999px;'
        f'background:{bg};color:{fg};font-size:0.78rem;font-weight:600;margin-top:4px;">'
        f'{emoji} {label.upper()} ({score:.0%}){extra}</span>'
    )


with st.sidebar:
    st.header("⚙️ Sentiment Controls")
    sentiment_on = st.toggle("Sentiment-aware mode", value=True, help="Toggle OFF for A/B comparison")
    st.caption(f"Session: `{st.session_state.t5_conv_id or 'Offline'}`")
    if st.button("🆕 New Conversation", use_container_width=True):
        try:
            r = httpx.post(f"{API_BASE}/conversations", timeout=10)
            st.session_state.t5_conv_id = r.json().get("conversation_id")
            st.session_state.t5_messages = []
            st.session_state.t5_trend = {"history": [], "labels": [], "negative_streak": 0, "trend": "stable", "rolling": 0.0}
            st.rerun()
        except Exception as e:
            st.error(f"Failed: {e}")

    st.divider()
    tr = st.session_state.t5_trend
    st.metric("Negative Streak", tr.get("negative_streak", 0))
    st.metric("Trend", str(tr.get("trend", "stable")).title(), f"Rolling {tr.get('rolling', 0.0):+.2f}")

    hist = tr.get("history") or []
    if hist:
        fig = go.Figure(go.Scatter(
            x=list(range(1, len(hist) + 1)),
            y=hist,
            mode="lines+markers",
            line=dict(color="#0284c7", width=2),
        ))
        fig.update_layout(
            height=200,
            margin=dict(l=10, r=10, t=25, b=10),
            title="Sentiment Polarity (-1 to +1)",
            yaxis=dict(range=[-1.05, 1.05]),
            xaxis=dict(title="Turn", dtick=1),
        )
        st.plotly_chart(fig, use_container_width=True)

col_chat, col_tips = st.columns([3, 1])
with col_tips:
    st.markdown("### 🧪 Try Scenarios")
    st.markdown("1. **Positive:** *'Thanks, the SmartWidget Pro works great!'*")
    st.markdown("2. **Confused:** *'I don't understand how to charge it, where is the light?'*")
    st.markdown("3. **Frustrated (2 turns):** *'Still not working, this is broken!'* then *'This is the 3rd time, nothing works!'*")

with col_chat:
    for idx, msg in enumerate(st.session_state.t5_messages):
        with st.chat_message(msg["role"], avatar="🧑" if msg["role"] == "user" else "🤖"):
            st.markdown(msg["content"])
            if msg.get("sentiment"):
                st.markdown(_sentiment_badge(msg["sentiment"]), unsafe_allow_html=True)
            if msg.get("handoff"):
                st.error("🚨 Escalation triggered: Human support hand-off offered.")
            if msg.get("tone") and msg["role"] == "assistant":
                st.caption(f"Tone strategy: `{msg['tone'].get('strategy', 'standard')}`")
            if msg["role"] == "assistant" and msg.get("message_id"):
                fb_c1, fb_c2, fb_c3 = st.columns([1, 1, 3])
                if fb_c1.button("👍", key=f"up_{idx}"):
                    httpx.post(f"{API_BASE}/feedback", json={
                        "conversation_id": st.session_state.t5_conv_id,
                        "message_id": msg["message_id"],
                        "thumbs": "up",
                        "csat": 5,
                    }, timeout=10)
                    st.toast("Recorded 👍 (CSAT 5/5)")
                if fb_c2.button("👎", key=f"dn_{idx}"):
                    httpx.post(f"{API_BASE}/feedback", json={
                        "conversation_id": st.session_state.t5_conv_id,
                        "message_id": msg["message_id"],
                        "thumbs": "down",
                        "csat": 2,
                    }, timeout=10)
                    st.toast("Recorded 👎 (CSAT 2/5)")

    prompt = st.chat_input("Type a customer message...")
    if prompt:
        if not st.session_state.t5_conv_id:
            r = httpx.post(f"{API_BASE}/conversations", timeout=10)
            st.session_state.t5_conv_id = r.json().get("conversation_id")

        with st.spinner("Analyzing sentiment & generating response..."):
            resp = httpx.post(
                f"{API_BASE}/multilingual/chat",
                data={
                    "conversation_id": st.session_state.t5_conv_id,
                    "query": prompt,
                    "enable_sentiment": str(sentiment_on).lower(),
                    "enable_multilingual": "false",
                },
                timeout=180.0,
            )
        if resp.status_code == 200:
            data = resp.json()
            st.session_state.t5_messages.append({
                "role": "user",
                "content": prompt,
                "sentiment": data.get("sentiment"),
            })
            st.session_state.t5_messages.append({
                "role": "assistant",
                "content": data.get("answer", ""),
                "tone": data.get("tone"),
                "handoff": data.get("handoff_suggested", False),
                "message_id": data.get("assistant_message_id"),
            })
            if data.get("trend"):
                st.session_state.t5_trend = data["trend"]
            st.rerun()
        else:
            st.error(f"Error {resp.status_code}: {resp.text}")
