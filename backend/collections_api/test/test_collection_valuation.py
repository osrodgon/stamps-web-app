"""Tests for the collection valuation summary (plan V1).

The figures are the service's job, so most tests call it directly: what is pinned is
the condition map, the quantity, the copies that cannot be valued, the complete
copies by the series' minimum, and the nulls that must not become zero. The endpoint
tests cover the contract the band will read.
"""

from decimal import Decimal

import pytest
from rest_framework import status

from _backend.settings import COLLECTIONS_URL_V1
from collection_items_api.models import CollectionItem
from collections_api.models import Collection
from collections_api.services.collection_valuation_service import (
    CollectionValuationService,
)
from common.core.jwt_token import JwtToken
from common.test.api_client import api_client  # noqa: F401  (fixture)
from common.test.collections_api_test_data import collections_table
from common.test.users_api_test_data import users_table
from condition_types_api.models import ConditionType
from issues_api.models import Issue
from stamps_api.models import Stamp
from years_api.models import Year

pytestmark = pytest.mark.django_db


class Api:
    """The endpoint and a real token for these tests."""

    @staticmethod
    def url(collection_id: int) -> str:
        return f"/{COLLECTIONS_URL_V1}{collection_id}/valuation/"

    @staticmethod
    def series_url(collection_id: int) -> str:
        return f"{Api.url(collection_id)}series/"

    @staticmethod
    def stamps_url(collection_id: int) -> str:
        return f"{Api.url(collection_id)}stamps/"

    @staticmethod
    def headers(user) -> dict:
        return {"HTTP_AUTHORIZATION": f"JWT {JwtToken().create(user)['token']}"}


@pytest.fixture
def valuation(db, collections_table, users_table) -> dict:
    """Two complete series, one of them with an unpriced copy, and an unmapped state.

    - The first series has a stamp held twice (2 × 10) and another once (20): 40.
    - The second has a used copy at 2 and another used copy without a used price.
    - The third has a copy whose state is `Mint`, which the map does not know.
    """
    new, _ = ConditionType.objects.get_or_create(
        name="Nuevo", defaults={"name_en": "New"}
    )
    used, _ = ConditionType.objects.get_or_create(
        name="Usado", defaults={"name_en": "Used"}
    )
    mint, _ = ConditionType.objects.get_or_create(
        name="Mint", defaults={"name_en": "Mint"}
    )

    year = Year.objects.create(year=1987)
    first = Issue.objects.create(year=year, name="First")
    second = Issue.objects.create(year=year, name="Second")
    third = Issue.objects.create(year=year, name="Third")

    a1 = Stamp.objects.create(
        issue=first, name="A1", face_value="1", market_value_mnh="10.00",
        market_value_used="4.00",
    )
    a2 = Stamp.objects.create(
        issue=first, name="A2", face_value="1", market_value_mnh="20.00",
        market_value_used="8.00",
    )
    b1 = Stamp.objects.create(
        issue=second, name="B1", face_value="1", market_value_mnh="5.00",
        market_value_used="2.00",
    )
    b2 = Stamp.objects.create(
        issue=second, name="B2", face_value="1", market_value_mnh="6.00",
        market_value_used=None,
    )
    c1 = Stamp.objects.create(
        issue=third, name="C1", face_value="1", market_value_mnh="4.00",
        market_value_used="1.00",
    )

    collection = collections_table[0]
    CollectionItem.objects.create(
        collection=collection, stamp=a1, condition_type=new, quantity=2,
        price_paid="7.50",
    )
    CollectionItem.objects.create(
        collection=collection, stamp=a2, condition_type=new, price_paid="3.00"
    )
    CollectionItem.objects.create(
        collection=collection, stamp=b1, condition_type=used, price_paid="1.00"
    )
    CollectionItem.objects.create(
        collection=collection, stamp=b2, condition_type=used
    )
    CollectionItem.objects.create(
        collection=collection, stamp=c1, condition_type=mint, price_paid="0.50"
    )

    return {
        "collection": collection,
        "user": users_table[0],
        "new": new,
        "used": used,
        "mint": mint,
        "a1": a1,
        "b2": b2,
    }


