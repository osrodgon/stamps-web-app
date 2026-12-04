"""The catalogue order of the stamps inside a series (2026-12-04).

The screens used to show the primary-key order; these tests pin the catalogue
order, including the alphanumeric codes of sheet blocks (`HB1234A`/`HB1234B`).
"""

from datetime import date

import pytest

from datadesk.ordering import StampOrder
from datadesk.service import stamps_in_catalogue_order
from issues_api.models import Issue
from stamps_api.models import Stamp
from years_api.models import Year


def stamp(edifil: str = "", fesofi: str = "", pk: int = 1) -> Stamp:
    """An unsaved stamp with the two codes the order reads."""
    return Stamp(pk=pk, edifil_code=edifil, fesofi_code=fesofi)


class TestTheNaturalKey:
    def test_numbers_compare_as_numbers(self) -> None:
        rows = [stamp(fesofi="10", pk=1), stamp(fesofi="2", pk=2)]

        assert [row.fesofi_code for row in StampOrder.sorted(rows)] == ["2", "10"]

    def test_a_short_code_comes_before_a_long_one(self) -> None:
        rows = [stamp(pk=1, fesofi="1998042"), stamp(pk=2, fesofi="5696")]

        assert [row.fesofi_code for row in StampOrder.sorted(rows)] == [
            "5696",
            "1998042",
        ]

    def test_sheet_block_codes_sort_by_their_number_and_suffix(self) -> None:
        rows = [
            stamp(pk=1, edifil="HB1234B"),
            stamp(pk=2, edifil="HB9A"),
            stamp(pk=3, edifil="HB10A"),
            stamp(pk=4, edifil="HB1234A"),
        ]

        assert [row.edifil_code for row in StampOrder.sorted(rows)] == [
            "HB9A",
            "HB10A",
            "HB1234A",
            "HB1234B",
        ]

    def test_suffixes_and_punctuation_are_kept(self) -> None:
        rows = [
            stamp(pk=1, edifil="SPD 2008/10"),
            stamp(pk=2, edifil="3793P"),
            stamp(pk=3, edifil="2019*069"),
        ]

        assert [row.edifil_code for row in StampOrder.sorted(rows)] == [
            "2019*069",
            "3793P",
            "SPD 2008/10",
        ]

    def test_a_stamp_without_a_code_goes_last(self) -> None:
        rows = [stamp(pk=1), stamp(pk=2, edifil="0001")]

        assert StampOrder.sorted(rows)[0].pk == 2

    def test_fesofi_is_the_primary_code(self) -> None:
        first = stamp(pk=1, edifil="9999", fesofi="0002")
        second = stamp(pk=2, edifil="0001", fesofi="0010")

        assert [row.pk for row in StampOrder.sorted([second, first])] == [1, 2]

    def test_edifil_is_the_fallback(self) -> None:
        only_edifil = stamp(pk=1, edifil="0005")
        both = stamp(pk=2, edifil="0001", fesofi="0010")

        assert [row.pk for row in StampOrder.sorted([both, only_edifil])] == [1, 2]

    def test_duplicates_are_settled_by_the_other_code(self) -> None:
        low = stamp(pk=1, edifil="8000", fesofi="0001")
        high = stamp(pk=2, edifil="9000", fesofi="0001")

        assert [row.pk for row in StampOrder.sorted([high, low])] == [1, 2]


@pytest.fixture
def series(db) -> Issue:
    year = Year.objects.create(year=2007)
    return Issue.objects.create(year=year, date=date(2007, 1, 1), name="Castillos")


@pytest.mark.django_db
class TestTheSeriesOrder:
    def test_the_stamps_of_a_series_come_in_code_order(self, series) -> None:
        """Inserted against the code on purpose: the pk must not decide."""
        for edifil, fesofi in (
            ("3204", "3204"),
            ("3198", "3198"),
            ("3200", "3200"),
        ):
            Stamp.objects.create(
                issue=series,
                name=f"Sello {edifil}",
                face_value="1",
                edifil_code=edifil,
                fesofi_code=fesofi,
            )

        rows = stamps_in_catalogue_order(series.pk)

        assert [row.edifil_code for row in rows] == ["3198", "3200", "3204"]
