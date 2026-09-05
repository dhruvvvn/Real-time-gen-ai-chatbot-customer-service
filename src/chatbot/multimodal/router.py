from dataclasses import dataclass
from typing import Optional

from chatbot.generation.generator import ResponseGenerator, SourceCitation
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


@dataclass
class RouterResponse:
    answer: str
    sources: list[SourceCitation]
    clarification_needed: bool = False
    image_description: Optional[str] = None


class MultimodalRouter:
    def __init__(self, memory=None, vision=None, retriever=None, evaluator=None, generator=None):
        self.memory = memory or MemoryManager()
        self.vision = vision or VisionProcessor(OllamaClient())
        self.retriever = retriever or Retriever()
        self.evaluator = evaluator or MultimodalEvaluator()
        self.generator = generator or ResponseGenerator()

    def process(self, req: RouterRequest) -> RouterResponse:
        if not req.query.strip() and not req.image_path:
            return RouterResponse("Please provide a question or an image.", [], True)
        clarification = self.evaluator.evaluate_ambiguity(req.query, None if not req.image_path else "present")
        if clarification:
            return RouterResponse(clarification, [], True)

        image_desc = None
        if req.image_path:
            image_desc = self.vision.extract_visual_context(
                self.vision.validate_and_format(req.image_path), req.query
            )
            clarification = self.evaluator.evaluate_ambiguity(req.query, image_desc)
            if clarification:
                return RouterResponse(clarification, [], True, image_desc)
            conflict = self.evaluator.detect_conflict(req.query, image_desc)
            if conflict:
                image_desc = f"{image_desc}\n\nEvaluation note: {conflict}"

        history = self.memory.get_history(req.conversation_id, limit=6)
        self.memory.add_message(req.conversation_id, MessageData(
            role="user", content=req.query, image_path=req.image_path, image_description=image_desc
        ))
        history_context = " ".join(
            part for message in history if message.role == "user"
            for part in (message.content, message.image_description) if part
        )
        search_query = " ".join(part for part in (history_context, req.query, image_desc) if part)
        retrieval_results = self.retriever.retrieve(search_query)
        result = self.generator.generate_multimodal(req.query, image_desc, history, retrieval_results)
        self.memory.add_message(req.conversation_id, MessageData(
            role="assistant", content=result.answer, retrieved_chunk_ids=result.chunk_ids_used
        ))
        return RouterResponse(result.answer, result.sources, False, image_desc)
