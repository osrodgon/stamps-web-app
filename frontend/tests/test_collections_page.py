"""Tests for the collections overview page (plan step A5).

`ft.View` cannot be built in this suite (the `_values` descriptor problem already
documented), so what can be tested here is tested: the label the page composes and
the contract it keeps with the base class. The screen itself is checked by hand.
"""

from unittest.mock import AsyncMock, MagicMock, patch

import flet as ft
import pytest

from components.constants import FONT_FAMILY_SMALL_CAPS
from components.templates.standard_page import StandardPage
from core.collection_names import CollectionNames
from core.edit_mode import EditMode
from core.translations import _
from pages.collection.collections_page import CollectionsPage


class TestPageContract:
    """The page is a `StandardPage` with one card per row up to four."""

    def test_it_is_a_standard_page(self) -> None:
        assert issubclass(CollectionsPage, StandardPage)

    def test_the_grid_is_four_columns_on_a_wide_window(self) -> None:
        assert CollectionsPage.GRID_COLUMNS == {"sm": 12, "md": 6, "lg": 4, "xl": 3}


class TestCountLabel:
    """The counter comes from the locale key, never from a literal."""

    def test_it_passes_the_count_to_the_key(self, mocker) -> None:
        mocker.patch(
            "pages.collection.collections_page._",
            side_effect=lambda key, **values: f"{key}:{values['count']}",
        )

        assert CollectionsPage.count_label(3) == "collections.count:3"


class PageTest:
    """A page built on a mocked `ft.Page`, which is enough to inspect it."""

    @pytest.fixture
    def page(self) -> MagicMock:
        page = MagicMock(spec=ft.Page)
        page.route = "/collections"
        page.overlay = []
        page.run_task = MagicMock()
        page.update = MagicMock()
        page.push_route = AsyncMock()
        return page

    @pytest.fixture
    def view(self, page) -> CollectionsPage:
        return CollectionsPage(page, service=MagicMock())

    @staticmethod
    def row(name: str = "Isabel II") -> dict:
        return {
            "id": 1,
            "name": name,
            "series": 3,
            "stamps": 9,
            "total": 14,
            "covers": [{"year": 1850, "code": "C0"}],
        }


class TestConstruction(PageTest):
    """The page builds with the header, the drawer and the four blocks."""

    def test_it_builds(self, view):
        assert view.content_area is not None
        assert view.drawer is not None

    def test_the_count_is_the_first_line_of_the_column(self, view) -> None:
        """No toolbar row: the count is the column's first control."""
        column = view.content_area.content

        assert column.controls[0] is view._count
        assert isinstance(view._count, ft.Text)

    def test_the_count_wears_small_caps(self, view) -> None:
        assert view._count.font_family == FONT_FAMILY_SMALL_CAPS

    def test_the_header_carries_the_path_and_the_add_action(self, view):
        """The path in the middle and the button on the right, as the admin's header."""
        assert len(view.header.left_area.controls) == 1
        assert view.header.center_area.controls == [view._crumbs]
        assert len(view.header.right_area.controls) == 1
        assert view.header.right_area.controls[0].tooltip == _("collections.new")


class TestRememberedNames(PageTest):
    """The overview is where every name is learned."""

    def test_it_remembers_what_it_lists(self, view, mocker):
        view._collections = [{"id": 7, "name": "Test"}]

        view._render()

        assert CollectionNames.get(7) == "Test"

    def test_deleting_forgets_the_name(self, view):
        EditMode.is_editing = True
        CollectionNames.remember(7, "Test")

        view._handle_delete({"id": 7, "name": "Test"})

        assert CollectionNames.get(7) is None


