"""Unit tests for Tasks 1 & 2 (run: .venv\\Scripts\\python -m pytest tests -q).
Tests core ingestion, chunking, cleaning, vectorstore, retrieval fallback,
multimodal vision validation, memory, and ambiguity/conflict evaluation.
"""
import os
import sys
from io import BytesIO
from pathlib import Path
import numpy as np
import pytest
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT))

from chatbot.utils.hashing import calculate_sha256
from chatbot.ingestion.cleaner import TextCleaner
from chatbot.ingestion.chunker import TextChunker
from chatbot.vectorstore.faiss_store import FaissStore
from chatbot.memory.manager import MemoryManager, MessageData
from chatbot.multimodal.evaluator import MultimodalEvaluator
from chatbot.multimodal.vision import VisionProcessor
from chatbot.generation.generator import ResponseGenerator, GenerationResult, SourceCitation
from chatbot.ingestion.sources.local_files import LocalDirectorySource
from chatbot.retrieval.retriever import RetrievalResult


# ------------------------------------------------------------------ Task 1: Clean, Chunk, Hash
def test_text_cleaner():
    raw = "Hello   world!\r\n\tThis has &amp; special &#39;quotes&#39; and    extra spaces."
    cleaned = TextCleaner.clean(raw)
    assert "Hello world!" in cleaned
    assert "&" in cleaned or "&amp;" not in cleaned
    assert "  " not in cleaned


def test_text_chunker():
    chunker = TextChunker(chunk_size=100, chunk_overlap=20, min_chunk_size=10)
    sample_text = (
        "The quick brown fox jumps over the lazy dog. "
        "Artificial intelligence and dynamic knowledge retrieval power modern chatbots. "
        "Periodic ingestion synchronizes external documentation into vector embeddings. "
        "This is an extended paragraph designed to exceed one hundred characters for chunk testing."
    )
    chunks = chunker.chunk(sample_text)
    assert len(chunks) >= 2
    for c in chunks:
        assert c.char_count > 0
        assert c.content.strip()
        assert c.index >= 0


def test_hashing_consistency():
    t1 = "Important support document text version 1."
    t2 = "Important support document text version 2."
    h1 = calculate_sha256(t1)
    h1_repeat = calculate_sha256(t1)
    h2 = calculate_sha256(t2)
    assert h1 == h1_repeat
    assert h1 != h2
    assert len(h1) == 64


def test_faiss_store_lifecycle(tmp_path):
    store = FaissStore()
    store.index_path = str(tmp_path / "test.index")
    store.meta_path = str(tmp_path / "test.index.meta.json")
    store._create_new_index()
    
    assert store.count == 0
    vectors = np.random.randn(3, store.dimension).astype(np.float32)
    # L2 normalize
    vectors = vectors / np.linalg.norm(vectors, axis=1, keepdims=True)
    store.add_vectors(vectors, [101, 102, 103])
    assert store.count == 3
    
    # Search
    q = vectors[0]
    hits = store.search(q, top_k=2)
    assert len(hits) == 2
    assert hits[0][0] == 101  # Exact match should rank 1st
    assert hits[0][1] >= 0.99
    
    # Remove
    removed = store.remove_vectors([102])
    assert removed == 1
    assert store.count == 2
    
    # Save & reload
    store.save()
    assert (tmp_path / "test.index").exists()


def test_response_generator_extractive_fallback():
    gen = ResponseGenerator()
    # Mock LLM to simulate offline Ollama failure
    class MockFailingLLM:
        def generate(self, *args, **kwargs):
            raise RuntimeError("Ollama is not running")
    gen.llm = MockFailingLLM()
    
    # When no retrieval results
    res_empty = gen.generate("any query")
    assert "couldn't find any relevant information" in res_empty.answer

    # When multimodal is called offline
    res_multi = gen.generate_multimodal(
        query="Explain device",
        image_desc="SmartWidget Pro with green LED",
        history=[],
        retrieval_results=[]
    )
    assert "Generative model is offline" in res_multi.answer
    assert "SmartWidget Pro with green LED" in res_multi.answer


def test_response_generator_passes_context_to_llm():
    gen = ResponseGenerator()
    gen.retriever.retrieve = lambda *args, **kwargs: [RetrievalResult(
        chunk_id=7,
        content="Hold the reset button for five seconds.",
        score=0.9,
        document_title="Setup guide",
        source_name="local_docs",
    )]

    class MockLLM:
        def __init__(self):
            self.prompt = ""

        def generate(self, prompt, system=None):
            self.prompt = prompt
            return "grounded answer"

    llm = MockLLM()
    gen.llm = llm
    result = gen.generate("How do I reset it?")

    assert result.answer == "grounded answer"
    assert "How do I reset it?" in llm.prompt
    assert "Hold the reset button for five seconds." in llm.prompt


def test_local_files_scanner(tmp_path):
    f1 = tmp_path / "doc1.txt"
    f2 = tmp_path / "doc2.md"
    f3 = tmp_path / "ignored.bin"
    f1.write_text("Text document content", encoding="utf-8")
    f2.write_text("Markdown document content", encoding="utf-8")
    f3.write_bytes(b"\x00\x01\x02")
    
    source = LocalDirectorySource({"path": str(tmp_path), "extensions": [".txt", ".md"], "recursive": False})
    items = source.scan()
    assert len(items) == 2
    names = {item.identifier for item in items}
    assert "doc1.txt" in names and "doc2.md" in names


# ------------------------------------------------------------------ Task 2: Multimodal & Memory
def test_multimodal_evaluator():
    evaluator = MultimodalEvaluator()
    
    # Missing image on visual inquiry
    ambig1 = evaluator.evaluate_ambiguity("What is shown in this image?", image_desc=None)
    assert ambig1 is not None and "upload an image" in ambig1
    
    # Text-only query without visual dependence
    ambig_none = evaluator.evaluate_ambiguity("What is the warranty policy for the product?", image_desc=None)
    assert ambig_none is None

    # Blurry image feedback
    ambig2 = evaluator.evaluate_ambiguity("Check this model", image_desc="The photo is blurry and cannot see label.")
    assert ambig2 is not None and "unclear" in ambig2

    # Brand conflict detection
    conflict = evaluator.detect_conflict("I have brand ACME-100", image_desc="Brand FOOBAR-200 is shown on front panel")
    assert conflict is not None and "appear to differ" in conflict


def test_vision_validation(tmp_path):
    class MockLLM:
        def generate_with_image(self, prompt, img_b64):
            return "Detected SmartWidget device."
            
    vp = VisionProcessor(MockLLM())
    
    # Valid image creation
    img_path = tmp_path / "test.png"
    img = Image.new("RGB", (200, 200), color="blue")
    img.save(img_path)
    
    b64 = vp.validate_and_format(str(img_path))
    assert isinstance(b64, str) and len(b64) > 50
    
    # Missing file error
    with pytest.raises(ValueError, match="not found"):
        vp.validate_and_format(str(tmp_path / "missing.jpg"))

    # Corrupt file error
    corrupt_path = tmp_path / "bad.png"
    corrupt_path.write_bytes(b"NOT_AN_IMAGE_DATA")
    with pytest.raises(ValueError, match="Unsupported or invalid image"):
        vp.validate_and_format(str(corrupt_path))


def test_memory_data_structure():
    m = MessageData(role="user", content="Hello", image_path="/path/test.png", image_description="Test desc")
    assert m.role == "user"
    assert m.content == "Hello"
    assert m.image_path == "/path/test.png"
    assert m.retrieved_chunk_ids == []
