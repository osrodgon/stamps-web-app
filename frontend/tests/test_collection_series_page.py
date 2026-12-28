"""Tests for the collection series screen (plan step B3).

`ft.View` cannot be built in this suite, so the page is built on a mocked `ft.Page`,
which is enough for the constructor, the header label and the render. The wiring with
the API is checked through the service tests and by hand.
"""

import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch
from urllib.parse import parse_qs, urlencode, urlsplit

import flet as ft
import pytest

from components.buttons.icon_button import IconButton
from components.collection.collection_summary_band import CollectionSummaryBand
from components.constants import FONT_FAMILY_SMALL_CAPS, SCROLL_EVENT_INTERVAL
from core.collection_names import CollectionNames
from core.collection_state import CollectionListState
from core.edit_mode import EditMode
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
    def test_it_restores_the_filters_from_the_route(self, page) -> None:
        page.route = (
            "/collections/7?name=Isabel&year=1975-1980&sort=name"
            "&completion=open&page=2&size=30"
        )

        view = CollectionSeriesPage(
            page,
            7,
            collection_service=MagicMock(),
            item_service=MagicMock(),
        )

        assert view._name_field.value == "Isabel"
        assert view._from_year.value == "1975"
        assert view._to_year.value == "1980"
        assert view._sort.value == "name"
        assert view._completion == "open"
        assert view._page_number == 2
        assert view._page_size == 30


    def test_the_header_carries_the_menu_and_the_path(self, view):
        assert len(view.header.left_area.controls) == 1
        assert view.header.center_area.controls == [view._crumbs]

    def test_the_add_action_lives_in_the_header(self, view) -> None:
        action = view.header.right_area.controls[-1]

        assert isinstance(action, IconButton)
        assert action.content.icon == ft.Icons.ADD
        assert action.tooltip == _("collections.add_stamps_action")
        assert action.on_click == view._open_add_dialog
        assert action.visible is False

    def test_the_cards_use_a_responsive_three_two_one_grid(self, view) -> None:
        assert isinstance(view._rows_column, ft.ResponsiveRow)
        assert view._rows_column.spacing == 14
        assert view._rows_column.run_spacing == 12
        assert CollectionSeriesPage.CARD_COLUMNS == {
            "xs": 12,
            "sm": 12,
            "md": 12,
            "lg": 6,
            "xl": 6,
            "xxl": 4,
        }

    def test_rendered_cards_carry_the_grid_spans(self, view) -> None:
        view._pagination.update_state = MagicMock()
        with patch(
            "components.collection.issue_progress_card.os.path.exists",
            return_value=False,
        ):
            view._render([self.row()])

        assert view._rows_column.controls[0].col == CollectionSeriesPage.CARD_COLUMNS

    def test_the_years_menu_sits_beside_the_add_action(self, view) -> None:
        menu = view.header.right_area.controls[0]

        assert isinstance(menu, ft.PopupMenuButton)
        assert menu is view._years_menu
        assert menu.visible is False

    def test_the_paginator_offers_nine_to_fifty(self, view):
        assert [option.key for option in view._pagination._dropdown.options] == [
            "9",
            "15",
            "30",
            "50",
        ]

    def test_the_default_page_size_is_nine(self, view) -> None:
        assert CollectionSeriesPage.PAGE_SIZE == 9
        assert view._desktop_page_size == 9
        assert view._page_size == 9


class TestFilters(PageTest):
    """The house controls, in a row the summary band hosts (plan L3b)."""

    def test_the_filters_use_a_responsive_row(self, view):
        """Phone, tablet and desktop reflow from the same controls (M4)."""
        row = view._build_filters()

        assert isinstance(row, ft.ResponsiveRow)
        assert not isinstance(row, ft.Row)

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
        assert view._rows_column.controls[0]._remove_icon.visible is False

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
        assert view._empty_action.visible is False
        assert view._pagination.visible is False

    def test_an_empty_page_in_edit_mode_shows_the_add_action(self, view, mocker):
        mocker.patch(
            "pages.collection.collection_series_page._",
            side_effect=lambda key, **values: key,
        )
        view._pagination.update_state = MagicMock()
        EditMode.is_editing = True

        view._render([])

        assert view._empty_action.visible is True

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
        assert view._summary_band.content.controls[-1] is view._filters_host
        assert view._filters_host.content is view._filters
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


