from datetime import datetime
import uuid
from sqlalchemy import Column, Integer, String, Boolean, DateTime, ForeignKey, Text, Float, JSON, BigInteger, text
from sqlalchemy.dialects.postgresql import UUID, JSONB, ARRAY
from sqlalchemy.orm import relationship
from chatbot.db.engine import Base

class Source(Base):
    __tablename__ = 'sources'
    
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(255), unique=True, nullable=False)
    source_type = Column(String(50), nullable=False)
    config = Column(JSONB, nullable=False, server_default='{}')
    enabled = Column(Boolean, nullable=False, default=True)
    poll_interval_minutes = Column(Integer, nullable=False, default=60)
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)
    updated_at = Column(DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)

    documents = relationship("Document", back_populates="source")
    ingestion_runs = relationship("IngestionRun", back_populates="source")

class Document(Base):
    __tablename__ = 'documents'
    
    id = Column(Integer, primary_key=True, index=True)
    source_id = Column(Integer, ForeignKey('sources.id'), nullable=False)
    source_identifier = Column(String(1024), nullable=False)
    title = Column(String(512))
    content_hash = Column(String(64), nullable=False, index=True)
    raw_content = Column(Text)
    status = Column(String(20), nullable=False, default='active', index=True)
    version = Column(Integer, nullable=False, default=1)
    mime_type = Column(String(100))
    file_size_bytes = Column(BigInteger)
    metadata_json = Column('metadata', JSONB, nullable=False, server_default='{}')
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)
    updated_at = Column(DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)
    deleted_at = Column(DateTime)

    source = relationship("Source", back_populates="documents")
    chunks = relationship("Chunk", back_populates="document", cascade="all, delete-orphan")
    ingestion_logs = relationship("IngestionLog", back_populates="document")

class Chunk(Base):
    __tablename__ = 'chunks'
    
    id = Column(Integer, primary_key=True, index=True)
    document_id = Column(Integer, ForeignKey('documents.id', ondelete='CASCADE'), nullable=False)
    chunk_index = Column(Integer, nullable=False)
    content = Column(Text, nullable=False)
    content_hash = Column(String(64), nullable=False)
    embedding_model = Column(String(100))
    token_count = Column(Integer)
    char_count = Column(Integer)
    metadata_json = Column('metadata', JSONB, nullable=False, server_default='{}')
    status = Column(String(20), nullable=False, default='active', index=True)
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)

    document = relationship("Document", back_populates="chunks")

class IngestionRun(Base):
    __tablename__ = 'ingestion_runs'
    
    id = Column(Integer, primary_key=True, index=True)
    source_id = Column(Integer, ForeignKey('sources.id'), nullable=False)
    status = Column(String(20), nullable=False, default='running')
    started_at = Column(DateTime, nullable=False, default=datetime.utcnow, index=True)
    completed_at = Column(DateTime)
    docs_found = Column(Integer, nullable=False, default=0)
    docs_new = Column(Integer, nullable=False, default=0)
    docs_modified = Column(Integer, nullable=False, default=0)
    docs_deleted = Column(Integer, nullable=False, default=0)
    docs_unchanged = Column(Integer, nullable=False, default=0)
    docs_failed = Column(Integer, nullable=False, default=0)
    chunks_created = Column(Integer, nullable=False, default=0)
    chunks_removed = Column(Integer, nullable=False, default=0)
    error_message = Column(Text)
    metadata_json = Column('metadata', JSONB, nullable=False, server_default='{}')

    source = relationship("Source", back_populates="ingestion_runs")
    logs = relationship("IngestionLog", back_populates="run")

class IngestionLog(Base):
    __tablename__ = 'ingestion_logs'
    
    id = Column(Integer, primary_key=True, index=True)
    run_id = Column(Integer, ForeignKey('ingestion_runs.id'), nullable=False)
    document_id = Column(Integer, ForeignKey('documents.id'))
    action = Column(String(20), nullable=False)
    source_identifier = Column(String(1024))
    old_content_hash = Column(String(64))
    new_content_hash = Column(String(64))
    details = Column(JSONB, nullable=False, server_default='{}')
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)

    run = relationship("IngestionRun", back_populates="logs")
    document = relationship("Document", back_populates="ingestion_logs")

class Conversation(Base):
    __tablename__ = 'conversations'
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)
    updated_at = Column(DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)
    metadata_json = Column('metadata', JSONB, nullable=False, server_default='{}')

    messages = relationship("Message", back_populates="conversation", cascade="all, delete-orphan")

class Message(Base):
    __tablename__ = 'messages'
    
    id = Column(Integer, primary_key=True, index=True)
    conversation_id = Column(UUID(as_uuid=True), ForeignKey('conversations.id', ondelete='CASCADE'), nullable=False)
    role = Column(String(20), nullable=False)
    content = Column(Text)
    image_path = Column(String(512))
    image_description = Column(Text)
    retrieved_chunk_ids = Column(ARRAY(Integer))
    confidence_score = Column(Float)
    metadata_json = Column('metadata', JSONB, nullable=False, server_default='{}')
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)

    conversation = relationship("Conversation", back_populates="messages")
