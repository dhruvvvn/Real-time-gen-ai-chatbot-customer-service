"""Unit tests for Tasks 3 & 4 (run: .venv\\Scripts\\python -m pytest tests -q).
Fast tests use tiny synthetic data; tests marked `index` need the built indexes."""
import os
import sys
import textwrap
from pathlib import Path

import faiss  # noqa: F401 - must precede sklearn/scipy on Windows
import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT))
os.environ.setdefault("MEDICAL_NER_DISABLE_MODEL", "1")

from chatbot.arxiv.dataset import normalize_paper, paper_year  # noqa: E402
from chatbot.arxiv.extraction import build_corpus_keyphrases, extract_info, sentences  # noqa: E402
from chatbot.domains.bm25 import BM25  # noqa: E402
from chatbot.domains.paths import ARXIV_INDEX_DIR, MEDQUAD_INDEX_DIR  # noqa: E402
from chatbot.medical.intent import detect_intent  # noqa: E402
from chatbot.medical.medquad import clean_answer, parse_file  # noqa: E402
from chatbot.medical.ner import MedicalNER  # noqa: E402
from chatbot.medical.safety import check_safety  # noqa: E402

needs_med = pytest.mark.skipif(not (MEDQUAD_INDEX_DIR / "manifest.json").exists(), reason="MedQuAD index not built")
needs_arxiv = pytest.mark.skipif(not (ARXIV_INDEX_DIR / "manifest.json").exists(), reason="arXiv index not built")


# ------------------------------------------------------------------ Task 3
def test_parse_medquad_xml(tmp_path):
    xml = textwrap.dedent("""\
        <?xml version="1.0" encoding="UTF-8"?>
        <Document id="0001" source="GHR" url="https://example.org/x">
        <Focus>Test syndrome</Focus>
        <FocusAnnotations><UMLS><SemanticTypes><SemanticType>T047</SemanticType></SemanticTypes>
        <SemanticGroup>Disorders</SemanticGroup></UMLS><Synonyms><Synonym>TS</Synonym></Synonyms></FocusAnnotations>
        <QAPairs><QAPair pid="1"><Question qid="0001-1" qtype="symptoms">What are the symptoms of Test syndrome ?</Question>
        <Answer>Symptoms include:    - fever    - rash and a very long tail of text.</Answer></QAPair>
        <QAPair pid="2"><Question qid="0001-2" qtype="treatment">How to treat?</Question><Answer></Answer></QAPair>
        </QAPairs></Document>""")
    f = tmp_path / "1_GHR" / "a.xml"
    f.parent.mkdir()
    f.write_text(xml, encoding="utf-8")
    doc = parse_file(f)
    assert doc is not None
    assert doc.focus == "Test syndrome" and doc.synonyms == ["TS"] and doc.entity_label == "DISEASE"
    assert doc.qa_pairs[0]["qtype"] == "symptoms"
    assert "\n- fever" in doc.qa_pairs[0]["answer"]
    assert doc.qa_pairs[1]["answer"] == ""


def test_clean_answer_bullets():
    assert clean_answer("Signs:    - a    - b") == "Signs:\n- a\n- b"


@pytest.mark.parametrize("q,expected", [
    ("What are the symptoms of glaucoma?", "symptoms"), ("How is asthma treated?", "treatment"),
    ("What causes gout?", "causes"), ("How to diagnose lupus?", "exams and tests"),
    ("Is Huntington disease inherited?", "inheritance"), ("What is anemia?", "information"),
    ("How common is autism?", "frequency"), ("Can measles be prevented?", "prevention"),
])
def test_intent(q, expected):
    assert detect_intent(q)[0] == expected


def test_safety():
    assert check_safety("I want to kill myself").is_emergency
    assert check_safety("severe chest pain spreading to my arm").is_emergency
    assert not check_safety("What are the symptoms of diabetes?").is_emergency
    assert check_safety("Should I take ibuprofen?").needs_personal_caution


def test_ner_dictionary():
    ner = MedicalNER(use_model=False)
    ner.add_term("Glaucoma", "DISEASE")
    ner.add_term("Type 2 Diabetes", "DISEASE")
    ents = {(e.text.lower(), e.label) for e in ner.extract("I have a headache, fever and type 2 diabetes. Glaucoma?")}
    assert ("headache", "SYMPTOM") in ents and ("fever", "SYMPTOM") in ents
    assert ("type 2 diabetes", "DISEASE") in ents and ("glaucoma", "DISEASE") in ents