class TestEditMode(PageTest):
    """View mode hides the series screen's editors; edit mode restores them in place."""

    @staticmethod
    def render(view: CollectionSeriesPage, mocker, rows: list[dict]) -> None:
        mocker.patch(
            "pages.collection.collection_series_page._",
            side_effect=lambda key, **values: key,
        )
        view._pagination.update_state = MagicMock()
        view._total = len(rows)
        with patch(
            "components.collection.issue_progress_card.os.path.exists",
            return_value=False,
        ):
            view._render(rows)

    def test_view_mode_hides_add_empty_action_and_row_bins(
        self, view, mocker
    ) -> None:
        self.render(view, mocker, [self.row()])
        row = view._rows_column.controls[0]

        assert view._add_button.visible is False
        assert view._empty_action.visible is False
        assert row._remove_icon is not None
        assert row._remove_icon.visible is False
        assert row._open_area.on_click is not None

    def test_edit_mode_restores_controls_in_place_and_keeps_filters(
        self, view, page, mocker
    ) -> None:
        view._name_filter = "Isabel"
        view._year_filter = "1975-1980"
        view._sort_key = "name"
        view._completion = "open"
        view._page_number = 2
        self.render(view, mocker, [self.row()])
        cards = list(view._rows_column.controls)
        rows = list(view._rows_data)
        page.update.reset_mock()

        view.apply_edit_mode(True)

        assert view._add_button.visible is True
        assert view._rows_column.controls == cards
        assert view._rows_data == rows
        assert cards[0]._remove_icon.visible is True
        assert view._name_filter == "Isabel"
        assert view._year_filter == "1975-1980"
        assert view._sort_key == "name"
        assert view._completion == "open"
        assert view._page_number == 2
        page.update.assert_called_once()

        view.apply_edit_mode(False)

        assert view._add_button.visible is False
        assert cards[0]._remove_icon.visible is False
        assert view._rows_column.controls == cards

    def test_edit_mode_shows_the_empty_action(self, view, mocker) -> None:
        self.render(view, mocker, [])
        assert view._empty_action.visible is False

        view.apply_edit_mode(True)

        assert view._empty_action.visible is True
        assert view._add_button.visible is True

        view.apply_edit_mode(False)
        assert view._empty_action.visible is False

    def test_a_filtered_empty_result_never_shows_the_add_action(
        self, view, mocker
    ) -> None:
        view._name_filter = "nothing"
        self.render(view, mocker, [])
        EditMode.is_editing = True

        view.apply_edit_mode(True)

        assert view._empty_action.visible is False

    def test_view_mode_guards_add_and_remove(self, view, mocker) -> None:
        view._catalogue_service = MagicMock()
        add_dialog = mocker.patch(
            "pages.collection.collection_series_page.AddStampsDialog"
        )
        remove_dialog = mocker.patch(
            "pages.collection.collection_series_page.RemoveSeriesDialog"
        )

        view._open_add_dialog(None)
        view._ask_remove(self.row())

        add_dialog.assert_not_called()
        remove_dialog.assert_not_called()

    def test_edit_mode_allows_the_dialogs(self, view, mocker) -> None:
        EditMode.is_editing = True
        view._catalogue_service = MagicMock()
        add_dialog = mocker.patch(
            "pages.collection.collection_series_page.AddStampsDialog"
        )
        remove_dialog = mocker.patch(
            "pages.collection.collection_series_page.RemoveSeriesDialog"
        )

        view._open_add_dialog(None)
        view._ask_remove(self.row())

        add_dialog.assert_called_once()
        add_dialog.return_value.show.assert_called_once()
        remove_dialog.assert_called_once()
        remove_dialog.return_value.show.assert_called_once()


class TestOpenSeries(PageTest):
    """A row is a door to the series detail (B4)."""
    async def test_it_pushes_the_series_route_with_back_state(self, view, page):
        await view._push_issue(3)

        url = page.push_route.await_args.args[0]
        split = urlsplit(url)
        assert split.path == "/collections/7/issues/3"
        token = parse_qs(split.query)["back"][0]
        back = CollectionListState.decode_route(token)
        assert back.startswith("/collections/7?")
        assert "sort=date_asc" in back


