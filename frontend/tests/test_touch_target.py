"""Tests for M10 touch-target sizing across controls and screens."""

from unittest.mock import MagicMock

import flet as ft
import pytest

from components.buttons.action_icon import ActionIcon
from components.buttons.icon_button import IconButton
from components.buttons.touch_target import TouchTarget
from components.collection.load_more_footer import LoadMoreFooter
from core.viewport import Viewport
from pages.collection.collection_issue_page import CollectionIssuePage
from pages.collection.collection_series_page import CollectionSeriesPage
from pages.collection.collection_valuation_page import CollectionValuationPage
from pages.collection.collections_page import CollectionsPage


class Touch:
    """Building viewports and controls for the touch tests."""

    @staticmethod
    def phone() -> Viewport:
        return Viewport.from_width(360, 800)

    @staticmethod
    def tablet() -> Viewport:
        return Viewport.from_width(768, 1024)

    @staticmethod
    def desktop() -> Viewport:
        return Viewport.from_width(1440, 900)

    @staticmethod
    def page(width: float, height: float = 800) -> MagicMock:
        page = MagicMock(spec=ft.Page)
        page.width = width
        page.height = height
        page.route = "/collections"
        page.query = {}
        page.overlay = []
        page.run_task = MagicMock()
        page.update = MagicMock()
        page.push_route = MagicMock()
        return page


class TestTouchTargetHelper:
    """Desktop keeps its sizes; touch gets the 44 px target."""

    def test_side_uses_desktop_size_only_on_desktop(self) -> None:
        assert TouchTarget.side(Touch.phone(), 24) == 44
        assert TouchTarget.side(Touch.tablet(), 40) == 44
        assert TouchTarget.side(Touch.desktop(), 24) == 24
        assert TouchTarget.side(Touch.desktop(), 40) == 40

    def test_icon_sizing_keeps_the_glyph_and_grows_the_box(self) -> None:
        control = ft.IconButton(icon=ft.Icons.EDIT, icon_size=24)

        TouchTarget.apply_icon(control, Touch.phone())

        assert control.width == 44
        assert control.height == 44
        assert control.icon_size == 24

    def test_button_sizing_changes_the_height(self) -> None:
        button = ft.Button(content=ft.Text("Save"))

        TouchTarget.apply_button(button, Touch.phone())

        assert button.height == 44
        TouchTarget.apply_button(button, Touch.desktop())
        assert button.height == 40


class TestIconComponents:
    """ActionIcon and IconButton reflow their hit areas per viewport."""

    def test_action_icon_gains_a_touch_box_and_restores_desktop(self) -> None:
        icon = ActionIcon(
            icon=ft.Icons.DELETE,
            tooltip="Delete",
            hover_color=ft.Colors.RED_700,
        )

        icon.apply_viewport(Touch.phone())

        assert icon.width == 44
        assert icon.height == 44
        assert icon.icon_size == 24

        icon.apply_viewport(Touch.desktop())

        assert icon.width == 24
        assert icon.height == 24
        assert icon.icon_size == 24

    def test_icon_button_is_44_circular_on_touch(self) -> None:
        button = IconButton(
            icon=ft.Icons.MENU,
            bgcolor="#1e2b3c",
            viewport=Touch.phone(),
        )

        assert button.width == 44
        assert button.height == 44
        assert button.border_radius == 22
        assert button.content.size == 24

        button.apply_viewport(Touch.desktop())

        assert button.width == 40
        assert button.height == 40
        assert button.border_radius == 20


class TestCollectionHeaderIcons:
    """The collection page headers carry 44 px icon buttons on touch."""

    @staticmethod
    def build(kind: str, width: float, height: float = 800):
        page = Touch.page(width, height)
        if kind == "collections":
            page.route = "/collections"
            view = CollectionsPage(page, service=MagicMock())
        elif kind == "series":
            page.route = "/collections/7"
            view = CollectionSeriesPage(
                page,
                7,
                collection_service=MagicMock(),
                item_service=MagicMock(),
                catalogue_service=MagicMock(),
                valuation_service=MagicMock(),
            )
        elif kind == "valuation":
            page.route = "/collections/7/valuation/series"
            view = CollectionValuationPage(
                page,
                7,
                "series",
                collection_service=MagicMock(),
                valuation_service=MagicMock(),
            )
        else:
            page.route = "/collections/7/issues/3"
            view = CollectionIssuePage(
                page,
                7,
                3,
                collection_service=MagicMock(),
                item_service=MagicMock(),
            )
        return view, page

    @pytest.mark.parametrize(
        "kind", ["collections", "series", "valuation", "issue"]
    )
    def test_menu_is_touch_sized_on_phone_and_tablet(self, kind: str) -> None:
        view, _ = self.build(kind, 360)

        assert view._menu.width == 44
        assert view._menu.height == 44

        view.apply_viewport(768, 1024)

        assert view._menu.width == 44
        assert view._menu.height == 44

        view.apply_viewport(1440, 900)

        assert view._menu.width == 40
        assert view._menu.height == 40

    def test_add_and_calendar_icons_in_series_header(self) -> None:
        view, _ = self.build("series", 360)

        assert view._add_button.width == 44
        assert view._years_button.width == 44

        view.apply_viewport(1440, 900)

        assert view._add_button.width == 40
        assert view._years_button.width == 40

    def test_add_icon_in_collections_header(self) -> None:
        view, _ = self.build("collections", 360)

        assert view._add_button.width == 44
        assert view._add_button.height == 44

    def test_compact_back_button_is_touch_sized(self) -> None:
        view, _ = self.build("series", 360)

        back = view._crumbs._back_button
        assert back is not None
        assert back.width == 44
        assert back.height == 44


class TestTouchButtons:
    """The shared load-more button and dialog actions grow on touch."""

    def test_load_more_button_height_follows_viewport(self) -> None:
        footer = LoadMoreFooter(on_load_more=MagicMock(), viewport=Touch.phone())

        assert footer._button.height == 44
        footer.apply_viewport(Touch.desktop())
        assert footer._button.height == 40


class TestPhoneGutter:
    """The scrollbar gutter shrinks on phones and tablets."""

    def test_no_viewport_reserves_a_gutter(self) -> None:
        assert Touch.phone().scroll_gutter == 0
        assert Touch.tablet().scroll_gutter == 0
        assert Touch.desktop().scroll_gutter == 0

    def test_series_list_leaves_no_gutter_on_any_viewport(self) -> None:
        view, _ = TestCollectionHeaderIcons.build("series", 360)

        assert view._rows_list.padding.right == 0

        view.apply_viewport(768, 1024)
        assert view._rows_list.padding.right == 0

        view.apply_viewport(1440, 900)
        assert view._rows_list.padding.right == 0
