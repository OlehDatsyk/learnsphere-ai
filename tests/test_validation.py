import pytest
from assessments.validation import validate_question_dict, QuestionValidationError, is_duplicate, normalize_text


def test_valid_mcq_passes():
    validate_question_dict({
        "type": "mcq", "text": "What is 2+2?",
        "options": [{"key": "A", "text": "3"}, {"key": "B", "text": "4"}],
        "correct_option": "B", "marks_available": 1,
    })


def test_mcq_duplicate_options_rejected():
    with pytest.raises(QuestionValidationError):
        validate_question_dict({
            "type": "mcq", "text": "What is 2+2?",
            "options": [{"key": "A", "text": "4"}, {"key": "B", "text": "4"}],
            "correct_option": "A", "marks_available": 1,
        })


def test_mcq_missing_correct_option_rejected():
    with pytest.raises(QuestionValidationError):
        validate_question_dict({
            "type": "mcq", "text": "What is 2+2?",
            "options": [{"key": "A", "text": "3"}, {"key": "B", "text": "4"}],
            "correct_option": "Z", "marks_available": 1,
        })


def test_empty_text_rejected():
    with pytest.raises(QuestionValidationError):
        validate_question_dict({"type": "short_answer", "text": "  ", "accepted_answers": ["x"], "marks_available": 1})


def test_zero_marks_rejected():
    with pytest.raises(QuestionValidationError):
        validate_question_dict({"type": "short_answer", "text": "Q?", "accepted_answers": ["x"], "marks_available": 0})


def test_open_response_requires_rubric():
    with pytest.raises(QuestionValidationError):
        validate_question_dict({"type": "open_response", "text": "Explain X.", "rubric": [], "marks_available": 5})


def test_open_response_valid_rubric():
    validate_question_dict({
        "type": "open_response", "text": "Explain X.",
        "rubric": [{"criterion": "mentions X", "marks": 2}, {"criterion": "gives example", "marks": 1}],
        "marks_available": 3,
    })


def test_duplicate_detection_exact():
    existing = ["What is the capital of France?"]
    assert is_duplicate("What is the capital of France?", existing) is not None


def test_duplicate_detection_near_match():
    existing = ["What is the capital of France"]
    assert is_duplicate("What is the capital of France?", existing) is not None


def test_duplicate_detection_different_question():
    existing = ["What is the capital of France?"]
    assert is_duplicate("What is the capital of Germany?", existing) is None


def test_normalize_text():
    assert normalize_text("  Hello,   World!  ") == "hello world"
