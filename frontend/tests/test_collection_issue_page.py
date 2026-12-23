"""Tests for the series detail screen (plan step B4).

`ft.View` cannot be built in the suite, so the page is built on a mocked `ft.Page`.
What is checked here is the constructor, the summary label, the render of the series
and the mapping of the write answers; the rest is checked by hand.
"""

from types import SimpleNamespace
from typing import Optional
from unittest.mock import AsyncMock, MagicMock, patch

import flet as ft
import pytest

from core.collection_names import CollectionNames
from core.collection_state import CollectionListState
from core.edit_mode import EditMode
from core.translations import _
from components.table.issue_detail.issue_specs_grid import IssueSpecsGrid
from pages.collection.collection_issue_page import CollectionIssuePage


class Details:
    """The detail payload the endpoint returns."""

    @staticmethod
    def issue() -> dict:
        return {
            "id": 3,
            "year": "1850",
            "date": "1850-01-01",
            "name": "Isabel II",
            "country": "España",
            "stamp_type": "Sello",
            "print_type": "Litografía",
            "printer": "Fábrica Nacional",
            "artist": "Bartolomé Coromina",
            "paper_type": "Estucado",
            "perforation": "Sin dentar",
            "total_printed": 5000000,
            "market_value_mnh": "37500.00",
            "market_value_used": "2250.00",
            "description": "…",
            "note": None,
        }

    @staticmethod
    def stamp(with_item: bool) -> dict:
        return {
            "id": 10 if with_item else 11,
            "name": "6 cuartos",
            "edifil_code": "1",
            "fesofi_code": "0001" if with_item else "0002",
            "face_value": "6 cuartos",
            "colors": ["Negro"],
            "market_value_mnh": "300.00",
            "market_value_used": "30.00",
            "item": {
                "id": 4,
                "condition_type": {"id": 1, "name": "Mint"},
                "location": {"id": 2, "name": "Album 1"},
                "quantity": 2,
                "price_paid": "120.00",
                "acquisition_date": "2024-03-12",
                "note": None,
            }
            if with_item
            else None,
        }

    @classmethod
    def payload(cls, neighbours: dict = None) -> dict:
        return {
            "issue": cls.issue(),
            "stamps": [cls.stamp(True), cls.stamp(False)],
            "summary": {"owned": 1, "total": 2, "paid": "120.00"},
            "neighbours": neighbours,
        }


class PageTest:
    """A page built on a mocked `ft.Page`."""

    @pytest.fixture
    def page(self) -> MagicMock:
        page = MagicMock(spec=ft.Page)
        page.route = "/collections/7/issues/3"
        page.overlay = []
        page.run_task = MagicMock()
        page.update = MagicMock()
        page.push_route = AsyncMock()
        return page

    @pytest.fixture
    def view(self, page) -> CollectionIssuePage:
        return CollectionIssuePage(
            page,
            7,
            3,
            collection_service=MagicMock(),
            item_service=MagicMock(),
        )


class TestConstruction(PageTest):
    """The page builds for the pair of ids."""

    def test_it_builds_for_the_series(self, view):
        assert view._collection_id == 7
        assert view._issue_id == 3

    def test_the_page_does_not_scroll(self, view) -> None:
        content = view.content_area.content

        assert isinstance(content, ft.Column)
        assert content.scroll is None

    def test_only_the_stamps_scroll(self, view) -> None:
        stamps = view._stamps_list

        assert isinstance(stamps, ft.ListView)
        assert stamps.expand is True
        assert stamps.padding.right == 0
        assert stamps.scroll == ft.ScrollMode.AUTO
        assert view._cards_row in stamps.controls
        assert view._empty_text in stamps.controls

    def test_the_fixed_parts_are_siblings_of_the_list(self, view) -> None:
        with patch(
            "components.collection.collection_stamp_card.os.path.exists",
            return_value=False,
        ):
            view._render(Details.payload())

        controls = view._detail_box.controls
        assert controls[-1] is view._stamps_list
        assert view._stamps_list not in controls[:-1]

    def test_the_header_carries_the_menu_and_the_path(self, view):
        assert len(view.header.left_area.controls) == 1
        assert view.header.center_area.controls == [view._crumbs]


