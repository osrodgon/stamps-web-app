"""The Profile page skeleton opened from the drawer.

Sections and cards follow the Settings shell so the account, password and
personal-details forms can be added later without changing the menu.
"""

from __future__ import annotations

import flet as ft

from components.colors import GREY_700
from components.constants import FONT_SIZE_DEFAULT
from components.settings.settings_card import SettingsCard
from components.settings.settings_section import SettingsSection
from components.templates.account_page import AccountPage
from core.translations import _


class ProfilePage(AccountPage):
    """Profile page skeleton with the shared account card slot."""

    def __init__(self, page: ft.Page) -> None:
        super().__init__(page=page, title=_("profile.profile"))
        self._placeholder: ft.Text = ft.Text(
            _("profile.placeholder"),
            size=FONT_SIZE_DEFAULT,
            color=GREY_700,
        )
        self.profile_card: SettingsCard = SettingsCard(
            controls=[self._placeholder]
        )
        self.profile_section: SettingsSection = SettingsSection(
            _("profile.profile"),
            cards=[self.profile_card],
        )
        self.sections = [self.profile_section]
        self._sections_column.controls = self.sections
        self.main_page.update()
