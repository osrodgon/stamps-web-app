"""The two valuation screens (plan V7–V8)."""

from unittest.mock import AsyncMock, MagicMock

import flet as ft
import pytest

from components.collection.collection_summary_band import CollectionSummaryBand
from components.collection.valuation_table import ValuationTable
from components.constants import PAGE_SCROLL_GUTTER
from components.table.table_pagination import TablePagination
from core.collection_state import CollectionListState
from pages.collection.collection_valuation_page import CollectionValuationPage

SUMMARY = {
    "value": "1830.00",
    "paid": "1245.50",
    "difference": "584.50",
    "valued": 80,
    "physical_copies": 93,
    "series": 12,
    "complete_copies": 5,
    "loose_copies": 44,
    "unvalued": 12,
    "without_condition": 3,
    "without_price": 9,
    "by_condition": {
        "new": {"copies": 52, "value": "1350.00"},
        "used": {"copies": 20, "value": "480.00"},
    },
}


class PageTest:
    @pytest.fixture
    def page(self) -> MagicMock:
        page = MagicMock(spec=ft.Page)
        page.route = "/collections/7/valuation/series"
        page.query = {}
        page.overlay = []
        page.run_task = MagicMock()
        page.update = MagicMock()
        page.push_route = AsyncMock()
        return page

    @pytest.fixture
    def view(self, page) -> CollectionValuationPage:
        return CollectionValuationPage(
            page,
            7,
            "series",
            collection_service=MagicMock(),
            valuation_service=MagicMock(),
        )

    @staticmethod
    def response(data: dict) -> MagicMock:
        response = MagicMock()
        response.status_code = 200
        response.json.return_value = {"data": data}
        return response

    async def load(self, view) -> None:
        view._collection_service.get_collections = AsyncMock(
            return_value=self.response(
                [
                    {
                        "id": 7,
                        "name": "Isabel II",
                        "series": 12,
                        "stamps": 84,
                        "total": 210,
                        "complete": 5,
                        "open": 7,
                    }
                ]
            )
        )
        view._valuation_service.summary = AsyncMock(
            return_value=self.response(dict(SUMMARY))
        )
        view._valuation_service.series_page = AsyncMock(
            return_value=self.response(
                {
                    "series": [
                        {
                            "id": 1,
                            "name": "Isabel II",
                            "complete_copies": 2,
                            "physical_copies": 8,
                            "loose_copies": 0,
                            "value": "1.60",
                            "paid": "0.25",
                            "difference": "1.35",
                        }
                    ],
                    "pagination": {"page": 1, "page_size": 10, "total": 12},
                }
            )
        )
        view._valuation_service.stamps_page = AsyncMock(
            return_value=self.response(
                {
                    "stamps": [
                        {
                            "stamp": 3,
                            "name": "50 ptas",
                            "issue_name": "Isabel II",
                            "condition_type": {"name": "Nuevo", "name_en": "New"},
                            "quantity": 2,
                            "value": "0.40",
                        }
                    ],
                    "pagination": {"page": 1, "page_size": 25, "total": 84},
                }
            )
        )
        await view.load()


class TestTheShell(PageTest):
    @pytest.mark.asyncio
    async def test_it_loads_the_band_tabs_and_series(self, view) -> None:
        await self.load(view)

        assert isinstance(view._band.content, CollectionSummaryBand)
        assert len(view._tabs.controls) == 2
        assert view._tabs.controls[0].border.bottom.width == 2
        assert view._tabs.controls[0].border.bottom.color == "#5898d4"
        assert view._valuation_service.series_page.await_count == 1

    @pytest.mark.asyncio
    async def test_the_series_table_has_its_pager(self, view) -> None:
        await self.load(view)

        pagers = [
            control
            for control in view._card.content.controls
            if isinstance(control, TablePagination)
        ]
        assert len(pagers) == 1
        assert pagers[0]._total == 12

class TestOpeningASeries(PageTest):
    def test_the_series_name_links_to_its_detail_with_a_way_back(self, view) -> None:
        route = view._issue_route(12)
        token = route.split("back=", 1)[1]

        assert route.startswith("/collections/7/issues/12?")
        assert CollectionListState.decode_route(token).startswith(
            "/collections/7/valuation/series?"
        )

    def test_opening_a_series_pushes_the_route(self, view) -> None:
        view.main_page.run_task.reset_mock()

        view._open_issue(12)

        view.main_page.run_task.assert_called_once()
        assert view.main_page.run_task.call_args.args[1].startswith(
            "/collections/7/issues/12?"
        )


class TestTheScroll(PageTest):
    def test_the_page_does_not_scroll(self, view) -> None:
        assert view._content.scroll is None

    @pytest.mark.asyncio
    async def test_only_the_table_scrolls(self, view) -> None:
        await self.load(view)

        assert isinstance(view._table_view, ft.ListView)
        assert view._table_view.expand is True
        assert view._table_view.padding.right == PAGE_SCROLL_GUTTER
        assert view._table_view in view._card.content.controls
        assert view._table_view.controls


