from assessments.scoring import calculate_percentage, has_passed, totals_from_answers


def test_percentage_basic():
    assert calculate_percentage(17, 20) == 85.0


def test_percentage_zero_available():
    assert calculate_percentage(5, 0) == 0.0


def test_percentage_clamped():
    assert calculate_percentage(25, 20) == 100.0
    assert calculate_percentage(-5, 20) == 0.0


def test_has_passed_threshold():
    assert has_passed(60, 60) is True
    assert has_passed(59.9, 60) is False
    assert has_passed(85, 60) is True


def test_totals_from_answers():
    earned, available = totals_from_answers([(1, 1), (0, 1), (3, 5)])
    assert earned == 4
    assert available == 7
