"""Tests for the collection series screen (plan step B3).

`ft.View` cannot be built in this suite, so the page is built on a mocked `ft.Page`,
which is enough for the constructor, the header label and the render. The wiring with
the API is checked through the service tests and by hand.
"""

from unittest.mock import AsyncMock, MagicMock, patch

import flet as ft
import pytest

from components.buttons.icon_button import IconButton
from components.collection.collection_summary_band import CollectionSummaryBand
from components.collection.collection_valuation_card import CollectionValuationCard
from components.constants import FONT_FAMILY_SMALL_CAPS, PAGE_SCROLL_GUTTER
from core.collection_names import CollectionNames
from components.form.dropdown import Dropdown as HouseDropdown
from core.translations import _
from core.urls import URLs
from pages.collection.collection_series_page import CollectionSeriesPage


class PageTest:
    """A page built on a mocked `ft.Page`."""

    @pytest.fixture
    def page(self) -> MagicMock:
        page = MagicMock(spec=ft.Page)
        page.route = "/collections/7"
        page.overlay = []
        page.run_task = MagicMock()
        page.update = MagicMock()
        page.push_route = AsyncMock()
        return page

    @pytest.fixture
    def view(self, page) -> CollectionSeriesPage:
        return CollectionSeriesPage(
            page,
            7,
            collection_service=MagicMock(),
            item_service=MagicMock(),
        )

    @staticmethod
    def row(name: str = "Isabel II") -> dict:
        return {
            "id": 1,
            "year": 1850,
            "date": "1850-01-01",
            "name": name,
            "country": "España",
            "stamp_type": "Sello",
            "cover": None,
            "total_stamps": 5,
            "owned_stamps": 3,
            "paid": "315.00",
            "catalogue_mnh": "24850.00",
        }


class TestConstruction(PageTest):
    """The page builds with the header, the filters and the paginator."""

    def test_it_builds_for_the_collection(self, view):
        assert view._collection_id == 7
        assert view._sort_key == CollectionSeriesPage.DEFAULT_SORT

    def test_the_header_carries_the_menu_and_the_path(self, view):
        assert len(view.header.left_area.controls) == 1
        assert view.header.center_area.controls == [view._crumbs]

    def test_the_add_action_lives_in_the_header(self, view) -> None:
        action = view.header.right_area.controls[0]

        assert isinstance(action, IconButton)
        assert action.content.icon == ft.Icons.ADD
        assert action.tooltip == _("collections.add_stamps_action")
        assert action.on_click == view._open_add_dialog

    def test_the_paginator_offers_15_30_and_50(self, view):
        assert [option.key for option in view._pagination._dropdown.options] == [
            "15",
            "30",
            "50",
        ]


