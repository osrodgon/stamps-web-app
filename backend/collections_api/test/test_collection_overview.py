"""Tests for the overview counters and covers (plan step A2).

They call the service directly: the figures are its job, and counting them here
keeps the endpoint tests about the contract. The query count is pinned because the
whole point of the step is that a page of cards costs a fixed number of queries.
"""

from datetime import date
from decimal import Decimal

import pytest

from collection_items_api.models import CollectionItem
from collections_api.models import Collection
from collections_api.services.collection_overview_service import CollectionOverviewService
from common.test.collection_overview_test_data import overview_catalogue  # noqa: F401
from common.test.collections_api_test_data import collections_table
from common.test.users_api_test_data import users_table
from issues_api.models import Issue
from stamps_api.models import Stamp
from years_api.models import Year


pytestmark = pytest.mark.django_db


class Rows:
    """Reading the overview rows without depending on their order."""

    @staticmethod
    def of(rows: list, collection_id: int) -> dict:
        """The row of one collection."""
        return next(row for row in rows if row["id"] == collection_id)


class TestCounters:
    """`series`, `stamps` and `total` answer three different questions."""

    def test_series_counts_distinct_series(self, overview_catalogue):
        rows = CollectionOverviewService().for_user(overview_catalogue["user"])

        assert Rows.of(rows, overview_catalogue["collection"].pk)["series"] == 2

    def test_stamps_counts_distinct_stamps(self, overview_catalogue):
        rows = CollectionOverviewService().for_user(overview_catalogue["user"])

        assert Rows.of(rows, overview_catalogue["collection"].pk)["stamps"] == 2

    def test_a_quantity_does_not_inflate_the_count(self, overview_catalogue):
        """One of the two items holds two copies; the card still says two stamps."""
        rows = CollectionOverviewService().for_user(overview_catalogue["user"])

        assert Rows.of(rows, overview_catalogue["collection"].pk)["stamps"] == 2

    def test_total_counts_the_stamps_of_those_series(self, overview_catalogue):
        """Two stamps in each of the two series, one of them not owned."""
        rows = CollectionOverviewService().for_user(overview_catalogue["user"])

        assert Rows.of(rows, overview_catalogue["collection"].pk)["total"] == 4

    def test_an_empty_collection_is_all_zeroes(self, overview_catalogue, collections_table):
        empty = collections_table[2]

        rows = CollectionOverviewService().for_user(overview_catalogue["user"])

        assert Rows.of(rows, empty.pk) == {
            "id": empty.pk,
            "name": empty.name,
            "series": 0,
            "stamps": 0,
            "total": 0,
            "catalogue": None,
            "complete": 0,
            "open": 0,
            "paid": None,
            "covers": [],
        }

    def test_another_users_items_do_not_count(self, overview_catalogue, users_table):
        """What user 2 owns is counted for user 2 and for nobody else."""
        theirs = Collection.objects.create(user=users_table[1], name="Theirs")
        CollectionItem.objects.create(
            collection=theirs, stamp=overview_catalogue["other"]
        )

        their_rows = CollectionOverviewService().for_user(users_table[1])
        my_rows = CollectionOverviewService().for_user(overview_catalogue["user"])

        assert Rows.of(their_rows, theirs.pk)["stamps"] == 1
        assert Rows.of(my_rows, overview_catalogue["collection"].pk)["stamps"] == 2

    def test_a_collection_without_an_owner_is_not_listed(self, overview_catalogue):
        Collection.objects.create(name="Nobody", user=None)

        rows = CollectionOverviewService().for_user(overview_catalogue["user"])

        assert "Nobody" not in {row["name"] for row in rows}


class Catalogues:
    """Small collections built just to be sorted."""

    @staticmethod
    def collection(user, name: str, year: int, dated=None) -> Collection:
        """A collection holding one stamp of a series of that year."""
        row, _ = Year.objects.get_or_create(year=year)
        stamp = Stamp.objects.create(
            issue=Issue.objects.create(year=row, name=f"Series {year}", date=dated),
            name=f"S{year}",
            face_value="1",
        )
        collection = Collection.objects.create(user=user, name=name)
        CollectionItem.objects.create(collection=collection, stamp=stamp)
        return collection


