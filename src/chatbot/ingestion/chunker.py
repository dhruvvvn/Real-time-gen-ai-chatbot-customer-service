from dataclasses import dataclass, field
from typing import List, Dict, Any
from chatbot.config import settings

@dataclass
class ChunkData:
    index: int
    content: str
    char_count: int
    metadata: Dict[str, Any] = field(default_factory=dict)

class TextChunker:
    def __init__(self, chunk_size: int = None, chunk_overlap: int = None, min_chunk_size: int = None):
        self.chunk_size = chunk_size if chunk_size is not None else settings.ingestion.chunk_size
        self.chunk_overlap = chunk_overlap if chunk_overlap is not None else settings.ingestion.chunk_overlap
        self.min_chunk_size = min_chunk_size if min_chunk_size is not None else settings.ingestion.min_chunk_size

    def chunk(self, text: str, base_metadata: Dict[str, Any] = None) -> List[ChunkData]:
        if not text:
            return []

        base_metadata = base_metadata or {}
        
        splits = []
        start = 0
        while start < len(text):
            end = min(start + self.chunk_size, len(text))
            if end < len(text):
                boundary = max(text.rfind(separator, start, end) for separator in ("\n\n", "\n", ". ", " "))
                if boundary > start:
                    end = boundary + 1
            splits.append(text[start:end])
            if end == len(text):
                break
            start = max(end - self.chunk_overlap, start + 1)
        
        chunks = []
        chunk_idx = 0
        for split in splits:
            split = split.strip()
            char_count = len(split)
            
            # Skip very small chunks unless it's the only one
            if char_count < self.min_chunk_size and len(splits) > 1:
                continue
                
            chunks.append(ChunkData(
                index=chunk_idx,
                content=split,
                char_count=char_count,
                metadata=base_metadata.copy()
            ))
            chunk_idx += 1
            
        return chunks
