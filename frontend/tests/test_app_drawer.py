"""Unit tests for components/layout/app_drawer.py — responsive drawer + scrim."""

from unittest.mock import MagicMock

import flet as ft

from components.layout.app_drawer import AppDrawer
from components.layout.menu_item import MenuItem
from components.layout.menu_section import MenuSection
from core.viewport import Viewport


class DrawerChecks:
    """Small assertions shared by the drawer tests."""

    @staticmethod
    def scrim_hidden(drawer: AppDrawer) -> None:
        """The scrim stays mounted, transparent and non-interactive."""
        assert drawer.scrim.visible is True
        assert drawer.scrim.opacity == 0.0
        assert drawer.scrim.ignore_interactions is True

    @staticmethod
    def scrim_shown(drawer: AppDrawer) -> None:
        """The scrim is mounted, visible and catches taps."""
        assert drawer.scrim.visible is True
        assert drawer.scrim.opacity == 1.0
        assert drawer.scrim.ignore_interactions is False

    @staticmethod
    def scrim_click_catcher(drawer: AppDrawer) -> None:
        """On wide viewports the open scrim is transparent but catches clicks."""
        assert drawer.scrim.visible is True
        assert drawer.scrim.opacity == 0.0
        assert drawer.scrim.ignore_interactions is False


class TestDrawerViewport:
    """Width and scrim follow the viewport class."""

    def test_desktop_keeps_the_full_width_and_no_scrim(self) -> None:
        drawer = AppDrawer(viewport=Viewport.from_width(1440))

        assert drawer.width == 300
        DrawerChecks.scrim_hidden(drawer)
        assert drawer.is_open is False

    def test_profile_header_has_a_bottom_hairline_above_mode(self) -> None:
        drawer = AppDrawer(viewport=Viewport.from_width(390))

        assert drawer.profile_header.border.bottom.width == 1
        assert drawer.profile_header.border.bottom.color == "#e0e0e0"

    def test_phone_keeps_300_when_it_fits(self) -> None:
        drawer = AppDrawer(viewport=Viewport.from_width(390))

        assert drawer.width == 300
        DrawerChecks.scrim_hidden(drawer)

    def test_narrow_phone_reserves_56_px(self) -> None:
        drawer = AppDrawer(viewport=Viewport.from_width(320))

        assert drawer.width == 264

    def test_tablet_uses_the_desktop_width(self) -> None:
        drawer = AppDrawer(viewport=Viewport.from_width(768))

        assert drawer.width == 300

    def test_apply_viewport_resizes_and_keeps_the_scrim_hidden_while_closed(
        self,
    ) -> None:
        drawer = AppDrawer(viewport=Viewport.from_width(1440))

        drawer.apply_viewport(Viewport.from_width(320))
        assert drawer.width == 264
        DrawerChecks.scrim_hidden(drawer)

        drawer.apply_viewport(Viewport.from_width(1440))
        assert drawer.width == 300
        DrawerChecks.scrim_hidden(drawer)

    def test_opening_on_a_phone_shows_the_scrim(self) -> None:
        drawer = AppDrawer(viewport=Viewport.from_width(390))

        drawer.open()

        assert drawer.is_open is True
        assert drawer.offset.x == 0
        DrawerChecks.scrim_shown(drawer)

    def test_tablet_opens_without_a_dimming_scrim(self) -> None:
        drawer = AppDrawer(viewport=Viewport.from_width(768))

        drawer.open()

        assert drawer.is_open is True
        DrawerChecks.scrim_click_catcher(drawer)

    def test_tablet_open_scrim_still_catches_outside_clicks(self) -> None:
        drawer = AppDrawer(viewport=Viewport.from_width(768))
        drawer.open()

        DrawerChecks.scrim_click_catcher(drawer)
        drawer.scrim.on_click(MagicMock())

        assert drawer.is_open is False
        DrawerChecks.scrim_hidden(drawer)

    def test_desktop_open_scrim_still_catches_outside_clicks(self) -> None:
        drawer = AppDrawer(viewport=Viewport.from_width(1440))
        drawer.open()

        DrawerChecks.scrim_click_catcher(drawer)
        drawer.scrim.on_click(MagicMock())

        assert drawer.is_open is False
        DrawerChecks.scrim_hidden(drawer)

    def test_closing_hides_the_scrim(self) -> None:
        drawer = AppDrawer(viewport=Viewport.from_width(390))
        drawer.open()

        drawer.close()

        assert drawer.is_open is False
        assert drawer.offset.x == -1
        DrawerChecks.scrim_hidden(drawer)

    def test_the_scrim_stays_mounted_while_opening_and_closing(self) -> None:
        """Keeping the Stack child in place preserves the drawer slide animation."""
        drawer = AppDrawer(viewport=Viewport.from_width(390))

        drawer.open()
        DrawerChecks.scrim_shown(drawer)

        drawer.close()
        DrawerChecks.scrim_hidden(drawer)

    def test_toggle_opens_and_closes(self) -> None:
        drawer = AppDrawer(viewport=Viewport.from_width(390))

        drawer.toggle()
        assert drawer.is_open is True
        drawer.toggle()
        assert drawer.is_open is False

    def test_scrim_click_closes_the_drawer(self) -> None:
        drawer = AppDrawer(viewport=Viewport.from_width(390))
        drawer.open()

        drawer.scrim.on_click(MagicMock())

        assert drawer.is_open is False
        DrawerChecks.scrim_hidden(drawer)

    def test_resizing_to_desktop_hides_the_scrim(self) -> None:
        drawer = AppDrawer(viewport=Viewport.from_width(390))
        drawer.open()

        drawer.apply_viewport(Viewport.from_width(768))

        DrawerChecks.scrim_click_catcher(drawer)


