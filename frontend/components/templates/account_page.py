"""Shared shell for leaf pages opened from the drawer (Settings, Profile).

The page owns the compact header, the back crumb, the drawer built from menu
sections and a scrollable vertical list of sections. New account screens can
reuse this shell and only provide their section controls.
"""

from __future__ import annotations

from typing import Optional

import flet as ft

from components.buttons.icon_button import IconButton
from components.colors import DARK_BLUE_GREY
from components.layout.app_header import AppHeader
from components.layout.header_crumbs import HeaderCrumbs
from components.templates.standard_page import StandardPage
from core.translations import _
from core.urls import URLs
from core.viewport import Viewport
from settings import USER_EMAIL, USER_FIRST_NAME, USER_LAST_NAME


class AccountPage(StandardPage):
    """A settings-like page with header, back crumb, drawer and scroll body.

    Args:
        page: the Flet page.
        title: translated page title used in the breadcrumb.
        sections: sections/cards rendered in the body.
        back_route: route opened by the breadcrumb back link.
    """

    MAX_WIDTH: int = 720

    def __init__(
        self,
        page: ft.Page,
        title: str,
        sections: Optional[list[ft.Control]] = None,
        back_route: str = URLs.Frontend.collections,
    ) -> None:
        super().__init__(page=page)
        self._back_route: str = back_route
        self.sections: list[ft.Control] = list(sections or [])

        self.header = self.set_app_header(AppHeader())
        self._menu: IconButton = IconButton(
            icon=ft.Icons.MENU,
            bgcolor=DARK_BLUE_GREY,
            on_click=self.menu_clicked,
            viewport=self.viewport,
        )
        self._crumbs: HeaderCrumbs = HeaderCrumbs(
            [
                (_("collections.title"), self._back),
                (title, None),
            ],
            on_back=self._back,
        )
        self._crumbs.apply_viewport(self.viewport)
        self.header.apply_viewport(self.viewport)
        self.header.add_left(self._menu)
        self.header.center_area.alignment=ft.MainAxisAlignment.START
        self.header.add_center(self._crumbs)

        self.drawer = self.build_drawer()
        self._sections_column: ft.Column = ft.Column(
            controls=self.sections,
            expand=True,
            scroll=ft.ScrollMode.AUTO,
            spacing=16,
            tight=True,
            horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
        )
        self._sections_box: ft.Container = ft.Container(
            content=self._sections_column,
            width=self._content_width(self.viewport),
        )
        self.content_area: ft.Container = ft.Container(
            expand=True,
            content=ft.Row(
                controls=[self._sections_box],
                alignment=ft.MainAxisAlignment.CENTER,
                vertical_alignment=ft.CrossAxisAlignment.STRETCH,
                expand=True,
            ),
        )
        self.register_content_area(self.content_area)
        self.main.content = ft.Stack(
            controls=[self.content_area, self.drawer.scrim, self.drawer],
            expand=True,
        )
        page.run_task(self.read_prefs)

    async def read_prefs(self) -> None:
        """Fill the drawer profile from the stored session preferences."""
        prefs = ft.SharedPreferences()
        first_name = await prefs.get(USER_FIRST_NAME)
        last_name = await prefs.get(USER_LAST_NAME)
        email = await prefs.get(USER_EMAIL)
        self.drawer.update_data(first_name, last_name, email)

    def on_viewport_changed(self, viewport: Viewport) -> None:
        """Reflow the shell, drawer and section controls in place."""
        self.header.apply_viewport(viewport)
        self._crumbs.apply_viewport(viewport)
        self.drawer.apply_viewport(viewport)
        self._menu.apply_viewport(viewport)
        self._sections_box.width = self._content_width(viewport)
        for section in self.sections:
            apply = getattr(section, "apply_viewport", None)
            if callable(apply):
                apply(viewport)

    def _content_width(self, viewport: Viewport) -> int:
        """The readable column width for the current viewport."""
        available = int(viewport.width - 2 * self._padding_for(viewport))
        return max(1, min(self.MAX_WIDTH, available))

    async def menu_clicked(self, event: Optional[ft.ControlEvent] = None) -> None:
        """Open or close the drawer."""
        self.drawer.toggle()
        self.main_page.update()

    async def _back(self, event: Optional[ft.ControlEvent] = None) -> None:
        """Return to the parent page."""
        await self.main_page.push_route(self._back_route)
