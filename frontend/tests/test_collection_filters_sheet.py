"""Tests for the phone bottom sheet carrying the series filters."""

from unittest.mock import MagicMock

import flet as ft

from components.collection.collection_filters_sheet import CollectionFiltersSheet
from core.translations import _


class SheetTest:
    """A sheet built over a mocked phone page and a small form control."""

    @staticmethod
    def page() -> MagicMock:
        page = MagicMock(spec=ft.Page)
        page.width = 390
        page.height = 844
        page.show_dialog = MagicMock()
        page.update = MagicMock()
        return page

    @staticmethod
    def build(on_dismiss=None) -> tuple[CollectionFiltersSheet, MagicMock, ft.Column]:
        page = SheetTest.page()
        form = ft.Column(controls=[ft.Text("name")])
        sheet = CollectionFiltersSheet(page, form, on_dismiss=on_dismiss)
        return sheet, page, form


class TestShowing:
    """The sheet shows the same form at phone width and closes cleanly."""

    def test_it_shows_a_white_bottom_sheet_with_the_form(self) -> None:
        sheet, page, form = SheetTest.build()

        sheet.show()

        page.show_dialog.assert_called_once()
        dialog = page.show_dialog.call_args[0][0]
        assert isinstance(dialog, ft.BottomSheet)
        assert dialog.content is sheet._box
        assert dialog.bgcolor == ft.Colors.WHITE
        assert form in sheet._content.controls
        assert sheet._box.width == 390
        assert sheet._done.width == 358
        assert sheet.is_open is True

    def test_showing_twice_keeps_one_sheet(self) -> None:
        sheet, page, _ = SheetTest.build()

        sheet.show()
        sheet.show()

        page.show_dialog.assert_called_once()

    def test_the_done_button_is_a_touch_target(self) -> None:
        sheet, page, form = SheetTest.build()

        sheet.show()

        assert sheet._done.height == 44
        assert sheet._done.on_click == sheet._close
        assert sheet._done.content.value == _("ui.done")

    def test_done_closes_the_sheet_and_releases_the_focus_flag(self) -> None:
        on_dismiss = MagicMock()
        sheet, page, _form = SheetTest.build(on_dismiss=on_dismiss)
        sheet.show()
        dialog = page.show_dialog.call_args[0][0]
        dialog.open = True

        sheet._close()

        assert dialog.open is False
        assert sheet.is_open is False
        assert page.update.call_count == 1
        on_dismiss.assert_called_once_with()

    def test_dismissing_resets_the_state_and_calls_the_page_once(self) -> None:
        on_dismiss = MagicMock()
        sheet, _, _ = SheetTest.build(on_dismiss=on_dismiss)
        sheet.show()
        sheet._sheet.open = True

        sheet._dismissed()
        sheet._dismissed()

        assert sheet.is_open is False
        assert sheet._sheet is None
        on_dismiss.assert_called_once_with()
