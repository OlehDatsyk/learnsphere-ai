import types
from assessments import marking


def make_mcq():
    return types.SimpleNamespace(
        type="mcq", marks_available=2.0, correct_option="B",
        options=[{"key": "A", "text": "Wrong"}, {"key": "B", "text": "Right"}],
        explanation="because B is right",
    )


def test_mcq_correct():
    q = make_mcq()
    result = marking.mark_mcq(q, "B")
    assert result.is_correct is True
    assert result.marks_awarded == 2.0
    assert result.marking_method == "deterministic"


def test_mcq_incorrect():
    q = make_mcq()
    result = marking.mark_mcq(q, "A")
    assert result.is_correct is False
    assert result.marks_awarded == 0.0


def test_mcq_shuffled_option_mapping():
    q = make_mcq()
    # displayed as A=Right(orig B), B=Wrong(orig A) - a shuffle
    shuffled = [{"display_key": "A", "text": "Right", "original_key": "B"},
                {"display_key": "B", "text": "Wrong", "original_key": "A"}]
    result = marking.mark_mcq(q, "A", shuffled)  # learner picked displayed "A" = original B = correct
    assert result.is_correct is True


def make_tf(correct=True):
    return types.SimpleNamespace(type="true_false", marks_available=1.0, correct_answer_bool=correct, explanation="")


def test_true_false_correct():
    q = make_tf(True)
    assert marking.mark_true_false(q, "true").is_correct is True
    assert marking.mark_true_false(q, "True").is_correct is True


def test_true_false_incorrect():
    q = make_tf(True)
    assert marking.mark_true_false(q, "false").is_correct is False


def test_true_false_unparseable_answer_marked_incorrect_not_crash():
    q = make_tf(True)
    result = marking.mark_true_false(q, "maybe")
    assert result.is_correct is False
    assert result.marks_awarded == 0.0


def make_short(accepted):
    return types.SimpleNamespace(type="short_answer", marks_available=1.0, accepted_answers=accepted, explanation="")


def test_short_answer_exact_match():
    q = make_short(["HTTP", "Hypertext Transfer Protocol"])
    assert marking.mark_short_answer(q, "HTTP").is_correct is True


def test_short_answer_case_insensitive_and_whitespace():
    q = make_short(["HTTP"])
    assert marking.mark_short_answer(q, "  http  ").is_correct is True


def test_short_answer_wrong():
    q = make_short(["HTTP"])
    assert marking.mark_short_answer(q, "FTP").is_correct is False
    assert marking.mark_short_answer(q, "FTP").marks_awarded == 0.0


def test_clamp_ai_marks():
    assert marking.clamp_ai_marks(7, 5) == 5.0
    assert marking.clamp_ai_marks(-2, 5) == 0.0
    assert marking.clamp_ai_marks(3, 5) == 3.0
    assert marking.clamp_ai_marks(None, 5) == 0.0
