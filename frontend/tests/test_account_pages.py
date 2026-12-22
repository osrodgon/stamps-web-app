"""Tests for the Settings/Profile skeletons and the shared drawer factory (ED1)."""

from unittest.mock import AsyncMock, MagicMock, patch

import flet as ft
import pytest

from components.layout.menu_item import MenuItem
from components.layout.menu_section import MenuSection
from components.layout.menu_toggle import MenuToggle
from pages.profile.profile_page import ProfilePage
from pages.settings.settings_page import SettingsPage
from core.translations import _
from core.urls import URLs


class Pages:
    """Builds the account pages on a mocked Flet page."""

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
        return page

    @staticmethod
    def entries(drawer) -> dict[str, MenuItem]:
        return {
            entry.label: entry
            for section in drawer.sections
            for entry in section.entries
            if isinstance(entry, MenuItem)
        }


class TestSettingsPage:
    """The Settings hub exists as a StandardPage shell with a MODE slot."""

    def test_it_builds_header_drawer_and_sections(self) -> None:
        page = Pages.page()
        view = SettingsPage(page)

        assert view.header.content is not None
        assert view.drawer is not None
        assert view.sections == [view.mode_section]
        assert view.mode_section.section_title == _("settings.section_mode")
        assert view.mode_section.cards == [view.mode_card]
        assert isinstance(view.mode_toggle, MenuToggle)
        assert view.mode_card.controls_list[0] is view.mode_toggle
        assert view._mode_explanation.value == _("settings.edit_mode_explanation")

    def test_the_drawer_sections_are_mode_account_and_session(self) -> None:
        view = SettingsPage(Pages.page())

        assert [section.section_title for section in view.drawer.sections] == [
            _("menu.mode"),
            _("menu.account"),
            _("menu.session"),
        ]
        assert set(Pages.entries(view.drawer)) == {
            _("profile.profile"),
            _("profile.settings"),
            _("auth.logout"),
        }
        mode_section = view.drawer.sections[0]
        assert mode_section.entries == [view.drawer_mode_toggle]

    def test_the_drawer_factory_wires_settings_and_profile_routes(self) -> None:
        page = Pages.page()
        view = SettingsPage(page)
        entries = Pages.entries(view.drawer)

        entries[_("profile.settings")].on_click(MagicMock())
        page.run_task.assert_called_with(
            page.push_route, URLs.Frontend.settings
        )
        page.run_task.reset_mock()

        entries[_("profile.profile")].on_click(MagicMock())
        page.run_task.assert_called_with(
            page.push_route, URLs.Frontend.profile
        )

    def test_the_menu_button_toggles_the_drawer(self) -> None:
        page = Pages.page(390, 844)
        view = SettingsPage(page)

        import asyncio

        asyncio.run(view.menu_clicked(MagicMock()))

        assert view.drawer.is_open is True

    @pytest.mark.asyncio
    async def test_read_prefs_fills_the_drawer_profile(self) -> None:
        view = SettingsPage(Pages.page())
        prefs = MagicMock()
        prefs.get = AsyncMock(side_effect=["Ana", "García", "ana@example.com"])
        with patch(
            "components.templates.account_page.ft.SharedPreferences",
            return_value=prefs,
        ):
            await view.read_prefs()

        assert view.drawer.user_full_name.value == "Ana García"
        assert view.drawer.user_email.value == "ana@example.com"

    def test_it_schedules_the_profile_read_on_start(self) -> None:
        page = Pages.page()
        SettingsPage(page)

        page.run_task.assert_called()

    def test_the_shared_drawer_sections_are_reusable(self) -> None:
        page = Pages.page()
        view = SettingsPage(page)
        sections = view.default_menu_sections()

        assert all(isinstance(section, MenuSection) for section in sections)
        assert [section.section_title for section in sections] == [
            _("menu.mode"),
            _("menu.account"),
            _("menu.session"),
        ]
        assert isinstance(sections[0].entries[0], MenuToggle)


class TestProfilePage:
    """The Profile skeleton reuses the same shell and drawer."""

    def test_it_builds_with_its_account_slot(self) -> None:
        page = Pages.page()
        page.route = URLs.Frontend.profile
        view = ProfilePage(page)

        assert view.sections == [view.profile_section]
        assert view.profile_section.cards == [view.profile_card]
        assert view._placeholder.value == _("profile.placeholder")
        assert view.drawer is not None
