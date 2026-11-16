"""arXiv metadata helpers: normalisation + CS category names."""
import re

CATEGORY_NAMES = {
    "cs.AI": "Artificial Intelligence", "cs.CL": "Computation & Language (NLP)", "cs.LG": "Machine Learning",
    "cs.CV": "Computer Vision", "cs.IR": "Information Retrieval", "cs.NE": "Neural & Evolutionary Computing",
    "cs.RO": "Robotics", "cs.CR": "Cryptography & Security", "cs.DC": "Distributed Computing",
    "cs.SE": "Software Engineering", "cs.HC": "Human-Computer Interaction", "stat.ML": "Statistics - ML",
}

_WS = re.compile(r"\s+")
_LATEX_CMD = re.compile(r"\\(emph|textit|textbf|mathrm|mathbf|cite)\{([^}]*)\}")


def clean(text: str) -> str:
    text = _LATEX_CMD.sub(r"\2", text or "")
    return _WS.sub(" ", text.replace("\n", " ")).strip()


def paper_year(raw: dict) -> int:
    versions = raw.get("versions") or []
    if versions:
        m = re.search(r"(\d{4})", versions[0].get("created", ""))
        if m:
            return int(m.group(1))
    m = re.match(r"(\d{4})", raw.get("update_date") or "")
    return int(m.group(1)) if m else 0


def authors_list(raw: dict, limit: int = 12) -> list[str]:
    parsed = raw.get("authors_parsed")
    if parsed:
        names = [" ".join(p for p in (a[1], a[0]) if p).strip() for a in parsed]
    else:
        names = [a.strip() for a in re.split(r",| and ", raw.get("authors") or "") if a.strip()]
    return names[:limit]


def normalize_paper(raw: dict) -> dict:
    cats = (raw.get("categories") or "").split()
    return {
        "id": raw["id"],
        "title": clean(raw.get("title")),
        "abstract": clean(raw.get("abstract")),
        "authors": authors_list(raw),
        "categories": cats,
        "primary_category": cats[0] if cats else "",
        "year": paper_year(raw),
        "doi": raw.get("doi"),
        "journal_ref": raw.get("journal-ref"),
        "url": f"https://arxiv.org/abs/{raw['id']}",
    }
