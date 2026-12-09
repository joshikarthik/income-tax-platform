from taxengine.money import basis_points_of


def test_twelve_and_a_half_percent_of_seventy_five_thousand_rupees() -> None:
    # 100 basis points = 1%, so 1250 basis points = 12.5%.
    assert basis_points_of(7_500_000, 1_250) == 937_500


def test_twenty_percent_in_basis_points() -> None:
    assert basis_points_of(10_000_000, 2_000) == 2_000_000


def test_basis_points_round_half_up() -> None:
    assert basis_points_of(100, 1_250) == 13  # 12.5 paise rounds up to 13
