"""
Login page for the Stamps web application (Flet frontend).

This page provides the user interface for authentication, featuring a background
image, a responsive auth layout with a centred login card, a top-right language
selector and the brand in the flow on phones/tablets. Language changes are
persisted to SharedPreferences and synchronized with the translation module.
"""

from __future__ import annotations

import asyncio
from typing import Any, Optional

import flet as ft
import requests

from components.auth.auth_layout import AuthLayout
from components.auth.login_card import LoginCard
from core.urls import URLs
from core.translations import _, set_language, get_language
from core.severity import Severity
from components.buttons.text_button import TextButton
from core.viewport import Viewport
from services.auth_service import AuthService
from core.base_ui import BaseUI
from core.data_desk import DataDeskEntry
from components.constants import TOUCH_TARGET
from settings import BACKGROUND_IMG, USER_LANGUAGE


class LoginPage(ft.View, BaseUI):
    """
    The login page view for the Stamps web application.

    This page provides the user interface for authentication, featuring:
    - A background image (if available)
    - A responsive auth card with username/password fields
    - A language selector button (top-right) for switching between
      English and Spanish
    - The brand scaled and placed in the scroll flow on compact viewports

    The page extends both ft.View (for routing) and BaseUI (for logging
    and common utilities like notifications). Language changes are persisted to
    SharedPreferences and synchronized with the translation module.

    Attributes:
        main_page (ft.Page): root page waiting for the auth view.
        background (ft.Container): the background image container.
        lang_button (ft.Container): the language selector container.
        auth_layout (AuthLayout): responsive foreground around card and brand.
        prefs (ft.SharedPreferences): persisted language and session storage.
        auth_service (AuthService): login API service.
        login_card (LoginCard): the card with the form.
        viewport (Viewport): initial viewport classification.
    """

    main_page: ft.Page
    background: ft.Container
    lang_button: ft.Container
    auth_layout: AuthLayout
    prefs: ft.SharedPreferences
    auth_service: AuthService
    login_card: LoginCard
    viewport: Viewport

    CLEAR_PREFILL_WINDOW: float = 3.0
    CLEAR_PREFILL_STEP: float = 0.25
    FOCUS_CLEAR_DELAY: float = 0.1

    def __init__(self, page: ft.Page) -> None:
        """
        Initialize the LoginPage with its background, language selector and card.

        The language button text is determined by the current language
        (shows 'EN' if Spanish is active, 'ES' if English is active).

        Args:
            page: The root Flet page instance, used for navigation and page
                operations.
        """
        self.log.debug("Initializing LoginPage...")
        self.main_page = page
        self.prefs = ft.SharedPreferences()
        self.auth_service = AuthService()
        self.data_desk = DataDeskEntry()
        self.viewport = Viewport.from_page(page)

        # Background Image (only if file exists)
        self.background = self._set_background(BACKGROUND_IMG)

        # Language Selector (Top Right)
        self.log.debug("Loading language selector control...")
        if get_language() == "es":
            lang_text = _("branding.language_en").upper()
        else:
            lang_text = _("branding.language_es").upper()
        self.lang_button = ft.Container(
            content=TextButton(
                text=lang_text,
                size=14,
                font_family="Roboto-Bold",
                height=TOUCH_TARGET,
                on_click=self._handle_language_change,
            ),
            padding=10,
            top=0,
            right=0,
        )

        # Login Card - centred in the responsive foreground
        self.log.debug("Loading Login Card...")
        self._field_focused = False
        self.login_card = LoginCard(
            on_login_click=self.on_login,
            on_sign_up_click=self._handle_sign_up,
            viewport=self.viewport,
            on_field_focus=self._on_field_focus,
        )
        self.auth_layout = AuthLayout(
            background=self.background,
            card=self.login_card,
            viewport=self.viewport,
            language=self.lang_button,
        )

        super().__init__(
            route=URLs.Frontend.login,
            padding=0,
            controls=[self.auth_layout],
        )
        self.main_page.run_task(self._watch_prefilled_fields)

    def _on_field_focus(self) -> None:
        """Stop the initial sweep and clear anything autofilled on focus."""
        if self._field_focused:
            return
        self._field_focused = True
        self.main_page.run_task(self._clear_after_focus)

    async def _clear_after_focus(self) -> None:
        """Clear a browser autofill that fired when the field was focused."""
        await asyncio.sleep(self.FOCUS_CLEAR_DELAY)
        self._force_clear_fields()

    async def _watch_prefilled_fields(self) -> None:
        """Keep forcing empty fields until the user starts interacting."""
        waited = 0.0
        while waited < self.CLEAR_PREFILL_WINDOW and not self._field_focused:
            await asyncio.sleep(self.CLEAR_PREFILL_STEP)
            waited += self.CLEAR_PREFILL_STEP
            if self._field_focused:
                return
            self._force_clear_fields()

    def _force_clear_fields(self) -> None:
        """Send a sentinel and then blank so Flet patches the client fields."""
        self.login_card.username.value = " "
        self.login_card.password.value = " "
        try:
            self.main_page.update()
            self.login_card.clear_fields()
            self.main_page.update()
        except RuntimeError:
            pass

    def apply_viewport(self, width: Any, height: Any = None) -> None:
        """Reflow the auth layout when the layout class changes.

        Args:
            width: new viewport width in logical pixels.
            height: new viewport height in logical pixels.
        """
        viewport = Viewport.from_width(width, height)
        if viewport.layout_class == self.viewport.layout_class:
            self.viewport = viewport
            return
        self.viewport = viewport
        self.auth_layout.apply_viewport(viewport)
        self.main_page.update()

    async def on_login(self, e: ft.ControlEvent) -> Optional[object]:
        """
        Handle the login button click event.

        Validates that username and password are present, disables the button
        while the request is in flight, and redirects according to user type.

        Args:
            e: The click event from the login button.

        Returns:
            The error message or response on failure, or None on success.
        """
        if not self.login_card.is_valid():
            message = _("auth.username_password_required")
            self.log.debug(message)
            await self.show_notification(
                message, severity=Severity.WARNING, duration=1500
            )
            return message

        self.log.debug("Login data valid. Attempting login...")
        payload = self.login_card.get_payload()
        self.login_card.set_busy(True)
        try:
            response = await self.auth_service.login(payload)
        finally:
            self.login_card.set_busy(False)

        # No response from backend
        if response is None:
            error_msg = _("messages.no_response")
            self.log.error(error_msg)
            await self.show_notification(
                error_msg, severity=Severity.ERROR, duration=1500
            )
            return error_msg

        data = response.json()
        # Login failed
        if response.status_code != requests.codes.ok:
            error_msg = data["errors"][0]["message"]
            self.log.error(f"Login failed: {error_msg}")
            await self.show_notification(
                _("auth.login_error"), severity=Severity.ERROR, duration=1500
            )
            return response

        # Login Success. Store auth token and user data in SharedPreferences
        self.log.debug("Login successful")
        token = data["data"].get("token", None)
        user_data = data["data"].get("payload", None)
        if token and user_data:
            self.log.debug("Auth token and user data stored in SharedPreferences")
            await self._save_user(token, user_data)

        # Redirect based on user type
        if user_data and user_data.get("is_admin"):
            if not token or not await self.data_desk.open(token):
                error_msg = _("auth.datadesk_error")
                self.log.error(error_msg)
                await self.show_notification(
                    error_msg, severity=Severity.ERROR, duration=2500
                )
                return error_msg
            return None

        await self.main_page.push_route(URLs.Frontend.collections)
        return None

    async def _handle_sign_up(self, e: ft.ControlEvent) -> None:
        """Navigate to the sign-up page."""
        self.log.debug("Navigating to Sign Up page")
        await self.main_page.push_route(URLs.Frontend.signup)

    async def _handle_language_change(self, e: ft.ControlEvent) -> None:
        """
        Toggle the application language between English and Spanish.

        Persists the choice, updates the translation module, refreshes the
        login card and both brand placements, and syncs the page locale.

        Args:
            e: The click event from the language button.
        """
        current_text = e.control.content.value

        if current_text == _("branding.language_es").upper():
            await self.prefs.set(USER_LANGUAGE, "es")
            set_language("es")  # Update the language in the translations module
            e.control.content.value = _("branding.language_en").upper()

            self.log.debug("Language changed to Spanish.")
        else:
            await self.prefs.set(USER_LANGUAGE, "en")
            set_language("en")  # Update the language in the translations module
            e.control.content.value = _("branding.language_es").upper()

            self.log.debug("Language changed to English.")

        # Sync Flet page locale so DatePicker etc. pick up the new language
        self.page.locale_configuration = ft.LocaleConfiguration(
            current_locale=ft.Locale(
                get_language(),
                "US" if get_language() == "en" else "ES",
            ),
            supported_locales=[
                ft.Locale("en", "US"),
                ft.Locale("es", "ES"),
            ],
        )
        self.auth_layout.update_brand()
        self.login_card.update()
        self.page.update()