class TestSummary(PageTest):
    """`3 of 5 stamps · Paid €315.00`, from the locale keys."""

    def test_it_passes_the_three_figures(self, mocker):
        mocker.patch(
            "pages.collection.collection_issue_page._",
            side_effect=lambda key, **values: (
                f"{key}:{values.get('owned')}/{values.get('total')}"
            ),
        )

        label = CollectionIssuePage.summary_label(1, 2, "120.00", "en")

        assert label.startswith("collections.progress:1/2")
        assert "120.00" in label


class TestRender(PageTest):
    """The read-only series and one card per stamp."""

    def test_it_paints_the_series_and_its_stamps(self, view, mocker):
        mocker.patch(
            "pages.collection.collection_issue_page._",
            side_effect=lambda key, **values: (
                f"{key}:{values.get('owned')}/{values.get('total')}"
            ),
        )

        view._render(Details.payload())

        assert len(view._cards) == 2
        assert view._cards[0].item is not None
        assert view._cards[1].item is None
        assert view._detail_box.visible is True
        assert view._crumbs.text(2) == "Isabel II"

    def test_the_summary_follows_the_cards(self, view, mocker):
        mocker.patch(
            "pages.collection.collection_issue_page._",
            side_effect=lambda key, **values: (
                f"{key}:{values.get('owned')}/{values.get('total')}"
            ),
        )
        view._render(Details.payload())

        view._cards[0].set_item(None)

        assert view._summary_text.value.startswith("collections.progress:0/2")

    def test_desktop_keeps_the_full_specs_grid(self, view) -> None:
        view._render(Details.payload())

        controls = view._detail_box.controls
        assert controls[1] is view._specs_grid
        assert view._info_card not in controls
        assert view._info_sheet is not None


class TestLayout(PageTest):
    """The stamps section of the mockup: a head and two cards per row."""

    def test_the_head_does_not_align_by_baseline(self, view):
        """`BASELINE` needs a `textBaseline` Flet does not send and collapses the page."""
        head = view._stamps_head()

        assert head.content.vertical_alignment is not ft.CrossAxisAlignment.BASELINE
        assert head.content.controls[0].value == _("collections.stamps_section")

    def test_the_cards_are_a_two_column_grid(self, view):
        view._render(Details.payload())

        cards = view._cards_row

        assert isinstance(cards, ft.ResponsiveRow)
        assert len(cards.controls) == 2
        assert all(
            card.col[ft.ResponsiveRowBreakpoint.LG] == 6 for card in cards.controls
        )


class TestNeighbours(PageTest):
    """The arrows walk the collection's list, in its order."""

    def test_the_position_and_both_arrows(self, view):
        view._render(
            Details.payload(
                {"position": 2, "total": 5, "previous": 1, "next": 3}
            )
        )

        assert view._position_text.value == "2 / 5"
        assert view._previous_button.disabled is False
        assert view._next_button.disabled is False

    def test_the_first_series_has_no_previous(self, view):
        view._render(
            Details.payload(
                {"position": 1, "total": 5, "previous": None, "next": 2}
            )
        )

        assert view._previous_button.disabled is True
        assert view._next_button.disabled is False

    def test_without_neighbours_the_arrows_are_hidden(self, view):
        """The catalogue reader has no list behind it."""
        view._render(Details.payload())

        assert view._previous_button.visible is False
        assert view._next_button.visible is False

    def test_an_arrow_opens_the_neighbour(self, view, page):
        view._render(
            Details.payload(
                {"position": 2, "total": 5, "previous": 1, "next": 3}
            )
        )

        view._go_next(None)

        assert page.run_task.called
        assert page.run_task.call_args.args[0].__name__.endswith("__push_series")
        assert page.run_task.call_args.args[1] == 3


class TestRememberedName(PageTest):
    """The collection's name is not asked for again when it is known."""

    def test_the_crumbs_start_filled(self, page):
        CollectionNames.remember(7, "Test")

        view = CollectionIssuePage(
            page, 7, 3, collection_service=MagicMock(), item_service=MagicMock()
        )

        assert view._crumbs.text(1) == "Test"

    async def test_a_known_name_costs_no_request(self, view):
        CollectionNames.remember(7, "Test")

        await view._load_collection_name()

        view._collection_service.get_collections.assert_not_called()
        assert view._collection_name == "Test"

    async def test_a_loaded_name_is_kept_for_the_next_screen(self, view):
        response = MagicMock()
        response.status_code = 200
        response.json.return_value = {"data": [{"id": 7, "name": "Test"}]}
        view._collection_service.get_collections = AsyncMock(return_value=response)

        await view._load_collection_name()

        assert CollectionNames.get(7) == "Test"