class TestDrawerCallbacks:
    """Choosing an item closes the drawer before calling its handler."""

    @staticmethod
    def tile(drawer: AppDrawer, index: int) -> MenuItem:
        tiles = [
            entry
            for section in drawer.sections
            for entry in section.entries
            if isinstance(entry, MenuItem)
        ]
        return tiles[index]

    def test_event_handler_receives_the_event_after_closing(self) -> None:
        called: list[object] = []

        def handler(event: ft.ControlEvent) -> None:
            called.append(event)

        drawer = AppDrawer(
            on_logout=handler,
            viewport=Viewport.from_width(390),
        )
        drawer.open()
        event = MagicMock()

        self.tile(drawer, 2).on_click(event)

        assert called == [event]
        assert drawer.is_open is False
        DrawerChecks.scrim_hidden(drawer)

    def test_no_argument_handler_is_called(self) -> None:
        called: list[bool] = []

        def handler() -> None:
            called.append(True)

        drawer = AppDrawer(
            on_profile=handler,
            viewport=Viewport.from_width(390),
        )
        drawer.open()

        self.tile(drawer, 0).on_click(MagicMock())

        assert called == [True]
        assert drawer.is_open is False

    def test_without_a_handler_the_item_has_no_click(self) -> None:
        drawer = AppDrawer(viewport=Viewport.from_width(390))

        assert self.tile(drawer, 0).on_click is None
        assert self.tile(drawer, 1).on_click is None
        assert self.tile(drawer, 2).on_click is None

    def test_update_data_writes_name_and_email(self) -> None:
        drawer = AppDrawer(viewport=Viewport.from_width(1440))

        drawer.update_data("Carmen", "García", "carmen@ejemplo.es")

        assert drawer.user_full_name.value == "Carmen García"
        assert drawer.user_email.value == "carmen@ejemplo.es"


class TestDrawerSections:
    """The drawer is a list of labelled sections and can grow."""

    def test_default_sections_have_account_and_session_entries(self) -> None:
        drawer = AppDrawer(viewport=Viewport.from_width(390))

        assert [section.section_title for section in drawer.sections] == [
            "Account",
            "Session",
        ]
        assert [entry.label for section in drawer.sections for entry in section.entries] == [
            "Profile",
            "Settings",
            "Logout",
        ]

    def test_a_custom_section_is_appended_without_changing_the_drawer(self) -> None:
        drawer = AppDrawer(viewport=Viewport.from_width(390))
        called: list[bool] = []

        drawer.add_section(
            MenuSection(
                "Extra",
                entries=[
                    MenuItem("New entry", on_click=lambda: called.append(True))
                ],
            )
        )
        drawer.open()
        entry = drawer.sections[-1].entries[0]
        entry.on_click(MagicMock())

        assert called == [True]
        assert drawer.is_open is False
        assert drawer.sections[-1] in drawer.menu_items.controls

    def test_sections_forward_the_viewport_to_their_entries(self) -> None:
        entry = MagicMock()
        section = MenuSection("Extra", entries=[entry])
        drawer = AppDrawer(
            sections=[section],
            viewport=Viewport.from_width(390),
        )
        entry.apply_viewport.reset_mock()

        drawer.apply_viewport(Viewport.from_width(1440))

        entry.apply_viewport.assert_called_once_with(Viewport.from_width(1440))
