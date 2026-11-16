"""MedQuAD XML parser (standard library only).

MedQuAD (Ben Abacha & Demner-Fushman, 2019) = 47,457 QA pairs from 12 NIH
websites. Each XML file is one *document* about one topic (the "Focus"):

    <Document id source url>
      <Focus>Glaucoma</Focus>
      <FocusAnnotations><UMLS><CUIs/><SemanticTypes/><SemanticGroup/></UMLS>
                        <Synonyms/></FocusAnnotations>       (or <Category>Drug</Category>)
      <QAPairs><QAPair><Question qid qtype>..</Question><Answer>..</Answer></QAPair>...</QAPairs>
    </Document>

Three subsets (10_MPlus_ADAM, 11_MPlusDrugs, 12_MPlusHerbsSupplements) had their
answers removed for copyright -> those QA pairs are skipped, but their Focus names
are still useful as a drug / treatment dictionary for NER.
"""
import html
import logging
import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterator

logger = logging.getLogger(__name__)

# Human readable names for the 12 sub-collections
SOURCE_NAMES = {
    "CancerGov": "National Cancer Institute (cancer.gov)",
    "GARD": "Genetic and Rare Diseases Information Center",
    "GHR": "Genetics Home Reference",
    "MPlusHealthTopics": "MedlinePlus Health Topics",
    "NIDDK": "National Institute of Diabetes and Digestive and Kidney Diseases",
    "NINDS": "National Institute of Neurological Disorders and Stroke",
    "NIHSeniorHealth": "NIHSeniorHealth",
    "NHLBI": "National Heart, Lung, and Blood Institute",
    "CDC": "Centers for Disease Control and Prevention",
    "ADAM": "MedlinePlus A.D.A.M. Encyclopedia",
    "MPlusDrugs": "MedlinePlus Drugs",
    "MPlusHerbsSupplements": "MedlinePlus Herbs & Supplements",
}

# UMLS semantic types we map onto our NER labels
SYMPTOM_TYPES = {"T184", "T033"}               # Sign or Symptom, Finding
TREATMENT_TYPES = {"T061", "T121", "T200", "T195", "T109", "T116", "T125", "T127", "T197"}
TEST_TYPES = {"T059", "T060", "T034"}          # Lab procedure, Diagnostic procedure, Lab result


@dataclass
class MedQuADDocument:
    doc_id: str
    source: str
    url: str
    focus: str
    synonyms: list[str] = field(default_factory=list)
    semantic_types: list[str] = field(default_factory=list)
    semantic_group: str = ""
    category: str = ""
    qa_pairs: list[dict] = field(default_factory=list)

    @property
    def entity_label(self) -> str:
        """Which NER label the Focus term belongs to."""
        types = set(self.semantic_types)
        if self.category in {"Drug", "Herb", "Supplement"} or self.source in {"MPlusDrugs", "MPlusHerbsSupplements"}:
            return "TREATMENT"
        if types & SYMPTOM_TYPES:
            return "SYMPTOM"
        if types & TREATMENT_TYPES or self.semantic_group == "Chemicals & Drugs":
            return "TREATMENT"
        if types & TEST_TYPES:
            return "TEST"
        return "DISEASE"


_WS = re.compile(r"[ \t\r\f\v]+")
_BULLET = re.compile(r"\s{2,}-\s+")


def clean_answer(text: str) -> str:
    """MedQuAD answers use runs of spaces + '-' for bullet lists; turn them into real lines."""
    text = html.unescape(text or "").replace("\r", "")
    text = _BULLET.sub("\n- ", text)
    lines = [_WS.sub(" ", ln).strip() for ln in text.split("\n")]
    out, prev_blank = [], False
    for ln in lines:
        if not ln:
            if not prev_blank and out:
                out.append("")
            prev_blank = True
            continue
        out.append(ln)
        prev_blank = False
    return "\n".join(out).strip()


def _text(el) -> str:
    return (el.text or "").strip() if el is not None else ""


def parse_file(path: Path) -> MedQuADDocument | None:
    try:
        root = ET.parse(path).getroot()
    except (ET.ParseError, OSError, UnicodeDecodeError, ValueError) as e:
        logger.warning("Skipping malformed XML %s: %s", path, e)
        return None
    ann = root.find("FocusAnnotations")
    doc = MedQuADDocument(
        doc_id=root.get("id", path.stem),
        source=root.get("source", path.parent.name),
        url=root.get("url", ""),
        focus=_text(root.find("Focus")),
    )
    if ann is not None:
        doc.synonyms = [_text(s) for s in ann.iter("Synonym") if _text(s)]
        doc.semantic_types = [_text(s) for s in ann.iter("SemanticType") if _text(s)]
        doc.semantic_group = _text(ann.find(".//SemanticGroup"))
        doc.category = _text(ann.find("Category"))
    for qa in root.iter("QAPair"):
        q, a = qa.find("Question"), qa.find("Answer")
        doc.qa_pairs.append({
            "qid": q.get("qid", "") if q is not None else "",
            "qtype": (q.get("qtype", "information") if q is not None else "information").strip().lower(),
            "question": " ".join(_text(q).split()),
            "answer": clean_answer(a.text if a is not None else ""),
        })
    return doc


def iter_documents(root_dir: str | Path) -> Iterator[MedQuADDocument]:
    for path in sorted(Path(root_dir).glob("*/*.xml")):
        doc = parse_file(path)
        if doc is not None:
            yield doc


def load_medquad(root_dir: str | Path) -> tuple[list[dict], list[dict], dict]:
    """Returns (qa_records, gazetteer_terms, stats).

    qa_records     - one dict per *answered* QA pair, ready for indexing
    gazetteer_terms- {"term", "label"} for every Focus/Synonym (incl. un-answered subsets)
    """
    records, terms, seen_hashes = [], {}, set()
    stats = {"documents": 0, "qa_total": 0, "qa_empty": 0, "qa_duplicate": 0, "by_source": {}}
    for doc in iter_documents(root_dir):
        stats["documents"] += 1
        label = doc.entity_label
        for term in [doc.focus, *doc.synonyms]:
            key = term.lower().strip()
            if 3 <= len(key) <= 80 and key not in terms:
                terms[key] = {"term": term, "label": label}
        for qa in doc.qa_pairs:
            stats["qa_total"] += 1
            if len(qa["answer"]) < 20 or not qa["question"]:
                stats["qa_empty"] += 1
                continue
            dedup_key = (qa["question"].lower(), qa["answer"][:300].lower())
            if dedup_key in seen_hashes:
                stats["qa_duplicate"] += 1
                continue
            seen_hashes.add(dedup_key)
            records.append({
                "id": qa["qid"] or f"{doc.doc_id}-{len(records)}",
                "question": qa["question"],
                "answer": qa["answer"],
                "qtype": qa["qtype"],
                "focus": doc.focus,
                "synonyms": doc.synonyms,
                "focus_label": label,
                "semantic_group": doc.semantic_group,
                "source": doc.source,
                "source_name": SOURCE_NAMES.get(doc.source, doc.source),
                "url": doc.url,
            })
            stats["by_source"][doc.source] = stats["by_source"].get(doc.source, 0) + 1
    stats["qa_indexed"] = len(records)
    stats["gazetteer_terms"] = len(terms)
    return records, list(terms.values()), stats
