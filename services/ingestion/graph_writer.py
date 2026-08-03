import logging
from typing import List, Dict

from services.scoring.networkx_provider import NetworkXProvider
from services.ingestion.llm_extractor import LLMClient
from services.ingestion.parser import parse_file
from app.core.config import settings

logger = logging.getLogger("esco_platform")

# Singleton graph provider
_graph = NetworkXProvider()

# Precompute a sorted list of (lower_name, node_id) for fuzzy matching
_FUZZY_NAMES: list[tuple[str, str]] = []
_FUZZY_NAME_LIST: list[str] = []

def _ensure_fuzzy_index():
    global _FUZZY_NAMES, _FUZZY_NAME_LIST
    if _FUZZY_NAMES:
        return
    _FUZZY_NAMES = [
        (name_lower, node_id)
        for name_lower, node_id in _graph.skill_name_to_id.items()
    ]
    _FUZZY_NAME_LIST = [pair[0] for pair in _FUZZY_NAMES]
    logger.info("Fuzzy index built — %d ESCO skill names indexed", len(_FUZZY_NAME_LIST))


# Cross-domain ESCO skill phrases that are clearly irrelevant to professional IT roles.
# These appear as false positives when general-purpose ESCO is searched with IT terms.
_NON_TECH_BLOCKLIST: set[str] = {
    "football", "first aid", "basketball", "swimming", "cycling", "fishing",
    "redistribute wagered money", "embargo regulations", "green building practices",
    "digital camera sensors", "cybernetics", "electronic communication",
    "adolescence medicine", "ecotourism", "curate artwork",
}


def _match_to_esco(raw: str) -> tuple[str | None, float]:
    """Map a raw skill phrase to the best ESCO node_id and similarity score.

    Strategy (in priority order):
      1. Exact case-insensitive match against preferredLabel or altLabel
      2. Substring: extracted phrase is contained in an ESCO label
         e.g.  raw="Python"  →  ESCO="Python (computer programming)"
      3. Reverse substring: ESCO label (≥8 chars) is fully contained in extracted phrase
         e.g.  raw="machine learning algorithms"  →  ESCO="machine learning"
         (min 8 chars prevents short accidental matches like "aid" → "first aid")

    Stage 4 (difflib) is intentionally omitted — difflib produces too many false
    positives when matching IT acronyms against a general-purpose taxonomy
    (e.g. "REST API" → "first aid" scores 0.71 similarity).

    Returns (esco_id | None, similarity 0.0–1.0)
    """
    _ensure_fuzzy_index()
    raw_lower = raw.lower().strip()
    if not raw_lower or len(raw_lower) < 2:
        return None, 0.0

    # 1. Exact match (preferredLabel or altLabel)
    if raw_lower in _graph.skill_name_to_id:
        node_id = _graph.skill_name_to_id[raw_lower]
        if _graph.get_node_attrs(node_id).get("name", "").lower() not in _NON_TECH_BLOCKLIST:
            return node_id, 1.0

    # 2. Extracted phrase is a substring of an ESCO label
    #    e.g. raw="Python" in esco="Python (computer programming)"
    for esco_name, node_id in _FUZZY_NAMES:
        if raw_lower in esco_name and esco_name not in _NON_TECH_BLOCKLIST:
            return node_id, 0.85

    # 3. ESCO label is a substring of the extracted phrase (min 8 chars to prevent noise)
    #    e.g. esco="machine learning" in raw="machine learning algorithms"
    for esco_name, node_id in _FUZZY_NAMES:
        if (
            len(esco_name) >= 8
            and esco_name in raw_lower
            and esco_name not in _NON_TECH_BLOCKLIST
        ):
            return node_id, 0.80

    return None, 0.0


def _ensure_job_node(job_id: str, title: str = "") -> None:
    if not _graph.node_exists(job_id):
        _graph.add_node(job_id, type="job", title=title)


def _ensure_resume_node(resume_id: str, candidate_name: str = "") -> None:
    if not _graph.node_exists(resume_id):
        _graph.add_node(resume_id, type="resume", candidate_name=candidate_name)


def _ingest(
    entity_id: str,
    entity_type: str,     # "job" | "resume"
    file_path: str,
    label: str = "",
) -> dict:
    """Shared ingestion logic for both jobs and resumes.

    Returns:
        {
          "mappings": [{raw, esco_id, esco_name, similarity}, ...],
          "raw_extractions": [{skill, confidence}, ...],
          "skills_mapped": int,
          "skills_extracted": int,
        }
    """
    text = parse_file(file_path)
    llm = LLMClient()
    raw_extractions = llm.extract_skills(text)

    mappings = []
    for item in raw_extractions:
        raw = (item.get("skill") or "").strip()
        confidence = float(item.get("confidence", 0.5))
        if not raw:
            continue
        esco_id, similarity = _match_to_esco(raw)
        if esco_id:
            # Add entity node + edge
            if entity_type == "job":
                _ensure_job_node(entity_id, label)
            else:
                _ensure_resume_node(entity_id, label)
            _graph.add_edge(
                entity_id, esco_id,
                weight=1.0,
                relation="has_skill",
                extraction_confidence=confidence,
                mapped_similarity=similarity,
            )
            esco_name = _graph.get_node_attrs(esco_id).get("name", esco_id)
            mappings.append({
                "raw": raw,
                "esco_id": esco_id,
                "esco_name": esco_name,
                "similarity": round(similarity, 3),
            })
        else:
            # Still record raw extraction even without ESCO match
            mappings.append({
                "raw": raw,
                "esco_id": None,
                "esco_name": None,
                "similarity": 0.0,
            })

    logger.info(
        "%s %s: extracted %d skill(s), %d mapped to ESCO",
        entity_type, entity_id,
        len(raw_extractions),
        sum(1 for m in mappings if m["esco_id"]),
    )
    return {
        "mappings": mappings,
        "raw_extractions": raw_extractions,
        "skills_mapped": sum(1 for m in mappings if m["esco_id"]),
        "skills_extracted": len(raw_extractions),
    }


def add_job_skills(job_id: str, file_path: str, title: str = "") -> dict:
    return _ingest(job_id, "job", file_path, title)


def add_resume_skills(resume_id: str, file_path: str, candidate_name: str = "") -> dict:
    return _ingest(resume_id, "resume", file_path, candidate_name)
