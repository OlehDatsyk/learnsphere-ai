from progress.mastery import level_for_score, WEIGHT_RECENT_AVERAGE, WEIGHT_LESSON_COMPLETION, \
    WEIGHT_KNOWLEDGE_CHECK, WEIGHT_EVIDENCE_CONFIDENCE
from progress.adaptive import recommend_next_difficulty, DIFFICULTY_LADDER


def test_mastery_weights_sum_to_one():
    total = WEIGHT_RECENT_AVERAGE + WEIGHT_LESSON_COMPLETION + WEIGHT_KNOWLEDGE_CHECK + WEIGHT_EVIDENCE_CONFIDENCE
    assert abs(total - 1.0) < 1e-9


def test_level_bands():
    assert level_for_score(95) == "Mastered"
    assert level_for_score(90) == "Mastered"
    assert level_for_score(85) == "Strong"
    assert level_for_score(80) == "Strong"
    assert level_for_score(70) == "Competent"
    assert level_for_score(60) == "Competent"
    assert level_for_score(50) == "Developing"
    assert level_for_score(40) == "Developing"
    assert level_for_score(20) == "Needs Significant Revision"
    assert level_for_score(0) == "Needs Significant Revision"


def test_adaptive_increase_difficulty():
    rec = recommend_next_difficulty([90, 88], "Beginner")
    assert rec["direction"] == "increase"
    assert rec["difficulty"] == "Intermediate"


def test_adaptive_increase_capped_at_advanced():
    rec = recommend_next_difficulty([95, 95], "Advanced")
    assert rec["difficulty"] == "Advanced"
    assert rec["direction"] == "maintain"


def test_adaptive_maintain_band():
    rec = recommend_next_difficulty([70, 65], "Intermediate")
    assert rec["direction"] == "maintain"
    assert rec["difficulty"] == "Intermediate"


def test_adaptive_decrease_on_low_score():
    rec = recommend_next_difficulty([45], "Intermediate")
    assert rec["direction"] == "decrease"
    assert rec["difficulty"] == "Beginner"


def test_adaptive_decrease_capped_at_beginner():
    rec = recommend_next_difficulty([10], "Beginner")
    assert rec["difficulty"] == "Beginner"
    assert rec["direction"] == "maintain"


def test_adaptive_no_history():
    rec = recommend_next_difficulty([], "Beginner")
    assert rec["direction"] == "maintain"