class TestFilters(PageTest):
    """The house controls, in a row the summary band hosts (plan L3b)."""

    def test_the_row_does_not_wrap(self, view):
        """A wrapping Row with an expand child breaks Flutter (B5)."""
        row = view._build_filters()

        assert row.wrap is not True

    def test_the_row_carries_the_four_filters_and_a_spacer(self, view):
        row = view._build_filters()
        controls = row.controls

        assert controls[:4] == [
            view._name_field,
            view._from_year,
            view._to_year,
            view._sort,
        ]
        assert controls[4] is view._chips
        assert len(controls) == 5

    def test_the_two_year_boxes_are_numbers(self, view):
        assert view._from_year.keyboard_type == ft.KeyboardType.NUMBER
        assert view._to_year.keyboard_type == ft.KeyboardType.NUMBER

    @pytest.mark.asyncio
    async def test_choosing_an_order_reloads_the_first_page(self, view):
        """The dropdown fires `on_select`, which carries the key in `data`."""
        view.load_series = AsyncMock()
        view._sort_key = "date_asc"
        view._page_number = 4

        await view._on_sort_change(
            ft.ControlEvent(data="name", control=view._sort, name="select")
        )

        assert view._sort_key == "name"
        assert view._page_number == 1
        view.load_series.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_a_key_the_screen_does_not_know_keeps_the_order(self, view):
        view.load_series = AsyncMock()
        view._sort_key = "date_asc"

        await view._on_sort_change(
            ft.ControlEvent(data="nonsense", control=view._sort, name="select")
        )

        assert view._sort_key == "date_asc"

    def test_the_four_labels_are_written_as_the_catalogue_does(self, view):
        """The text is sentence case; the small capitals are the font's job."""
        assert view._name_field.label == _("collections.filter_series")
        assert view._from_year.label == _("collections.filter_from_year")
        assert view._to_year.label == _("collections.filter_to_year")
        assert view._sort.label == _("collections.filter_sort")

    def test_the_four_labels_are_grey_small_caps(self, view):
        """The filter card's labels are a step softer than the band's (2026-12-02)."""
        controls = (view._name_field, view._from_year, view._to_year, view._sort)

        for control in controls:
            assert control.label_style.font_family == FONT_FAMILY_SMALL_CAPS
            assert control.label_style.color == ft.Colors.GREY_500

    def test_the_sort_wears_the_house_dropdown(self, view):
        """The same underline and label as the fields beside it, not `ft.Dropdown`."""
        assert isinstance(view._sort, HouseDropdown)


class TestYearFilter(PageTest):
    """The two boxes become the endpoint's `year` parameter."""

    def test_both_bounds_are_a_range(self):
        assert CollectionSeriesPage.year_filter("1850", "1860") == "1850-1860"

    def test_one_bound_leaves_the_other_end_open(self):
        assert CollectionSeriesPage.year_filter("1850", "") == "1850-"
        assert CollectionSeriesPage.year_filter("", "1860") == "-1860"

    def test_nothing_typed_asks_for_nothing(self):
        assert CollectionSeriesPage.year_filter("", None) == ""

    def test_half_typed_or_junk_is_ignored(self):
        assert CollectionSeriesPage.year_filter("18a", "") == ""
        assert CollectionSeriesPage.year_filter("1850", "x") == "1850-"


class TestCrumbs(PageTest):
    """The path lives in the header, not in a row of the page (plan D1)."""

    def test_the_header_carries_it_in_the_middle(self, view):
        """The middle is the space that stretches, so the names can truncate."""
        assert view.header.center_area.controls == [view._crumbs]

    def test_a_remembered_name_is_there_from_the_start(self, page):
        """Coming back from a series does not paint the header empty first."""
        CollectionNames.remember(7, "Test")

        view = CollectionSeriesPage(
            page, 7, collection_service=MagicMock(), item_service=MagicMock()
        )

        assert view._crumbs.text(1) == "Test"

    def test_the_collection_fills_the_last_step(self, view):
        view._crumbs.set_text(1, "Isabel II")

        assert view._crumbs.text(1) == "Isabel II"

    def test_the_current_step_is_white_and_bold(self, view):
        label = view._crumbs._steps[1]

        assert label.weight == ft.FontWeight.BOLD
        assert label.color == ft.Colors.WHITE


class TestEmptyState(PageTest):
    """An empty collection offers the only door there is."""

    def test_it_carries_the_action_that_adds_the_first_stamp(self, view):
        assert view._empty_action.on_click == view._open_add_dialog
        assert view._empty_action in view._empty_box.controls

    def test_an_empty_page_shows_it(self, view, mocker):
        mocker.patch(
            "pages.collection.collection_series_page._",
            side_effect=lambda key, **values: key,
        )
        view._pagination.update_state = MagicMock()

        view._render([])

        assert view._empty_box.visible is True
        assert view._rows_box.visible is False


