"""Tests for the years of a collection (2026-12-14).

The screen asks one question per year: how many of its series are still missing
from the collection. The fixture's year 1900 has five series and the collection
holds four of them, so the answer is one missing — the series nobody owns.
"""

from datetime import date

import pytest
from rest_framework import status

from _backend.settings import COLLECTIONS_URL_V1
from collections_api.services.collection_years_service import CollectionYearsService
from common.core.jwt_token import JwtToken
from common.test.api_client import api_client  # noqa: F401  (fixture)
from common.test.collection_issues_test_data import (  # noqa: F401  (fixture)
    collection_issues_catalogue,
)
from common.test.collections_api_test_data import collections_table
from common.test.users_api_test_data import users_table
from issues_api.models import Issue
from stamps_api.models import Stamp
from users_api.models import UserCollection
from years_api.models import Year


pytestmark = pytest.mark.django_db


class Api:
    """The URL and the headers these tests need."""

    @staticmethod
    def years(collection_id: int) -> str:
        """The years of a collection."""
        return f"/{COLLECTIONS_URL_V1}{collection_id}/years/"

    @staticmethod
    def headers(user: UserCollection) -> dict:
        """A real Authorization header for `user`."""
        token = JwtToken().create(user)["token"]
        return {"HTTP_AUTHORIZATION": f"JWT {token}"}


@pytest.fixture
def owner(users_table) -> dict:
    """Headers for the user who owns the fixture's collection."""
    return Api.headers(users_table[0])


class TestTheYears:
    """One row per year the collection touches, oldest first."""

    def test_a_year_says_its_series_and_the_ones_held(
        self, collection_issues_catalogue
    ):
        rows = CollectionYearsService().for_collection(
            collection_issues_catalogue["collection"]
        )

        assert rows == [{"year": 1900, "series": 5, "owned": 4}]

    def test_a_year_with_nothing_in_the_collection_is_not_listed(
        self, collection_issues_catalogue
    ):
        other = Year.objects.create(year=1890)
        issue = Issue.objects.create(year=other, name="Otra", date=date(1890, 1, 1))
        Stamp.objects.create(
            issue=issue, name="Otro", face_value="1", fesofi_code="F-OTHER"
        )

        rows = CollectionYearsService().for_collection(
            collection_issues_catalogue["collection"]
        )

        assert [row["year"] for row in rows] == [1900]

    def test_an_empty_collection_has_no_years(self, collections_table):
        rows = CollectionYearsService().for_collection(collections_table[2])

        assert rows == []

    def test_the_years_are_one_query(
        self, collection_issues_catalogue, django_assert_num_queries
    ):
        with django_assert_num_queries(1):
            CollectionYearsService().for_collection(
                collection_issues_catalogue["collection"]
            )


class TestTheEndpoint:
    """The contract the series screen reads."""

    def test_the_years_answer_the_series_and_the_ones_held(
        self, api_client, collection_issues_catalogue, owner
    ):
        response = api_client.get(
            Api.years(collection_issues_catalogue["collection"].pk), **owner
        )

        assert response.status_code == status.HTTP_200_OK
        assert response.json()["data"]["years"] == [
            {"year": 1900, "series": 5, "owned": 4}
        ]

    def test_a_foreign_collection_is_404(self, api_client, collections_table, owner):
        response = api_client.get(
            Api.years(collections_table[1].pk), **owner
        )

        assert response.status_code == status.HTTP_404_NOT_FOUND

    def test_without_a_token_it_is_403(self, api_client, collection_issues_catalogue):
        response = api_client.get(
            Api.years(collection_issues_catalogue["collection"].pk)
        )

        assert response.status_code == status.HTTP_403_FORBIDDEN
