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


class TestTheCatalogueFaceValue:
    """The face values of the catalogue, which are not always pesetas."""

    def test_pesetas_are_converted(self) -> None:
        assert Money.from_face_value("1 pta") == Decimal("0.006")
        assert Money.from_face_value("5 ptas") == Decimal("0.030")
        assert Money.from_face_value("1,50 pta") == Decimal("0.009")

    def test_a_face_value_in_euros_is_read_as_it_is(self) -> None:
        assert Money.from_face_value("0,26 €") == Decimal("0.260")
        assert Money.from_face_value("4,60 euros") == Decimal("4.600")

    def test_the_euro_wins_when_both_are_written(self) -> None:
        """`40 pta (0,24 €)` is the catalogue's own conversion."""
        assert Money.from_face_value("40 pta (0,24 €)") == Decimal("0.240")
        assert Money.from_face_value("200 pta (1,20 €)") == Decimal("1.200")

    def test_a_value_that_is_not_money_has_no_price(self) -> None:
        for text in ("25 cts", "Falta valor facial", "Tarifa A", ""):
            assert Money.from_face_value(text) is None, text