class Head:
    """The date line the series' actions share (plan D2b, variant C)."""

    @staticmethod
    def date_line(header: ft.Container) -> ft.Row:
        return header.content.controls[0]


class TestKeyboard(PageTest):
    """`[` and `]` walk the collection's series, as the arrows do (2026-11-30)."""

    @staticmethod
    def key(name: str, alt: bool = False) -> MagicMock:
        return MagicMock(key=name, alt=alt, ctrl=alt, shift=False, meta=False)

    @pytest.fixture(autouse=True)
    def painted(self, view) -> None:
        """The rendered page starts on the series in the middle of its list."""
        with patch(
            "components.collection.collection_stamp_card.os.path.exists",
            return_value=False,
        ):
            view._render(
                Details.payload({"previous": 2, "next": 4, "position": 2, "total": 5})
            )
        view.main_page.run_task.reset_mock()

    def test_the_page_holds_the_handler(self, view, page) -> None:
        assert page.on_keyboard_event == view._on_key

    def test_the_right_bracket_opens_the_next_series(self, view) -> None:
        view._on_key(self.key("]"))

        view.main_page.run_task.assert_called_once()
        assert view.main_page.run_task.call_args.args[1] == 4

    def test_the_left_bracket_opens_the_previous_one(self, view) -> None:
        view._on_key(self.key("["))

        view.main_page.run_task.assert_called_once()
        assert view.main_page.run_task.call_args.args[1] == 2

    def test_a_spanish_keyboard_sends_altgr(self, view) -> None:
        view._on_key(self.key("]", alt=True))

        view.main_page.run_task.assert_called_once()
        assert view.main_page.run_task.call_args.args[1] == 4

    def test_the_last_series_has_nothing_after_it(self, view) -> None:
        with patch(
            "components.collection.collection_stamp_card.os.path.exists",
            return_value=False,
        ):
            view._render(Details.payload({"previous": 2, "next": None}))

        view._on_key(self.key("]"))

        view.main_page.run_task.assert_not_called()

    def test_another_key_does_nothing(self, view) -> None:
        view._on_key(self.key("a"))

        view.main_page.run_task.assert_not_called()

    def test_a_copy_being_edited_keeps_its_brackets(self, view) -> None:
        view._cards[0]._editing = True

        view._on_key(self.key("]"))

        view.main_page.run_task.assert_not_called()

    def test_escape_leaves_for_the_collections_series(self, view) -> None:
        view._on_key(self.key("Escape"))

        args = view.main_page.run_task.call_args.args
        assert args[1] == "/collections/7"

    def test_escape_closes_the_dialog_instead_of_leaving(self, view) -> None:
        dialog = MagicMock()
        dialog.open = True
        view.main_page.overlay = [dialog]

        view._on_key(self.key("Escape"))

        assert dialog.open is False
        view.main_page.run_task.assert_not_called()

    def test_escape_keeps_the_cursor_in_the_copy_form(self, view) -> None:
        view._cards[0]._editing = True

        view._on_key(self.key("Escape"))

        view.main_page.run_task.assert_not_called()

    def test_an_open_dialog_keeps_its_brackets(self, view) -> None:
        dialog = MagicMock()
        dialog.open = True
        view.main_page.overlay = [dialog]

        view._on_key(self.key("]"))

        view.main_page.run_task.assert_not_called()


