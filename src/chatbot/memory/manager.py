import uuid
from dataclasses import dataclass, field
from typing import Optional

from chatbot.db.engine import SessionLocal
from chatbot.db.models import Conversation, Message

_FALLBACK_CONVS: dict[str, dict] = {}
_FALLBACK_MSGS: dict[str, list["MessageData"]] = {}
_FALLBACK_MSG_SEQ = 1


def _coerce_uuid(val: str | uuid.UUID | None) -> uuid.UUID:
    if isinstance(val, uuid.UUID):
        return val
    raw = (str(val) if val is not None else "").strip()
    if not raw:
        return uuid.uuid4()
    try:
        return uuid.UUID(raw)
    except Exception:
        return uuid.uuid5(uuid.NAMESPACE_DNS, raw)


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

    @staticmethod
    def _ensure_conversation(db, cid: uuid.UUID) -> Conversation:
        conversation = db.query(Conversation).filter(Conversation.id == cid).first()
        if not conversation:
            conversation = Conversation(id=cid, metadata_json={})
            db.add(conversation)
            db.commit()
            db.refresh(conversation)
        return conversation

    def create_conversation(self) -> str:
        db = self.session_factory()
        try:
            conversation = Conversation()
            db.add(conversation)
            db.commit()
            db.refresh(conversation)
            return str(conversation.id)
        except Exception:
            cid = str(uuid.uuid4())
            _FALLBACK_CONVS.setdefault(cid, {})
            _FALLBACK_MSGS.setdefault(cid, [])
            return cid
        finally:
            db.close()

    def get_conversation_metadata(self, conv_id: str) -> dict:
        cid = _coerce_uuid(conv_id)
        db = self.session_factory()
        try:
            conversation = self._ensure_conversation(db, cid)
            return dict(conversation.metadata_json or {})
        except Exception:
            return dict(_FALLBACK_CONVS.setdefault(str(cid), {}))
        finally:
            db.close()

    def update_conversation_metadata(self, conv_id: str, patch: dict) -> dict:
        cid = _coerce_uuid(conv_id)
        db = self.session_factory()
        try:
            conversation = self._ensure_conversation(db, cid)
            current = dict(conversation.metadata_json or {})
            current.update(patch)
            conversation.metadata_json = current
            db.commit()
            return current
        except Exception:
            current = _FALLBACK_CONVS.setdefault(str(cid), {})
            current.update(patch)
            return dict(current)
        finally:
            db.close()

    def add_message(self, conv_id: str, data: MessageData) -> int:
        global _FALLBACK_MSG_SEQ
        cid = _coerce_uuid(conv_id)
        db = self.session_factory()
        try:
            conversation = self._ensure_conversation(db, cid)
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
        except Exception:
            mid = _FALLBACK_MSG_SEQ
            _FALLBACK_MSG_SEQ += 1
            entry = MessageData(
                role=data.role,
                content=data.content,
                image_path=data.image_path,
                image_description=data.image_description,
                retrieved_chunk_ids=list(data.retrieved_chunk_ids or []),
                metadata=dict(data.metadata or {}),
                id=mid,
            )
            _FALLBACK_MSGS.setdefault(str(cid), []).append(entry)
            return mid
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
        except Exception:
            for msgs in _FALLBACK_MSGS.values():
                for m in msgs:
                    if m.id == message_id:
                        m.metadata.update(patch)
                        return dict(m.metadata)
            return dict(patch)
        finally:
            db.close()

    def get_history(self, conv_id: str, limit: int = 5, pivot: bool = False) -> list[MessageData]:
        cid = _coerce_uuid(conv_id)
        db = self.session_factory()
        try:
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
        except Exception:
            msgs = _FALLBACK_MSGS.get(str(cid), [])[-limit:]
            out = []
            for m in msgs:
                meta = dict(m.metadata or {})
                content = (meta.get("pivot_en") or m.content or "") if pivot else (m.content or "")
                out.append(MessageData(
                    role=m.role,
                    content=content,
                    image_path=m.image_path,
                    image_description=m.image_description,
                    retrieved_chunk_ids=list(m.retrieved_chunk_ids or []),
                    metadata=meta,
                    id=m.id,
                ))
            return out
        finally:
            db.close()
