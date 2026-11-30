"""Tests for `Dialogs`, the guard the keyboard shortcuts read."""

from unittest.mock import MagicMock

import flet as ft
import pytest

from core.dialogs import Dialogs


class Pages:
    """A page with the two places a dialog can live in."""

    @staticmethod
    def build(overlay: list, flet_dialogs: list = None) -> MagicMock:
        page = MagicMock(spec=ft.Page)
        page.overlay = overlay
        if flet_dialogs is not None:
            page._dialogs = MagicMock()
            page._dialogs.controls = flet_dialogs
        return page


class TestIsOpen:
    """True while anything modal is on screen."""

    def test_an_empty_page_has_nothing_open(self) -> None:
        assert Dialogs.is_open(Pages.build([])) is False

    def test_a_house_dialog_in_the_overlay_counts(self) -> None:
        dialog = MagicMock()
        dialog.open = True

        assert Dialogs.is_open(Pages.build([dialog])) is True

    def test_a_closed_dialog_does_not_count(self) -> None:
        dialog = MagicMock()
        dialog.open = False

        assert Dialogs.is_open(Pages.build([dialog])) is False

    def test_flets_own_stack_counts(self) -> None:
        dialog = MagicMock()
        dialog.open = True

        assert Dialogs.is_open(Pages.build([], [dialog])) is True

    def test_a_non_dialog_in_the_overlay_is_ignored(self) -> None:
        overlay = [ft.Text("a picker"), ft.Container()]

        assert Dialogs.is_open(Pages.build(overlay)) is False
