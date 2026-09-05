"""
Section 104 - AI marking validation: an AI response that awards more than
max_marks (or negative marks) must be rejected, not silently clamped and
accepted at the schema level.
"""
import pytest
from pydantic import ValidationError
from schemas import AIMarkingResult


def test_valid_marking_result():
    r = AIMarkingResult(awarded_marks=4, max_marks=5, feedback="Good", confidence=0.8)
    assert r.awarded_marks == 4


def test_rejects_awarded_exceeding_max():
    with pytest.raises(ValidationError):
        AIMarkingResult(awarded_marks=7, max_marks=5, feedback="bad", confidence=0.5)


def test_rejects_negative_marks():
    with pytest.raises(ValidationError):
        AIMarkingResult(awarded_marks=-1, max_marks=5, feedback="bad", confidence=0.5)


def test_rejects_zero_or_negative_max_marks():
    with pytest.raises(ValidationError):
        AIMarkingResult(awarded_marks=0, max_marks=0, feedback="bad", confidence=0.5)


def test_rejects_confidence_out_of_range():
    with pytest.raises(ValidationError):
        AIMarkingResult(awarded_marks=1, max_marks=5, feedback="ok", confidence=1.5)


def test_lesson_output_requires_title():
    from schemas import AILessonOutput
    with pytest.raises(ValidationError):
        AILessonOutput(title="   ")


def test_generated_mcq_rejects_duplicate_options():
    from schemas import AIGeneratedMCQ
    with pytest.raises(ValidationError):
        AIGeneratedMCQ(text="Q?", options=[{"key": "A", "text": "Same"}, {"key": "B", "text": "Same"}], correct_option="A")


def test_generated_mcq_rejects_unmatched_correct_option():
    from schemas import AIGeneratedMCQ
    with pytest.raises(ValidationError):
        AIGeneratedMCQ(text="Q?", options=[{"key": "A", "text": "X"}, {"key": "B", "text": "Y"}], correct_option="Z")
