"""Tests for the edit-mode switches in the drawer and Settings (ED3)."""

from unittest.mock import AsyncMock, MagicMock, patch

import flet as ft
import pytest

from components.colors import (
    DARK_BLUE_GREY,
    DRAWER_MODE_ACTIVE_BG,
    DRAWER_MODE_ACTIVE_INK,
    DRAWER_MODE_BORDER,
    SKY_BLUE,
)
from components.constants import TOUCH_TARGET
from components.layout.menu_toggle import MenuToggle
from core.edit_mode import EditMode
from core.severity import Severity
from core.translations import _
from core.urls import URLs
from pages.settings.settings_page import SettingsPage
from settings import EDIT_MODE


class ModePages:
    """Builds the Settings page on a mocked Flet page."""

    @staticmethod
    def page(width: int = 1440, height: int = 900) -> MagicMock:
        page = MagicMock(spec=ft.Page)
        page.width = width
        page.height = height
        page.route = URLs.Frontend.settings
        page.query = {}
        page.overlay = []
        page.run_task = MagicMock()
        page.update = MagicMock()
        page.push_route = AsyncMock()
        page.show_dialog = MagicMock()
        return page

    @staticmethod
    def drawer_section(view: SettingsPage):
        return next(
            section
            for section in view.drawer.sections
            if section.section_title == _("menu.mode")
        )

    @staticmethod
    def prefs() -> MagicMock:
        prefs = MagicMock()
        prefs.set = AsyncMock()
        prefs.get = AsyncMock(return_value=None)
        return prefs


class TestModeSwitchDefaults:
    """Both switches start in view mode with their shared label and caption."""

    def test_the_drawer_has_a_mode_section_with_the_switch_off(self) -> None:
        page = ModePages.page(390, 844)
        view = SettingsPage(page)
        section = ModePages.drawer_section(view)
        toggle = section.entries[0]

        assert section._divider.visible is False
        assert isinstance(toggle, MenuToggle)
        assert toggle is view.drawer_mode_toggle
        assert toggle.is_on is False
        assert toggle.switch.value is False
        assert toggle.label_text.value == _("settings.edit_mode_label")
        assert toggle.caption_text.value == _("settings.edit_mode_view_caption")
        assert toggle.caption_text.visible is True
        assert toggle.switch.on_change is not None

    def test_the_settings_card_has_the_same_switch_explanation_and_hint(self) -> None:
        page = ModePages.page()
        view = SettingsPage(page)

        assert view.mode_toggle.is_on is False
        assert view.mode_toggle.switch.value is False
        assert view.mode_toggle.height == TOUCH_TARGET
        assert view.mode_toggle.label_text.value == _("settings.edit_mode_label")
        assert view.mode_card.controls_list[0] is view.mode_toggle
        assert view._mode_explanation.value == _("settings.edit_mode_explanation")
        assert view._mode_hint.value == _("settings.edit_mode_reset_hint")

    def test_the_drawer_mode_tile_uses_the_mock_colours_and_lines(self) -> None:
        view = SettingsPage(ModePages.page())
        toggle = view.drawer_mode_toggle
        icon_box = toggle._row.controls[0]

        assert toggle.bgcolor == ft.Colors.WHITE
        assert toggle.label_text.color == DARK_BLUE_GREY
        assert toggle.border.top.color == DRAWER_MODE_BORDER
        assert toggle.border.bottom.color == DRAWER_MODE_BORDER
        assert toggle.padding.top == 12
        assert toggle.padding.bottom == 14
        assert icon_box.width == MenuToggle.ICON_SIZE
        assert icon_box.content.icon == ft.Icons.EDIT
        assert icon_box.content.color == SKY_BLUE
        assert icon_box.content.size == MenuToggle.ICON_GLYPH_SIZE
        assert view.mode_toggle.bgcolor is None

        view.apply_edit_mode(True)
        assert toggle.bgcolor == DRAWER_MODE_ACTIVE_BG
        assert toggle.label_text.color == DRAWER_MODE_ACTIVE_INK
        assert view.mode_toggle.bgcolor is None

        view.apply_edit_mode(False)
        assert toggle.bgcolor == ft.Colors.WHITE
        assert toggle.label_text.color == DARK_BLUE_GREY

    @pytest.mark.asyncio
    async def test_a_page_opens_with_the_current_mode_already_on(self) -> None:
        prefs = ModePages.prefs()
        with patch("core.edit_mode.ft.SharedPreferences", return_value=prefs):
            await EditMode.set(True, prefs)

        view = SettingsPage(ModePages.page())

        assert view.drawer_mode_toggle.is_on is True
        assert view.mode_toggle.is_on is True
        assert (
            view.drawer_mode_toggle.caption_text.value
            == _("settings.edit_mode_edit_caption")
        )