class TestTheSummary:
    def test_it_values_every_copy_by_its_condition_and_quantity(self, valuation):
        summary = CollectionValuationService().summary(valuation["collection"])

        assert summary["value"] == Decimal("42.000")
        assert summary["paid"] == Decimal("12.000")
        assert summary["difference"] == Decimal("30.000")
        assert summary["by_condition"]["new"] == {
            "copies": 3,
            "value": Decimal("40.000"),
        }
        assert summary["by_condition"]["used"] == {
            "copies": 1,
            "value": Decimal("2.000"),
        }

    def test_a_used_copy_is_not_valued_as_new(self, valuation):
        summary = CollectionValuationService().summary(valuation["collection"])

        # The used copy of the second series is 2, not its MNH 5.
        assert summary["by_condition"]["used"]["value"] == Decimal("2.000")

    def test_a_quantity_multiplies_the_value(self, valuation):
        summary = CollectionValuationService().summary(valuation["collection"])

        # A1 is held twice: 2 × 10, and A2 once: 20.
        assert summary["by_condition"]["new"]["value"] == Decimal("40.000")

    def test_the_copies_without_a_price_or_state_are_counted(self, valuation):
        summary = CollectionValuationService().summary(valuation["collection"])

        assert summary["physical_copies"] == 6
        assert summary["valued"] == 4
        assert summary["unvalued"] == 2
        assert summary["without_price"] == 1
        assert summary["without_condition"] == 1

    def test_the_series_complete_copies_are_the_minimum(self, valuation):
        summary = CollectionValuationService().summary(valuation["collection"])

        # First: 2,1 → one complete; second: 1,1 → one; third: 1 → one.
        assert summary["complete_copies"] == 3
        assert summary["loose_copies"] == 1
        assert summary["series"] == 3
        assert summary["stamps"] == 5

    def test_a_series_with_a_missing_stamp_has_no_complete_copy(
        self, valuation, collections_table, users_table
    ):
        year = Year.objects.create(year=1900)
        issue = Issue.objects.create(year=year, name="Partial")
        stamp_a = Stamp.objects.create(
            issue=issue, name="P1", face_value="1", market_value_mnh="1.00"
        )
        Stamp.objects.create(
            issue=issue, name="P2", face_value="1", market_value_mnh="1.00"
        )
        partial = Collection.objects.create(
            user=users_table[0], name="Partial collection"
        )
        CollectionItem.objects.create(
            collection=partial, stamp=stamp_a, condition_type=valuation["new"]
        )

        summary = CollectionValuationService().summary(partial)

        assert summary["complete_copies"] == 0
        assert summary["loose_copies"] == 1
        assert summary["physical_copies"] == 1

    def test_a_missing_quantity_reads_as_one(self, valuation):
        item = CollectionItem.objects.get(
            collection=valuation["collection"], stamp=valuation["a1"]
        )
        item.quantity = None
        item.save(update_fields=["quantity"])

        summary = CollectionValuationService().summary(valuation["collection"])

        # A1 now holds one copy at 10, so the new value is 30 and the physical 5.
        assert summary["physical_copies"] == 5
        assert summary["by_condition"]["new"]["value"] == Decimal("30.000")

    def test_no_value_and_no_paid_are_none_not_zero(self, collections_table):
        empty = collections_table[2]

        summary = CollectionValuationService().summary(empty)

        assert summary["value"] is None
        assert summary["paid"] is None
        assert summary["difference"] is None
        assert summary["physical_copies"] == 0
        assert summary["by_condition"]["new"] == {"copies": 0, "value": None}
        assert summary["by_condition"]["used"] == {"copies": 0, "value": None}

    def test_a_collection_with_no_prices_has_no_value(self, valuation):
        CollectionItem.objects.filter(collection=valuation["collection"]).update(
            price_paid=None
        )
        valuation["a1"].market_value_mnh = None
        valuation["a1"].save(update_fields=["market_value_mnh"])

        summary = CollectionValuationService().summary(valuation["collection"])

        assert summary["value"] == Decimal("22.000")
        assert summary["paid"] is None
        assert summary["difference"] is None


