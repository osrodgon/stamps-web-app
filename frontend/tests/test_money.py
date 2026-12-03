"""The peseta reading of a typed price.

The copy stores euros, but the face value of an old stamp is written in pesetas:
``3p`` is 0.018 € at the irrevocable 166.386, with the third decimal the model
keeps. What these tests pin is the forms a collector may write and the rounding,
which is the part that is easy to get wrong by hand.
"""

from decimal import Decimal

from core.money import Money


class TestThePeseta:
    def test_every_way_a_peseta_is_written(self) -> None:
        for text in (
            "3p",
            "3 p",
            "3 pta",
            "3 ptas",
            "3 ptas.",
            "3 pts",
            "3 peseta",
            "3 pesetas",
            "3P",
        ):
            assert Money.pesetas(text) == Decimal("0.018"), text

    def test_the_third_decimal_is_rounded_and_not_truncated(self) -> None:
        assert Money.pesetas("100p") == Decimal("0.601")
        assert Money.pesetas("166.386p") == Decimal("1.000")
        assert Money.pesetas("1p") == Decimal("0.006")

    def test_a_comma_decimal_is_read_like_a_dot(self) -> None:
        assert Money.pesetas("3,5p") == Decimal("0.021")
        assert Money.pesetas("3.5p") == Decimal("0.021")

    def test_zero_is_a_price(self) -> None:
        assert Money.pesetas("0p") == Decimal("0.000")

    def test_a_plain_number_is_euros_and_answers_nothing(self) -> None:
        assert Money.pesetas("3") is None
        assert Money.pesetas("12.50") is None
        assert Money.pesetas("") is None

    def test_a_word_is_not_a_peseta_amount(self) -> None:
        assert Money.pesetas("doce") is None
        assert Money.pesetas("3 euros") is None
        assert Money.pesetas("p") is None