class TestScroll(PageTest):
    """Only the rows scroll; the paginator is always inside the window."""

    def test_the_screen_is_a_column_that_does_not_scroll(self, view) -> None:
        column = view.content_area.content

        assert isinstance(column, ft.Column)
        assert column.scroll is None
        assert column.expand is True

    def test_the_rows_are_the_only_scrolling_list(self, view) -> None:
        column = view.content_area.content
        rows = view._rows_list

        assert isinstance(rows, ft.ListView)
        assert rows.expand is True
        assert rows.padding.right == 0
        assert rows.scroll == ft.ScrollMode.AUTO
        assert rows.build_controls_on_demand is False
        assert rows is column.controls[2]

    def test_the_states_live_inside_the_list(self, view) -> None:
        controls = view._rows_list.controls

        assert view._loading in controls
        assert view._error_box in controls
        assert view._empty_box in controls
        assert view._rows_box in controls

    def test_the_paginator_is_a_sibling_of_the_list(self, view) -> None:
        column = view.content_area.content

        assert view._pagination not in view._rows_list.controls
        assert column.controls[3] is view._pagination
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
        view._page_size = 5
        view._page_number = 5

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
    """The band and the years are refreshed with the rows after adding stamps."""

    def test_it_reloads_the_collection_the_years_and_the_series(self, view) -> None:
        view.main_page.run_task.reset_mock()

        view._after_add(3, 0)

        tasks = [call.args[0] for call in view.main_page.run_task.call_args_list]
        assert len(tasks) == 3
        assert view._load_collection in tasks
        assert view._load_years in tasks
        assert view.load_series in tasks


class TestYears(PageTest):
    """The header's years menu says whether a year is complete (2026-12-14)."""

    @staticmethod
    def years_response(years: list) -> MagicMock:
        """The answer of the years endpoint."""
        response = MagicMock()
        response.status_code = 200
        response.json.return_value = {"data": {"years": years}}
        return response

    async def test_the_years_reach_the_header_menu(self, view) -> None:
        view._collection_service.get_years = AsyncMock(
            return_value=self.years_response(
                [
                    {"year": 1975, "series": 22, "owned": 20},
                    {"year": 1976, "series": 27, "owned": 27},
                ]
            )
        )

        await view._load_years()

        assert view._years_menu.visible is True
        assert len(view._years_menu.items) == 2
        assert view._years_menu.items[0].checked is False
        assert view._years_menu.items[1].checked is False

    async def test_the_badge_is_not_needed(self, view) -> None:
        """The menu is a door, not an alarm: no badge over the calendar."""
        view._collection_service.get_years = AsyncMock(
            return_value=self.years_response(
                [
                    {"year": 1975, "series": 22, "owned": 20},
                    {"year": 1976, "series": 27, "owned": 27},
                ]
            )
        )

        await view._load_years()

        assert view._years_menu.badge is None
        assert view._years_menu.tooltip == "1 of 2 years complete"

    async def test_no_years_hides_the_menu(self, view) -> None:
        view._collection_service.get_years = AsyncMock(
            return_value=self.years_response([])
        )

        await view._load_years()

        assert view._years_menu.visible is False

    async def test_a_failed_read_hides_the_menu(self, view) -> None:
        view._collection_service.get_years = AsyncMock(return_value=None)

        await view._load_years()

        assert view._years_menu.visible is False

    async def test_the_active_year_is_checked(self, view) -> None:
        view._from_year.value = "1976"
        view._to_year.value = "1976"
        view._collection_service.get_years = AsyncMock(
            return_value=self.years_response(
                [
                    {"year": 1975, "series": 22, "owned": 20},
                    {"year": 1976, "series": 27, "owned": 27},
                ]
            )
        )

        await view._load_years()

        assert view._years_menu.items[1].checked is True

    def test_choosing_a_year_from_the_menu_filters_the_list(self, view) -> None:
        view.main_page.run_task.reset_mock()

        view._on_year_select(1976)

        assert view._from_year.value == "1976"
        assert view._to_year.value == "1976"
        assert view._year_filter == "1976-1976"
        assert view._page_number == 1
        tasks = [call.args[0] for call in view.main_page.run_task.call_args_list]
        assert view.load_series in tasks

    def test_choosing_the_active_year_clears_it(self, view) -> None:
        view._from_year.value = "1976"
        view._to_year.value = "1976"

        view._on_year_select(1976)

        assert view._from_year.value == ""
        assert view._to_year.value == ""

    async def test_a_menu_item_selects_its_year(self, view) -> None:
        view._collection_service.get_years = AsyncMock(
            return_value=self.years_response(
                [
                    {"year": 1975, "series": 22, "owned": 20},
                    {"year": 1976, "series": 27, "owned": 27},
                ]
            )
        )
        await view._load_years()
        view.main_page.run_task.reset_mock()

        view._years_menu.items[0].on_click(None)

        assert view._from_year.value == "1975"
        tasks = [call.args[0] for call in view.main_page.run_task.call_args_list]
        assert view.load_series in tasks

    def test_clearing_the_year_empties_the_boxes(self, view) -> None:
        view._on_year_select(None)

        assert view._from_year.value == ""
        assert view._to_year.value == ""
        assert view._year_filter == ""

    def test_one_year_is_the_year_both_boxes_name(self, view) -> None:
        view._from_year.value = "1976"
        view._to_year.value = "1976"

        assert view._single_year() == 1976

        view._to_year.value = "1980"

        assert view._single_year() is None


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