class TestTheConditionMap:
    def test_a_condition_named_new_maps_to_mnh(self, valuation):
        summary = CollectionValuationService().summary(valuation["collection"])

        assert summary["by_condition"]["new"]["copies"] == 3

    def test_a_condition_named_used_maps_to_used(self, valuation):
        summary = CollectionValuationService().summary(valuation["collection"])

        assert summary["by_condition"]["used"]["copies"] == 1

    def test_an_unmapped_condition_is_counted_not_valued(self, valuation):
        summary = CollectionValuationService().summary(valuation["collection"])

        assert summary["without_condition"] == 1
        assert summary["by_condition"]["new"]["copies"] == 3
        assert summary["by_condition"]["used"]["copies"] == 1

    def test_the_english_label_maps_too(self, collections_table, users_table):
        condition, _ = ConditionType.objects.get_or_create(
            name="Renamed", defaults={"name_en": "New"}
        )
        year = Year.objects.create(year=1901)
        stamp = Stamp.objects.create(
            issue=Issue.objects.create(year=year, name="English"),
            name="E1",
            face_value="1",
            market_value_mnh="3.00",
        )
        collection = Collection.objects.create(user=users_table[0], name="English")
        CollectionItem.objects.create(
            collection=collection, stamp=stamp, condition_type=condition
        )

        summary = CollectionValuationService().summary(collection)

        assert summary["value"] == Decimal("3.000")
        assert summary["by_condition"]["new"]["copies"] == 1


class TestTheEndpoint:
    def test_it_answers_the_summary(
        self, api_client, valuation, users_table
    ):
        response = api_client.get(
            Api.url(valuation["collection"].pk),
            **Api.headers(users_table[0]),
        )

        assert response.status_code == status.HTTP_200_OK
        data = response.json()["data"]
        assert data["value"] == "42.000"
        assert data["paid"] == "12.000"
        assert data["difference"] == "30.000"
        assert data["physical_copies"] == 6
        assert data["complete_copies"] == 3
        assert data["loose_copies"] == 1
        assert data["by_condition"]["new"]["value"] == "40.000"
        assert data["by_condition"]["used"]["value"] == "2.000"

    def test_a_foreign_collection_is_404(
        self, api_client, collections_table, users_table
    ):
        response = api_client.get(
            Api.url(collections_table[1].pk),
            **Api.headers(users_table[0]),
        )

        assert response.status_code == status.HTTP_404_NOT_FOUND

    def test_without_a_token_is_403(self, api_client, valuation):
        response = api_client.get(Api.url(valuation["collection"].pk))

        assert response.status_code == status.HTTP_403_FORBIDDEN

    def test_the_cost_is_three_queries(self, valuation, django_assert_num_queries):
        with django_assert_num_queries(3):
            CollectionValuationService().summary(valuation["collection"])


