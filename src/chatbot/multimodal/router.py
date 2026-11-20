from dataclasses import dataclass, field
from typing import Any, Optional

from chatbot.generation.generator import ResponseGenerator, SourceCitation
from chatbot.hospital.service import hospital_service
from chatbot.llm.ollama import OllamaClient
from chatbot.memory.manager import MemoryManager, MessageData
from chatbot.multimodal.evaluator import MultimodalEvaluator
from chatbot.multimodal.vision import VisionProcessor
from chatbot.retrieval.retriever import Retriever


@dataclass
class RouterRequest:
    conversation_id: str
    query: str = ""
    image_path: Optional[str] = None
    pivot_query: Optional[str] = None
    target_lang: str = "en"
    tone: Optional[Any] = None
    user_metadata: dict = field(default_factory=dict)
    assistant_metadata: dict = field(default_factory=dict)
    use_pivot_history: bool = False


@dataclass
class RouterResponse:
    answer: str
    sources: list[SourceCitation]
    clarification_needed: bool = False
    image_description: Optional[str] = None
    degraded: bool = False
    user_message_id: Optional[int] = None
    assistant_message_id: Optional[int] = None


class MultimodalRouter:
    def __init__(self, memory=None, vision=None, retriever=None, evaluator=None, generator=None):
        self.memory = memory or MemoryManager()
        self.vision = vision or VisionProcessor(OllamaClient())
        self.retriever = retriever or Retriever()
        self.evaluator = evaluator or MultimodalEvaluator()
        self.generator = generator or ResponseGenerator()

    def process(self, req: RouterRequest) -> RouterResponse:
        effective_query = (req.pivot_query if req.pivot_query is not None else req.query) or ""
        if not effective_query.strip() and not req.image_path:
            return RouterResponse("Please provide a question or an image.", [], True)
        clarification = self.evaluator.evaluate_ambiguity(
            effective_query, None if not req.image_path else "present", lang=req.target_lang
        )
        if clarification:
            return RouterResponse(clarification, [], True)

        image_desc = None
        if req.image_path:
            image_desc = self.vision.extract_visual_context(
                self.vision.validate_and_format(req.image_path), effective_query
            )
            clarification = self.evaluator.evaluate_ambiguity(effective_query, image_desc, lang=req.target_lang)
            if clarification:
                return RouterResponse(clarification, [], True, image_desc)
            conflict = self.evaluator.detect_conflict(effective_query, image_desc)
            if conflict:
                image_desc = f"{image_desc}\n\nEvaluation note: {conflict}"

        history = self.memory.get_history(req.conversation_id, limit=6, pivot=req.use_pivot_history)
        user_msg_id = self.memory.add_message(req.conversation_id, MessageData(
            role="user",
            content=req.query,
            image_path=req.image_path,
            image_description=image_desc,
            metadata=req.user_metadata,
        ))
        if not req.image_path:
            appt_act = hospital_service.try_handle_chat(req.query, effective_query)
            if appt_act.handled:
                ans_text = appt_act.answer
                if req.tone and getattr(req.tone, "prefix", "") and req.tone.strategy in ("escalate", "apologize"):
                    ans_text = f"{req.tone.prefix}\n\n{ans_text}"
                cit = SourceCitation(
                    chunk_id=1,
                    title="Sumitra Hospital OPD Appointment & Doctor Registry",
                    source_name="hospital_appointments_dataset.json",
                )
                asst_meta = dict(req.assistant_metadata or {})
                asst_meta["appointment_action"] = appt_act.action_type
                if appt_act.appointment:
                    asst_meta["appointment"] = appt_act.appointment
                asst_msg_id = self.memory.add_message(req.conversation_id, MessageData(
                    role="assistant",
                    content=ans_text,
                    retrieved_chunk_ids=[1],
                    metadata=asst_meta,
                ))
                return RouterResponse(
                    ans_text,
                    [cit],
                    False,
                    None,
                    degraded=False,
                    user_message_id=user_msg_id,
                    assistant_message_id=asst_msg_id,
                )
        history_context = " ".join(
            part for message in history if message.role == "user"
            for part in (message.content, message.image_description) if part
        )
        search_query = " ".join(part for part in (history_context, effective_query, image_desc) if part)
        retrieval_results = self.retriever.retrieve(search_query)
        result = self.generator.generate_multimodal(
            effective_query,
            image_desc,
            history,
            retrieval_results,
            tone=req.tone,
            target_lang=req.target_lang,
        )
        asst_msg_id = self.memory.add_message(req.conversation_id, MessageData(
            role="assistant",
            content=result.answer,
            retrieved_chunk_ids=result.chunk_ids_used,
            metadata=req.assistant_metadata,
        ))
        return RouterResponse(
            result.answer,
            result.sources,
            False,
            image_desc,
            degraded=getattr(result, "degraded", False),
            user_message_id=user_msg_id,
            assistant_message_id=asst_msg_id,
        )