class TestValuationEntry(PageTest):
    """The collapsed bar is the door to the series valuation screen."""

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

    def test_the_bar_is_built_from_the_summary(self, view) -> None:
        view._valuation_summary = dict(self.SUMMARY)
        view._summary_band = MagicMock()

        view._build_valuation()

        assert view._valuation_bar.visible is True
        assert view._column.controls[1] is view._valuation_bar

    def test_opening_pushes_the_series_valuation_with_the_list_state(
        self, view
    ) -> None:
        view._valuation_summary = dict(self.SUMMARY)
        view._name_filter = "Isabel"
        view._year_filter = "1975-1980"
        view._sort_key = "name"
        view._completion = "open"
        view._page_number = 2
        view._page_size = 30
        view.main_page.run_task.reset_mock()

        view._open_valuation()

        expected = (
            "/collections/7/valuation/series?"
            + urlencode(
                {
                    "name": "Isabel",
                    "year": "1975-1980",
                    "sort": "name",
                    "completion": "open",
                    "page": 2,
                    "size": 30,
                }
            )
        )
        view.main_page.run_task.assert_called_once_with(
            view.main_page.push_route, expected
        )

    def test_an_empty_valuation_does_not_navigate(self, view) -> None:
        view._valuation_summary = dict(self.SUMMARY, physical_copies=0)
        view.main_page.run_task.reset_mock()

        view._open_valuation()

        view.main_page.run_task.assert_not_called()


class TestFilterColumns(PageTest):
    """The filter grid spans columns per breakpoint and removes fixed widths."""

    def test_the_controls_carry_the_responsive_columns(self, view) -> None:
        row = view._build_filters()

        assert row.controls == [
            view._name_field,
            view._from_year,
            view._to_year,
            view._sort,
            view._chips,
        ]
        assert view._name_field.col == CollectionSeriesPage.FILTER_COLUMNS["name"]
        assert view._from_year.col == CollectionSeriesPage.FILTER_COLUMNS["year"]
        assert view._to_year.col == CollectionSeriesPage.FILTER_COLUMNS["year"]
        assert view._sort.col == CollectionSeriesPage.FILTER_COLUMNS["sort"]
        assert view._chips.col == CollectionSeriesPage.FILTER_COLUMNS["chips"]

    def test_phone_spans(self) -> None:
        cols = CollectionSeriesPage.FILTER_COLUMNS

        assert cols["name"]["xs"] == 12
        assert cols["year"]["xs"] == 6
        assert cols["sort"]["xs"] == 12
        assert cols["chips"]["xs"] == 12

    def test_tablet_spans(self) -> None:
        cols = CollectionSeriesPage.FILTER_COLUMNS

        assert cols["name"]["md"] == 4
        assert cols["year"]["md"] == 2
        assert cols["sort"]["md"] == 4
        assert cols["chips"]["md"] == 12

    def test_desktop_spans_sum_to_twelve(self) -> None:
        cols = CollectionSeriesPage.FILTER_COLUMNS

        assert (
            cols["name"]["xl"]
            + cols["year"]["xl"] * 2
            + cols["sort"]["xl"]
            + cols["chips"]["xl"]
            == 12
        )

    def test_no_fixed_widths_remain_on_the_filters(self, view) -> None:
        view._build_filters()

        assert view._name_field.width is None
        assert view._from_year.width is None
        assert view._to_year.width is None
        assert view._sort.width is None
        assert view._name_field.expand is False
        assert view._from_year.expand is False
        assert view._to_year.expand is False
        assert view._sort.expand is False

    def test_chips_stay_on_one_row_in_their_cell(self, view) -> None:
        assert view._chips.content.wrap is not True


class MobilePageTest(PageTest):
    """A page built at 390 px so the incremental list is active."""

    WIDTH: float = 390

    @pytest.fixture
    def page(self) -> MagicMock:
        page = MagicMock(spec=ft.Page)
        page.width = self.WIDTH
        page.height = 844
        page.route = "/collections/7"
        page.query = {}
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
    def response(
        names: list[str],
        total: int = 65,
        page: int = 1,
        page_size: int = 20,
        start_id: int = 1,
    ) -> MagicMock:
        response = MagicMock()
        response.status_code = 200
        response.json.return_value = {
            "data": {
                "issues": [
                    PageTest.row(name) | {"id": start_id + index}
                    for index, name in enumerate(names)
                ],
                "pagination": {
                    "total": total,
                    "page": page,
                    "page_size": page_size,
                },
            }
        }
        return response


