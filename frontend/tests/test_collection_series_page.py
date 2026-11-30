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
from components.constants import PAGE_SCROLL_GUTTER
from core.collection_names import CollectionNames
from components.form.dropdown import Dropdown as HouseDropdown
from core.translations import _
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

    def test_the_rows_are_the_only_scrolling_list(self, view) -> None:
        column = view.content_area.content
        rows = view._rows_list

        assert isinstance(rows, ft.ListView)
        assert rows.expand is True
        assert rows.padding.right == PAGE_SCROLL_GUTTER
        assert rows is column.controls[1]

    def test_the_states_live_inside_the_list(self, view) -> None:
        controls = view._rows_list.controls

        assert view._loading in controls
        assert view._error_box in controls
        assert view._empty_box in controls
        assert view._rows_box in controls

    def test_the_paginator_is_a_sibling_of_the_list(self, view) -> None:
        column = view.content_area.content

        assert view._pagination not in view._rows_list.controls
        assert column.controls[2] is view._pagination
        assert view._pagination.margin == 0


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
