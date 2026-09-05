"""
Question quality validation and duplicate detection.

Runs on every AI-generated question BEFORE it is saved to the question
bank. Nothing that fails these checks is stored or shown to a learner.
"""
from __future__ import annotations
import re
from difflib import SequenceMatcher
from typing import List, Dict, Any, Optional

VALID_TYPES = {"mcq", "true_false", "short_answer", "open_response", "fill_blank"}

DUPLICATE_SIMILARITY_THRESHOLD = 0.94   # character-level fallback (near-identical strings, e.g. typos)
DUPLICATE_TOKEN_JACCARD_THRESHOLD = 0.85  # word-level primary check (robust to single-word substitutions)


def normalize_text(text: str) -> str:
    text = (text or "").lower().strip()
    text = re.sub(r"\s+", " ", text)
    text = re.sub(r"[^\w\s]", "", text)
    return text


class QuestionValidationError(Exception):
    pass


def validate_question_dict(q: Dict[str, Any]) -> None:
    """Raises QuestionValidationError if the question is structurally invalid."""
    qtype = q.get("type")
    if qtype not in VALID_TYPES:
        raise QuestionValidationError(f"invalid question type: {qtype}")

    text = (q.get("text") or "").strip()
    if not text:
        raise QuestionValidationError("question text must not be empty")

    marks = q.get("marks_available", 1)
    try:
        marks = float(marks)
    except (TypeError, ValueError):
        raise QuestionValidationError("marks_available must be numeric")
    if marks <= 0:
        raise QuestionValidationError("marks_available must be greater than 0")

    if qtype == "mcq":
        options = q.get("options") or []
        if len(options) < 2:
            raise QuestionValidationError("MCQ requires at least 2 options")
        texts = [normalize_text(o.get("text", "")) for o in options]
        if len(texts) != len(set(texts)) or any(t == "" for t in texts):
            raise QuestionValidationError("MCQ options must be non-empty and unique (no duplicates)")
        keys = [str(o.get("key", "")).strip().upper() for o in options]
        correct = str(q.get("correct_option", "")).strip().upper()
        if not correct or correct not in keys:
            raise QuestionValidationError("MCQ correct_option must reference a valid option key")

    elif qtype == "true_false":
        if not isinstance(q.get("correct_answer"), bool) and q.get("correct_answer") not in (True, False, "true", "false"):
            raise QuestionValidationError("true_false requires a boolean correct_answer")

    elif qtype == "short_answer":
        accepted = q.get("accepted_answers") or []
        if not accepted or not any(str(a).strip() for a in accepted):
            raise QuestionValidationError("short_answer requires at least one accepted answer")

    elif qtype == "open_response":
        rubric = q.get("rubric") or []
        if not rubric:
            raise QuestionValidationError("open_response requires a rubric")
        total = 0.0
        for c in rubric:
            m = c.get("marks", 0)
            try:
                m = float(m)
            except (TypeError, ValueError):
                raise QuestionValidationError("rubric criterion marks must be numeric")
            if m <= 0:
                raise QuestionValidationError("rubric criterion marks must be > 0")
            total += m
        if total <= 0:
            raise QuestionValidationError("rubric total marks must be > 0")

    elif qtype == "fill_blank":
        if "___" not in text and "____" not in text and "[blank]" not in text.lower():
            # not strictly required, but warn via exception only if no accepted answers either
            accepted = q.get("accepted_answers") or []
            if not accepted:
                raise QuestionValidationError("fill_blank requires accepted_answers")


def _token_jaccard(a: str, b: str) -> float:
    tokens_a, tokens_b = set(a.split()), set(b.split())
    if not tokens_a or not tokens_b:
        return 0.0
    intersection = len(tokens_a & tokens_b)
    union = len(tokens_a | tokens_b)
    return intersection / union if union else 0.0


def is_duplicate(candidate_text: str, existing_texts: List[str]) -> Optional[str]:
    """Returns the matching existing text if candidate is a near-duplicate, else None.

    Uses word-level (Jaccard) similarity as the primary signal, because raw
    character-level similarity produces false positives for two otherwise
    identical questions that differ by a single meaningful word (e.g.
    "...capital of France?" vs "...capital of Germany?" share ~88% of their
    characters but ask about different things). A character-level ratio is
    kept only as a fallback for near-identical strings (e.g. minor typos).
    """
    cand_norm = normalize_text(candidate_text)
    if not cand_norm:
        return None
    for existing in existing_texts:
        existing_norm = normalize_text(existing)
        if not existing_norm:
            continue
        if cand_norm == existing_norm:
            return existing
        if _token_jaccard(cand_norm, existing_norm) >= DUPLICATE_TOKEN_JACCARD_THRESHOLD:
            return existing
        if SequenceMatcher(None, cand_norm, existing_norm).ratio() >= DUPLICATE_SIMILARITY_THRESHOLD:
            return existing
    return None
