"""Tests for the parameterised routes (plan step B3)."""

from unittest.mock import AsyncMock, MagicMock

import flet as ft
import pytest

from core.routing import RouteResolver
from pages.collection.collection_issue_page import CollectionIssuePage
from pages.collection.collection_series_page import CollectionSeriesPage
from pages.collection.collection_valuation_page import CollectionValuationPage


class TestRouteResolver:
    """The exact table keeps its routes; this class adds the ones with ids."""

    @pytest.fixture
    def page(self) -> MagicMock:
        page = MagicMock(spec=ft.Page)
        page.route = "/collections/7"
        page.overlay = []
        page.run_task = MagicMock()
        page.update = MagicMock()
        page.push_route = AsyncMock()
        return page

    def test_the_series_route_builds_the_page(self, page):
        view = RouteResolver.view("/collections/7", page)

        assert isinstance(view, CollectionSeriesPage)
        assert view._collection_id == 7

    def test_the_exact_route_is_left_to_the_table(self, page):
        assert RouteResolver.view("/collections", page) is None

    def test_a_non_numeric_id_is_not_a_route(self, page):
        assert RouteResolver.view("/collections/abc", page) is None

    def test_the_series_detail_builds_the_page(self, page):
        view = RouteResolver.view("/collections/7/issues/3", page)

        assert isinstance(view, CollectionIssuePage)
        assert view._collection_id == 7
        assert view._issue_id == 3

    def test_the_valuation_series_route_builds_the_page(self, page):
        view = RouteResolver.view("/collections/7/valuation/series", page)

        assert isinstance(view, CollectionValuationPage)
        assert view._collection_id == 7
        assert view._mode == "series"

    def test_the_valuation_stamps_route_builds_the_page(self, page):
        view = RouteResolver.view("/collections/7/valuation/stamps", page)

        assert isinstance(view, CollectionValuationPage)
        assert view._mode == "stamps"

    def test_the_valuation_root_opens_series(self, page):
        view = RouteResolver.view("/collections/7/valuation", page)

        assert isinstance(view, CollectionValuationPage)
        assert view._mode == "series"

    def test_the_valuation_ids_are_read_without_a_view(self):
        assert RouteResolver.valuation_ids(
            "/collections/7/valuation/stamps"
        ) == (7, "stamps")
        assert RouteResolver.valuation_root_id(
            "/collections/7/valuation"
        ) == 7

    def test_an_unknown_route_is_not_resolved(self, page):
        assert RouteResolver.view("/somewhere", page) is None

    def test_the_detail_ids_are_read_without_building_a_view(self):
        assert RouteResolver.detail_ids("/collections/7/issues/3") == (7, 3)

    def test_a_list_route_has_no_detail_ids(self):
        assert RouteResolver.detail_ids("/collections/7") is None

    def test_an_unknown_route_has_no_detail_ids(self):
        assert RouteResolver.detail_ids("/somewhere") is None