class TestInPlaceNavigation(PageTest):
    """Another series of the same collection keeps the frame (2026-11-30).

    The router asks `takes_route` before rebuilding; when it says yes, only the
    body travels, which is what the series list does when a filter runs.
    """

    @staticmethod
    def response(payload: dict = None) -> MagicMock:
        response = MagicMock()
        response.status_code = 200
        response.json.return_value = {"data": payload or Details.payload()}
        return response

    @pytest.fixture(autouse=True)
    def no_pictures(self) -> None:
        with patch(
            "components.collection.collection_stamp_card.os.path.exists",
            return_value=False,
        ):
            yield

    def test_it_takes_another_series_of_its_collection(self, view) -> None:
        assert view.takes_route("/collections/7/issues/4") is True

    def test_another_collection_is_somebody_elses_route(self, view) -> None:
        assert view.takes_route("/collections/8/issues/4") is False

    def test_the_series_on_screen_is_not_a_move(self, view) -> None:
        assert view.takes_route("/collections/7/issues/3") is False

    def test_a_list_route_is_not_its_route(self, view) -> None:
        assert view.takes_route("/collections/7") is False

    def test_a_route_it_cannot_read_is_not_its_route(self, view) -> None:
        assert view.takes_route("/somewhere") is False

    async def test_the_new_series_arrives_in_the_same_frame(
        self, view, page
    ) -> None:
        view._item_service.get_issue = AsyncMock(return_value=self.response())
        view._render(Details.payload())

        await view.open_route("/collections/7/issues/4")

        view._item_service.get_issue.assert_awaited_once_with(7, 4)
        assert view._issue_id == 4
        assert view.route == "/collections/7/issues/4"
        assert view._detail_box.visible is True
        assert view._detail_box.opacity == 1.0

    async def test_the_body_fades_instead_of_showing_a_bar(self, view) -> None:
        """The move is a dim of what is on screen, not a blank body and a bar."""
        view._render(Details.payload())
        seen: dict = {}

        async def travelling(collection_id: int, issue_id: int) -> MagicMock:
            seen["opacity"] = view._detail_box.opacity
            seen["bar"] = view._loading.visible
            return self.response()

        view._item_service.get_issue = travelling

        await view.open_route("/collections/7/issues/4")

        assert seen["opacity"] == CollectionIssuePage.LOADING_DIM
        assert seen["bar"] is False

    async def test_the_stamps_go_back_to_the_top(self, view) -> None:
        """The new series does not start where the previous one was read."""
        view._item_service.get_issue = AsyncMock(return_value=self.response())
        view._render(Details.payload())
        view._scroll_stamps_to_top = AsyncMock()

        await view.open_route("/collections/7/issues/4")

        view._scroll_stamps_to_top.assert_awaited_once()

    async def test_a_failed_move_offers_the_retry_and_keeps_the_new_id(
        self, view
    ) -> None:
        view._item_service.get_issue = AsyncMock(return_value=None)
        view._render(Details.payload())

        await view.open_route("/collections/7/issues/4")

        assert view._issue_id == 4
        assert view._error_box.visible is True
        assert view._detail_box.visible is False
        assert view._loading.visible is False


class TestRemoveSeries(PageTest):
    """The bin and the arrows share the date line, and the dialog is the shared one."""

    def test_the_bin_travels_with_the_date_line(self, view):
        view._render(Details.payload())

        assert view._remove_button in Head.date_line(view._detail_box.controls[0]).controls

    def test_the_arrows_and_the_counter_travel_with_it(self, view):
        view._render(Details.payload())

        controls = Head.date_line(view._detail_box.controls[0]).controls
        assert view._previous_button in controls
        assert view._position_text in controls
        assert view._next_button in controls

    def test_there_is_no_footer_any_more(self, view) -> None:
        view._render(Details.payload())

        assert not hasattr(view, "_footer")
        assert view._detail_box.controls[-1] is view._stamps_list

    def test_the_name_lives_only_in_the_breadcrumb(self, view) -> None:
        view._render(Details.payload())
        header = view._detail_box.controls[0]

        assert header._hide_name is True
        assert header.content.controls[0] is not header._name_container

    def test_the_read_only_badge_goes_with_the_date(self, view):
        view._render(Details.payload())
        controls = Head.date_line(view._detail_box.controls[0]).controls

        # The date and the three pills come first, then the spacer pushes the
        # chip and the actions to the right.
        assert controls[2].expand is True
        assert controls[3].content.value == _("collections.catalogue_readonly_short")
        assert controls[3].tooltip == _("collections.catalogue_readonly")

    def test_the_bin_opens_the_shared_dialog(self, view, mocker):
        EditMode.is_editing = True
        dialog = mocker.patch(
            "pages.collection.collection_issue_page.RemoveSeriesDialog"
        )
        view._crumbs.set_text(2, "Isabel II")
        view._owned_copies = 5

        view._ask_remove_series(None)

        dialog.assert_called_once()
        assert dialog.call_args.args[2] == 7
        assert dialog.call_args.args[3] == 3
        assert dialog.call_args.kwargs["name"] == "Isabel II"
        assert dialog.call_args.kwargs["count"] == 5
        dialog.return_value.show.assert_called_once_with()

    async def test_removing_says_what_left_and_goes_back(self, view, page):
        view.show_notification = AsyncMock()

        await view._say_removed(3)

        page.push_route.assert_awaited_once_with("/collections/7")


