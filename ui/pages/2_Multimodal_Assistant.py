"""Task 2 Streamlit Page - Multimodal AI Assistant (Vision + Text RAG + Memory)."""
import os
import sys
import httpx
import streamlit as st

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from common import API_BASE, api, setup  # noqa: E402

setup(
    "Multimodal AI Assistant",
    "Task 2 · Visual reasoning · Evidence conflict resolution · Ambiguity handling · Multi-turn session memory",
    "🖼️",
    "#059669",
    "#10b981",
)

if "t2_messages" not in st.session_state:
    st.session_state.t2_messages = []
if "t2_conv_id" not in st.session_state:
    try:
        res = httpx.post(f"{API_BASE}/conversations", timeout=10)
        st.session_state.t2_conv_id = res.json().get("conversation_id")
    except Exception:
        st.session_state.t2_conv_id = None

with st.sidebar:
    st.header("⚙️ Session & Image")
    st.caption(f"Session ID: `{st.session_state.t2_conv_id or 'Connecting...'}`")
    if st.button("🆕 New Conversation", use_container_width=True):
        try:
            res = httpx.post(f"{API_BASE}/conversations", timeout=10)
            st.session_state.t2_conv_id = res.json().get("conversation_id")
            st.session_state.t2_messages = []
            st.rerun()
        except Exception as e:
            st.error(f"Failed to create conversation: {e}")

    uploaded_file = st.file_uploader("Upload product / label image", type=["jpg", "jpeg", "png", "webp"])
    if uploaded_file:
        st.image(uploaded_file, caption="Input image for visual inspection", use_container_width=True)

    st.divider()
    st.markdown("**Core Capabilities:**")
    st.markdown("• **Vision Reasoning**: Extracts model names & symptoms via VLM.")
    st.markdown("• **Ambiguity Check**: Requests clearer image if input is blurry.")
    st.markdown("• **Conflict Detection**: Prioritizes manual instructions over visual ambiguities.")
    st.markdown("• **Conversation Memory**: Maintains multi-turn context across questions.")

col_main, col_info = st.columns([3, 1])

with col_info:
    st.markdown("### 💡 Try Example Scenarios")
    st.markdown("1. **Image Inquiry**: Upload a device photo and ask *'What product is this and what is its warranty?'*")
    st.markdown("2. **Missing Image**: Ask *'What is shown in this image?'* without an upload to test ambiguity triage.")
    st.markdown("3. **Follow-up**: After identifying a product, ask *'How do I turn it on?'* to test session memory.")

with col_main:
    top_c1, top_c2 = st.columns([4, 1])
    top_c1.caption("Chat with full multimodal context. The assistant reasons over both visual inputs and grounded documentation.")
    if top_c2.button("🗑️ Clear Chat", key="clear_t2"):
        st.session_state.t2_messages = []
        st.rerun()

    for msg in st.session_state.t2_messages:
        with st.chat_message(msg["role"], avatar="🧑" if msg["role"] == "user" else "🤖"):
            st.markdown(msg["content"])
            if msg.get("image_desc"):
                st.info(f"👁️ **Visual Extraction:** {msg['image_desc']}")
            if msg.get("clarification"):
                st.warning("⚠️ Ambiguity triage flagged this request for clarification.")
            if msg.get("sources"):
                with st.expander(f"📑 Grounded Sources ({len(msg['sources'])})", expanded=False):
                    for idx, src in enumerate(msg["sources"], 1):
                        st.caption(f"[{idx}] **{src.get('title', 'Unknown')}** ({src.get('source_name', 'General')}) · Chunk ID: `{src.get('chunk_id')}`")

    prompt = st.chat_input("Ask a question about your device or image...")
    if prompt:
        st.session_state.t2_messages.append({"role": "user", "content": prompt})
        with st.chat_message("user", avatar="🧑"):
            st.markdown(prompt)

        with st.chat_message("assistant", avatar="🤖"):
            with st.spinner("Analyzing image & searching knowledge base..."):
                try:
                    files = None
                    if uploaded_file:
                        files = {"file": (uploaded_file.name, uploaded_file.getvalue(), uploaded_file.type)}
                    data = {"conversation_id": st.session_state.t2_conv_id or "", "query": prompt}
                    resp = httpx.post(f"{API_BASE}/chat/multimodal", data=data, files=files, timeout=180.0)
                    if resp.status_code == 200:
                        data = resp.json()
                        answer = data.get("answer", "")
                        sources = data.get("sources", [])
                        image_desc = data.get("image_description")
                        clarif = data.get("clarification_needed", False)

                        st.markdown(answer)
                        if image_desc:
                            st.info(f"👁️ **Visual Extraction:** {image_desc}")
                        if clarif:
                            st.warning("⚠️ Ambiguity triage flagged this request for clarification.")
                        if sources:
                            with st.expander(f"📑 Grounded Sources ({len(sources)})", expanded=False):
                                for idx, src in enumerate(sources, 1):
                                    st.caption(f"[{idx}] **{src.get('title', 'Unknown')}** ({src.get('source_name', 'General')}) · Chunk ID: `{src.get('chunk_id')}`")

                        st.session_state.t2_messages.append({
                            "role": "assistant",
                            "content": answer,
                            "sources": sources,
                            "image_desc": image_desc,
                            "clarification": clarif,
                        })
                    else:
                        st.error(f"Error {resp.status_code}: {resp.text}")
                except Exception as e:
                    st.error(f"Backend API unreachable: {e}")
