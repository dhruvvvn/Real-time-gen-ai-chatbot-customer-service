import streamlit as st
import httpx

st.set_page_config(page_title="GenAI Knowledge Base Chatbot", layout="wide")

API_BASE = "http://127.0.0.1:8000/api/v1"

st.title("📚 GenAI Knowledge Base Chatbot")

if "messages" not in st.session_state:
    st.session_state.messages = []
if "conversation_id" not in st.session_state:
    try:
        st.session_state.conversation_id = httpx.post(f"{API_BASE}/conversations", timeout=10).json()["conversation_id"]
    except Exception:
        st.session_state.conversation_id = None

# Sidebar for source management
with st.sidebar:
    st.header("Admin Controls")
    if st.button("New Conversation"):
        resp = httpx.post(f"{API_BASE}/conversations", timeout=10)
        st.session_state.conversation_id = resp.json()["conversation_id"]
        st.session_state.messages = []
        st.rerun()
    uploaded = st.file_uploader("Upload an image", type=["jpg", "jpeg", "png", "webp"])
    if st.button("Trigger Ingestion (Source 1)"):
        try:
            resp = httpx.post(f"{API_BASE}/ingestion/1/trigger")
            if resp.status_code == 200:
                st.success("Ingestion triggered!")
            else:
                st.error("Failed to trigger ingestion.")
        except Exception as e:
            st.error(f"API unreachable: {e}")

# Display chat
for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])
        if msg.get("sources"):
            with st.expander("Sources"):
                for idx, src in enumerate(msg["sources"]):
                    st.caption(f"[{idx+1}] {src['title']} ({src['source_name']})")

# Input
if prompt := st.chat_input("Ask a question based on the knowledge base..."):
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    with st.chat_message("assistant"):
        message_placeholder = st.empty()
        message_placeholder.markdown("Thinking...")
        
        try:
            files = None
            if uploaded:
                files = {"file": (uploaded.name, uploaded.getvalue(), uploaded.type)}
            data = {"conversation_id": st.session_state.conversation_id, "query": prompt}
            resp = httpx.post(f"{API_BASE}/chat/multimodal", data=data, files=files, timeout=180.0)
            if resp.status_code == 200:
                data = resp.json()
                answer = data["answer"]
                sources = data["sources"]
                
                message_placeholder.markdown(answer)
                if sources:
                    with st.expander("Sources"):
                        for idx, src in enumerate(sources):
                            st.caption(f"[{idx+1}] {src['title']} ({src['source_name']})")
                
                st.session_state.messages.append({
                    "role": "assistant", 
                    "content": answer,
                    "sources": sources
                })
            else:
                message_placeholder.markdown("Error: Could not get a response from the API.")
        except Exception as e:
            message_placeholder.markdown(f"API is unreachable: {e}")