class TestWrites(PageTest):
    """The page maps the API's answers without inventing anything."""

    @pytest.fixture(autouse=True)
    def _edit_mode(self) -> None:
        EditMode.is_editing = True

    async def test_a_save_returns_the_item(self, view):
        response = MagicMock()
        response.status_code = 200
        response.json.return_value = {"data": {"id": 4, "quantity": 3}}
        view._item_service.update_item = AsyncMock(return_value=response)

        saved = await view._save_item({}, 4, {"quantity": 3})

        assert saved == {"id": 4, "quantity": 3}

    async def test_an_add_returns_the_new_item(self, view):
        response = MagicMock()
        response.status_code = 201
        response.json.return_value = {"data": {"id": 5}}
        view._item_service.add_item = AsyncMock(return_value=response)

        added = await view._add_item({"id": 11})

        assert added == {"id": 5}

    async def test_a_duplicate_reloads_the_detail(self, view):
        response = MagicMock()
        response.status_code = 409
        view._item_service.add_item = AsyncMock(return_value=response)
        view._load_detail = AsyncMock()

        added = await view._add_item({"id": 11})

        assert added is None
        view._load_detail.assert_awaited_once_with()

    async def test_a_remove_answers_whether_it_worked(self, view):
        response = MagicMock()
        response.status_code = 200
        view._item_service.delete_item = AsyncMock(return_value=response)

        assert await view._remove_item(4) is True

class TestEditMode(PageTest):
    """View mode hides the detail's editors; edit mode restores them in place."""

    @staticmethod
    def render(view: CollectionIssuePage) -> None:
        with patch(
            "components.collection.collection_stamp_card.os.path.exists",
            return_value=False,
        ):
            view._render(Details.payload())

    def test_view_mode_hides_the_bin_and_copy_actions(self, view) -> None:
        self.render(view)

        assert view._remove_button.visible is False
        assert all(card._action_icons == [] for card in view._cards)
        assert view._cards[0].item is not None
        assert view._cards[1].item is None

    def test_edit_mode_restores_controls_in_place(self, view, page) -> None:
        self.render(view)
        cards = list(view._cards)
        page.update.reset_mock()

        view.apply_edit_mode(True)

        assert view._remove_button.visible is True
        assert view._cards == cards
        assert [icon.icon for icon in cards[0]._action_icons] == [
            ft.Icons.EDIT,
            ft.Icons.DELETE,
        ]
        assert [icon.icon for icon in cards[1]._action_icons] == [ft.Icons.ADD]
        page.update.assert_called_once()

        view.apply_edit_mode(False)

        assert view._remove_button.visible is False
        assert all(card._action_icons == [] for card in cards)
        assert view._cards == cards

    def test_entering_view_closes_an_open_copy_form(self, view) -> None:
        self.render(view)
        view.apply_edit_mode(True)
        card = view._cards[0]
        card._start_edit(None)
        assert card.editing is True

        view.apply_edit_mode(False)

        assert card.editing is False
        assert card._action_icons == []

    def test_view_mode_guards_remove_series(self, view, mocker) -> None:
        dialog = mocker.patch(
            "pages.collection.collection_issue_page.RemoveSeriesDialog"
        )

        view._ask_remove_series(None)

        dialog.assert_not_called()

    async def test_view_mode_guards_every_write(self, view) -> None:
        view._item_service.update_item = AsyncMock()
        view._item_service.add_item = AsyncMock()
        view._item_service.delete_item = AsyncMock()

        assert await view._save_item({}, 4, {"quantity": 3}) is None
        assert await view._add_item({"id": 11}) is None
        assert await view._remove_item(4) is False

        view._item_service.update_item.assert_not_awaited()
        view._item_service.add_item.assert_not_awaited()
        view._item_service.delete_item.assert_not_awaited()