class TestRender(PageTest):
    """The rows, the empty state and the paginator follow the data."""

    def test_it_paints_one_row_per_series(self, view):
        view._pagination.update_state = MagicMock()
        view._total = 2

        with patch(
            "components.collection.issue_progress_card.os.path.exists",
            return_value=False,
        ):
            view._render([self.row("A"), self.row("B")])

        assert len(view._rows_column.controls) == 2
        assert view._rows_box.visible is True
        assert view._empty_text.visible is False
        assert view._pagination.visible is True
        assert view._rows_column.controls[0]._open_area.on_click is not None
        assert view._rows_column.controls[0]._remove_icon is not None

    def test_an_empty_page_shows_the_empty_state(self, view, mocker):
        mocker.patch(
            "pages.collection.collection_series_page._",
            side_effect=lambda key, **values: key,
        )
        view._pagination.update_state = MagicMock()

        view._render([])

        assert view._rows_box.visible is False
        assert view._empty_text.visible is True
        assert view._empty_text.value == "collections.no_series_yet"
        assert view._empty_action.visible is True
        assert view._pagination.visible is False

    def test_an_empty_filter_result_says_so(self, view, mocker):
        mocker.patch(
            "pages.collection.collection_series_page._",
            side_effect=lambda key, **values: key,
        )
        view._pagination.update_state = MagicMock()
        view._name_filter = "nothing"

        view._render([])

        assert view._empty_text.value == "collections.empty_series"
        assert view._empty_action.visible is False


    def test_an_empty_completion_result_says_so(self, view, mocker):
        mocker.patch(
            "pages.collection.collection_series_page._",
            side_effect=lambda key, **values: key,
        )
        view._pagination.update_state = MagicMock()
        view._completion = "open"

        view._render([])

        assert view._empty_text.value == "collections.empty_series"
        assert view._empty_action.visible is False


class TestCollectionLoading(PageTest):
    """The header is filled from the overview row, not from a new endpoint."""

    async def test_a_found_collection_fills_the_header(self, view):
        response = MagicMock()
        response.status_code = 200
        response.json.return_value = {
            "data": [
                {
                    "id": 7,
                    "name": "Isabel II",
                    "series": 3,
                    "stamps": 9,
                    "open": 1,
                    "complete": 2,
                }
            ]
        }
        view._collection_service.get_collections = AsyncMock(return_value=response)

        await view._load_collection()

        assert view._crumbs.text(1) == "Isabel II"
        assert CollectionNames.get(7) == "Isabel II"
        assert view._collection is not None
        assert isinstance(view._summary_band, CollectionSummaryBand)
        assert view._column.controls[0] is view._summary_band
        assert view._summary_band.content.controls[-1] is view._filters
        assert view._filters not in view._column.controls
        assert view._chips._counts["open"].value == "1"
        assert view._chips._counts["complete"].value == "2"

    async def test_the_valuation_summary_reaches_the_band(self, view):
        overview = MagicMock()
        overview.status_code = 200
        overview.json.return_value = {
            "data": [{"id": 7, "name": "Isabel II", "series": 3, "stamps": 9}]
        }
        summary = MagicMock()
        summary.status_code = 200
        summary.json.return_value = {
            "data": {
                "value": "1830.00",
                "paid": "1245.50",
                "difference": "584.50",
                "valued": 72,
                "physical_copies": 84,
                "unvalued": 12,
            }
        }
        view._collection_service.get_collections = AsyncMock(return_value=overview)
        view._valuation_service = MagicMock()
        view._valuation_service.summary = AsyncMock(return_value=summary)

        await view._load_collection()

        assert view._valuation_summary["value"] == "1830.00"
        assert view._summary_band._value_value.value != "—"
        assert view._valuation_bar.visible is True

    async def test_a_failed_valuation_leaves_the_money_a_dash(self, view):
        overview = MagicMock()
        overview.status_code = 200
        overview.json.return_value = {
            "data": [{"id": 7, "name": "Isabel II", "series": 3, "stamps": 9}]
        }
        view._collection_service.get_collections = AsyncMock(return_value=overview)
        view._valuation_service = MagicMock()
        view._valuation_service.summary = AsyncMock(return_value=None)

        await view._load_collection()

        assert view._valuation_summary is None
        assert view._summary_band._value_value.value == "—"
        assert view._summary_band._value_sub.value == _(
            "collections.valuation_error"
        )

    async def test_a_missing_collection_goes_back_to_the_list(self, view):
        view.show_notification = AsyncMock()
        response = MagicMock()
        response.status_code = 200
        response.json.return_value = {"data": []}
        view._collection_service.get_collections = AsyncMock(return_value=response)

        await view._load_collection()

        view.main_page.push_route.assert_awaited_once_with("/collections")