class TestTheSeriesPage:
    """One row per series, ordered by value, with complete and loose copies."""

    def test_the_rows_carry_the_complete_and_loose_copies(self, valuation):
        page = CollectionValuationService().series_page(valuation["collection"])

        first = page["series"][0]
        assert first["name"] == "First"
        assert first["stamps"] == 2
        assert first["owned_stamps"] == 2
        assert first["complete_copies"] == 1
        assert first["physical_copies"] == 3
        assert first["loose_copies"] == 1
        assert first["value"] == Decimal("40.000")
        assert first["paid"] == Decimal("10.500")
        assert first["difference"] == Decimal("29.500")
        assert first["valued"] == 3
        assert first["unvalued"] == 0

    def test_the_rows_are_ordered_by_value_and_nulls_go_last(self, valuation):
        page = CollectionValuationService().series_page(valuation["collection"])

        assert [row["name"] for row in page["series"]] == [
            "First",
            "Second",
            "Third",
        ]
        assert page["series"][2]["value"] is None
        assert page["series"][2]["difference"] is None

    def test_a_series_with_an_unpriced_copy_keeps_its_value_and_counts_it(
        self, valuation
    ):
        second = CollectionValuationService().series_page(
            valuation["collection"]
        )["series"][1]

        assert second["value"] == Decimal("2.000")
        assert second["valued"] == 1
        assert second["unvalued"] == 1

    def test_a_page_slices_and_says_how_much_is_left(self, valuation):
        first = CollectionValuationService().series_page(
            valuation["collection"], page=1, page_size=2
        )
        second = CollectionValuationService().series_page(
            valuation["collection"], page=2, page_size=2
        )

        assert [row["name"] for row in first["series"]] == ["First", "Second"]
        assert first["pagination"]["total"] == 3
        assert first["pagination"]["has_more"] is True
        assert [row["name"] for row in second["series"]] == ["Third"]
        assert second["pagination"]["has_more"] is False

    def test_a_page_size_of_zero_returns_all(self, valuation):
        page = CollectionValuationService().series_page(
            valuation["collection"], page=1, page_size=0
        )

        assert len(page["series"]) == 3
        assert page["pagination"]["has_more"] is False

    def test_a_series_with_a_missing_stamp_has_no_complete_copies(
        self, valuation, users_table
    ):
        year = Year.objects.create(year=1910)
        issue = Issue.objects.create(year=year, name="Partial")
        one = Stamp.objects.create(
            issue=issue, name="P1", face_value="1", market_value_mnh="1.00"
        )
        Stamp.objects.create(
            issue=issue, name="P2", face_value="1", market_value_mnh="1.00"
        )
        partial = Collection.objects.create(user=users_table[0], name="Partial")
        CollectionItem.objects.create(
            collection=partial, stamp=one, condition_type=valuation["new"]
        )

        row = CollectionValuationService().series_page(partial)["series"][0]

        assert row["complete_copies"] == 0
        assert row["physical_copies"] == 1
        assert row["loose_copies"] == 1
        assert row["value"] == Decimal("1.000")

    def test_an_empty_collection_answers_an_empty_page(self, collections_table):
        page = CollectionValuationService().series_page(collections_table[2])

        assert page["series"] == []
        assert page["pagination"]["total"] == 0
        assert page["pagination"]["has_more"] is False

    def test_the_cost_is_three_queries(self, valuation, django_assert_num_queries):
        with django_assert_num_queries(3):
            CollectionValuationService().series_page(valuation["collection"])


class TestTheSeriesEndpoint:
    def test_it_answers_a_page_of_series(
        self, api_client, valuation, users_table
    ):
        response = api_client.get(
            Api.series_url(valuation["collection"].pk) + "?page=1&pageSize=2",
            **Api.headers(users_table[0]),
        )

        assert response.status_code == status.HTTP_200_OK
        data = response.json()["data"]
        assert [row["name"] for row in data["series"]] == ["First", "Second"]
        assert data["series"][0]["value"] == "40.000"
        assert data["series"][0]["complete_copies"] == 1
        assert data["pagination"]["page"] == 1
        assert data["pagination"]["page_size"] == 2
        assert data["pagination"]["total"] == 3
        assert data["pagination"]["has_more"] is True

    def test_the_default_page_size_is_ten(
        self, api_client, valuation, users_table
    ):
        response = api_client.get(
            Api.series_url(valuation["collection"].pk),
            **Api.headers(users_table[0]),
        )

        assert response.json()["data"]["pagination"]["page_size"] == 10

    def test_a_foreign_collection_is_404(
        self, api_client, collections_table, users_table
    ):
        response = api_client.get(
            Api.series_url(collections_table[1].pk),
            **Api.headers(users_table[0]),
        )

        assert response.status_code == status.HTTP_404_NOT_FOUND

    def test_without_a_token_is_403(self, api_client, valuation):
        response = api_client.get(Api.series_url(valuation["collection"].pk))

        assert response.status_code == status.HTTP_403_FORBIDDEN