class TestIncrementalSetup(MobilePageTest):
    """Phones and tablets start incremental; desktop keeps the paginator."""

    def test_mobile_loading_shows_the_pinned_overlay(self, view) -> None:
        view._rows_column.controls = []
        view._empty_box.visible = False

        view._set_loading(True)

        assert view._loading.visible is False
        assert view.loading_feedback._bar.visible is True
        assert view.loading_feedback._chip.visible is True

    def test_it_is_incremental_and_hides_the_paginator(self, view) -> None:
        assert view._incremental is True
        assert view._pagination.visible is False
        assert view._load_more_footer.visible is False
        assert view._page_size == CollectionSeriesPage.INCREMENTAL_BATCH == 20
        assert view._page_number == 1
        assert view._rows_list.on_scroll == view._on_scroll
        assert view._rows_list.scroll_interval == SCROLL_EVENT_INTERVAL

    def test_desktop_stays_paginated(self) -> None:
        page = MagicMock(spec=ft.Page)
        page.width = 1440
        page.height = 900
        page.route = "/collections/7"
        page.overlay = []
        page.run_task = MagicMock()
        page.update = MagicMock()
        page.push_route = AsyncMock()
        view = CollectionSeriesPage(
            page, 7, collection_service=MagicMock(), item_service=MagicMock()
        )

        assert view._incremental is False
        assert view._page_size == view._list_state.size
        assert view._pagination.visible is False
        assert view._load_more_footer.visible is False

    def test_it_restores_filters_and_loaded_rows_from_the_route(self) -> None:
        page = MagicMock(spec=ft.Page)
        page.width = 390
        page.height = 844
        page.route = (
            "/collections/7?name=Isabel&year=1975-1980&sort=name"
            "&completion=open&loaded=40&scroll=420"
        )
        page.query = {}
        page.overlay = []
        page.run_task = MagicMock()
        page.update = MagicMock()
        page.push_route = AsyncMock()
        view = CollectionSeriesPage(
            page, 7, collection_service=MagicMock(), item_service=MagicMock()
        )

        assert view._name_filter == "Isabel"
        assert view._year_filter == "1975-1980"
        assert view._sort_key == "name"
        assert view._completion == "open"
        assert view._restore_loaded == 40
        assert view._restore_scroll == 420

    def test_mobile_keyboard_brackets_do_not_page(self, view) -> None:
        view._total = 100
        view._page_number = 1
        view.main_page.run_task.reset_mock()

        view._on_key(SimpleNamespace(key="]"))

        view.main_page.run_task.assert_not_called()

    def test_desktop_keyboard_brackets_still_page(self) -> None:
        page = MagicMock(spec=ft.Page)
        page.width = 1440
        page.height = 900
        page.route = "/collections/7"
        page.overlay = []
        page.run_task = MagicMock()
        page.update = MagicMock()
        page.push_route = AsyncMock()
        view = CollectionSeriesPage(
            page, 7, collection_service=MagicMock(), item_service=MagicMock()
        )
        view._total = 60
        view._page_number = 1
        view.main_page.run_task.reset_mock()

        view._on_key(SimpleNamespace(key="]"))

        view.main_page.run_task.assert_called_once_with(view._on_page_change, 2)