class TestOpenSeries(PageTest):
    """A row is a door to the series detail (B4)."""

    async def test_it_pushes_the_series_route(self, view, page):
        await view._push_issue(3)

        page.push_route.assert_awaited_once_with("/collections/7/issues/3")


class TestScroll(PageTest):
    """Only the rows scroll; the paginator is always inside the window."""

    def test_the_screen_is_a_column_that_does_not_scroll(self, view) -> None:
        column = view.content_area.content

        assert isinstance(column, ft.Column)
        assert column.scroll is None
        assert column.expand is True

    def test_the_rows_and_the_valuation_scroll_one_at_a_time(self, view) -> None:
        column = view.content_area.content
        rows = view._rows_list

        assert isinstance(rows, ft.ListView)
        assert rows.expand is True
        assert rows.padding.right == PAGE_SCROLL_GUTTER
        assert rows is column.controls[3]
        assert view._valuation_list is column.controls[2]
        assert view._valuation_list.visible is False

    def test_the_states_live_inside_the_list(self, view) -> None:
        controls = view._rows_list.controls

        assert view._loading in controls
        assert view._error_box in controls
        assert view._empty_box in controls
        assert view._rows_box in controls

    def test_the_paginator_is_a_sibling_of_the_list(self, view) -> None:
        column = view.content_area.content

        assert view._pagination not in view._rows_list.controls
        assert column.controls[4] is view._pagination
        assert view._pagination.margin == 0


class TestLoading(PageTest):
    """A request says it is running without moving the rows (2026-11-30).

    The thin bar is the list's first child, so showing it pushed every card down
    by the bar plus the list's spacing and back: two jumps per filter. The bar is
    kept for a blank screen and the list fades when there is something on it.
    """

    def test_with_rows_on_screen_the_list_fades_and_no_bar(self, view) -> None:
        view._rows_column.controls = [MagicMock()]

        view._set_loading(True)

        assert view._loading.visible is False
        assert view._rows_list.opacity == CollectionSeriesPage.LOADING_DIM

    def test_with_the_empty_state_on_screen_the_list_fades_too(self, view) -> None:
        view._empty_box.visible = True

        view._set_loading(True)

        assert view._loading.visible is False
        assert view._rows_list.opacity == CollectionSeriesPage.LOADING_DIM

    def test_a_blank_screen_gets_the_bar(self, view) -> None:
        view._rows_column.controls = []
        view._empty_box.visible = False

        view._set_loading(True)

        assert view._loading.visible is True
        assert view._rows_list.opacity == 1.0

    def test_finishing_puts_both_back(self, view) -> None:
        view._rows_column.controls = [MagicMock()]
        view._set_loading(True)

        view._set_loading(False)

        assert view._loading.visible is False
        assert view._rows_list.opacity == 1.0

    async def test_a_filter_ends_with_the_rows_whole(self, view) -> None:
        response = MagicMock()
        response.status_code = 200
        response.json.return_value = {
            "data": {"issues": [PageTest.row()], "pagination": {"total": 1}}
        }
        view._item_service.get_series = AsyncMock(return_value=response)
        view._pagination.update_state = MagicMock()
        view._rows_column.controls = [MagicMock()]

        with patch(
            "components.collection.issue_progress_card.os.path.exists",
            return_value=False,
        ):
            await view.load_series()

        assert view._loading.visible is False
        assert view._rows_list.opacity == 1.0

    def test_the_fade_is_animated(self, view) -> None:
        assert view._rows_list.animate_opacity == 180


