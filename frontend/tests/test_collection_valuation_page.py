"""The two valuation screens (plan V7–V8)."""

from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import flet as ft
import pytest

from components.collection.collection_summary_band import CollectionSummaryBand
from components.collection.valuation_table import ValuationTable
from components.constants import SCROLL_EVENT_INTERVAL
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
    async def test_only_the_table_scrolls_and_its_header_stays_fixed(
        self, view
    ) -> None:
        await self.load(view)

        table = view._table_view.controls[0]
        scroller = view._card.content.controls[3]
        inner = scroller.controls[0].content
        assert isinstance(view._table_view, ft.ListView)
        assert view._table_view.expand is True
        assert view._table_view.padding.right == 0
        assert view._table_view.scroll == ft.ScrollMode.AUTO
        assert isinstance(scroller, ft.ListView)
        assert scroller.horizontal is True
        assert isinstance(table, ValuationTable)
        assert inner.controls == [table.header, view._table_view]
        assert table.header not in table.content.controls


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


class MobileValuationTest(PageTest):
    """A valuation page built at 390 px so incremental loading is active."""

    WIDTH: float = 390
    HEIGHT: float = 844

    @pytest.fixture
    def page(self) -> MagicMock:
        page = MagicMock(spec=ft.Page)
        page.width = self.WIDTH
        page.height = self.HEIGHT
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
    def series_page(page: int, size: int, total: int = 45) -> MagicMock:
        start = (page - 1) * size
        count = max(0, min(size, total - start))
        rows = [
            {
                "id": start + index + 1,
                "name": f"Serie {start + index + 1:02d}",
                "complete_copies": 1,
                "physical_copies": 2,
                "loose_copies": 0,
                "value": "1.60",
                "paid": "0.25",
                "difference": "1.35",
            }
            for index in range(count)
        ]
        return PageTest.response(
            {
                "series": rows,
                "pagination": {"page": page, "page_size": size, "total": total},
            }
        )

    @staticmethod
    def stamps_page(page: int, size: int, total: int = 93) -> MagicMock:
        start = (page - 1) * size
        count = max(0, min(size, total - start))
        rows = [
            {
                "stamp": start + index + 1,
                "name": f"Sello {start + index + 1:02d}",
                "issue_name": "Isabel II",
                "condition_type": {"name": "Nuevo", "name_en": "New"},
                "quantity": 1,
                "value": "0.40",
            }
            for index in range(count)
        ]
        return PageTest.response(
            {
                "stamps": rows,
                "pagination": {"page": page, "page_size": size, "total": total},
            }
        )

    async def prepare(
        self,
        view: CollectionValuationPage,
        series_total: int = 45,
        stamps_total: int = 93,
    ) -> None:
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
            side_effect=lambda collection_id, page, page_size: self.series_page(
                page, page_size, series_total
            )
        )
        view._valuation_service.stamps_page = AsyncMock(
            side_effect=lambda collection_id, page, page_size: self.stamps_page(
                page, page_size, stamps_total
            )
        )
        await view.load()