class TestOrder:
    """The cards read from the oldest period to the newest (decided 2026-12-01).

    A collection covers a period and, for one country, periods do not overlap, so
    the natural order is the one of the stamps it holds — not the name.
    """

    def test_the_collection_with_the_oldest_stamp_comes_first(self, users_table):
        old = Catalogues.collection(users_table[0], "Zulu", 1850)
        recent = Catalogues.collection(users_table[0], "Alpha", 1975)

        names = [
            row["name"]
            for row in CollectionOverviewService().for_user(users_table[0])
        ]

        assert names == [old.name, recent.name]

    def test_the_order_uses_the_oldest_stamp_not_the_newest(self, users_table):
        """A collection that starts in 1850 and reaches 1975 is still an old one."""
        collection = Catalogues.collection(users_table[0], "Mixed", 1850)
        Catalogues.collection(users_table[0], "Recent", 1900)
        late_issue = Issue.objects.create(
            year=Year.objects.create(year=1975), name="Later series"
        )
        late = Stamp.objects.create(issue=late_issue, name="Late", face_value="1")
        CollectionItem.objects.create(collection=collection, stamp=late)

        names = [
            row["name"]
            for row in CollectionOverviewService().for_user(users_table[0])
        ]

        assert names == ["Mixed", "Recent"]

    def test_the_same_year_is_decided_by_the_date(self, users_table):
        june = Catalogues.collection(
            users_table[0], "June", 1888, dated=date(1888, 6, 1)
        )
        january = Catalogues.collection(
            users_table[0], "January", 1888, dated=date(1888, 1, 5)
        )

        names = [
            row["name"]
            for row in CollectionOverviewService().for_user(users_table[0])
        ]

        assert names == [january.name, june.name]

    def test_a_collection_with_nothing_in_it_goes_last(self, users_table):
        Catalogues.collection(users_table[0], "Zulu", 1850)
        empty = Collection.objects.create(user=users_table[0], name="Aaa empty")

        names = [
            row["name"]
            for row in CollectionOverviewService().for_user(users_table[0])
        ]

        assert names == ["Zulu", empty.name]


class TestPaid:
    """`paid` is what the copies cost, and nothing when no copy has a price."""

    def test_it_sums_the_prices_of_the_copies(self, overview_catalogue):
        items = CollectionItem.objects.filter(
            collection=overview_catalogue["collection"]
        )
        items.filter(stamp=overview_catalogue["owned"]).update(
            price_paid=Decimal("120.00")
        )
        items.filter(stamp=overview_catalogue["owned_without_code"]).update(
            price_paid=Decimal("30.50")
        )

        rows = CollectionOverviewService().for_user(overview_catalogue["user"])

        assert Rows.of(rows, overview_catalogue["collection"].pk)["paid"] == Decimal(
            "150.50"
        )

    def test_a_quantity_does_not_multiply_the_price(self, overview_catalogue):
        """`owned` holds two copies at 120.00: 240.00 is not what was paid."""
        CollectionItem.objects.filter(
            collection=overview_catalogue["collection"],
            stamp=overview_catalogue["owned"],
        ).update(price_paid=Decimal("120.00"))

        rows = CollectionOverviewService().for_user(overview_catalogue["user"])

        assert Rows.of(rows, overview_catalogue["collection"].pk)["paid"] == Decimal(
            "120.00"
        )

    def test_a_collection_without_prices_has_no_paid(self, overview_catalogue):
        """No price is not the same as having paid nothing."""
        rows = CollectionOverviewService().for_user(overview_catalogue["user"])

        assert Rows.of(rows, overview_catalogue["collection"].pk)["paid"] is None


class TestCatalogue:
    """The catalogue value of what the user owns, each stamp once."""

    def test_it_sums_the_value_of_the_owned_stamps(self, overview_catalogue):
        Stamp.objects.filter(pk=overview_catalogue["owned"].pk).update(
            market_value_mnh=Decimal("10.00")
        )
        Stamp.objects.filter(pk=overview_catalogue["owned_without_code"].pk).update(
            market_value_mnh=Decimal("20.50")
        )

        rows = CollectionOverviewService().for_user(overview_catalogue["user"])

        assert Rows.of(rows, overview_catalogue["collection"].pk)[
            "catalogue"
        ] == Decimal("30.50")

    def test_a_quantity_does_not_multiply_the_value(self, overview_catalogue):
        Stamp.objects.filter(pk=overview_catalogue["owned"].pk).update(
            market_value_mnh=Decimal("10.00")
        )

        rows = CollectionOverviewService().for_user(overview_catalogue["user"])

        assert Rows.of(rows, overview_catalogue["collection"].pk)[
            "catalogue"
        ] == Decimal("10.00")

    def test_no_values_is_none(self, overview_catalogue):
        rows = CollectionOverviewService().for_user(overview_catalogue["user"])

        assert Rows.of(rows, overview_catalogue["collection"].pk)["catalogue"] is None