class TestTheStampsPage:
    """One row per copy, with its condition, quantity and price."""

    def test_the_rows_carry_the_unit_and_total_value(self, valuation):
        page = CollectionValuationService().stamps_page(valuation["collection"])

        first = page["stamps"][0]
        assert first["name"] == "A1"
        assert first["quantity"] == 2
        assert first["unit_value"] == Decimal("10.000")
        assert first["value"] == Decimal("20.000")
        assert first["kind"] == "new"
        assert first["condition_type"] == {
            "id": valuation["new"].pk,
            "name": "Nuevo",
            "name_en": "New",
        }

    def test_an_unpriced_copy_keeps_its_condition_but_no_value(self, valuation):
        page = CollectionValuationService().stamps_page(valuation["collection"])
        row = next(row for row in page["stamps"] if row["name"] == "B2")

        assert row["kind"] == "used"
        assert row["condition_type"]["name"] == "Usado"
        assert row["unit_value"] is None
        assert row["value"] is None

    def test_an_unmapped_condition_has_no_kind(self, valuation):
        page = CollectionValuationService().stamps_page(valuation["collection"])
        row = next(row for row in page["stamps"] if row["name"] == "C1")

        assert row["kind"] is None
        assert row["condition_type"]["name"] == "Mint"
        assert row["value"] is None

    def test_the_rows_are_ordered_by_value_and_nulls_go_last(self, valuation):
        page = CollectionValuationService().stamps_page(valuation["collection"])

        assert [row["name"] for row in page["stamps"]] == [
            "A1",
            "A2",
            "B1",
            "B2",
            "C1",
        ]

    def test_the_values_add_up_to_the_summary(self, valuation):
        summary = CollectionValuationService().summary(valuation["collection"])
        page = CollectionValuationService().stamps_page(valuation["collection"])
        total = sum(
            row["value"] for row in page["stamps"] if row["value"] is not None
        )

        assert total == summary["value"]

    def test_a_page_slices_and_says_how_much_is_left(self, valuation):
        first = CollectionValuationService().stamps_page(
            valuation["collection"], page=1, page_size=2
        )
        second = CollectionValuationService().stamps_page(
            valuation["collection"], page=2, page_size=2
        )

        assert [row["name"] for row in first["stamps"]] == ["A1", "A2"]
        assert first["pagination"]["total"] == 5
        assert first["pagination"]["has_more"] is True
        assert [row["name"] for row in second["stamps"]] == ["B1", "B2"]
        assert second["pagination"]["has_more"] is True

    def test_a_page_size_of_zero_returns_all(self, valuation):
        page = CollectionValuationService().stamps_page(
            valuation["collection"], page=1, page_size=0
        )

        assert len(page["stamps"]) == 5
        assert page["pagination"]["has_more"] is False

    def test_an_empty_collection_answers_an_empty_page(self, collections_table):
        page = CollectionValuationService().stamps_page(collections_table[2])

        assert page["stamps"] == []
        assert page["pagination"]["total"] == 0

    def test_the_cost_is_two_queries(self, valuation, django_assert_num_queries):
        with django_assert_num_queries(2):
            CollectionValuationService().stamps_page(valuation["collection"])


class TestTheStampsEndpoint:
    def test_it_answers_a_page_of_stamps(
        self, api_client, valuation, users_table
    ):
        response = api_client.get(
            Api.stamps_url(valuation["collection"].pk) + "?page=1&pageSize=2",
            **Api.headers(users_table[0]),
        )

        assert response.status_code == status.HTTP_200_OK
        data = response.json()["data"]
        assert [row["name"] for row in data["stamps"]] == ["A1", "A2"]
        assert data["stamps"][0]["unit_value"] == "10.000"
        assert data["stamps"][0]["value"] == "20.000"
        assert data["pagination"]["page_size"] == 2
        assert data["pagination"]["total"] == 5
        assert data["pagination"]["has_more"] is True

    def test_the_default_page_size_is_twenty_five(
        self, api_client, valuation, users_table
    ):
        response = api_client.get(
            Api.stamps_url(valuation["collection"].pk),
            **Api.headers(users_table[0]),
        )

        assert response.json()["data"]["pagination"]["page_size"] == 25

    def test_a_foreign_collection_is_404(
        self, api_client, collections_table, users_table
    ):
        response = api_client.get(
            Api.stamps_url(collections_table[1].pk),
            **Api.headers(users_table[0]),
        )

        assert response.status_code == status.HTTP_404_NOT_FOUND

    def test_without_a_token_is_403(self, api_client, valuation):
        response = api_client.get(Api.stamps_url(valuation["collection"].pk))

        assert response.status_code == status.HTTP_403_FORBIDDEN
