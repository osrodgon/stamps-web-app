"""
Navigation drawer component for the application.

This module provides a side drawer (navigation menu) that slides in from
the left side of the screen. It displays user profile information,
navigation menu items, and the organization logo.

On narrow viewports (< 768 px, below `md`) the drawer is capped to
`min(300, width - 56)` and gets a scrim behind it that closes the drawer when
tapped. Wider viewports keep the existing slide-over behaviour.
"""

from __future__ import annotations

import inspect
from typing import Callable, Optional

import flet as ft

from settings import ORG_LOGO
from core.translations import _
from core.viewport import Breakpoints, Viewport
from components.constants import DRAWER_ANIMATION_DURATION, DRAWER_WIDTH


class AppDrawer(ft.Container):
    """
    A sliding navigation drawer component.

    This component provides a side menu that slides in from the left edge
    of the screen. It includes:
    - User profile section with name and email
    - Menu items (Profile, Settings, Logout)
    - Organization logo at the bottom
    - A scrim control (for narrow viewports) that must be placed behind the
      drawer in the page's stack

    The drawer animates in/out with a smooth slide transition and can be
    triggered by a menu button in the header.

    Attributes:
        user_full_name (ft.Text): Display name of the logged-in user.
        user_email (ft.Text): Email address of the logged-in user.
        scrim (ft.Container): Dismissing scrim for narrow viewports.
    """

    user_full_name: ft.Text
    user_email: ft.Text
    scrim: ft.Container
    #: Reserved gap left uncovered when the drawer covers a phone screen.
    NARROW_GAP: int = 56

    def __init__(
        self,
        on_logout: Optional[Callable] = None,
        on_profile: Optional[Callable] = None,
        on_settings: Optional[Callable] = None,
        viewport: Optional[Viewport] = None,
    ) -> None:
        """
        Initialize the AppDrawer component.

        Sets up the drawer layout with profile header, menu items, and logo.
        Configures animation properties for smooth slide transitions.

        Args:
            on_logout: called when the logout item is clicked.
            on_profile: called when the profile item is clicked.
            on_settings: called when the settings item is clicked.
            viewport: initial viewport classification; desktop by default.
        """
        super().__init__()
        self.width = DRAWER_WIDTH
        self.bgcolor = ft.Colors.GREY_50
        self.shadow = ft.BoxShadow(blur_radius=5, color=ft.Colors.BLACK_26)

        # Subtle right border to separate from main content
        self.border = ft.Border.only(right=ft.BorderSide(1, ft.Colors.BLACK_12))
        self.padding = ft.Border.only(top=0, left=0, right=0, bottom=0)

        self.offset = ft.Offset(-1, 0)
        self.animate_offset = ft.Animation(DRAWER_ANIMATION_DURATION, "decelerate")
        self.animate_size = ft.Animation(DRAWER_ANIMATION_DURATION, "decelerate")

        #: Scrim sibling placed behind the drawer in the page Stack.
        #: It stays mounted (visible=True) and toggles opacity/ignore_interactions:
        #: changing `visible` changes the Stack child list, recreates the drawer
        #: element on mobile and cancels its slide animation (ED0, 2026-12-22).
        self.scrim = ft.Container(
            left=0,
            top=0,
            right=0,
            bottom=0,
            bgcolor=ft.Colors.with_opacity(0.42, ft.Colors.BLACK),
            visible=True,
            opacity=0.0,
            ignore_interactions=True,
            animate_opacity=ft.Animation(
                DRAWER_ANIMATION_DURATION, "decelerate"
            ),
            on_click=self._on_scrim_click,
        )
        self._narrow: bool = False

        # 1. Profile Header Area
        self.user_full_name = ft.Text("Unknown", font_family="Roboto-Bold", size=18, color=ft.Colors.BLACK_87)
        self.user_email = ft.Text("Unknown", size=14, color=ft.Colors.BLUE_600)
        self.profile_header = ft.Container(
            content=ft.Row([
                ft.Icon(
                    ft.Icons.ACCOUNT_CIRCLE,
                    size=50,
                    color=ft.Colors.BLUE_400
                ),
                ft.Column([
                    self.user_full_name,
                    self.user_email,
                ], spacing=0)
            ]),
            bgcolor=ft.Colors.WHITE,
            padding=ft.Border.only(top=20, bottom=20, left=10, right=10),
            alignment=ft.Alignment.CENTER
        )

        # 2. Menu Items Area
        # Using a Column with expand=True so it pushes the logo to the bottom
        self.menu_items = ft.Column(
            controls=[
                ft.Divider(height=1, color=ft.Colors.BLACK),
                ft.ListTile(
                    leading=ft.Icon(ft.Icons.PERSON, color=ft.Colors.BLACK_54),
                    title=ft.Text(_("profile.profile"), color=ft.Colors.BLACK_87),
                    on_click=self._closing(on_profile),
                ),
                ft.ListTile(
                    leading=ft.Icon(ft.Icons.SETTINGS, color=ft.Colors.BLACK_54),
                    title=ft.Text(_("profile.settings"), color=ft.Colors.BLACK_87),
                    on_click=self._closing(on_settings),
                ),
                ft.Divider(height=1, color=ft.Colors.BLACK_12),
                ft.ListTile(
                    leading=ft.Icon(ft.Icons.LOGOUT, color=ft.Colors.RED_400),
                    title=ft.Text(_("auth.logout"), color=ft.Colors.RED_400),
                    on_click=self._closing(on_logout),
                ),
            ],
            expand=True,  # This takes up all available middle space
            scroll=ft.ScrollMode.ADAPTIVE,
            spacing=0
        )

        # 3. Logo Area (Bottom)
        self.logo_footer = ft.Container(
            content=ft.Column([
                ft.Image(
                    src=ORG_LOGO,  # Replace with your local assets path
                    width=None,
                    height=75
                ),
            ], horizontal_alignment=ft.CrossAxisAlignment.CENTER),
            alignment=ft.Alignment.BOTTOM_RIGHT,
            padding=ft.Border.only(right=20, bottom=20)
        )

        # Main Layout of the Drawer
        self.content = ft.Container(
            content=ft.Column(
                controls=[
                    self.profile_header,
                    self.menu_items,
                    self.logo_footer
                ],
                spacing=0,
                expand=True
            ),
            width=0,
            clip_behavior=ft.ClipBehavior.HARD_EDGE
        )
        self.apply_viewport(viewport or Viewport.from_width(None))

    # ------------------------------------------------------------------
    # Viewport and window
    # ------------------------------------------------------------------

    def apply_viewport(self, viewport: Viewport) -> None:
        """Resize the drawer and enable the scrim on narrow viewports.

        Args:
            viewport: the current viewport classification.
        """
        self._narrow = viewport.width < Breakpoints.MD
        if self._narrow:
            available = max(0, int(viewport.width) - self.NARROW_GAP)
            self.width = min(DRAWER_WIDTH, available)
        else:
            self.width = DRAWER_WIDTH
        self._sync_scrim()
        self._refresh()

    @property
    def is_open(self) -> bool:
        """Whether the drawer is currently slid in."""
        return self.offset is not None and self.offset.x == 0

    def open(self) -> None:
        """Slide the drawer in and show the scrim on narrow viewports."""
        self.offset = ft.Offset(0, 0)
        self._sync_scrim()
        self._refresh()

    def close(self) -> None:
        """Slide the drawer out and hide its scrim."""
        self.offset = ft.Offset(-1, 0)
        self._sync_scrim()
        self._refresh()

    def toggle(self) -> None:
        """Open the drawer when closed and close it when open."""
        if self.is_open:
            self.close()
        else:
            self.open()

    def _sync_scrim(self) -> None:
        """Fade the mounted scrim in/out without changing Stack children.

        Keeping the scrim always visible preserves the drawer's identity in the
        Stack so its offset animation runs on phones as well as desktop.
        """
        shown = self._narrow and self.is_open
        self.scrim.opacity = 1.0 if shown else 0.0
        self.scrim.ignore_interactions = not shown

    def _on_scrim_click(self, event: ft.ControlEvent) -> None:
        """Close the drawer when the scrim outside it is tapped."""
        self.close()

    def _refresh(self) -> None:
        """Repaint the drawer and its scrim when they are mounted."""
        for control in (self, self.scrim):
            try:
                control.update()
            except RuntimeError:
                pass

    # ------------------------------------------------------------------
    # Item callbacks
    # ------------------------------------------------------------------

    @staticmethod
    def _accepts_event(handler: Callable) -> bool:
        """Whether a click handler accepts the Flet event argument."""
        try:
            parameters = inspect.signature(handler).parameters.values()
        except (TypeError, ValueError):
            return False
        return any(
            parameter.kind
            in (
                inspect.Parameter.POSITIONAL_ONLY,
                inspect.Parameter.POSITIONAL_OR_KEYWORD,
                inspect.Parameter.VAR_POSITIONAL,
            )
            for parameter in parameters
        )

    def _closing(self, handler: Optional[Callable]) -> Optional[Callable]:
        """Wrap an item callback so choosing it closes the drawer first."""
        if handler is None:
            return None

        def _clicked(event: ft.ControlEvent) -> None:
            self.close()
            if self._accepts_event(handler):
                handler(event)
            else:
                handler()

        return _clicked

    def update_data(self, first_name: str, last_name: str, email: str) -> None:
        """
        Update the user profile information displayed in the drawer.

        Args:
            first_name (str): User's first name.
            last_name (str): User's last name.
            email (str): User's email address.
        """
        self.user_full_name.value = f"{first_name} {last_name}"
        self.user_email.value = email

        try:
            self.update()
        except RuntimeError:
            pass
