import uuid
from dataclasses import dataclass, field
from typing import Optional

from chatbot.db.engine import SessionLocal
from chatbot.db.models import Conversation, Message


def _coerce_uuid(val: str | uuid.UUID):
    if isinstance(val, uuid.UUID):
        return val
    try:
        return uuid.UUID(str(val))
    except Exception:
        return val


@dataclass
class MessageData:
    role: str
    content: str
    image_path: Optional[str] = None
    image_description: Optional[str] = None
    retrieved_chunk_ids: list[int] = field(default_factory=list)
    metadata: dict = field(default_factory=dict)
    id: Optional[int] = None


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

    def get_conversation_metadata(self, conv_id: str) -> dict:
        db = self.session_factory()
        try:
            cid = _coerce_uuid(conv_id)
            conversation = db.query(Conversation).filter(Conversation.id == cid).first()
            if not conversation:
                raise ValueError("Conversation not found")
            return dict(conversation.metadata_json or {})
        finally:
            db.close()

    def update_conversation_metadata(self, conv_id: str, patch: dict) -> dict:
        db = self.session_factory()
        try:
            cid = _coerce_uuid(conv_id)
            conversation = db.query(Conversation).filter(Conversation.id == cid).first()
            if not conversation:
                raise ValueError("Conversation not found")
            current = dict(conversation.metadata_json or {})
            current.update(patch)
            conversation.metadata_json = current
            db.commit()
            return current
        finally:
            db.close()

    def add_message(self, conv_id: str, data: MessageData) -> int:
        db = self.session_factory()
        try:
            cid = _coerce_uuid(conv_id)
            conversation = db.query(Conversation).filter(Conversation.id == cid).first()
            if not conversation:
                raise ValueError("Conversation not found")
            msg = Message(
                conversation_id=conversation.id,
                role=data.role,
                content=data.content,
                image_path=data.image_path,
                image_description=data.image_description,
                retrieved_chunk_ids=data.retrieved_chunk_ids or None,
                metadata_json=data.metadata or {},
            )
            db.add(msg)
            db.commit()
            db.refresh(msg)
            return msg.id
        finally:
            db.close()

    def update_message_metadata(self, message_id: int, patch: dict) -> dict:
        db = self.session_factory()
        try:
            msg = db.query(Message).filter(Message.id == message_id).first()
            if not msg:
                raise ValueError("Message not found")
            current = dict(msg.metadata_json or {})
            current.update(patch)
            msg.metadata_json = current
            db.commit()
            return current
        finally:
            db.close()

    def get_history(self, conv_id: str, limit: int = 5, pivot: bool = False) -> list[MessageData]:
        db = self.session_factory()
        try:
            cid = _coerce_uuid(conv_id)
            messages = db.query(Message).filter(
                Message.conversation_id == cid
            ).order_by(Message.created_at.desc(), Message.id.desc()).limit(limit).all()
            result = []
            for message in reversed(messages):
                meta = dict(message.metadata_json or {})
                content = (meta.get("pivot_en") or message.content or "") if pivot else (message.content or "")
                result.append(MessageData(
                    role=message.role,
                    content=content,
                    image_path=message.image_path,
                    image_description=message.image_description,
                    retrieved_chunk_ids=message.retrieved_chunk_ids or [],
                    metadata=meta,
                    id=message.id,
                ))
            return result
        finally:
            db.close()
