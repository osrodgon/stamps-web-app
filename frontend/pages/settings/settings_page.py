"""The Settings hub: the entry point for user and app preferences.

The shared shell hosts the MODE card with the edit/view switch; language,
rows-per-page and account cards join the same sections without changing the
menu structure.
"""

from __future__ import annotations

import flet as ft

from components.colors import GREY_700
from components.constants import FONT_SIZE_XS
from components.layout.menu_toggle import MenuToggle
from components.settings.settings_card import SettingsCard
from components.settings.settings_section import SettingsSection
from components.templates.account_page import AccountPage
from core.edit_mode import EditMode
from core.translations import _


class SettingsPage(AccountPage):
    """Settings hub with extensible sections and the MODE card."""

    def __init__(self, page: ft.Page) -> None:
        super().__init__(page=page, title=_("profile.settings"))
        self.mode_toggle: MenuToggle = MenuToggle(
            _("settings.edit_mode_label"),
            value=EditMode.is_editing,
            on_change=self._schedule_edit_mode_change,
            padding=ft.Padding.symmetric(vertical=4),
        )
        self.register_mode_toggle(self.mode_toggle)
        self._mode_explanation: ft.Text = ft.Text(
            _("settings.edit_mode_explanation"),
            size=FONT_SIZE_XS,
            color=GREY_700,
        )
        self._mode_hint: ft.Text = ft.Text(
            _("settings.edit_mode_reset_hint"),
            size=FONT_SIZE_XS,
            color=GREY_700,
        )
        self.mode_card: SettingsCard = SettingsCard(
            controls=[
                self.mode_toggle,
                self._mode_explanation,
                self._mode_hint,
            ]
        )
        self.mode_section: SettingsSection = SettingsSection(
            _("settings.section_mode"),
            cards=[self.mode_card],
        )
        self.sections = [self.mode_section]
        self._sections_column.controls = self.sections
        self.main_page.update()
