from typing import Any, Optional

import flet as ft
from core.base_ui import BaseUI
from core.edit_mode import EditMode
from core.severity import Severity
from core.urls import URLs
from core.translations import _
from components.buttons.alert_button import AlertButton
from components.buttons.default_button import DefaultButton
from components.colors import (
    DRAWER_MODE_ACTIVE_BG,
    DRAWER_MODE_ACTIVE_INK,
    DRAWER_MODE_BORDER,
)
from components.constants import (
    CARD_BORDER_RADIUS,
    HEADER_HEIGHT,
    HEADER_HEIGHT_PHONE,
    HEADER_HEIGHT_TABLET,
    PAGE_PADDING,
    PAGE_PADDING_PHONE,
    PAGE_PADDING_TABLET,
)
from components.layout.app_drawer import AppDrawer
from components.feedback.loading_feedback import LoadingFeedback
from components.layout.menu_item import MenuItem
from components.layout.menu_section import MenuSection
from components.layout.menu_toggle import MenuToggle
from core.viewport import Viewport

class StandardPage(ft.View, BaseUI):
    """
    A base page template with header and main content areas.

    Used as the base class for authenticated pages like:
    - Stamps Manager Page
    - Collections Page

    Layout:
    - Header: Contains AppHeader, height depends on the viewport class
      (56 phone, 64 tablet, 80 desktop unless an explicit height is given)
    - Main: Expands to fill remaining space (vertical & horizontal)

    Attributes:
        header (ft.Container): Header section containing AppHeader.
        main (ft.Container): Main content area that expands.
        main_page (ft.Page): The underlying Flet page instance.
        viewport (Viewport): Classified size of the page.
        content_padding (int): Padding for the registered content area.
    """

    header: ft.Container
    main: ft.Container
    main_page: ft.Page
    viewport: Viewport
    content_padding: int
    #: How far the content fades while a request is in the air.
    LOADING_DIM: float = 0.5

    def __init__(
        self,
        page: ft.Page,
        header_height: Optional[int] = None,
    ) -> None:
        """
        Initialize StandardPage with header and main containers.

        Args:
            page: The Flet page instance.
            header_height: Optional fixed height in pixels. When omitted, the
                height follows the viewport class (56 phone, 64 tablet, 80
                desktop).
        """
        self.main_page = page
        self.viewport = Viewport.from_page(page)
        self._fixed_header_height: Optional[int] = header_height
        self.content_padding: int = self._padding_for(self.viewport)
        self._content_area: Optional[ft.Container] = None
        self.loading_feedback: LoadingFeedback = LoadingFeedback(self.viewport)
        self.drawer_mode_toggle: Optional[MenuToggle] = None
        self._extra_mode_toggles: list[MenuToggle] = []

        # Header - fixed at top, contains AppHeader (to be created)
        height = (
            header_height
            if header_height is not None
            else self._header_height_for(self.viewport)
        )
        self.header = ft.Container(
            height=height,
            expand=False,
        )
        #: The outer header bar; pages replace ``self.header`` with the inner
        #: AppHeader they pass to ``set_app_header``, so keep the bar here.
        self._header_container: ft.Container = self.header

        # Main - expands to fill remaining space
        self.main = ft.Container(
            expand=True,
        )

        super().__init__(
            route=page.route,
            padding=0,
            controls=[
                ft.Column(
                    controls=[self.header, self.main],
                    expand=True,
                    spacing=0
                )
            ]
        )

    @staticmethod
    def _header_height_for(viewport: Viewport) -> int:
        """The default header height for a viewport class."""
        if viewport.is_phone:
            return HEADER_HEIGHT_PHONE
        if viewport.is_tablet:
            return HEADER_HEIGHT_TABLET
        return HEADER_HEIGHT

    @staticmethod
    def _padding_for(viewport: Viewport) -> int:
        """The content-area padding for a viewport class."""
        if viewport.is_phone:
            return PAGE_PADDING_PHONE
        if viewport.is_tablet:
            return PAGE_PADDING_TABLET
        return PAGE_PADDING

    def register_content_area(self, area: ft.Container) -> ft.Container:
        """Adopt the page's content area so the shell manages its padding.

        Args:
            area: the container that frames the content, sibling of the drawer
                inside the main stack.

        Returns:
            The same container, with its padding set for the current viewport.
        """
        self._content_area = area
        area.padding = self.content_padding
        return area

    def apply_viewport(self, width: Any, height: Any = None) -> None:
        """Update shell sizes and notify the screen on a layout-class change.

        It only reflows when the viewport crosses a phone/tablet/desktop
        boundary. The view is never rebuilt; subclasses update their controls in
        ``on_viewport_changed`` so typed values and focus are preserved.

        Args:
            width: new viewport width in logical pixels.
            height: new viewport height in logical pixels.
        """
        viewport = Viewport.from_width(width, height)
        if (
            viewport.layout_class == self.viewport.layout_class
            and viewport.series_columns == self.viewport.series_columns
        ):
            self.viewport = viewport
            return

        self.viewport = viewport
        self.loading_feedback.apply_viewport(viewport)
        self.content_padding = self._padding_for(viewport)
        new_header_height = (
            self._fixed_header_height
            if self._fixed_header_height is not None
            else self._header_height_for(viewport)
        )
        if self._header_container.height != new_header_height:
            self._header_container.height = new_header_height
            if self._header_container.content is not None:
                self._header_container.content.height = new_header_height
        if self._content_area is not None:
            self._content_area.padding = self.content_padding
        self.on_viewport_changed(viewport)
        update = getattr(self.main_page, "update", None)
        if callable(update):
            update()

    def on_viewport_changed(self, viewport: Viewport) -> None:
        """Hook for subclasses to reflow their controls in place.

        It is called only after the layout class changes. Subclasses should
        update existing controls instead of rebuilding the view.

        Args:
            viewport: the new classified viewport.
        """
        return

    def apply_edit_mode(self, editing: bool) -> None:
        """Apply an edit/view mode change to the active view in place.

        The view is kept (filters, scroll position and route stay intact);
        subclasses reveal or hide their editing controls in
        ``on_edit_mode_changed``. Registered mode switches are synced too.

        Args:
            editing: whether edit mode is now enabled.
        """
        self._sync_mode_toggles(editing)
        self.on_edit_mode_changed(editing)
        update = getattr(self.main_page, "update", None)
        if callable(update):
            update()

    def on_edit_mode_changed(self, editing: bool) -> None:
        """Hook for subclasses to reveal or hide editing controls in place.

        Args:
            editing: whether edit mode is now enabled.
        """
        return

    @staticmethod
    def _edit_mode_caption(editing: bool) -> str:
        """The drawer caption for the current mode."""
        return _(
            "settings.edit_mode_edit_caption"
            if editing
            else "settings.edit_mode_view_caption"
        )

    def _mode_section(self) -> MenuSection:
        """Build the drawer MODE section with the shared switch."""
        self.drawer_mode_toggle = MenuToggle(
            _("settings.edit_mode_label"),
            value=EditMode.is_editing,
            on_change=self._schedule_edit_mode_change,
            caption=self._edit_mode_caption(EditMode.is_editing),
            icon=ft.Icons.EDIT,
            bgcolor=ft.Colors.WHITE,
            active_bgcolor=DRAWER_MODE_ACTIVE_BG,
            active_label_color=DRAWER_MODE_ACTIVE_INK,
            border=ft.Border.only(
                top=ft.BorderSide(1, DRAWER_MODE_BORDER),
                bottom=ft.BorderSide(1, DRAWER_MODE_BORDER),
            ),
            padding=ft.Padding.only(left=16, right=16, top=12, bottom=14),
        )
        return MenuSection(
            _("menu.mode"),
            entries=[self.drawer_mode_toggle],
            divider=False,
        )

    def register_mode_toggle(self, toggle: MenuToggle) -> MenuToggle:
        """Keep an extra mode switch (Settings card) in sync with the drawer.

        Args:
            toggle: a `MenuToggle` that writes the same `EditMode` state.

        Returns:
            The same toggle, initialised to the current mode.
        """
        if toggle not in self._extra_mode_toggles:
            self._extra_mode_toggles.append(toggle)
        toggle.set_value(EditMode.is_editing)
        return toggle

    def _sync_mode_toggles(self, editing: bool) -> None:
        """Reflect the current mode on every switch without notifying."""
        if self.drawer_mode_toggle is not None:
            self.drawer_mode_toggle.set_value(editing)
            self.drawer_mode_toggle.set_caption(self._edit_mode_caption(editing))
        for toggle in self._extra_mode_toggles:
            toggle.set_value(editing)

    def _schedule_edit_mode_change(self, enabled: bool) -> None:
        """Schedule the async mode update after a switch is toggled."""
        self.main_page.run_task(self.set_edit_mode, enabled)

    async def set_edit_mode(self, enabled: bool) -> None:
        """Persist the mode, repaint the active view and confirm the change.

        The drawer is left open so the user can see the new state and undo it.

        Args:
            enabled: whether edit mode is now enabled.
        """
        value = bool(enabled)
        if value == EditMode.is_editing:
            self._sync_mode_toggles(value)
            return
        try:
            await EditMode.set(value)
        except Exception:
            self.log.error("Could not save the edit mode preference.")
            self._sync_mode_toggles(EditMode.is_editing)
            await self.show_notification(
                _("messages.unexpected_error"), Severity.ERROR
            )
            return
        self.apply_edit_mode(EditMode.is_editing)
        await self.show_notification(
            _(
                "settings.edit_mode_enabled"
                if EditMode.is_editing
                else "settings.edit_mode_disabled"
            ),
            Severity.INFO,
        )

    def set_app_header(self, app_header: ft.Container) -> ft.Container:
        """Set the AppHeader control in the header container.

        Args:
            app_header: The AppHeader control to display in the header.

        Returns:
            The app_header that was set.
        """
        app_header.height = self._header_container.height
        self._header_container.content = app_header
        return app_header

    def show_loading(
        self,
        bar: ft.ProgressBar,
        content: ft.Control,
        loading: bool,
        has_content: bool,
    ) -> None:
        """Say a request is running without moving what is already on screen.

        The thin bar is a child of the area being filled, so showing it pushes
        everything below it: one jump when it appears and another when it goes.
        It is kept for the blank screen, where nothing can move; once there is
        something to read, that fades instead.

        Args:
            bar: the progress bar of the screen.
            content: what holds the screen's data, and fades.
            loading: whether a request is in the air.
            has_content: whether the user already has something on screen.
        """
        bar.visible = (
            loading
            and not has_content
            and self.viewport.is_desktop
        )
        content.opacity = self.LOADING_DIM if loading and has_content else 1.0
        self.loading_feedback.set_state(loading, has_content)

    
    def update_header(self):
        """Update the header to reflect any changes made via add_* methods.
        
        Call this AFTER the page is fully initialized and after using
        add_left(), add_center(), or add_right() methods on the AppHeader.
        """
        if self._header_container.content and self.page:
            self.page.update()
            
    def default_menu_sections(self) -> list[MenuSection]:
        """The Mode, Account and Session sections shared by every drawer."""
        return [
            self._mode_section(),
            MenuSection(
                _("menu.account"),
                entries=[
                    MenuItem(
                        _("profile.profile"),
                        icon=ft.Icons.PERSON,
                        on_click=self.open_profile,
                    ),
                    MenuItem(
                        _("profile.settings"),
                        icon=ft.Icons.SETTINGS,
                        on_click=self.open_settings,
                    ),
                ],
            ),
            MenuSection(
                _("menu.session"),
                entries=[
                    MenuItem(
                        _("auth.logout"),
                        icon=ft.Icons.LOGOUT,
                        on_click=self.request_logout,
                        color=ft.Colors.RED_400,
                        icon_color=ft.Colors.RED_400,
                    ),
                ],
            ),
        ]

    def build_drawer(
        self, sections: Optional[list[MenuSection]] = None
    ) -> AppDrawer:
        """Build the drawer from sections so every page wires it the same way.

        Args:
            sections: optional full section list; defaults to the shared Mode,
                Account and Session sections. Future menus can insert or append
                sections.

        Returns:
            The configured `AppDrawer`.
        """
        return AppDrawer(
            sections=sections or self.default_menu_sections(),
            viewport=self.viewport,
        )

    def open_settings(
        self, event: Optional[ft.ControlEvent] = None
    ) -> None:
        """Open the Settings hub."""
        self.main_page.run_task(
            self.main_page.push_route, URLs.Frontend.settings
        )

    def open_profile(
        self, event: Optional[ft.ControlEvent] = None
    ) -> None:
        """Open the Profile screen."""
        self.main_page.run_task(
            self.main_page.push_route, URLs.Frontend.profile
        )

    def request_settings(self) -> None:
        """Handle settings request from the header menu.
        
        Logs the event and is intended to be overridden by subclasses
        to provide navigation or modal behavior.
        """
        self.log.debug("Settings requested.")
        
    def request_profile(self) -> None:
        """Handle profile request from the header menu.
        
        Logs the event and is intended to be overridden by subclasses
        to provide navigation or modal behavior.
        """
        self.log.debug("Profile requested.")
        
    async def logout(self) -> None:
        """Perform logout by pushing the logout route.
        
        Delegates to the authentication system via URL routing and
        should trigger token invalidation on the backend.
        """
        self.log.debug("Logging out...")
        drawer = getattr(self, "drawer", None)
        close = getattr(drawer, "close", None)
        if callable(close):
            close()
        await self.main_page.push_route(URLs.Frontend.logout)

    def request_logout(self, e: ft.ControlEvent) -> None:
        """Show a confirmation dialog before logging out.
        
        Args:
            e: The Flet control event that triggered the logout request.
        """
        self.log.debug("Logout requested.")
        
        # 1. Create the 'Yes' action
        async def confirm_action(e: ft.ControlEvent) -> None:
            self.confirm_dialog.open = False
            self.main_page.update()
            await self.logout()

        # 2. Create the 'No' action
        def cancel_action(e: ft.ControlEvent) -> None:
            self.confirm_dialog.open = False
            self.main_page.update()

        # 3. Define the Dialog
        self.confirm_dialog = ft.AlertDialog(
            modal=True,
            title=ft.Text(_("auth.logout_confirm"), font_family="Roboto-Bold"),
            content=ft.Text(_("auth.logout_confirm_message"), font_family="Roboto"),
            shape=ft.RoundedRectangleBorder(radius=CARD_BORDER_RADIUS),
            actions=[
                DefaultButton(_("ui.cancel").upper(), on_click=cancel_action),
                AlertButton(_("auth.logout").upper(), on_click=confirm_action)
            ],
            actions_alignment="end",
        )
        
        if self.confirm_dialog not in self.page.overlay:
            self.page.overlay.append(self.confirm_dialog)

        # 4. Show the Dialog
        self.main_page.dialog = self.confirm_dialog
        self.confirm_dialog.open = True
        self.main_page.update()