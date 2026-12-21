"""
Sign up page for the Stamps web application.

This page provides the user interface for user registration, featuring:
- A background image (if available)
- A responsive auth layout with a centred signup card
- The brand in the flow on phones/tablets (scaled down) and pinned at the
  bottom on desktop
"""

from __future__ import annotations

from typing import Any, Optional

import flet as ft
import requests

from core.base_ui import BaseUI
from core.urls import URLs
from core.translations import _
from components.auth.auth_layout import AuthLayout
from components.auth.signup_card import SignupCard
from core.severity import Severity
from core.viewport import Viewport
from services.auth_service import AuthService
from settings import BACKGROUND_IMG


class SignupPage(ft.View, BaseUI):
    """The user registration page for the Stamps web application.

    This page provides the user interface for creating a new account,
    featuring:
    - A background image (if available in assets)
    - A responsive signup card with form fields (first name, last name,
      username, email, password, confirm password)
    - Brand footer component

    The page extends both ft.View (for routing) and BaseUI (for logging
    and common utilities like notifications).

    Attributes:
        main_page: The Flet page instance.
        background: The background image container.
        signup_card: The SignupCard component with form fields.
        auth_layout: The responsive foreground around card and brand.
        auth_service: The AuthService for API calls.
        viewport: initial viewport classification.
    """

    main_page: ft.Page
    background: ft.Container
    signup_card: SignupCard
    auth_layout: AuthLayout
    auth_service: AuthService
    sign_up_card: SignupCard
    viewport: Viewport

    def __init__(self, page: ft.Page) -> None:
        self.log.debug("Initializating SignupPage...")
        self.main_page = page
        self.auth_service = AuthService()
        self.viewport = Viewport.from_page(page)

        # Background Image (only if file exists)
        self.background = self._set_background(BACKGROUND_IMG)

        # Signup card - centred in the responsive foreground
        self.log.debug("Loading Signup Card...")
        self.sign_up_card = SignupCard(
            on_sign_up_click=self.on_sign_up,
            on_sign_up_cancel=self._handle_sign_up_cancel,
            viewport=self.viewport,
        )
        self.signup_card = self.sign_up_card
        self.auth_layout = AuthLayout(
            background=self.background,
            card=self.sign_up_card,
            viewport=self.viewport,
        )

        super().__init__(
            route=URLs.Frontend.signup,
            padding=0,
            controls=[self.auth_layout],
        )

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

    async def on_sign_up(
        self, e: Optional[ft.ControlEvent] = None
    ) -> Optional[object]:
        self.log.debug("Sign up button clicked")
        if not self.sign_up_card.is_valid():
            self.main_page.update()
            return None
        self.log.debug("Sign up data valid. Attempting to create a user...")
        payload = self.sign_up_card.get_payload()
        self.sign_up_card.set_busy(True)
        try:
            response = await self.auth_service.signup(payload)
        finally:
            self.sign_up_card.set_busy(False)

        # No response from backend
        if response is None:
            error_msg = _("messages.no_response")
            self.log.error(error_msg)
            await self.show_notification(
                error_msg, severity=Severity.ERROR, duration=1500
            )
            return error_msg

        data = response.json()
        if response.status_code != requests.codes.created:
            error_msg = data["errors"][0]["message"]
            self.log.error(f"Sig up failed: {error_msg}")
            await self.show_notification(
                f"Error: {error_msg}", severity=Severity.ERROR, duration=1500
            )
            return response

        # Sign up successful
        await self.show_notification(_("auth.sign_up_success"), wait=True)
        await self.main_page.push_route(URLs.Frontend.login)
        self.main_page.update()
        return None

    async def _handle_sign_up_cancel(
        self, e: Optional[ft.ControlEvent] = None
    ) -> None:
        self.log.debug("Sign up cancelled.")
        await self.main_page.push_route(URLs.Frontend.login)