class TestBackToValuation(PageTest):
    """Opening a series from a valuation screen keeps the way back."""

    BACK = (
        "/collections/7/valuation/stamps?"
        "name=Isabel&year=1975-1980&sort=name&completion=open&page=2&size=30"
    )

    @pytest.fixture
    def valuation_page(self, page) -> CollectionIssuePage:
        page.route = (
            "/collections/7/issues/3?back="
            + CollectionListState.encode_route(self.BACK)
        )
        return CollectionIssuePage(
            page,
            7,
            3,
            collection_service=MagicMock(),
            item_service=MagicMock(),
        )

    def test_it_adds_a_valuation_step(self, valuation_page) -> None:
        assert valuation_page._crumbs.text(2) == _("collections.valuation")

    def test_back_goes_to_the_valuation_screen(self, valuation_page) -> None:
        valuation_page._back_to_series()

        valuation_page.main_page.run_task.assert_called()
        assert valuation_page.main_page.run_task.call_args.args[1].startswith(
            "/collections/7/valuation/stamps?"
        )

    def test_moving_to_another_series_keeps_the_way_back(
        self, valuation_page
    ) -> None:
        route = valuation_page.series_route(5)

        assert route.startswith("/collections/7/issues/5")
        assert "back=" in route


class TestBackToSeriesList(PageTest):
    """Opening a series from the incremental list keeps filters and rows."""

    BACK = (
        "/collections/7?name=Isabel&year=1975-1980&sort=name"
        "&completion=open&page=1&size=5&loaded=40"
    )

    @pytest.fixture
    def list_page(self, page) -> CollectionIssuePage:
        page.route = (
            "/collections/7/issues/3?back="
            + CollectionListState.encode_route(self.BACK)
        )
        return CollectionIssuePage(
            page,
            7,
            3,
            collection_service=MagicMock(),
            item_service=MagicMock(),
        )

    def test_the_valuation_step_is_not_added(self, list_page) -> None:
        assert list_page._valuation_back is False
        assert list_page._crumbs.text(2) != _("collections.valuation")

    def test_back_returns_to_the_filtered_list(self, list_page) -> None:
        list_page._back_to_series()

        list_page.main_page.run_task.assert_called()
        assert list_page.main_page.run_task.call_args.args[1] == self.BACK

    async def test_the_collection_crumb_keeps_the_list_state(
        self, list_page
    ) -> None:
        await list_page._go_collections_parent(None)

        list_page.main_page.push_route.assert_awaited_once_with(self.BACK)

    def test_moving_to_another_series_keeps_the_list_back_route(
        self, list_page
    ) -> None:
        route = list_page.series_route(5)

        assert route.startswith("/collections/7/issues/5")
        assert "back=" in route

    def test_a_foreign_back_route_is_ignored(self, page) -> None:
        page.route = (
            "/collections/7/issues/3?back="
            + CollectionListState.encode_route("/stamps/9")
        )

        view = CollectionIssuePage(
            page,
            7,
            3,
            collection_service=MagicMock(),
            item_service=MagicMock(),
        )

        assert view._back_route is None
        assert view._valuation_back is False


class MobilePageTest(PageTest):
    """A detail page built at 390 px so the single scroll is active."""

    @pytest.fixture
    def page(self) -> MagicMock:
        page = MagicMock(spec=ft.Page)
        page.width = 390
        page.height = 844
        page.route = "/collections/7/issues/3"
        page.overlay = []
        page.run_task = MagicMock()
        page.update = MagicMock()
        page.push_route = AsyncMock()
        return page

    @pytest.fixture
    def view(self, page) -> CollectionIssuePage:
        return CollectionIssuePage(
            page,
            7,
            3,
            collection_service=MagicMock(),
            item_service=MagicMock(),
        )