class TestMobileValuationLayout(MobileValuationTest):
    """M7: stacked breakdown/split/foot and a sideways-scrolling table."""

    async def test_incremental_mode_has_no_pager_and_puts_footer_in_the_table(
        self, view
    ) -> None:
        await self.prepare(view)

        assert view._incremental is True
        assert not any(
            isinstance(control, TablePagination)
            for control in view._card.content.controls
        )
        table, footer = view._table_view.controls
        scroller = view._card.content.controls[3]
        assert isinstance(scroller, ft.ListView)
        assert scroller.horizontal is True
        assert scroller.scroll == ft.ScrollMode.AUTO
        assert isinstance(table, ValuationTable)
        assert footer is view._load_more_footer
        assert footer.visible is True
        assert footer._button.visible is True
        assert "20" in footer._status.value
        assert "45" in footer._status.value

    async def test_phone_tabs_are_touch_high(self, view) -> None:
        await self.prepare(view)

        assert all(tab.height == 44 for tab in view._tabs.controls)

    async def test_phone_breakdown_split_line_and_foot_stack(self, view) -> None:
        await self.prepare(view)

        head, breakdown, split, _, foot = view._card.content.controls
        assert isinstance(head, ft.Column)
        assert isinstance(breakdown, ft.ResponsiveRow)
        assert [cell.col for cell in breakdown.controls] == [
            {"xs": 4, "md": 4},
            {"xs": 4, "md": 4},
            {"xs": 4, "md": 4},
        ]
        assert isinstance(split, ft.Column)
        assert isinstance(foot.content, ft.Column)
        assert view._card.padding.left == 12

    async def test_table_keeps_a_minimum_width_inside_horizontal_scroll(
        self, view
    ) -> None:
        await self.prepare(view)

        scroller = view._card.content.controls[3]
        inner = scroller.controls[0]
        table = view._tables["series"]

        assert isinstance(table, ValuationTable)
        assert inner.width == max(table.minimum_width(), 326)
        assert inner.width >= table.minimum_width()
        assert view._content.scroll is None
        assert view._table_view.scroll == ft.ScrollMode.AUTO
        assert view._table_view.padding is None

    async def test_table_header_stays_outside_the_vertical_scroll(
        self, view
    ) -> None:
        await self.prepare(view)

        scroller = view._card.content.controls[3]
        inner = scroller.controls[0].content
        table = view._tables["series"]

        assert inner.controls == [table.header, view._table_view]
        assert table.header not in table.content.controls
        assert view._table_view.controls[0] is table
        assert len(table.content.controls) == 20

    async def test_stamps_table_also_uses_its_own_minimum_width(self, view) -> None:
        await self.prepare(view)
        await view.open_route("/collections/7/valuation/stamps")

        scroller = view._card.content.controls[3]
        table = view._tables["stamps"]
        inner = scroller.controls[0]

        assert isinstance(table, ValuationTable)
        assert table.minimum_width() == 565
        assert inner.width == 565
        assert inner.content.controls[0] is table.header

    async def test_resizing_to_tablet_keeps_rows_and_reflows_in_place(
        self, view
    ) -> None:
        await self.prepare(view)
        view._valuation_service.series_page.reset_mock()

        view.apply_viewport(768, 1024)

        assert view._incremental is True
        assert len(view._series) == 20
        view._valuation_service.series_page.assert_not_awaited()
        assert view._card.padding.left == 16
        head, breakdown, split, _, foot = view._card.content.controls
        assert isinstance(head, ft.Row)
        assert isinstance(breakdown, ft.ResponsiveRow)
        assert isinstance(split, ft.Row)
        assert isinstance(foot.content, ft.Row)
        scroller = view._card.content.controls[3]
        assert scroller.controls[0].width == max(
            view._tables["series"].minimum_width(),
            768 - 32 - 32 - view.viewport.scroll_gutter,
        )

class TestDesktopValuationLayout(PageTest):
    """Desktop keeps the single-line split and footer and the pager."""

    @staticmethod
    def desktop_view() -> CollectionValuationPage:
        page = MagicMock(spec=ft.Page)
        page.width = 1440
        page.height = 900
        page.route = "/collections/7/valuation/series"
        page.query = {}
        page.overlay = []
        page.run_task = MagicMock()
        page.update = MagicMock()
        page.push_route = AsyncMock()
        return CollectionValuationPage(
            page,
            7,
            "series",
            collection_service=MagicMock(),
            valuation_service=MagicMock(),
        )

    async def test_desktop_keeps_single_line_split_and_footer(self) -> None:
        view = self.desktop_view()
        await self.load(view)

        head, breakdown, split, _, _, foot = view._card.content.controls
        assert view._incremental is False
        assert isinstance(head, ft.Row)
        assert head.wrap is False
        assert isinstance(breakdown, ft.ResponsiveRow)
        assert isinstance(split, ft.Row)
        assert isinstance(foot.content, ft.Row)

    async def test_desktop_fixes_the_header_above_the_scrolling_rows(self) -> None:
        view = self.desktop_view()
        await self.load(view)

        scroller = view._card.content.controls[3]
        inner = scroller.controls[0].content
        table = view._tables["series"]

        assert isinstance(table, ValuationTable)
        assert inner.controls == [table.header, view._table_view]
        assert table.header not in table.content.controls
        assert view._table_view.controls[0] is table
        assert len(table.content.controls) == 1

    async def test_desktop_stamps_table_also_fixes_its_header(self) -> None:
        view = self.desktop_view()
        await self.load(view)
        await view.open_route("/collections/7/valuation/stamps")

        scroller = view._card.content.controls[3]
        inner = scroller.controls[0].content
        table = view._tables["stamps"]

        assert isinstance(table, ValuationTable)
        assert inner.controls == [table.header, view._table_view]
        assert table.header not in table.content.controls