class TestKeyboard(PageTest):
    """`[` and `]` walk the pages, as DataDesk walks its lists (2026-11-30)."""

    @pytest.fixture(autouse=True)
    def _forget_the_initial_load(self, view) -> None:
        # The constructor schedules `read_prefs`; only the keys matter here.
        view.main_page.run_task.reset_mock()

    @staticmethod
    def key(name: str, alt: bool = False) -> MagicMock:
        return MagicMock(key=name, alt=alt, ctrl=alt, shift=False, meta=False)

    def test_the_page_holds_the_handler(self, view, page) -> None:
        assert page.on_keyboard_event == view._on_key

    def test_the_right_bracket_goes_forward(self, view) -> None:
        view._total = 25
        view._page_number = 1

        view._on_key(self.key("]"))

        view.main_page.run_task.assert_called_once_with(view._on_page_change, 2)

    def test_the_left_bracket_goes_back(self, view) -> None:
        view._total = 25
        view._page_number = 2

        view._on_key(self.key("["))

        view.main_page.run_task.assert_called_once_with(view._on_page_change, 1)

    def test_the_first_page_has_nothing_before_it(self, view) -> None:
        view._total = 25
        view._page_number = 1

        view._on_key(self.key("["))

        view.main_page.run_task.assert_not_called()

    def test_the_last_page_has_nothing_after_it(self, view) -> None:
        view._total = 25
        view._page_number = 2

        view._on_key(self.key("]"))

        view.main_page.run_task.assert_not_called()

    def test_a_spanish_keyboard_sends_altgr(self, view) -> None:
        # AltGr arrives as Ctrl+Alt; the brackets still page, because that is the
        # only way to type them on an es-ES layout.
        view._total = 25
        view._page_number = 1

        view._on_key(self.key("]", alt=True))

        view.main_page.run_task.assert_called_once_with(view._on_page_change, 2)

    def test_a_focused_field_keeps_its_brackets(self, view) -> None:
        view._total = 25
        view._page_number = 1
        view._has_focus(MagicMock())

        view._on_key(self.key("]"))

        view.main_page.run_task.assert_not_called()

    def test_leaving_the_field_gives_the_keys_back(self, view) -> None:
        view._total = 25
        view._page_number = 1
        view._has_focus(MagicMock())
        view._lost_focus(MagicMock())

        view._on_key(self.key("]"))

        view.main_page.run_task.assert_called_once_with(view._on_page_change, 2)

    def test_escape_goes_back_to_the_overview(self, view) -> None:
        view._on_key(self.key("Escape"))

        args = view.main_page.run_task.call_args.args
        assert args[1] == URLs.Frontend.collections

    def test_escape_is_the_fields_while_a_filter_has_the_cursor(self, view) -> None:
        view._field_focused = True

        view._on_key(self.key("Escape"))

        view.main_page.run_task.assert_not_called()

    def test_escape_closes_the_dialog_instead_of_leaving(self, view) -> None:
        dialog = MagicMock()
        dialog.open = True
        view.main_page.overlay = [dialog]

        view._on_key(self.key("Escape"))

        assert dialog.open is False
        view.main_page.run_task.assert_not_called()

    def test_an_open_dialog_keeps_its_brackets(self, view) -> None:
        view._total = 25
        view._page_number = 1
        dialog = MagicMock()
        dialog.open = True
        view.main_page.overlay = [dialog]

        view._on_key(self.key("]"))

        view.main_page.run_task.assert_not_called()

    def test_another_key_does_nothing(self, view) -> None:
        view._total = 25

        view._on_key(self.key("a"))

        view.main_page.run_task.assert_not_called()

    @pytest.mark.parametrize(
        ("total", "size", "pages"),
        [(25, 15, 2), (30, 15, 2), (31, 15, 3), (1, 15, 1), (0, 15, 1)],
    )
    def test_the_page_count(self, view, total, size, pages) -> None:
        view._total = total
        view._page_size = size

        assert view._page_count() == pages