class TestIncrementalLoading(MobilePageTest):
    """The list grows batch by batch at the end of the scroll."""

    async def test_first_batch_paints_rows_and_footer(self, view) -> None:
        view._item_service.get_series = AsyncMock(
            return_value=self.response(["A", "B"], total=65)
        )

        await view.load_series()

        assert [row["name"] for row in view._rows_data] == ["A", "B"]
        assert len(view._rows_column.controls) == 2
        assert view._page_number == 1
        assert view._page_size == 20
        assert view._total == 65
        assert view._has_more is True
        assert view._load_more_footer.visible is True
        assert view._load_more_footer._button.visible is True
        assert view._load_more_footer._spinner.visible is False
        assert "2" in view._load_more_footer._status.value
        assert "65" in view._load_more_footer._status.value
        assert view._pagination.visible is False
        assert isinstance(
            view._rows_column.controls[0]._open_area.content, ft.Column
        )
        kwargs = view._item_service.get_series.await_args.kwargs
        assert kwargs["page"] == 1
        assert kwargs["page_size"] == 20

    async def test_next_batch_appends_without_replacing_rows(self, view) -> None:
        view._item_service.get_series = AsyncMock(
            side_effect=[
                self.response(["A", "B"], total=5, page=1),
                self.response(["C"], total=5, page=2, start_id=3),
            ]
        )
        await view.load_series()
        first_cards = list(view._rows_column.controls)

        await view._load_more()

        assert [row["name"] for row in view._rows_data] == ["A", "B", "C"]
        assert len(view._rows_column.controls) == 3
        assert view._rows_column.controls[:2] == first_cards
        assert view._page_number == 2
        assert view._has_more is True
        assert view._load_more_footer._button.visible is True
        assert view._item_service.get_series.await_args.kwargs["page"] == 2
        assert view._item_service.get_series.await_args.kwargs["page_size"] == 20

    async def test_the_last_batch_hides_the_footer(self, view) -> None:
        view._item_service.get_series = AsyncMock(
            return_value=self.response(["A", "B"], total=2, page=1)
        )

        await view.load_series()

        assert view._has_more is False
        assert view._load_more_footer.visible is False
        assert view._load_more_footer._button.visible is False

    async def test_a_failed_next_batch_keeps_the_rows_and_the_retry(self, view) -> None:
        view._item_service.get_series = AsyncMock(
            side_effect=[
                self.response(["A", "B"], total=5, page=1),
                None,
            ]
        )
        await view.load_series()

        assert await view._load_batch(reset=False) is False

        assert [row["name"] for row in view._rows_data] == ["A", "B"]
        assert len(view._rows_column.controls) == 2
        assert view._loading_more is False
        assert view._has_more is True
        assert view._load_more_footer.visible is True
        assert view._load_more_footer._button.visible is True
        assert view._error_box.visible is False

    async def test_a_failed_first_batch_shows_the_error(self, view) -> None:
        view._item_service.get_series = AsyncMock(return_value=None)

        await view.load_series()

        assert view._error_box.visible is True
        assert view._load_more_footer.visible is False
        assert view._pagination.visible is False

    async def test_duplicate_load_more_is_ignored(self, view) -> None:
        view._item_service.get_series = AsyncMock(
            return_value=self.response(["A"], total=5)
        )
        view._loading_more = True

        assert await view._load_batch(reset=False) is False

        view._item_service.get_series.assert_not_awaited()

    async def test_stale_answer_is_ignored(self, view) -> None:
        view._rows_data = [{"id": 99, "name": "Kept"}]

        async def slow(*args, **kwargs):
            view._generation += 1
            return self.response(["Late"], total=5)

        view._item_service.get_series = AsyncMock(side_effect=slow)

        assert await view._load_batch(reset=True) is False
        assert [row["id"] for row in view._rows_data] == [99]

    def test_scroll_near_the_end_schedules_the_next_batch(self, view) -> None:
        view._has_more = True
        view.main_page.run_task.reset_mock()

        view._on_scroll(
            SimpleNamespace(
                pixels=700, max_scroll_extent=1000, viewport_dimension=400
            )
        )

        view.main_page.run_task.assert_called_once_with(view._load_more)

    def test_scroll_far_from_the_end_does_nothing(self, view) -> None:
        view._has_more = True
        view.main_page.run_task.reset_mock()

        view._on_scroll(
            SimpleNamespace(
                pixels=100, max_scroll_extent=1000, viewport_dimension=400
            )
        )

        view.main_page.run_task.assert_not_called()

    def test_scroll_does_not_auto_update_the_page(self, view, mocker) -> None:
        disable = mocker.patch.object(ft.context, "disable_auto_update")

        view._on_scroll(
            SimpleNamespace(
                pixels=100, max_scroll_extent=1000, viewport_dimension=400
            )
        )

        disable.assert_called_once_with()

    def test_scroll_is_ignored_when_loading_or_finished(self, view) -> None:
        view._has_more = True
        view._loading_more = True
        view.main_page.run_task.reset_mock()
        event = SimpleNamespace(
            pixels=1000, max_scroll_extent=1000, viewport_dimension=400
        )

        view._on_scroll(event)

        view.main_page.run_task.assert_not_called()

    def test_scroll_is_ignored_on_desktop(self, view) -> None:
        view._incremental = False
        view._has_more = True
        view.main_page.run_task.reset_mock()

        view._on_scroll(
            SimpleNamespace(
                pixels=1000, max_scroll_extent=1000, viewport_dimension=400
            )
        )

        view.main_page.run_task.assert_not_called()

    def test_fallback_button_schedules_load_more(self, view) -> None:
        view.main_page.run_task.reset_mock()

        view._on_load_more_clicked(None)

        view.main_page.run_task.assert_called_once_with(view._load_more)

    async def test_a_filter_reset_replaces_the_accumulated_rows(self, view) -> None:
        view._item_service.get_series = AsyncMock(
            side_effect=[
                self.response(["A", "B"], total=5, page=1),
                self.response(["Only"], total=1, page=1),
            ]
        )
        await view.load_series()
        view._name_filter = "Only"

        await view.load_series()

        assert [row["name"] for row in view._rows_data] == ["Only"]
        assert len(view._rows_column.controls) == 1
        assert view._page_number == 1
        assert view._total == 1
        assert view._has_more is False
        assert view._load_more_footer.visible is False

    async def test_rows_are_not_keyed_so_hover_survives_a_reset(self, view) -> None:
        view._item_service.get_series = AsyncMock(
            side_effect=[
                self.response(["A", "B"], total=5, page=1),
                self.response(["A"], total=1, page=1),
            ]
        )
        await view.load_series()
        view._name_filter = "A"
        await view.load_series()

        cards = view._rows_column.controls
        assert len(cards) == 1
        assert cards[0].key is None

    async def test_scroll_does_not_load_more_while_a_reset_is_in_flight(
        self, view
    ) -> None:
        release = asyncio.Event()
        started = asyncio.Event()

        async def slow(*args, **kwargs):
            started.set()
            await release.wait()
            return self.response(["A"], total=5, page=1)

        view._item_service.get_series = AsyncMock(side_effect=slow)
        view._has_more = True
        view.main_page.run_task.reset_mock()

        task = asyncio.create_task(view.load_series())
        await started.wait()

        assert view._has_more is False
        assert view._load_more_footer.visible is False
        view._on_scroll(
            SimpleNamespace(
                pixels=900, max_scroll_extent=1000, viewport_dimension=400
            )
        )
        view.main_page.run_task.assert_not_called()

        release.set()
        await task
        assert view._has_more is True
        assert view._load_more_footer.visible is True

    async def test_loaded_state_restores_a_bigger_first_batch(self) -> None:
        page = MagicMock(spec=ft.Page)
        page.width = 390
        page.height = 844
        page.route = "/collections/7?loaded=40"
        page.query = {}
        page.overlay = []
        page.run_task = MagicMock()
        page.update = MagicMock()
        page.push_route = AsyncMock()
        view = CollectionSeriesPage(
            page, 7, collection_service=MagicMock(), item_service=MagicMock()
        )
        view._item_service.get_series = AsyncMock(
            return_value=self.response([], total=65, page=1, page_size=40)
        )

        await view.load_series()

        assert view._restore_loaded == 0
        assert view._item_service.get_series.await_args.kwargs["page_size"] == 40
        assert view._page_number == 1

    async def test_scroll_offset_is_restored_after_the_first_batch(self) -> None:
        page = MagicMock(spec=ft.Page)
        page.width = 390
        page.height = 844
        page.route = "/collections/7?loaded=40&scroll=420"
        page.query = {}
        page.overlay = []
        page.run_task = MagicMock()
        page.update = MagicMock()
        page.push_route = AsyncMock()
        view = CollectionSeriesPage(
            page, 7, collection_service=MagicMock(), item_service=MagicMock()
        )
        view._item_service.get_series = AsyncMock(
            return_value=self.response(["A", "B"], total=65, page_size=40)
        )
        view._rows_list.scroll_to = AsyncMock()

        await view.load_series()

        view._rows_list.scroll_to.assert_awaited_once_with(offset=420)
        assert view._restore_scroll == 0
        assert view._scroll_offset == 420.0

    def test_scroll_offset_is_tracked_even_when_no_more_batches(self, view) -> None:
        view._has_more = False
        view.main_page.run_task.reset_mock()

        view._on_scroll(
            SimpleNamespace(
                pixels=430, max_scroll_extent=1000, viewport_dimension=400
            )
        )

        assert view._scroll_offset == 430.0
        view.main_page.run_task.assert_not_called()

    async def test_pushed_detail_route_carries_filters_and_loaded_rows(self, view) -> None:
        view._name_filter = "Isabel"
        view._completion = "open"
        view._rows_data = [{"id": 1}, {"id": 2}, {"id": 3}]
        view._page_number = 2
        view._scroll_offset = 640.0

        await view._push_issue(3)

        url = view.main_page.push_route.await_args.args[0]
        split = urlsplit(url)
        assert split.path == "/collections/7/issues/3"
        token = parse_qs(split.query)["back"][0]
        back = CollectionListState.decode_route(token)
        state = CollectionListState.from_route(back)
        assert state.name == "Isabel"
        assert state.completion == "open"
        assert state.loaded == 3
        assert state.scroll == 640
        assert state.size == view._desktop_page_size

    async def test_resizing_switches_between_modes_and_reloads(self, view) -> None:
        view._item_service.get_series = AsyncMock(
            return_value=self.response(["A"], total=1, page_size=15)
        )
        await view.load_series()
        view._loaded_once = True
        view.main_page.run_task.reset_mock()

        view._change_loading_mode(False)

        assert view._incremental is False
        assert view._page_size == view._desktop_page_size
        assert view._rows_data == []
        view.main_page.run_task.assert_called_once_with(view.load_series)


