import asyncio
from typing import Any, Optional

import flet as ft
from core.base_ui import BaseUI
from core.translations import _
from core.urls import URLs
from core.viewport import Viewport
from components.buttons.primary_button import PrimaryButton


class NotFoundPage(ft.View, BaseUI):
    """A 404 Not Found page displayed for unknown routes.

    Shows a centered layout with a 404 message, descriptive text, and a button
    to navigate back to the home page. The content is wrapped in a bounded,
    centered scroll area so short or landscape phones can scroll while taller
    screens keep it centered. Sizes follow the viewport class.
    """

    main_page: ft.Page
    viewport: Viewport

    PHONE_CODE_SIZE: int = 112
    DESKTOP_CODE_SIZE: int = 150
    PHONE_PADDING: int = 16
    TABLET_PADDING: int = 24
    DESKTOP_PADDING: int = 20
    PHONE_MARGIN_H: int = 16
    PHONE_MARGIN_V: int = 12
    TABLET_MARGIN_H: int = 24
    TABLET_MARGIN_V: int = 20
    DESKTOP_MARGIN: int = 30
    TOUCH_BUTTON_HEIGHT: int = 44
    DESKTOP_BUTTON_HEIGHT: int = 40

    def __init__(self, page: ft.Page) -> None:
        """Initialize the 404 page with centered message and home button."""
        super().__init__(
            route=URLs.Frontend.not_found,
            padding=0,
        )
        self.main_page = page
        self.route = URLs.Frontend.not_found
        self.padding = 0
        self.viewport = Viewport.from_page(page)
        self.alignment = ft.Alignment.CENTER

        self._code: ft.Text = ft.Text(
            "404",
            size=self.DESKTOP_CODE_SIZE,
            font_family="Roboto-Black",
            color=ft.Colors.BLUE_700,
        )
        self._title: ft.Text = ft.Text(
            _("errors.you_are_lost"),
            size=24,
            font_family="Roboto-Bold",
            text_align=ft.TextAlign.CENTER,
        )
        self._message: ft.Container = ft.Container(
            ft.Markdown(_("errors.page_not_found")),
            alignment=ft.Alignment.CENTER,
            margin=self.DESKTOP_MARGIN,
        )
        self._home_button: PrimaryButton = PrimaryButton(
            _("errors.take_me_home"),
            icon=ft.Icons.HOME,
            on_click=self._go_home,
            expand=False,
        )
        self._footer: ft.Text = ft.Text(
            "Stamps App",
            size=14,
            color=ft.Colors.GREY_400,
        )
        self._column: ft.Column = ft.Column(
            alignment=ft.MainAxisAlignment.CENTER,
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            controls=[
                self._code,
                self._title,
                self._message,
                self._home_button,
                self._footer,
            ],
            spacing=10,
            tight=True,
            scroll=ft.ScrollMode.AUTO,
        )
        self._body: ft.Container = ft.Container(
            expand=True,
            alignment=ft.Alignment.CENTER,
            padding=self.DESKTOP_PADDING,
            content=self._column,
        )
        self.controls = [self._body]
        self._apply_sizes(self.viewport)

    def _apply_sizes(self, viewport: Viewport) -> None:
        """Apply padding, code size, marks margins and button height."""
        if viewport.is_phone:
            self._code.size = self.PHONE_CODE_SIZE
            self._body.padding = self.PHONE_PADDING
            self._message.margin = ft.Margin(
                left=self.PHONE_MARGIN_H,
                right=self.PHONE_MARGIN_H,
                top=self.PHONE_MARGIN_V,
                bottom=self.PHONE_MARGIN_V,
            )
            self._home_button.height = self.TOUCH_BUTTON_HEIGHT
        elif viewport.is_tablet:
            self._code.size = self.DESKTOP_CODE_SIZE
            self._body.padding = self.TABLET_PADDING
            self._message.margin = ft.Margin(
                left=self.TABLET_MARGIN_H,
                right=self.TABLET_MARGIN_H,
                top=self.TABLET_MARGIN_V,
                bottom=self.TABLET_MARGIN_V,
            )
            self._home_button.height = self.TOUCH_BUTTON_HEIGHT
        else:
            self._code.size = self.DESKTOP_CODE_SIZE
            self._body.padding = self.DESKTOP_PADDING
            self._message.margin = self.DESKTOP_MARGIN
            self._home_button.height = self.DESKTOP_BUTTON_HEIGHT

    def apply_viewport(self, width: Any, height: Any = None) -> None:
        """Reflow the 404 page when the layout class changes.

        Args:
            width: new viewport width in logical pixels.
            height: new viewport height in logical pixels.
        """
        viewport = Viewport.from_width(width, height)
        if viewport.layout_class == self.viewport.layout_class:
            self.viewport = viewport
            return
        self.viewport = viewport
        self._apply_sizes(viewport)
        update = getattr(self.main_page, "update", None)
        if callable(update):
            update()

    def _go_home(self, e: Optional[ft.ControlEvent]) -> None:
        """Navigate to root page."""
        asyncio.create_task(self.main_page.push_route(URLs.Frontend.root))