class TestRender(PageTest):
    """The grid, the counter and the empty state follow the data."""

    def test_it_paints_one_card_per_collection(self, view, mocker):
        mocker.patch(
            "pages.collection.collections_page._",
            side_effect=lambda key, **values: key,
        )
        view._collections = [self.row("A"), self.row("B")]

        with patch(
            "components.collection.collection_card.os.path.exists", return_value=True
        ):
            view._render()

        assert len(view._grid.controls) == 2
        assert all(
            card.col == CollectionsPage.GRID_COLUMNS for card in view._grid.controls
        )
        assert view._grid.visible is True
        assert view._empty.visible is False
        assert view._count.visible is True

    def test_an_empty_list_shows_the_empty_state(self, view, mocker):
        mocker.patch(
            "pages.collection.collections_page._",
            side_effect=lambda key, **values: key,
        )
        view._collections = []

        view._render()

        assert view._grid.visible is False
        assert view._empty.visible is True
        assert view._grid.controls == []
        assert view._count.visible is False


class TestOpenCollection(PageTest):
    """A card is a door to the collection's series (B3)."""

    def test_the_cards_receive_the_open_handler(self, view, mocker):
        mocker.patch(
            "pages.collection.collections_page._",
            side_effect=lambda key, **values: key,
        )
        view._collections = [self.row()]

        with patch(
            "components.collection.collection_card.os.path.exists", return_value=True
        ):
            view._render()

        assert view._grid.controls[0].on_click is not None

    async def test_it_pushes_the_collection_route(self, view, page):
        await view._push_collection(5)

        page.push_route.assert_awaited_once_with("/collections/5")


class TestEditMode(PageTest):
    """View mode hides the overview's editors; edit mode restores them in place."""

    @staticmethod
    def render(view: CollectionsPage, mocker) -> None:
        mocker.patch(
            "pages.collection.collections_page._",
            side_effect=lambda key, **values: key,
        )
        view._collections = [PageTest.row()]
        with patch(
            "components.collection.collection_card.os.path.exists", return_value=True
        ):
            view._render()

    def test_view_mode_hides_the_header_add_empty_action_and_card_actions(
        self, view, mocker
    ) -> None:
        self.render(view, mocker)

        assert view._add_button.visible is False
        assert view._empty_action.visible is False
        card = view._grid.controls[0]
        assert card._actions
        assert all(action.visible is False for action in card._actions)
        assert card.on_click is not None

    def test_the_empty_state_has_no_action_in_view_mode(self, view, mocker) -> None:
        mocker.patch(
            "pages.collection.collections_page._",
            side_effect=lambda key, **values: key,
        )
        view._collections = []

        view._render()

        assert view._empty.visible is True
        assert view._empty_action.visible is False

    def test_edit_mode_restores_the_controls_in_place(self, view, page, mocker) -> None:
        self.render(view, mocker)
        card = view._grid.controls[0]
        page.update.reset_mock()

        view.apply_edit_mode(True)

        assert view._add_button.visible is True
        assert view._empty_action.visible is True
        assert all(action.visible is True for action in card._actions)
        assert view._grid.controls == [card]
        page.update.assert_called_once()

        view.apply_edit_mode(False)

        assert view._add_button.visible is False
        assert view._empty_action.visible is False
        assert all(action.visible is False for action in card._actions)
        assert view._grid.controls == [card]

    def test_edit_mode_shows_the_empty_action(self, view, mocker) -> None:
        mocker.patch(
            "pages.collection.collections_page._",
            side_effect=lambda key, **values: key,
        )
        view._collections = []
        view._render()

        view.apply_edit_mode(True)

        assert view._empty_action.visible is True
        view.apply_edit_mode(False)
        assert view._empty_action.visible is False

    def test_card_click_still_opens_in_view_mode(self, view, page, mocker) -> None:
        self.render(view, mocker)
        page.run_task.reset_mock()

        view._grid.controls[0].on_click(None)

        page.run_task.assert_called_once_with(view._push_collection, 1)

    def test_view_mode_guards_new_rename_and_delete(self, view, mocker) -> None:
        form = mocker.patch(
            "pages.collection.collections_page.CollectionForm"
        )
        delete = mocker.patch(
            "pages.collection.collections_page.CollectionDeleteDialog"
        )
        CollectionNames.remember(7, "Test")
        row = {"id": 7, "name": "Test"}

        view._handle_new(MagicMock())
        view._handle_rename(row)
        view._handle_delete(row)

        form.assert_not_called()
        delete.assert_not_called()
        assert CollectionNames.get(7) == "Test"

    def test_edit_mode_guards_allow_the_dialogs(self, view, mocker) -> None:
        EditMode.is_editing = True
        form = mocker.patch(
            "pages.collection.collections_page.CollectionForm"
        )
        delete = mocker.patch(
            "pages.collection.collections_page.CollectionDeleteDialog"
        )
        row = {"id": 7, "name": "Test"}

        view._handle_new(MagicMock())
        view._handle_rename(row)
        view._handle_delete(row)

        assert form.call_count == 2
        form.return_value.show.assert_called()
        delete.assert_called_once()
        delete.return_value.show.assert_called_once()