class TestPhoneFilters(MobilePageTest):
    """Phones move every filter, including the pills, into the sheet."""

    def test_phone_puts_every_filter_in_the_sheet(self, view) -> None:
        assert view._sheet_form.controls == [
            view._name_field,
            view._from_year,
            view._to_year,
            view._sort,
            view._chips,
        ]
        assert view._filters.controls == []
        assert view._filters_host.content is None

    def test_desktop_keeps_all_five_controls_in_the_band(self) -> None:
        page = MagicMock(spec=ft.Page)
        page.width = 1440
        page.height = 900
        page.route = "/collections/7"
        page.overlay = []
        page.run_task = MagicMock()
        page.update = MagicMock()
        page.push_route = AsyncMock()
        view = CollectionSeriesPage(
            page, 7, collection_service=MagicMock(), item_service=MagicMock()
        )

        assert view._filters.controls == [
            view._name_field,
            view._from_year,
            view._to_year,
            view._sort,
            view._chips,
        ]
        assert view._sheet_form.controls == []
        assert view._filters_host.content is view._filters

    def test_resizing_moves_the_controls_without_duplicating_them(
        self, view
    ) -> None:
        view.apply_viewport(1440, 900)

        assert view._sheet_form.controls == []
        assert view._filters_host.content is view._filters
        assert view._filters.controls == [
            view._name_field,
            view._from_year,
            view._to_year,
            view._sort,
            view._chips,
        ]

        view.apply_viewport(390, 844)

        assert view._filters.controls == []
        assert view._sheet_form.controls == [
            view._name_field,
            view._from_year,
            view._to_year,
            view._sort,
            view._chips,
        ]
        assert view._filters_host.content is None

        view.apply_viewport(1440, 900)

        assert view._filters_host.content is view._filters
        assert view._filters.controls == [
            view._name_field,
            view._from_year,
            view._to_year,
            view._sort,
            view._chips,
        ]
        assert view._sheet_form.controls == []

    def test_phone_hides_the_valuation_bar_and_shows_its_band_link(
        self, view
    ) -> None:
        view._valuation_summary = {
            "value": "1830.00",
            "paid": "1245.50",
            "difference": "584.50",
            "valued": 72,
            "physical_copies": 84,
            "unvalued": 12,
        }

        view._build_valuation()

        assert view._valuation_bar.visible is False
        assert view._valuation_link.visible is True
        assert view._column.spacing == 12

    async def test_the_band_actions_carry_filters_and_valuation(
        self, view
    ) -> None:
        response = MagicMock()
        response.status_code = 200
        response.json.return_value = {
            "data": [
                {
                    "id": 7,
                    "name": "Isabel II",
                    "series": 3,
                    "stamps": 9,
                    "total": 9,
                    "open": 1,
                    "complete": 2,
                }
            ]
        }
        view._collection_service.get_collections = AsyncMock(return_value=response)
        view._valuation_summary = {
            "value": "1830.00",
            "paid": "1245.50",
            "difference": "584.50",
            "valued": 72,
            "physical_copies": 84,
            "unvalued": 12,
        }
        view._valuation_service = MagicMock()
        view._valuation_service.summary = AsyncMock(
            return_value=MagicMock(
                status_code=200,
                json=MagicMock(return_value={"data": view._valuation_summary}),
            )
        )

        await view._load_collection()

        row = view._summary_band._actions_row
        assert view._summary_band.content.controls[-1] is row
        assert row.controls[0] is view._filter_button
        assert view._valuation_link in row.controls
        assert not hasattr(view._summary_band, "_detail_button")

    def test_the_buttons_open_the_sheet_and_the_valuation(self, view) -> None:
        assert view._filter_button.on_click == view._open_filters
        assert view._valuation_link.on_click == view._open_valuation

    def test_active_hidden_filters_are_counted_in_the_button(self, view) -> None:
        view._name_filter = "Isabel"
        view._year_filter = "1975-1980"
        view._sort_key = "name"
        view._completion = "open"

        view._update_filter_button()

        assert view._filter_button.content.value == _(
            "collections.filters_active", count=4
        )