class TestAfterAdd(PageTest):
    """The band is refreshed with the rows after adding stamps."""

    def test_it_reloads_the_collection_and_the_series(self, view) -> None:
        view.main_page.run_task.reset_mock()

        view._after_add(3, 0)

        tasks = [call.args[0] for call in view.main_page.run_task.call_args_list]
        assert len(tasks) == 2
        assert view._load_collection in tasks
        assert view.load_series in tasks


class TestCompletion(PageTest):
    """The chips choose what the list asks for."""

    def test_it_starts_on_all(self, view) -> None:
        assert view._completion == "all"

    def test_choosing_a_chip_resets_the_page_and_reloads(self, view) -> None:
        view._page_number = 3
        view.main_page.run_task.reset_mock()

        view._on_completion_change("open")

        tasks = [call.args[0] for call in view.main_page.run_task.call_args_list]
        assert view._completion == "open"
        assert view._page_number == 1
        assert view.load_series in tasks

    async def test_the_load_sends_the_completion(self, view) -> None:
        response = MagicMock()
        response.status_code = 200
        response.json.return_value = {
            "data": {"issues": [], "pagination": {"total": 0, "page": 1}}
        }
        view._item_service.get_series = AsyncMock(return_value=response)
        view._pagination.update_state = MagicMock()
        view._completion = "open"

        await view.load_series()

        assert (
            view._item_service.get_series.await_args.kwargs["completion"] == "open"
        )


class TestValuation(PageTest):
    """V4: the collapsed bar opens the valuation and hides the series list."""

    SUMMARY = {
        "value": "1830.00",
        "paid": "1245.50",
        "difference": "584.50",
        "valued": 72,
        "physical_copies": 84,
        "unvalued": 12,
        "without_condition": 3,
        "without_price": 9,
        "by_condition": {
            "new": {"copies": 52, "value": "1350.00"},
            "used": {"copies": 20, "value": "480.00"},
        },
    }

    def with_valuation(self, view) -> CollectionSeriesPage:
        """A page with the summary, a band and the bar already built."""
        view._valuation_summary = dict(self.SUMMARY)
        view._summary_band = CollectionSummaryBand(
            {"series": 1, "stamps": 1, "total": 1, "complete": 0, "open": 1},
            "en",
            valuation=view._valuation_summary,
            filters=view._filters,
        )
        view._column.controls[0] = view._summary_band
        view._build_valuation()
        view._total = 3
        view._pagination.visible = True
        return view

    def test_the_bar_is_built_from_the_summary(self, view) -> None:
        self.with_valuation(view)

        assert view._valuation_bar.visible is True
        assert view._column.controls[1] is view._valuation_bar

    def test_opening_hides_the_series_its_filters_and_its_pager(self, view) -> None:
        self.with_valuation(view)

        view._open_valuation()

        assert view._valuation_open is True
        assert view._valuation_list.visible is True
        assert view._valuation_bar.visible is False
        assert view._rows_list.visible is False
        assert view._pagination.visible is False
        assert view._filters.visible is False

    def test_closing_brings_them_back(self, view) -> None:
        self.with_valuation(view)
        view._open_valuation()

        view._close_valuation()

        assert view._valuation_open is False
        assert view._valuation_list.visible is False
        assert view._valuation_bar.visible is True
        assert view._rows_list.visible is True
        assert view._pagination.visible is True
        assert view._filters.visible is True

    def test_an_empty_valuation_does_not_open(self, view) -> None:
        view._valuation_summary = dict(self.SUMMARY, physical_copies=0)
        view._valuation_open = False

        view._open_valuation()

        assert view._valuation_open is False
        assert view._valuation_list.visible is False


