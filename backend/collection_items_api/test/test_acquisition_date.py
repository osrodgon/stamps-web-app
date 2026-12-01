"""The date a copy is given when it is created without one (2026-11-30).

It follows the series, not the clock: a subscription sends a quarter's stamps
after the quarter the series was issued in, so a copy starts on the first day of
the quarter after its series' date — dating a 1976 series in 2027 would be a lie.
The rule lives on `CollectionItem.save()`, so every door that creates a copy
(the detail, the bulk add of the dialog, the admin, DataDesk) gives the same one.
"""

import datetime

import pytest

from collection_items_api.models import AcquisitionDate, CollectionItem
from common.test.collections_api_test_data import collections_table
from common.test.colors_api_test_data import colors_table  # noqa: F401  (fixture)
from common.test.countries_api_test_data import countries_table  # noqa: F401
from common.test.issues_api_test_data import issues_table
from common.test.print_types_api_test_data import print_types_table  # noqa: F401
from common.test.stamp_types_api_test_data import stamp_types_table  # noqa: F401
from common.test.stamps_api_test_data import stamps_table
from common.test.users_api_test_data import users_table
from common.test.year_api_test_data import years_table


class Issue:
    """The two things a series is read for."""

    def __init__(self, date: datetime.date | None, year: int | None = 1850) -> None:
        self.date = date
        self.year = type("Year", (), {"year": year})() if year is not None else None


class TestFirstDayOfNextQuarter:
    """The arithmetic, at the edges of every quarter."""

    def test_a_date_in_the_last_quarter_lands_in_the_next_year(self) -> None:
        assert AcquisitionDate.first_day_of_next_quarter(
            datetime.date(1976, 11, 16)
        ) == datetime.date(1977, 1, 1)

    def test_the_last_day_of_a_quarter_lands_on_the_next_one(self) -> None:
        assert AcquisitionDate.first_day_of_next_quarter(
            datetime.date(1850, 3, 31)
        ) == datetime.date(1850, 4, 1)

    def test_the_first_day_of_a_quarter_goes_to_the_following_one(self) -> None:
        assert AcquisitionDate.first_day_of_next_quarter(
            datetime.date(1850, 10, 1)
        ) == datetime.date(1851, 1, 1)

    def test_the_four_quarters(self) -> None:
        cases = [
            (datetime.date(1850, 1, 5), datetime.date(1850, 4, 1)),
            (datetime.date(1850, 5, 20), datetime.date(1850, 7, 1)),
            (datetime.date(1850, 8, 1), datetime.date(1850, 10, 1)),
            (datetime.date(1850, 12, 31), datetime.date(1851, 1, 1)),
        ]
        for reference, expected in cases:
            assert AcquisitionDate.first_day_of_next_quarter(reference) == expected

    def test_a_series_with_no_date_gives_no_date(self) -> None:
        assert AcquisitionDate.first_day_of_next_quarter(None) is None


class TestOfSeries:
    """A copy is dated from its own series."""

    def test_the_series_date_decides(self) -> None:
        assert AcquisitionDate.of_series(
            Issue(datetime.date(1976, 3, 1))
        ) == datetime.date(1976, 4, 1)

    def test_a_series_with_only_a_year_lands_in_april(self) -> None:
        assert AcquisitionDate.of_series(Issue(None, 1850)) == datetime.date(
            1850, 4, 1
        )

    def test_a_series_with_neither_stays_undated(self) -> None:
        assert AcquisitionDate.of_series(Issue(None, None)) is None

    def test_no_series_at_all_stays_undated(self) -> None:
        assert AcquisitionDate.of_series(None) is None


class TestTheModel:
    """Creating a copy without a date gives it the series' next quarter."""

    @pytest.fixture
    def collection(self, collections_table):
        """A collection of the user who owns the stamps."""
        return collections_table[0]

    @pytest.fixture
    def dated_stamp(
        self,
        users_table,
        stamps_table,
        issues_table,
        countries_table,
        colors_table,
        stamp_types_table,
        print_types_table,
        years_table,
    ):
        """A stamp whose series is dated 1 January 1850."""
        stamp = stamps_table[0]
        stamp.issue.date = datetime.date(1850, 1, 1)
        stamp.issue.save()
        return stamp

    @pytest.mark.django_db
    def test_a_new_copy_is_dated_from_its_series(
        self, collection, dated_stamp
    ) -> None:
        item = CollectionItem.objects.create(collection=collection, stamp=dated_stamp)

        assert item.acquisition_date == datetime.date(1850, 4, 1)

    @pytest.mark.django_db
    def test_an_explicit_date_is_kept(self, collection, dated_stamp) -> None:
        item = CollectionItem.objects.create(
            collection=collection,
            stamp=dated_stamp,
            acquisition_date=datetime.date(1850, 1, 2),
        )

        assert item.acquisition_date == datetime.date(1850, 1, 2)

    @pytest.mark.django_db
    def test_clearing_it_on_an_update_keeps_it_cleared(
        self, collection, dated_stamp
    ) -> None:
        item = CollectionItem.objects.create(collection=collection, stamp=dated_stamp)

        item.acquisition_date = None
        item.save()

        assert CollectionItem.objects.get(pk=item.pk).acquisition_date is None
