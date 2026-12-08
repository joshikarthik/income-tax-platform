import pytest

from taxengine.money import format_inr, percent_of, round_to_nearest, rupees_to_paise


def test_rupees_to_paise_whole_rupees() -> None:
    assert rupees_to_paise("15,00,000") == 150_000_000


def test_rupees_to_paise_with_paise_part() -> None:
    assert rupees_to_paise("12,34,567.89") == 123_456_789


def test_rupees_to_paise_rejects_third_decimal() -> None:
    with pytest.raises(ValueError):
        rupees_to_paise("1.234")


def test_rupees_to_paise_rejects_words() -> None:
    with pytest.raises(ValueError):
        rupees_to_paise("lots")


def test_format_inr_uses_indian_grouping() -> None:
    assert format_inr(150_000_000) == "Rs 15,00,000.00"
    assert format_inr(123_456_789) == "Rs 12,34,567.89"
    assert format_inr(99_900) == "Rs 999.00"
    assert format_inr(0) == "Rs 0.00"


def test_percent_of_is_exact_for_whole_results() -> None:
    assert percent_of(100_000, 4) == 4_000


def test_percent_of_rounds_half_up() -> None:
    assert percent_of(50, 1) == 1  # 0.5 paise rounds up to 1


def test_round_to_nearest_ten_rupees() -> None:
    assert round_to_nearest(1_040, 1_000) == 1_000
    assert round_to_nearest(1_500, 1_000) == 2_000