class TestResponsive:
    """The overview keeps its responsive grid and scales each card."""
    @staticmethod
    def build(width: int, height: int = 800) -> tuple[CollectionsPage, MagicMock]:
        page = MagicMock(spec=ft.Page)
        page.width = width
        page.height = height
        page.route = "/collections"
        page.overlay = []
        page.run_task = MagicMock()
        page.update = MagicMock()
        page.push_route = AsyncMock()
        return CollectionsPage(page, service=MagicMock()), page

    @staticmethod
    def row(name: str = "Isabel II") -> dict:
        return {
            "id": 1,
            "name": name,
            "series": 3,
            "stamps": 9,
            "total": 14,
            "covers": [{"year": 1850, "code": "C0"}],
        }

    @staticmethod
    def render(view: CollectionsPage, mocker, names: list[str]) -> None:
        mocker.patch(
            "pages.collection.collections_page._",
            side_effect=lambda key, **values: key,
        )
        view._collections = [TestResponsive.row(name) for name in names]
        with patch(
            "components.collection.collection_card.os.path.exists",
            return_value=True,
        ):
            view._render()

    def test_phone_one_column_compact_cards(self, mocker) -> None:
        view, _ = self.build(360, 800)

        self.render(view, mocker, ["A", "B"])

        assert view.content_area.padding == 12
        assert view._grid.controls[0].col == CollectionsPage.GRID_COLUMNS
        assert view._grid.controls[0]._cover_box.height == 190
        assert view._grid.controls[0]._actions[0].width == 44

    def test_tablet_cards_use_tablet_sizes(self, mocker) -> None:
        view, _ = self.build(768, 1024)

        self.render(view, mocker, ["A"])

        assert view._grid.controls[0]._cover_box.height == 220
        assert view._grid.controls[0].col == CollectionsPage.GRID_COLUMNS

    def test_desktop_cards_are_unchanged(self, mocker) -> None:
        view, _ = self.build(1440, 900)

        self.render(view, mocker, ["A"])

        assert view._grid.controls[0]._cover_box.height == 260
        assert view._grid.controls[0]._actions[0].width == 24

    def test_resize_reflows_cards_in_place(self, mocker) -> None:
        view, page = self.build(1440, 900)
        self.render(view, mocker, ["A", "B"])
        cards = list(view._grid.controls)
        page.update.reset_mock()

        view.apply_viewport(768, 1024)

        assert list(view._grid.controls) == cards
        assert all(card._cover_box.height == 220 for card in cards)
        page.update.assert_called_once()

        view.apply_viewport(360, 800)
        assert all(card._cover_box.height == 190 for card in cards)
        assert all(card.col == CollectionsPage.GRID_COLUMNS for card in cards)

        view.apply_viewport(1440, 900)
        assert all(card._cover_box.height == 260 for card in cards)

    def test_resize_without_cards_is_safe(self, mocker) -> None:
        view, page = self.build(1440, 900)
        mocker.patch(
            "pages.collection.collections_page._",
            side_effect=lambda key, **values: key,
        )
        view._collections = []
        view._render()
        page.update.reset_mock()

        view.apply_viewport(360, 800)

        assert view.content_area.padding == 12
        page.update.assert_called_once()