class TestTheTwoScreens(PageTest):
    @pytest.mark.asyncio
    async def test_switching_to_stamps_keeps_the_page(self, view) -> None:
        await self.load(view)
        view._tabs.controls[1].on_click(None)
        view.main_page.run_task.reset_mock()

        route = "/collections/7/valuation/stamps"
        assert view.takes_route(route) is True
        await view.open_route(route)

        assert view._mode == "stamps"
        assert view._valuation_service.stamps_page.await_count == 1
        assert view._valuation_service.series_page.await_count == 1
        assert any(
            isinstance(control, TablePagination)
            for control in view._card.content.controls
        )

    @pytest.mark.asyncio
    async def test_the_series_takes_the_space_in_the_stamp_table(self, view) -> None:
        await self.load(view)
        await view.open_route("/collections/7/valuation/stamps")

        table = view._table_view.controls[0]
        assert isinstance(table, ValuationTable)

        assert [column.width for column in table._columns] == [
            None,
            None,
            95,
            75,
            95,
        ]
        assert [column.flex for column in table._columns] == [
            2,
            3,
            None,
            None,
            None,
        ]

    @pytest.mark.asyncio
    async def test_a_page_change_asks_for_the_series_page(self, view) -> None:
        await self.load(view)
        view._valuation_service.series_page.reset_mock()

        await view._on_series_page(2)

        view._valuation_service.series_page.assert_awaited_once_with(
            7, page=2, page_size=10
        )

    @pytest.mark.asyncio
    async def test_a_size_change_starts_at_page_one(self, view) -> None:
        await self.load(view)
        view._pages["series"] = 3
        view._valuation_service.series_page.reset_mock()

        await view._on_series_size(50)

        assert view._pages["series"] == 1
        view._valuation_service.series_page.assert_awaited_once_with(
            7, page=1, page_size=50
        )

    @pytest.mark.asyncio
    async def test_the_back_link_carries_the_collection_state(self, view) -> None:
        view._list_state = CollectionListState(
            name="Isabel",
            year="1975-1980",
            sort="name",
            completion="open",
            page=2,
            size=30,
        )
        view.main_page.push_route.reset_mock()

        await view._back_collection()

        view.main_page.push_route.assert_awaited_once()
        route = view.main_page.push_route.call_args.args[0]
        assert route.startswith("/collections/7?")
        assert "name=Isabel" in route
        assert "page=2" in route
        assert "size=30" in route

    def test_escape_from_stamps_goes_to_series(self, view) -> None:
        view._mode = "stamps"
        view.main_page.run_task.reset_mock()

        view._on_key(MagicMock(key="Escape"))

        view.main_page.run_task.assert_called_once()
        route = view.main_page.run_task.call_args.args[1]
        assert route.startswith("/collections/7/valuation/series")


class TestLoading(PageTest):
    """A page change does not jump: no bar over a table that is already there."""

    async def test_the_bar_shows_only_on_a_blank_screen(self, view) -> None:
        """The first load may show the bar: there is nothing to move."""
        seen = {}

        async def answer(*args, **kwargs):
            seen["bar"] = view._loading.visible
            seen["opacity"] = view._table_view.opacity
            return PageTest.response(
                {
                    "series": [],
                    "pagination": {"page": 1, "page_size": 15, "total": 0},
                }
            )

        view._valuation_service.series_page = answer

        await view._load_mode("series")

        assert seen["bar"] is True
        assert seen["opacity"] == 1.0
        assert view._loading.visible is False

    async def test_a_page_change_fades_the_table_without_the_bar(self, view) -> None:
        await self.load(view)
        seen = {}

        async def answer(*args, **kwargs):
            seen["bar"] = view._loading.visible
            seen["opacity"] = view._table_view.opacity
            return PageTest.response(
                {
                    "series": [],
                    "pagination": {"page": 2, "page_size": 10, "total": 12},
                }
            )

        view._valuation_service.series_page = answer

        await view._on_series_page(2)

        assert seen["bar"] is False
        assert seen["opacity"] == CollectionValuationPage.LOADING_DIM
        assert view._loading.visible is False
        assert view._table_view.opacity == 1.0

    async def test_a_stamps_page_change_fades_it_too(self, view) -> None:
        stamps = CollectionValuationPage(
            view.main_page,
            7,
            "stamps",
            collection_service=view._collection_service,
            valuation_service=view._valuation_service,
        )
        await self.load(stamps)
        seen = {}

        async def answer(*args, **kwargs):
            seen["bar"] = stamps._loading.visible
            seen["opacity"] = stamps._table_view.opacity
            return PageTest.response(
                {
                    "stamps": [],
                    "pagination": {"page": 2, "page_size": 25, "total": 84},
                }
            )

        stamps._valuation_service.stamps_page = answer

        await stamps._on_stamps_page(2)

        assert seen["bar"] is False
        assert seen["opacity"] == CollectionValuationPage.LOADING_DIM
        assert stamps._table_view.opacity == 1.0