class TestCompletion:
    """How many of the series are complete and how many still miss stamps."""

    def test_both_series_are_open_at_the_start(self, overview_catalogue):
        rows = CollectionOverviewService().for_user(overview_catalogue["user"])

        row = Rows.of(rows, overview_catalogue["collection"].pk)
        assert row["complete"] == 0
        assert row["open"] == 2

    def test_owning_every_stamp_makes_a_series_complete(self, overview_catalogue):
        CollectionItem.objects.create(
            collection=overview_catalogue["collection"],
            stamp=overview_catalogue["not_owned"],
        )

        rows = CollectionOverviewService().for_user(overview_catalogue["user"])

        row = Rows.of(rows, overview_catalogue["collection"].pk)
        assert row["complete"] == 1
        assert row["open"] == 1


class TestCovers:
    """Only stamps with a picture code, at most twelve, always the same."""

    def test_only_the_stamps_with_a_code_are_covers(self, overview_catalogue):
        rows = CollectionOverviewService().for_user(overview_catalogue["user"])

        covers = Rows.of(rows, overview_catalogue["collection"].pk)["covers"]

        assert covers == [
            {"year": overview_catalogue["year"], "code": "F-OWNED"}
        ]

    def test_a_stamp_without_a_code_contributes_nothing(self, overview_catalogue):
        rows = CollectionOverviewService().for_user(overview_catalogue["user"])

        covers = Rows.of(rows, overview_catalogue["collection"].pk)["covers"]

        assert len(covers) == 1

    def test_the_covers_are_stable(self, overview_catalogue):
        first = CollectionOverviewService().for_user(overview_catalogue["user"])
        second = CollectionOverviewService().for_user(overview_catalogue["user"])

        assert first == second

    @staticmethod
    def collection_with(user, series: int, stamps: int) -> Collection:
        """A new collection holding ``stamps`` stamps of each of ``series`` series.

        The series are created in order, so their ids say which is first; every
        stamp carries a picture code.
        """
        collection = Collection.objects.create(user=user, name=f"S{series}x{stamps}")
        year = Year.objects.create(year=1900 + series * 10 + stamps)
        for series_index in range(series):
            issue = Issue.objects.create(
                year=year, name=f"Serie {series_index}", date=None
            )
            for stamp_index in range(stamps):
                stamp = Stamp.objects.create(
                    issue=issue,
                    name=f"Stamp {series_index}-{stamp_index}",
                    face_value="1",
                    fesofi_code=f"F-{series_index}-{stamp_index}",
                )
                CollectionItem.objects.create(collection=collection, stamp=stamp)
        return collection

    def test_three_series_give_one_stamp_each(self, overview_catalogue, users_table):
        collection = self.collection_with(users_table[0], 4, 3)

        rows = CollectionOverviewService().for_user(users_table[0])

        covers = Rows.of(rows, collection.pk)["covers"]
        assert len(covers) == 3
        assert [cover["code"] for cover in covers] == ["F-0-0", "F-1-0", "F-2-0"]

    def test_two_series_repeat_the_first(self, overview_catalogue, users_table):
        collection = self.collection_with(users_table[0], 2, 3)

        rows = CollectionOverviewService().for_user(users_table[0])

        covers = Rows.of(rows, collection.pk)["covers"]
        assert [cover["code"] for cover in covers] == ["F-0-0", "F-1-0", "F-0-0"]

    def test_one_series_shows_up_to_three_of_its_stamps(
        self, overview_catalogue, users_table
    ):
        collection = self.collection_with(users_table[0], 1, 4)

        rows = CollectionOverviewService().for_user(users_table[0])

        covers = Rows.of(rows, collection.pk)["covers"]
        assert [cover["code"] for cover in covers] == ["F-0-0", "F-0-1", "F-0-2"]

    def test_one_series_of_one_stamp_shows_one(
        self, overview_catalogue, users_table
    ):
        collection = self.collection_with(users_table[0], 1, 1)

        rows = CollectionOverviewService().for_user(users_table[0])

        assert len(Rows.of(rows, collection.pk)["covers"]) == 1


class TestQueryCount:
    """The page costs six queries whatever the number of cards."""

    def test_the_overview_is_six_queries(self, overview_catalogue, django_assert_num_queries):
        with django_assert_num_queries(6):
            rows = CollectionOverviewService().for_user(overview_catalogue["user"])

        assert len(rows) == 2
