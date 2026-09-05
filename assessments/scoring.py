"""
Deterministic score calculation. AI is NEVER asked to calculate a score -
this module is pure Python arithmetic over marks that were themselves
either deterministically marked or clamped/validated AI marks.
"""
from __future__ import annotations
from typing import List, Tuple
from config import settings


def calculate_percentage(marks_earned: float, marks_available: float) -> float:
    if marks_available <= 0:
        return 0.0
    pct = (marks_earned / marks_available) * 100.0
    return round(max(0.0, min(100.0, pct)), 2)


def has_passed(percentage: float, pass_threshold: int = None) -> bool:
    threshold = pass_threshold if pass_threshold is not None else settings.PASS_THRESHOLD_PERCENT
    return percentage >= threshold


def totals_from_answers(marks_pairs: List[Tuple[float, float]]) -> Tuple[float, float]:
    """marks_pairs: list of (marks_awarded, marks_available)."""
    earned = sum(m[0] for m in marks_pairs)
    available = sum(m[1] for m in marks_pairs)
    return round(earned, 2), round(available, 2)