class TestValuationLists(PageTest):
    """V5: the two lists are lazy, paginate and paint the card."""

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
    }

    @staticmethod
    def response(data: dict) -> MagicMock:
        response = MagicMock()
        response.status_code = 200
        response.json.return_value = {"data": data}
        return response

    def with_service(self, view) -> CollectionSeriesPage:
        """A page with a summary, an open card and a service to answer."""
        view._valuation_summary = dict(self.SUMMARY)
        view._summary_band = MagicMock()
        view._valuation_service = MagicMock()
        view._valuation_service.series_page = AsyncMock(
            return_value=self.response(
                {
                    "series": [{"id": 1, "name": "Isabel II"}],
                    "pagination": {
                        "page": 1,
                        "page_size": 10,
                        "total": 12,
                    },
                }
            )
        )
        view._valuation_service.stamps_page = AsyncMock(
            return_value=self.response(
                {
                    "stamps": [{"stamp": 3, "name": "50 ptas"}],
                    "pagination": {
                        "page": 1,
                        "page_size": 25,
                        "total": 84,
                    },
                }
            )
        )
        view._open_valuation()
        return view

    def test_the_first_open_asks_for_the_lists(self, view) -> None:
        view = self.with_service(view)

        assert view._valuation_open is True
        view.main_page.run_task.assert_any_call(view._load_valuation_lists)

    def test_a_cached_list_is_not_read_again(self, view) -> None:
        view._valuation_series = []
        view._valuation_stamps = []
        view._valuation_summary = dict(self.SUMMARY)
        view._summary_band = MagicMock()
        view.main_page.run_task.reset_mock()

        view._open_valuation()

        view.main_page.run_task.assert_not_called()

    @pytest.mark.asyncio
    async def test_both_lists_fill_the_card(self, view) -> None:
        view = self.with_service(view)

        await view._load_valuation_lists()

        assert view._valuation_series[0]["name"] == "Isabel II"
        assert view._valuation_series_total == 12
        assert view._valuation_stamps[0]["name"] == "50 ptas"
        assert view._valuation_stamps_total == 84
        assert isinstance(
            view._valuation_list.controls[0], CollectionValuationCard
        )

    @pytest.mark.asyncio
    async def test_a_series_page_change_asks_for_that_page(self, view) -> None:
        view = self.with_service(view)

        await view._on_valuation_series_page(2)

        view._valuation_service.series_page.assert_awaited_once_with(
            7, page=2, page_size=10
        )

    @pytest.mark.asyncio
    async def test_a_size_change_goes_back_to_the_first_page(self, view) -> None:
        view = self.with_service(view)
        view._valuation_stamps_page = 3
        view._valuation_service.stamps_page = AsyncMock(
            return_value=self.response(
                {
                    "stamps": [{"stamp": 3, "name": "50 ptas"}],
                    "pagination": {
                        "page": 1,
                        "page_size": 50,
                        "total": 84,
                    },
                }
            )
        )

        await view._on_valuation_stamps_size(50)

        assert view._valuation_stamps_size == 50
        assert view._valuation_stamps_page == 1
        view._valuation_service.stamps_page.assert_awaited_once_with(
            7, page=1, page_size=50
        )

    @pytest.mark.asyncio
    async def test_a_failed_list_is_marked_as_such(self, view) -> None:
        view = self.with_service(view)
        view._valuation_service.series_page = AsyncMock(return_value=None)
        view._valuation_service.stamps_page = AsyncMock(return_value=None)

        await view._load_valuation_lists()

        assert view._valuation_lists_error is True
        assert view._valuation_card._lists_error is True

    @pytest.mark.asyncio
    async def test_a_403_expires_the_session(self, view) -> None:
        view = self.with_service(view)
        forbidden = MagicMock()
        forbidden.status_code = 403
        view._valuation_service.series_page = AsyncMock(return_value=forbidden)
        view._expire_session = AsyncMock()

        await view._load_valuation_series()

        view._expire_session.assert_awaited_once()