class TestResponsiveLayout(MobilePageTest):
    """Phones/tablets scroll the whole detail; desktop keeps only stamps."""

    def test_mobile_starts_compact_with_a_scrolling_detail(self, view) -> None:
        assert view._compact is True
        assert view._detail_box.scroll == ft.ScrollMode.AUTO
        assert view._remove_button.width == 44
        assert view._previous_button.width == 44
        assert view._next_button.width == 44
        assert view._swipe_detector.content is view._detail_box
        assert view._swipe_detector in view.content_area.content.controls
        assert view._detail_box not in view.content_area.content.controls
        assert view._swipe_detector.on_horizontal_drag_start == view._on_swipe_start
        assert view._swipe_detector.on_horizontal_drag_update == view._on_swipe_update
        assert view._swipe_detector.on_horizontal_drag_end == view._on_swipe_end

    def test_mobile_renders_header_specs_head_and_cards_in_one_column(
        self, view
    ) -> None:
        with patch(
            "components.collection.collection_stamp_card.os.path.exists",
            return_value=False,
        ):
            view._render(
                Details.payload(
                    {"previous": 2, "next": 4, "position": 2, "total": 5}
                )
            )

        controls = view._detail_box.controls
        assert controls == [
            view._header_section,
            view._info_card,
            view._stamps_head_box,
            view._empty_text,
            view._cards_row,
        ]
        assert view._specs_grid not in controls
        assert view._stamps_list not in controls
        assert view._cards_row not in view._stamps_list.controls
        assert view._header_section._viewport.is_phone
        assert view._header_section.content.controls[2].controls == [
            view._previous_button,
            view._position_text,
            view._next_button,
            view._remove_button,
        ]
        assert all(card._compact for card in view._cards)
        assert all(card._plate.width == 108 for card in view._cards)

    def test_phone_basic_card_opens_the_full_record_sheet(self, view) -> None:
        view._render(Details.payload())
        view.main_page.show_dialog = MagicMock()

        assert view._detail_box.controls[1] is view._info_card
        assert view._info_sheet is not None
        assert view._info_sheet._title.value == _("collections.full_record")
        assert isinstance(view._info_sheet._form, IssueSpecsGrid)
        assert (
            len(view._info_sheet._form.content.content.controls[0].controls) == 8
        )

        view._open_info_sheet()

        view.main_page.show_dialog.assert_called_once()
        dialog = view.main_page.show_dialog.call_args[0][0]
        assert isinstance(dialog, ft.BottomSheet)
        assert view._info_sheet.is_open is True

    async def test_mobile_scrolls_the_detail_to_the_top_when_moving(
        self, view
    ) -> None:
        with patch(
            "components.collection.collection_stamp_card.os.path.exists",
            return_value=False,
        ):
            view._render(Details.payload())
        view._detail_box.scroll_to = AsyncMock()
        view._stamps_list.scroll_to = AsyncMock()

        await view._scroll_stamps_to_top()

        view._detail_box.scroll_to.assert_awaited_once_with(offset=0)
        view._stamps_list.scroll_to.assert_not_awaited()

    def test_resizing_switches_between_single_scroll_and_paginator_free_stamps(
        self, view
    ) -> None:
        with patch(
            "components.collection.collection_stamp_card.os.path.exists",
            return_value=False,
        ):
            view._render(Details.payload())
        cards = list(view._cards)
        header = view._header_section

        view.apply_viewport(1440, 900)

        assert view._compact is False
        assert view._detail_box.scroll is None
        assert view._detail_box.controls[-1] is view._stamps_list
        assert view._cards_row in view._stamps_list.controls
        assert view._empty_text in view._stamps_list.controls
        assert view._cards == cards
        assert all(card._plate.width == 176 for card in cards)
        assert header.content.controls[0].controls[0] is header._date_container
        assert header._viewport.is_desktop
        assert view._remove_button.width == 24

        view.apply_viewport(390, 844)

        assert view._compact is True
        assert view._detail_box.scroll == ft.ScrollMode.AUTO
        assert view._cards_row in view._detail_box.controls
        assert view._stamps_list not in view._detail_box.controls
        assert view._cards == cards
        assert all(card._plate.width == 108 for card in cards)
        assert header._viewport.is_phone

    def test_resize_keeps_the_handlers_and_swipe_guard_turns_them_off(
        self, view
    ) -> None:
        assert view._swipe_detector.on_horizontal_drag_start == view._on_swipe_start
        assert view._swipe_detector.on_horizontal_drag_update == view._on_swipe_update
        assert view._swipe_detector.on_horizontal_drag_end == view._on_swipe_end

        view.apply_viewport(1440, 900)

        assert view._swipe_detector.on_horizontal_drag_start == view._on_swipe_start
        assert view._swipe_detector.on_horizontal_drag_update == view._on_swipe_update
        assert view._swipe_detector.on_horizontal_drag_end == view._on_swipe_end
        assert view._can_swipe() is False

        view.apply_viewport(390, 844)

        assert view._compact is True
        assert view._swipe_detector.on_horizontal_drag_start == view._on_swipe_start
        assert view._swipe_detector.on_horizontal_drag_end == view._on_swipe_end

    def test_resize_keeps_an_open_copy_form_and_its_values(self, view) -> None:
        with patch(
            "components.collection.collection_stamp_card.os.path.exists",
            return_value=False,
        ):
            view._render(Details.payload())
        view.apply_edit_mode(True)
        card = view._cards[0]
        card._start_edit(None)
        card._quantity.value = "9"
        fields = (card._condition, card._quantity, card._paid, card._date)

        view.apply_viewport(768, 1024)

        assert card._editing is True
        assert (card._condition, card._quantity, card._paid, card._date) == fields
        assert card._quantity.value == "9"
        assert card._plate.width == 128
        assert card._copy_box.height is None


