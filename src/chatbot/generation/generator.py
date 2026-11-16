from dataclasses import dataclass, field
from typing import List, Dict, Any, Optional
from chatbot.retrieval.retriever import Retriever, RetrievalResult
from chatbot.llm.ollama import OllamaClient
from chatbot.multilingual.context import LANGUAGE_NAMES

SYSTEM_PROMPT_MULTIMODAL = (
    "You are a helpful multimodal customer-service assistant. Answer only from the "
    "conversation history, visual context, and retrieved knowledge. If evidence is "
    "missing or conflicting, say so clearly and prioritize safe knowledge-base procedures."
)

@dataclass
class SourceCitation:
    chunk_id: int
    title: str
    source_name: str
    
@dataclass
class GenerationResult:
    answer: str
    sources: List[SourceCitation]
    chunk_ids_used: List[int]
    degraded: bool = False

class ResponseGenerator:
    def __init__(self):
        self.retriever = Retriever()
        self.llm = OllamaClient()
        self.system_prompt = (
            "You are a helpful assistant. Answer the user's question based ONLY "
            "on the provided context. If the answer is not in the context, say "
            "that you don't know based on the provided knowledge base. Do not make up information."
        )

    def generate(self, query: str, source_filter: str = None) -> GenerationResult:
        retrieval_results = self.retriever.retrieve(query, source_filter=source_filter)
        
        if not retrieval_results:
            return GenerationResult(
                answer="I'm sorry, but I couldn't find any relevant information in my knowledge base to answer your question.",
                sources=[],
                chunk_ids_used=[]
            )
            
        context_blocks = []
        citations = []
        chunk_ids = []
        
        for i, res in enumerate(retrieval_results):
            context_blocks.append(f"[Source {i+1}: {res.document_title}]\n{res.content}\n")
            citations.append(SourceCitation(chunk_id=res.chunk_id, title=res.document_title, source_name=res.source_name))
            chunk_ids.append(res.chunk_id)
            
        context_text = "\n".join(context_blocks)
        prompt = f"Knowledge base context:\n{context_text}\n\nUser question:\n{query}\n\nAnswer:"
        
        try:
            answer = self.llm.generate(prompt, system=self.system_prompt)
            if not answer or not str(answer).strip():
                raise RuntimeError("Empty response from LLM")
        except Exception:
            # Fallback to extractive display if LLM is offline or model unavailable
            answer = (
                "*(Generative model is offline — showing relevant documentation excerpt)*\n\n"
                + "\n\n".join(f"**From {r.document_title}:**\n{r.content}" for r in retrieval_results[:2])
            )
        
        return GenerationResult(
            answer=answer,
            sources=citations,
            chunk_ids_used=chunk_ids
        )

    def generate_multimodal(
        self,
        query,
        image_desc,
        history,
        retrieval_results,
        tone: Optional[Any] = None,
        target_lang: str = "en",
    ):
        context = "\n\n".join(
            f"[Source: {r.document_title}]\n{r.content}" for r in retrieval_results
        ) or "(No relevant knowledge-base context.)"
        history_text = "\n".join(f"{m.role}: {m.content}" for m in history) or "(No prior conversation.)"
        prompt = (
            f"Conversation History:\n{history_text}\n\n"
            f"Visual Context:\n{image_desc or '(No image provided.)'}\n\n"
            f"Retrieved Knowledge:\n{context}\n\n"
            f"User Question:\n{query or 'Describe the image.'}\n\nAnswer:"
        )
        system_prompt = SYSTEM_PROMPT_MULTIMODAL
        if tone is not None and getattr(tone, "instruction", ""):
            system_prompt = f"{system_prompt}\n\nTone & Response Policy: {tone.instruction}"
        if target_lang and target_lang != "en":
            lang_label = LANGUAGE_NAMES.get(target_lang, target_lang)
            system_prompt = (
                f"{system_prompt}\n\nLanguage Policy: Answer directly in {lang_label}. "
                "Keep product names, model codes, and numbers unchanged."
            )

        degraded = False
        try:
            answer = self.llm.generate(prompt, system=system_prompt)
            if not answer or not str(answer).strip():
                raise RuntimeError("Empty response from LLM")
        except Exception:
            degraded = True
            prefix = f"{tone.template_prefix}\n\n" if (tone is not None and getattr(tone, "template_prefix", "")) else ""
            if retrieval_results:
                body = "\n\n".join(f"**From {r.document_title}:**\n{r.content}" for r in retrieval_results[:2])
            elif image_desc:
                body = f"**Visual Observation:** {image_desc}"
            else:
                body = "I couldn't find a matching passage in the knowledge base. Could you share a bit more detail?"
            answer = (
                f"{prefix}*(Generative model is offline — showing relevant visual and knowledge context)*\n\n"
                + (f"**Visual Observation:** {image_desc}\n\n" if (image_desc and retrieval_results) else "")
                + body
            )
            if tone is not None and getattr(tone, "handoff_suggested", False) and getattr(tone, "handoff_message", None):
                answer = f"{answer}\n\n{tone.handoff_message}"

        citations = [SourceCitation(
            chunk_id=r.chunk_id, title=r.document_title, source_name=r.source_name
        ) for r in retrieval_results]
        return GenerationResult(
            answer=answer, sources=citations,
            chunk_ids_used=[r.chunk_id for r in retrieval_results],
            degraded=degraded,
        )
