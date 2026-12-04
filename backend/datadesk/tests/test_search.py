"""Unit tests for `IssueSearch`, the way DataDesk finds a series (2026-12-04).

The accent behaviour is PostgreSQL's `unaccent`; the suite runs on SQLite, so what
is pinned here is the branch that chooses it and the resolution used by research.
"""

from datetime import date
from types import SimpleNamespace
from unittest.mock import patch

import pytest

from datadesk.search import IssueSearch
from issues_api.models import Issue
from stamps_api.models import Stamp
from years_api.models import Year


class TestTheLookup:
    def test_postgres_ignores_accents(self) -> None:
        with patch(
            "datadesk.search.connection",
            SimpleNamespace(vendor="postgresql"),
        ):
            assert IssueSearch.suffix() == "__unaccent__icontains"

    def test_other_databases_take_the_plain_lookup(self) -> None:
        with patch(
            "datadesk.search.connection", SimpleNamespace(vendor="sqlite")
        ):
            assert IssueSearch.suffix() == "__icontains"


@pytest.fixture
def series(db) -> dict:
    """A series with a stamp whose name is not the series' own."""
    year = Year.objects.create(year=1999)
    issue = Issue.objects.create(year=year, date=date(1999, 1, 1), name="Castillos")
    Stamp.objects.create(issue=issue, name="Alcázar", face_value="1")
    return {"issue": issue}


@pytest.mark.django_db
class TestSeriesFor:
    def test_a_stamp_name_resolves_to_its_series(self, series) -> None:
        found = IssueSearch.series_for("Alcázar")

        assert found is not None
        assert found.pk == series["issue"].pk

    def test_a_series_name_is_left_alone(self, series) -> None:
        Stamp.objects.create(
            issue=series["issue"], name="Castillos", face_value="1"
        )

        assert IssueSearch.series_for("Castillos") is None

    def test_two_series_with_the_same_stamp_are_not_a_match(self, series) -> None:
        other = Issue.objects.create(
            year=series["issue"].year, date=date(1999, 2, 2), name="Otro"
        )
        Stamp.objects.create(issue=other, name="Alcázar", face_value="1")

        assert IssueSearch.series_for("Alcázar") is None

    def test_an_empty_name_resolves_to_nothing(self, series) -> None:
        assert IssueSearch.series_for("  ") is None