class TestSwipeNavigation(MobilePageTest):
    """Phones/tablets can swipe between the neighbouring series."""

    @staticmethod
    def event(x: Optional[float] = None) -> SimpleNamespace:
        position = SimpleNamespace(x=x) if x is not None else None
        return SimpleNamespace(local_position=position)

    def paint(self, view: CollectionIssuePage, neighbours: dict) -> None:
        with patch(
            "components.collection.collection_stamp_card.os.path.exists",
            return_value=False,
        ):
            view._render(Details.payload(neighbours))
        view.main_page.run_task.reset_mock()

    def swipe(self, view: CollectionIssuePage, start: float, end: float) -> None:
        view._on_swipe_start(self.event(start))
        view._on_swipe_update(self.event((start + end) / 2))
        view._on_swipe_update(self.event(end))
        view._on_swipe_end(self.event(end))

    @staticmethod
    def middle() -> dict:
        return {
            "position": 2,
            "total": 5,
            "previous": 2,
            "next": 4,
        }

    def test_swiping_left_opens_the_next_series(self, view) -> None:
        self.paint(view, self.middle())

        self.swipe(view, 300, 200)

        view.main_page.run_task.assert_called_once()
        assert view.main_page.run_task.call_args.args[1] == 4

    def test_swiping_right_opens_the_previous_series(self, view) -> None:
        self.paint(view, self.middle())

        self.swipe(view, 100, 200)

        view.main_page.run_task.assert_called_once()
        assert view.main_page.run_task.call_args.args[1] == 2

    def test_a_short_swipe_does_nothing(self, view) -> None:
        self.paint(view, self.middle())

        self.swipe(view, 200, 230)

        view.main_page.run_task.assert_not_called()

    def test_no_neighbour_means_no_navigation(self, view) -> None:
        self.paint(view, {"position": 1, "total": 5, "previous": None, "next": 4})

        self.swipe(view, 300, 200)
        view.main_page.run_task.assert_called_once()

        view.main_page.run_task.reset_mock()
        self.swipe(view, 100, 200)
        view.main_page.run_task.assert_not_called()

    def test_swiping_is_ignored_while_a_copy_is_being_edited(self, view) -> None:
        self.paint(view, self.middle())
        view._cards[0]._editing = True

        self.swipe(view, 300, 200)

        view.main_page.run_task.assert_not_called()

    def test_swiping_is_ignored_while_a_dialog_is_open(self, view) -> None:
        self.paint(view, self.middle())
        view.main_page.overlay.append(SimpleNamespace(open=True))

        self.swipe(view, 300, 200)

        view.main_page.run_task.assert_not_called()

    def test_an_incomplete_gesture_does_nothing(self, view) -> None:
        self.paint(view, self.middle())

        view._on_swipe_end(self.event(100))

        view.main_page.run_task.assert_not_called()

    def test_desktop_does_not_swipe(self, view) -> None:
        self.paint(view, self.middle())
        view.apply_viewport(1440, 900)

        self.swipe(view, 300, 200)

        view.main_page.run_task.assert_not_called()
