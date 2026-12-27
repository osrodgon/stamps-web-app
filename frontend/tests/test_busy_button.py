"""Tests for the busy state of action buttons."""

from unittest.mock import MagicMock

import flet as ft

from components.buttons.busy_button import BusyButton
from components.buttons.default_button import DefaultButton
from components.buttons.primary_button import PrimaryButton


class TestBusyButton:
    """An action button shows a spinner and ignores clicks while busy."""

    def test_start_swaps_the_label_for_a_spinner_and_disables(self) -> None:
        page = MagicMock()
        button = PrimaryButton("Save", on_click=lambda e: None, expand=False)

        BusyButton.start(button, page)

        assert button.disabled is True
        assert isinstance(button.content, ft.Row)
        assert any(isinstance(c, ft.ProgressRing) for c in button.content.controls)
        page.update.assert_called_once()

    def test_stop_restores_the_label_and_enabled_state(self) -> None:
        page = MagicMock()
        button = DefaultButton("Create", on_click=lambda e: None, expand=False)
        BusyButton.start(button, page)
        page.update.reset_mock()

        BusyButton.stop(button, page)

        assert button.disabled is False
        assert isinstance(button.content, ft.Text)
        assert button.content.value == "Create"
        page.update.assert_called_once()

    def test_a_second_start_does_not_replace_the_busy_label(self) -> None:
        page = MagicMock()
        button = PrimaryButton("Save", on_click=lambda e: None, expand=False)
        BusyButton.start(button, page)
        busy_content = button.content

        BusyButton.start(button, page)

        assert button.content is busy_content
        assert page.update.call_count == 1
