"""
Deterministic marking engine.

MCQ, True/False and Short Answer questions are marked ENTIRELY in Python.
AI is never asked whether a deterministic answer is correct. Open-ended
responses are marked by AI against a rubric elsewhere (see AIRouter +
this module's `clamp_ai_marks` safety net), and are clearly labelled as
AI-assisted marking everywhere they are displayed.
"""
from __future__ import annotations
import re
from dataclasses import dataclass
from difflib import SequenceMatcher
from typing import Optional, List, Dict, Any

import models

FUZZY_MATCH_THRESHOLD = 0.90


@dataclass
class MarkResult:
    marks_awarded: float
    marks_available: float
    is_correct: Optional[bool]
    marking_method: str  # "deterministic" or "ai"
    explanation: str = ""
    correct_answer_display: str = ""
    note: str = ""


def _normalize_short_answer(text: str) -> str:
    text = (text or "").strip().lower()
    text = re.sub(r"\s+", " ", text)
    text = text.rstrip(".!? ")
    return text


def resolve_original_key(display_key: str, shuffled_options: Optional[List[Dict[str, Any]]]) -> str:
    """Map a displayed option key back to the question's canonical option key."""
    if not shuffled_options:
        return (display_key or "").strip().upper()
    for opt in shuffled_options:
        if str(opt.get("display_key", "")).strip().upper() == (display_key or "").strip().upper():
            return str(opt.get("original_key", "")).strip().upper()
    return (display_key or "").strip().upper()


def mark_mcq(question: models.Question, learner_answer: str,
             shuffled_options: Optional[List[Dict[str, Any]]] = None) -> MarkResult:
    original_key = resolve_original_key(learner_answer, shuffled_options)
    correct_key = (question.correct_option or "").strip().upper()
    is_correct = original_key == correct_key and bool(original_key)
    marks = question.marks_available if is_correct else 0.0
    correct_text = next((o.get("text", "") for o in (question.options or [])
                          if str(o.get("key", "")).strip().upper() == correct_key), correct_key)
    return MarkResult(
        marks_awarded=marks, marks_available=question.marks_available, is_correct=is_correct,
        marking_method="deterministic",
        explanation=question.explanation or "",
        correct_answer_display=f"{correct_key}: {correct_text}",
    )


def mark_true_false(question: models.Question, learner_answer: str) -> MarkResult:
    ans = (learner_answer or "").strip().lower()
    parsed: Optional[bool]
    if ans in ("true", "t", "yes", "1"):
        parsed = True
    elif ans in ("false", "f", "no", "0"):
        parsed = False
    else:
        parsed = None
    is_correct = parsed is not None and parsed == bool(question.correct_answer_bool)
    marks = question.marks_available if is_correct else 0.0
    return MarkResult(
        marks_awarded=marks, marks_available=question.marks_available, is_correct=is_correct,
        marking_method="deterministic",
        explanation=question.explanation or "",
        correct_answer_display=str(bool(question.correct_answer_bool)),
    )


def mark_short_answer(question: models.Question, learner_answer: str) -> MarkResult:
    norm_answer = _normalize_short_answer(learner_answer)
    accepted = [(_normalize_short_answer(a), a) for a in (question.accepted_answers or [])]
    is_correct = False
    note = ""
    if norm_answer:
        for norm_acc, _raw in accepted:
            if norm_answer == norm_acc:
                is_correct = True
                break
        if not is_correct:
            # transparent, conservative fuzzy match (e.g. minor typo) - clearly noted
            for norm_acc, raw in accepted:
                if norm_acc and SequenceMatcher(None, norm_answer, norm_acc).ratio() >= FUZZY_MATCH_THRESHOLD:
                    is_correct = True
                    note = f"Matched '{raw}' via close-match normalisation (minor spelling/spacing difference)."
                    break
    marks = question.marks_available if is_correct else 0.0
    return MarkResult(
        marks_awarded=marks, marks_available=question.marks_available, is_correct=is_correct,
        marking_method="deterministic",
        explanation=question.explanation or "",
        correct_answer_display=", ".join(question.accepted_answers or []),
        note=note,
    )


def mark_deterministic(question: models.Question, learner_answer: str,
                        shuffled_options: Optional[List[Dict[str, Any]]] = None) -> Optional[MarkResult]:
    """Returns None for question types that require AI/rubric marking."""
    if question.type == "mcq":
        return mark_mcq(question, learner_answer, shuffled_options)
    if question.type == "true_false":
        return mark_true_false(question, learner_answer)
    if question.type in ("short_answer", "fill_blank"):
        return mark_short_answer(question, learner_answer)
    return None


def clamp_ai_marks(awarded_marks: float, max_marks: float) -> float:
    """Defense-in-depth clamp, even though AIMarkingResult already validates bounds."""
    if awarded_marks is None:
        return 0.0
    return round(max(0.0, min(float(awarded_marks), float(max_marks))), 2)