def test_ner_longest_match():
    ner = MedicalNER(use_model=False)
    ents = ner.extract("radiation therapy and chest pain")
    assert [e.text for e in ents] == ["radiation therapy", "chest pain"]


# ------------------------------------------------------------------ shared
def test_bm25_ranks_keyword_doc_first(tmp_path):
    docs = ["the cat sat on the mat", "glaucoma damages the optic nerve", "dogs like to run"]
    bm = BM25().fit(docs)
    assert int(np.argmax(bm.scores("optic nerve glaucoma"))) == 1
    bm.save(tmp_path)
    assert int(np.argmax(BM25.load(tmp_path).scores("cat mat"))) == 0


# ------------------------------------------------------------------ Task 4
def test_arxiv_normalize():
    raw = {"id": "2101.00001", "title": "A  \\emph{Great}\n Paper", "abstract": " We propose X. ",
           "categories": "cs.CL cs.LG", "authors_parsed": [["Doe", "Jane", ""]],
           "versions": [{"created": "Mon, 4 Jan 2021 00:00:00 GMT"}]}
    p = normalize_paper(raw)
    assert p["title"] == "A Great Paper" and p["year"] == 2021 and p["primary_category"] == "cs.CL"
    assert p["authors"] == ["Jane Doe"] and paper_year(raw) == 2021


def test_extract_info():
    info = extract_info("BERT for QA", "We propose a novel pre-training method called FooNet. "
                        "Experiments on the SQuAD dataset show an F1 of 92.1 on SQuAD.")
    assert "SQuAD" in info["datasets"] and info["contributions"]
    assert any("FooNet" in m for m in info["models_methods"])
    assert any("92.1" in m for m in info["metrics"])


def test_corpus_keyphrases():
    texts = [f"graph neural networks for molecule property prediction study {i}" for i in range(5)] + \
            [f"reinforcement learning agents for robotic control task {i}" for i in range(5)] + \
            ["unrelated text about cooking pasta"] * 50
    kp = build_corpus_keyphrases(texts, top_n=3, max_df=0.2)
    assert any("graph neural" in k or "neural networks" in k for k in kp[0])


def test_sentences():
    assert len(sentences("First sentence is here. Second one is here too! Third?")) == 2


# --------------------------------------------------------- integration
@needs_med
def test_medical_bot_end_to_end():
    from chatbot.medical.service import medical_bot
    r = medical_bot.ask("What are the symptoms of glaucoma?")
    assert r.mode == "extractive" and r.intent == "symptoms"
    assert "glaucoma" in r.sources[0]["focus"].lower()
    assert medical_bot.ask("I want to kill myself").mode == "emergency"


@needs_arxiv
def test_arxiv_search_and_followup():
    from chatbot.arxiv.service import arxiv_expert
    res = arxiv_expert.search("graph neural networks", top_k=5)
    assert len(res) == 5 and any("graph" in p["title"].lower() for p in res)
    sid = arxiv_expert.new_session()
    arxiv_expert.sessions[sid].history = [{"role": "user", "content": "What are graph neural networks?"},
                                          {"role": "assistant", "content": "..."}]
    q, method = arxiv_expert.rewrite_query("how do they compare to CNNs?", arxiv_expert.sessions[sid])
    assert method in ("llm", "heuristic") and q != "how do they compare to CNNs?"


def test_api_routes_registered():
    os.environ.setdefault("HF_HUB_OFFLINE", "1")
    from fastapi.testclient import TestClient
    from api.main import app
    paths = set(app.openapi()["paths"].keys())
    assert "/api/v1/medical/ask" in paths and "/api/v1/arxiv/chat" in paths
    assert "/api/v1/sentiment/analyze" in paths and "/api/v1/feedback" in paths
    assert "/api/v1/multilingual/chat" in paths and "/api/v1/multilingual/detect" in paths
    client = TestClient(app)
    assert client.post("/api/v1/medical/ask", json={"question": "x", "mode": "bad"}).status_code == 422
