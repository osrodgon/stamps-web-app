"""
Login card component for user authentication.

This module provides the LoginCard component for user login with
username and password fields, including validation and error display.
"""

from __future__ import annotations

from typing import Callable, Optional

import flet as ft
from core.translations import _
from components.buttons.primary_button import PrimaryButton
from components.form.text_field import TextField
from components.buttons.link_button import LinkButton
from components.colors import GREY_700, DELETE_RED
from core.base_ui import BaseUI
from core.viewport import Viewport
from components.constants import (
    BUTTON_HEIGHT,
    CARD_BORDER_RADIUS,
    CARD_PADDING,
    CARD_SHADOW_BLUR,
    CARD_SHADOW_OPACITY,
    CARD_SPACING,
    FONT_SIZE_DEFAULT,
    FONT_SIZE_HEADING,
    FONT_SIZE_XS,
    TOUCH_TARGET,
)


class LoginCard(ft.Container, BaseUI):
    """A login card with username/password fields, sign-in button, and sign-up link.

    The card sits in a single column at a width bounded by the viewport, so its
    fields and primary button fill the card instead of relying on intrinsic
    sizing or one-child rows.

    Attributes:
        username: Input field for the username.
        password: Input field for the password (with reveal toggle).
        sign_in: Button to trigger the login action.
        sign_in_header: Header text displaying 'Sign In'.
        sign_in_desc: Description text prompting username/password entry.
        sign_up_text: Text prompting users without an account.
        sign_up_button: Link button navigating to sign-up.
        error_message: Text control for displaying login errors.
        size: Default font size for text elements.
        busy: Whether a login request is in flight.
    """

    username: TextField
    password: TextField
    sign_in: PrimaryButton
    sign_in_header: ft.Text
    sign_in_desc: ft.Text
    sign_up_text: ft.Text
    sign_up_button: LinkButton
    error_message: ft.Text
    busy: bool = False
    size: int = FONT_SIZE_DEFAULT

    #: Width caps for the desktop card and for phones/tablets.
    DESKTOP_WIDTH: int = 420
    COMPACT_WIDTH: int = 380
    MARGIN: int = 16

    def __init__(
        self,
        on_login_click: Callable,
        on_sign_up_click: Callable,
        viewport: Optional[Viewport] = None,
        on_field_focus: Optional[Callable] = None,
    ) -> None:
        """Build the login card with text fields, buttons, and layout.

        The sign-in button's data property holds references to the username
        and password fields so the handler can read their values via
        ``e.control.data``.

        Args:
            on_login_click: Called when the sign-in button is clicked.
            on_sign_up_click: Called when the sign-up link is clicked.
            viewport: initial viewport classification (desktop by default).
        """
        self.log.debug("Initializing LoginCard...")

        super().__init__()

        self.on_login_click = on_login_click
        self.on_sign_up_click = on_sign_up_click
        self.on_field_focus = on_field_focus

        self.sign_in_header = ft.Text(
            _("auth.sign_in"),
            size=FONT_SIZE_HEADING,
            font_family="Roboto-Bold",
            color=ft.Colors.BLACK,
        )
        self.sign_in_desc = ft.Text(
            _("auth.username_and_password"),
            size=self.size,
            font_family="Roboto",
            color=GREY_700,
        )
        self.username = TextField(
            label=_("auth.username"),
            on_submit=self._handle_login_click,
            on_focus=self._handle_field_focus,
            expand=False,
            capitalization=ft.TextCapitalization.NONE,
            autocorrect=False,
            autofill_hints=None,
        )
        self.password = TextField(
            label=_("auth.password"),
            password=True,
            can_reveal_password=True,
            on_submit=self._handle_login_click,
            on_focus=self._handle_field_focus,
            expand=False,
            autofill_hints=None,
        )

        self.sign_in = PrimaryButton(
            text=_("auth.sign_in").upper(),
            on_click=self._handle_login_click,
            data={
                "username": self.username,
                "password": self.password,
            },
            expand=False,
        )

        self.sign_up_text = ft.Text(
            _("auth.no_account"),
            color=GREY_700,
            size=self.size,
            font_family="Roboto",
        )
        self.sign_up_button = LinkButton(
            _("auth.sign_up"),
            on_click=self.on_sign_up_click,
            size=self.size,
        )

        self.error_message = ft.Text(
            "",
            size=FONT_SIZE_XS,
            color=DELETE_RED,
            font_family="Roboto",
            visible=False,
        )

        self.content = ft.Column(
            controls=[
                self.sign_in_header,
                self.sign_in_desc,
                self.username,
                self.password,
                self.error_message,
                self.sign_in,
                ft.Row(
                    controls=[self.sign_up_text, self.sign_up_button],
                    alignment=ft.MainAxisAlignment.CENTER,
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    spacing=4,
                    run_spacing=0,
                    wrap=True,
                ),
            ],
            spacing=CARD_SPACING,
            tight=True,
            horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
        )

        self.bgcolor = ft.Colors.WHITE
        self.padding = CARD_PADDING
        self.border_radius = CARD_BORDER_RADIUS
        self.shadow = ft.BoxShadow(
            blur_radius=CARD_SHADOW_BLUR,
            color=ft.Colors.with_opacity(CARD_SHADOW_OPACITY, ft.Colors.BLACK),
        )
        self.apply_viewport(viewport or Viewport.from_width(None))

    def width_for(self, viewport: Viewport) -> int:
        """The card width for a viewport, capped by the available space.

        Args:
            viewport: the viewport to size the card for.

        Returns:
            Card width in pixels (integer).
        """
        preferred = (
            self.DESKTOP_WIDTH if viewport.is_desktop else self.COMPACT_WIDTH
        )
        return int(
            viewport.available_width(preferred=preferred, margin=self.MARGIN)
        )

    def apply_viewport(self, viewport: Viewport) -> None:
        """Resize the card and its button for the viewport class.

        Args:
            viewport: the current viewport classification.
        """
        self.width = self.width_for(viewport)
        self.sign_in.height = (
            BUTTON_HEIGHT if viewport.is_desktop else TOUCH_TARGET
        )

    def set_busy(self, busy: bool) -> None:
        """Disable the sign-in button while a request is in flight.

        Args:
            busy: whether a login request is running.
        """
        self.busy = busy
        self.sign_in.disabled = busy
        try:
            self.sign_in.update()
        except RuntimeError:
            pass

    def _handle_field_focus(self, e: ft.ControlEvent) -> None:
        """Tell the page that the user has started interacting with a field."""
        if self.on_field_focus is not None:
            self.on_field_focus()

    async def _handle_login_click(self, e: ft.ControlEvent) -> None:
        """Handle login button click with validation."""
        self.log.debug("Handling login button click...")
        if self.busy:
            return

        self.clear_errors()

        if not self.is_valid():
            self._show_validation_errors()
            self.update()
            return

        self.update()
        await self.on_login_click(e)

    def _show_validation_errors(self) -> None:
        """Show error styling on invalid fields."""
        self.log.debug("Showing validation errors on login form")

        if not self.username.value:
            self.username.border_color = DELETE_RED
            self.username.focused_border_color = DELETE_RED

        if not self.password.value:
            self.password.border_color = DELETE_RED
            self.password.focused_border_color = DELETE_RED

    def clear_errors(self) -> None:
        """Clear all error states and messages."""
        self.log.debug("Clearing all error states and messages")

        self.error_message.value = ""
        self.error_message.visible = False
        self.username.border_color = None
        self.password.border_color = None

    def clear_fields(self) -> None:
        """Clear both fields, including a browser's autofilled values."""
        self.log.debug("Clearing login fields")
        self.username.value = ""
        self.password.value = ""
        self.clear_errors()

    def update(self) -> None:
        """Refresh all translatable text to match the current locale.

        Updates labels, button text, header, description, and sign-up prompt.
        Call ``page.update()`` afterward to re-render the component.
        """
        self.log.debug("Updating LoginCard text...")

        self.username.label = _("auth.username")
        self.password.label = _("auth.password")
        self.sign_in.content = ft.Text(_("auth.sign_in").upper())
        self.sign_in_header.value = _("auth.sign_in")
        self.sign_in_desc.value = _("auth.username_and_password")
        self.sign_up_text.value = _("auth.no_account")
        self.sign_up_button.content = ft.Text(_("auth.sign_up"))
        try:
            if self.page:
                self.page.update()
        except RuntimeError:
            pass

    def is_valid(self) -> bool:
        """Check that both username and password are filled in."""
        valid = bool(self.username.value and self.username.value.strip()) and \
                bool(self.password.value and self.password.value.strip())
        self.log.debug(f"Login form validation result: {valid}")
        return valid

    def get_payload(self) -> dict[str, str]:
        """Return the current username and password as a dict."""
        self.log.debug("Getting login form payload...")

        return {
            "username": self.username.value,
            "password": self.password.value,
        }
