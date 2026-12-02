"""v3 acceptance: the dashboard measures each column from the same counters.

The page no longer prints how many rows are missing and stops there: it turns
the six queues into a percentage per column. These tests pin the arithmetic
(a share is done over the catalogue, not over the gaps), the words behind it,
and the one thing a bar cannot guess: an empty catalogue is not a broken one.
"""

import pytest
from django.utils import translation

from datadesk.health import CatalogueHealth
from datadesk.prices import PriceQueue
from datadesk.service import dashboard_queues
from datadesk.texts import NumberText
from issues_api.models import Issue
from stamps_api.models import Stamp


class Reading:
    """The builder over the database as the tests left it."""

    @staticmethod
    def of() -> CatalogueHealth:
        queue = PriceQueue()
        return CatalogueHealth(
            cards=dashboard_queues(),
            series_total=Issue.objects.count(),
            stamp_total=Stamp.objects.count(),
            series_left=queue.series_count(),
            stamps_left=queue.stamp_count(),
        )


@pytest.mark.django_db
class TestTheShare:
    def test_a_column_is_done_over_the_catalogue(self, dataset) -> None:
        series = {row.key: row for row in Reading.of().groups()[0].rows}
        stamps = {row.key: row for row in Reading.of().groups()[1].rows}

        assert series["issues_without_country"].pct == 75.0
        assert stamps["stamps_without_image"].pct == 25.0
        assert stamps["stamps_without_colors"].pct == 75.0

    def test_a_partial_share_keeps_one_decimal(self) -> None:
        assert NumberText.percent(66.666) == "66.7"
        assert NumberText.percent(100.0) == "100"
        assert NumberText.percent(0.0) == "0"

    def test_the_width_is_css_and_never_the_comma(self, dataset) -> None:
        with translation.override("es"):
            row = Reading.of().groups()[0].rows[0]

        assert row.pct_text == "75"
        assert row.width == "75.0"

        with translation.override("es"):
            assert NumberText.percent(82.7) == "82,7"

    def test_an_empty_catalogue_is_clean_not_broken(self, db) -> None:
        empty = CatalogueHealth(
            cards=dashboard_queues(),
            series_total=0,
            stamp_total=0,
            series_left=0,
            stamps_left=0,
        )

        for group in empty.groups() + [empty.prices()]:
            for row in group.rows:
                assert row.pct == 100.0
                assert row.complete
                assert row.note.endswith("nothing to do")


@pytest.mark.django_db
class TestTheNote:
    def test_a_gap_says_how_many_and_in_how_many_series(self, dataset) -> None:
        stamps = {row.key: row for row in Reading.of().groups()[1].rows}
        picture = stamps["stamps_without_image"]

        assert picture.note == "1 of 4 · 3 missing in 3 series"

    def test_a_partial_column_says_what_is_missing(self, dataset) -> None:
        health_rows = Reading.of().groups()[0].rows
        country = next(
            row for row in health_rows if row.key == "issues_without_country"
        )

        assert country.note == "3 of 4 · 1 missing"

    def test_the_prices_say_waiting_and_to_type(self, dataset) -> None:
        rows = {row.key: row for row in Reading.of().prices().rows}

        assert rows["series_priced"].note == "0 of 4 · 4 waiting"
        assert rows["stamps_priced"].note == "0 of 4 · 4 to type"
        assert str(Reading.of().prices().title) == "Catalogue prices"

    def test_the_groups_are_series_then_stamps(self, db) -> None:
        groups = Reading.of().groups()

        assert [group.key for group in groups] == ["series", "stamps"]
        assert [str(group.title) for group in groups] == [
            "Series records",
            "Stamp records",
        ]