class TestModeSwitchCallbacks:
    """Toggling either switch schedules the same in-place mode update."""

    def test_toggling_the_drawer_switch_keeps_the_drawer_open(self) -> None:
        page = ModePages.page(390, 844)
        view = SettingsPage(page)
        view.drawer.open()
        event = MagicMock()
        event.control.value = True

        view.drawer_mode_toggle.switch.on_change(event)

        page.run_task.assert_called_with(view.set_edit_mode, True)
        assert view.drawer.is_open is True

    def test_toggling_the_settings_switch_uses_the_same_handler(self) -> None:
        page = ModePages.page()
        view = SettingsPage(page)
        event = MagicMock()
        event.control.value = True

        view.mode_toggle.switch.on_change(event)

        page.run_task.assert_called_with(view.set_edit_mode, True)

    @pytest.mark.asyncio
    async def test_enabling_persists_repaints_syncs_and_notifies(self) -> None:
        page = ModePages.page()
        view = SettingsPage(page)
        view.show_notification = AsyncMock()
        hook = MagicMock()
        view.on_edit_mode_changed = hook
        prefs = ModePages.prefs()

        with patch("core.edit_mode.ft.SharedPreferences", return_value=prefs):
            await view.set_edit_mode(True)

        assert EditMode.is_editing is True
        prefs.set.assert_awaited_once_with(EDIT_MODE, True)
        hook.assert_called_once_with(True)
        page.update.assert_called()
        assert view.drawer_mode_toggle.is_on is True
        assert view.drawer_mode_toggle.switch.value is True
        assert view.mode_toggle.is_on is True
        assert (
            view.drawer_mode_toggle.caption_text.value
            == _("settings.edit_mode_edit_caption")
        )
        view.show_notification.assert_awaited_once_with(
            _("settings.edit_mode_enabled"), Severity.INFO
        )

    @pytest.mark.asyncio
    async def test_disabling_restores_view_mode_caption_and_notifies(self) -> None:
        page = ModePages.page()
        view = SettingsPage(page)
        view.show_notification = AsyncMock()
        prefs = ModePages.prefs()

        with patch("core.edit_mode.ft.SharedPreferences", return_value=prefs):
            await view.set_edit_mode(True)
            await view.set_edit_mode(False)

        assert EditMode.is_editing is False
        assert view.drawer_mode_toggle.is_on is False
        assert view.mode_toggle.is_on is False
        assert (
            view.drawer_mode_toggle.caption_text.value
            == _("settings.edit_mode_view_caption")
        )
        assert view.show_notification.await_args_list[-1].args == (
            _("settings.edit_mode_disabled"),
            Severity.INFO,
        )

    def test_apply_edit_mode_syncs_both_switches_without_persisting(self) -> None:
        view = SettingsPage(ModePages.page())

        view.apply_edit_mode(True)
        assert view.drawer_mode_toggle.is_on is True
        assert view.mode_toggle.is_on is True
        assert (
            view.drawer_mode_toggle.caption_text.value
            == _("settings.edit_mode_edit_caption")
        )

        view.apply_edit_mode(False)
        assert view.drawer_mode_toggle.is_on is False
        assert view.mode_toggle.is_on is False
        assert EditMode.is_editing is False

    @pytest.mark.asyncio
    async def test_a_failed_save_restores_the_switches_and_shows_an_error(self) -> None:
        page = ModePages.page()
        view = SettingsPage(page)
        view.show_notification = AsyncMock()
        view.drawer_mode_toggle.set_value(True)
        view.mode_toggle.set_value(True)

        with patch(
            "core.edit_mode.EditMode.set",
            AsyncMock(side_effect=RuntimeError("storage down")),
        ):
            await view.set_edit_mode(True)

        assert EditMode.is_editing is False
        assert view.drawer_mode_toggle.is_on is False
        assert view.mode_toggle.is_on is False
        view.show_notification.assert_awaited_once_with(
            _("messages.unexpected_error"), Severity.ERROR
        )

    @pytest.mark.asyncio
    async def test_setting_the_same_mode_only_syncs_without_a_notification(self) -> None:
        view = SettingsPage(ModePages.page())
        view.show_notification = AsyncMock()

        await view.set_edit_mode(False)

        assert view.drawer_mode_toggle.is_on is False
        assert view.mode_toggle.is_on is False
        view.show_notification.assert_not_awaited()
