from dataclasses import dataclass, field
from typing import Optional

from chatbot.db.engine import SessionLocal
from chatbot.db.models import Conversation, Message


@dataclass
class MessageData:
    role: str
    content: str
    image_path: Optional[str] = None
    image_description: Optional[str] = None
    retrieved_chunk_ids: list[int] = field(default_factory=list)


class MemoryManager:
    def __init__(self, session_factory=SessionLocal):
        self.session_factory = session_factory

    def create_conversation(self) -> str:
        db = self.session_factory()
        try:
            conversation = Conversation()
            db.add(conversation)
            db.commit()
            db.refresh(conversation)
            return str(conversation.id)
        finally:
            db.close()

    def add_message(self, conv_id: str, data: MessageData) -> None:
        db = self.session_factory()
        try:
            conversation = db.query(Conversation).filter(Conversation.id == conv_id).first()
            if not conversation:
                raise ValueError("Conversation not found")
            db.add(Message(
                conversation_id=conversation.id,
                role=data.role,
                content=data.content,
                image_path=data.image_path,
                image_description=data.image_description,
                retrieved_chunk_ids=data.retrieved_chunk_ids or None,
            ))
            db.commit()
        finally:
            db.close()

    def get_history(self, conv_id: str, limit: int = 5) -> list[MessageData]:
        db = self.session_factory()
        try:
            messages = db.query(Message).filter(
                Message.conversation_id == conv_id
            ).order_by(Message.created_at.desc(), Message.id.desc()).limit(limit).all()
            return [MessageData(
                role=message.role,
                content=message.content or "",
                image_path=message.image_path,
                image_description=message.image_description,
                retrieved_chunk_ids=message.retrieved_chunk_ids or [],
            ) for message in reversed(messages)]
        finally:
            db.close()
