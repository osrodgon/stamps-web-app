"""The Settings hub: the entry point for user and app preferences.

ED1 creates the shared shell and the MODE card slot; later steps fill the mode
switch, language, rows-per-page and account cards without changing the menu.
"""

from __future__ import annotations

import flet as ft

from components.colors import GREY_700
from components.constants import FONT_SIZE_DEFAULT
from components.settings.settings_card import SettingsCard
from components.settings.settings_section import SettingsSection
from components.templates.account_page import AccountPage
from core.translations import _


class SettingsPage(AccountPage):
    """Settings hub with extensible sections and the mode card slot."""

    def __init__(self, page: ft.Page) -> None:
        super().__init__(page=page, title=_("profile.settings"))
        self._mode_placeholder: ft.Text = ft.Text(
            _("settings.mode_placeholder"),
            size=FONT_SIZE_DEFAULT,
            color=GREY_700,
        )
        self.mode_card: SettingsCard = SettingsCard(
            controls=[self._mode_placeholder]
        )
        self.mode_section: SettingsSection = SettingsSection(
            _("settings.section_mode"),
            cards=[self.mode_card],
        )
        self.sections = [self.mode_section]
        self._sections_column.controls = self.sections
        self.main_page.update()