class TestIncrementalValuation(MobileValuationTest):
    """M7: batches append to the table and keep loaded rows per tab."""

    async def test_first_batch_requests_twenty_and_paints_the_table(
        self, view
    ) -> None:
        await self.prepare(view)

        view._valuation_service.series_page.assert_awaited_once_with(
            7, page=1, page_size=20
        )
        assert len(view._series) == 20
        assert view._totals["series"] == 45
        assert view._has_more["series"] is True
        table = view._tables["series"]
        assert table is not None
        assert len(table.content.controls) == 20

    async def test_next_batches_append_to_the_same_table(self, view) -> None:
        await self.prepare(view)
        table = view._tables["series"]

        await view._load_more()

        assert len(view._series) == 40
        assert len(table.content.controls) == 40
        assert view._tables["series"] is table
        assert view._has_more["series"] is True
        view._valuation_service.series_page.assert_awaited_with(
            7, page=2, page_size=20
        )

        await view._load_more()

        assert len(view._series) == 45
        assert len(table.content.controls) == 45
        assert view._has_more["series"] is False
        assert view._load_more_footer.visible is False
        view._valuation_service.series_page.assert_awaited_with(
            7, page=3, page_size=20
        )

    async def test_failed_next_batch_keeps_rows_and_fallback(self, view) -> None:
        await self.prepare(view)
        table = view._tables["series"]
        view._valuation_service.series_page = AsyncMock(return_value=None)

        await view._load_more()

        assert len(view._series) == 20
        assert len(table.content.controls) == 20
        assert view._errors["series"] is False
        assert view._loading_more is False
        assert view._has_more["series"] is True
        assert view._load_more_footer.visible is True
        assert view._load_more_footer._button.visible is True

    async def test_duplicate_load_more_is_ignored(self, view) -> None:
        await self.prepare(view)
        view._loading_more = True
        view._valuation_service.series_page.reset_mock()

        await view._load_more()

        view._valuation_service.series_page.assert_not_awaited()

    async def test_stale_answer_is_ignored(self, view) -> None:
        await self.prepare(view)
        table = view._tables["series"]

        async def stale(*args, **kwargs):
            view._generation += 1
            view._loading_more = False
            return self.series_page(2, 20, 45)

        view._valuation_service.series_page = AsyncMock(side_effect=stale)

        await view._load_more()

        assert len(view._series) == 20
        assert len(table.content.controls) == 20

    def test_scroll_near_the_end_schedules_load_more(self, view) -> None:
        view._has_more["series"] = True
        view.main_page.run_task.reset_mock()

        view._on_scroll(
            SimpleNamespace(
                pixels=700, max_scroll_extent=1000, viewport_dimension=400
            )
        )

        view.main_page.run_task.assert_called_once_with(view._load_more)

    def test_scroll_far_from_the_end_does_nothing(self, view) -> None:
        view._has_more["series"] = True
        view.main_page.run_task.reset_mock()

        view._on_scroll(
            SimpleNamespace(
                pixels=100, max_scroll_extent=1000, viewport_dimension=400
            )
        )

        view.main_page.run_task.assert_not_called()

    def test_table_scroll_is_throttled_and_skips_auto_update(
        self, view, mocker
    ) -> None:
        disable = mocker.patch.object(ft.context, "disable_auto_update")

        assert view._table_view.scroll_interval == SCROLL_EVENT_INTERVAL
        view._on_scroll(
            SimpleNamespace(
                pixels=100, max_scroll_extent=1000, viewport_dimension=400
            )
        )

        disable.assert_called_once_with()

    def test_scroll_is_ignored_when_loading_or_finished(self, view) -> None:
        view._has_more["series"] = True
        view._loading_more = True
        view.main_page.run_task.reset_mock()

        view._on_scroll(
            SimpleNamespace(
                pixels=1000, max_scroll_extent=1000, viewport_dimension=400
            )
        )

        view.main_page.run_task.assert_not_called()

    def test_fallback_footer_button_schedules_load_more(self, view) -> None:
        view.main_page.run_task.reset_mock()

        view._load_more_footer._button.on_click(None)

        view.main_page.run_task.assert_called_once_with(view._load_more)

    async def test_switching_tabs_keeps_loaded_rows_per_tab(self, view) -> None:
        await self.prepare(view)
        await view._load_more()
        assert len(view._series) == 40

        await view.open_route("/collections/7/valuation/stamps")
        assert len(view._stamps) == 20
        assert len(view._series) == 40
        assert "20" in view._load_more_footer._status.value
        assert "93" in view._load_more_footer._status.value
        series_calls = view._valuation_service.series_page.await_count

        await view.open_route("/collections/7/valuation/series")

        assert view._valuation_service.series_page.await_count == series_calls
        assert len(view._series) == 40
        assert len(view._stamps) == 20
        assert len(view._tables["series"].content.controls) == 40
        assert "40" in view._load_more_footer._status.value
        assert "45" in view._load_more_footer._status.value

    async def test_changing_loading_mode_resets_and_reloads(self, view) -> None:
        await self.prepare(view)

        view._change_loading_mode(False)

        assert view._incremental is False
        assert view._series is None
        assert view._stamps is None
        assert view._table_view.controls == []
        view.main_page.run_task.assert_called_with(view._load_mode, "series")
