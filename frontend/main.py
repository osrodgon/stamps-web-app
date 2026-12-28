"""
Main entry point for the Stamps web application (Flet frontend).

This module initializes the Flet application, sets up routing, and
configures the initial page state including language preferences.

The application uses client_storage for persisting user session data
and supports dynamic language switching via the translation module.
"""

import flet as ft
from core.base_ui import BaseUI
from core.data_desk import DataDeskEntry
from core.datadesk_proxy import FrontendApp
from core.edit_mode import EditMode
from core.utils import _read_client_timezone, validate_jwt_token
from core.viewport import Viewport
from pages.auth.signup_page import SignupPage
from pages.auth.login_page import LoginPage
from pages.common.not_found_page import NotFoundPage
from pages.collection.collections_page import CollectionsPage
from pages.settings.settings_page import SettingsPage
from pages.profile.profile_page import ProfilePage
from pages.admin.stamps_manager_page import StampsManagerPage
from core.urls import URLs
from core.log_setup import log_setup
from core.mock_login import MockLogin
from core.routing import RouteResolver
from core.translations import init_language, get_language


from settings import    APP_NAME, ASSETS_DIR, BACKEND_SERVER_URL, FONT_REGULAR, FONT_BOLD, FONT_BLACK, FRONTEND_PORT, \
                        FONT_SMALL_CAPS, FONT_SMALL_CAPS_BOLD, \
                        USER_JWT_TOKEN, USER_IS_ADMIN, FAV_ICON, MOCK_LOGIN

from components.colors import SKY_BLUE
from components.constants import BUTTON_BORDER_RADIUS


def _locale_config(lang: str) -> ft.LocaleConfiguration:
    """Build a ``LocaleConfiguration`` for the given language code.

    Args:
        lang: Two-letter language code (``"en"`` or ``"es"``).

    Returns:
        A ``LocaleConfiguration`` with the current locale set and both
        English and Spanish listed as supported locales.
    """
    mapping: dict[str, ft.Locale] = {
        "en": ft.Locale("en", "US"),
        "es": ft.Locale("es", "ES"),
    }
    return ft.LocaleConfiguration(
        current_locale=mapping.get(lang, mapping["en"]),
        supported_locales=list(mapping.values()),
    )

# Route handlers for implemented pages
ROUTE_HANDLERS = {
    URLs.Frontend.login: LoginPage,
    URLs.Frontend.signup: SignupPage,
    URLs.Frontend.collections: CollectionsPage,
    URLs.Frontend.settings: SettingsPage,
    URLs.Frontend.profile: ProfilePage,
    URLs.Frontend.stamps_manager: StampsManagerPage,
    # TODO: Implement these pages
    # URLs.Frontend.logout: LogoutPage,
}


def configure_page(page: ft.Page):
    """Configure page properties including title, fonts, theme, and icon.

    Sets up the fundamental page configuration:
    - Page title from APP_NAME setting
    - Custom fonts (Roboto variants)
    - Theme with Linux page transition disabled
    - Window favicon icon
    - The single resize handler that reflows the current view on a layout-class
      change

    Args:
        page (ft.Page): The Flet page instance to configure.
    """
    page.title = APP_NAME
    #: The collection screens paint light surfaces and inks explicitly. Flet
    #: defaults to ``ThemeMode.SYSTEM``, so a phone in dark mode mixed dark
    #: Material text/buttons with those light cards. Pin the app to light
    #: until a full dark palette is designed.
    page.theme_mode = ft.ThemeMode.LIGHT
    page.expand = True
    page.fonts = {
        "Roboto": FONT_REGULAR,
        "Roboto-Bold": FONT_BOLD,
        "Roboto-Black": FONT_BLACK,
        "Roboto-SmallCaps": FONT_SMALL_CAPS,
        "Roboto-SmallCaps-Bold": FONT_SMALL_CAPS_BOLD,
    }
    
    # Remove the "Zoom" animation for Linux
    page.theme = ft.Theme(
        page_transitions=ft.PageTransitionsTheme(
            linux=ft.PageTransitionTheme.NONE
        ),
        font_family="Roboto",
        date_picker_theme=ft.DatePickerTheme(
            confirm_button_style=ft.ButtonStyle(
                bgcolor=SKY_BLUE,
                color=ft.Colors.WHITE,
                overlay_color=ft.Colors.with_opacity(0.2, SKY_BLUE),
                shape=ft.RoundedRectangleBorder(radius=BUTTON_BORDER_RADIUS),
            ),
            cancel_button_style=ft.ButtonStyle(
                color=SKY_BLUE,
                overlay_color=ft.Colors.with_opacity(0.1, SKY_BLUE),
                shape=ft.RoundedRectangleBorder(radius=BUTTON_BORDER_RADIUS),
            ),
            day_overlay_color=ft.Colors.with_opacity(0.15, SKY_BLUE),
            year_overlay_color=ft.Colors.with_opacity(0.15, SKY_BLUE),
            today_bgcolor=SKY_BLUE,
            today_foreground_color=ft.Colors.WHITE,
            day_shape=ft.RoundedRectangleBorder(radius=BUTTON_BORDER_RADIUS),
            shape=ft.RoundedRectangleBorder(radius=BUTTON_BORDER_RADIUS),
        ),
    )

    page.window.icon = FAV_ICON

    page.locale_configuration = _locale_config(get_language())
    page.on_resize = handle_resize


def handle_resize(e: ft.PageResizeEvent) -> None:
    """Forward a page resize to the current view when its layout class changes.

    The view is kept; ``StandardPage.apply_viewport`` updates the shell and the
    screen reflows its controls in place. Pixel changes inside the same class
    (phone/tablet/desktop) are ignored so typing and scroll position are not
    disturbed.

    Args:
        e: the resize event carrying the new page width and height.
    """
    page = getattr(e, "page", None)
    if page is None:
        return
    views = getattr(page, "views", None) or []
    view = views[-1] if views else None
    if view is None:
        return

    viewport = Viewport.from_width(
        getattr(e, "width", None),
        getattr(e, "height", None),
    )
    current = getattr(view, "viewport", None)
    if (
        getattr(current, "layout_class", None) == viewport.layout_class
        and getattr(current, "series_columns", None) == viewport.series_columns
    ):
        return

    apply_viewport = getattr(view, "apply_viewport", None)
    if callable(apply_viewport):
        apply_viewport(viewport.width, viewport.height)


async def route_change(e: ft.RouteChangeEvent):
    """Handle route changes and render the appropriate view."""
    page = e.page
    route = page.route
    prefs = ft.SharedPreferences()
        
    if route == URLs.Frontend.root:
        auth_token = await prefs.get(USER_JWT_TOKEN)
        if auth_token:
            user_is_admin = await prefs.get(USER_IS_ADMIN)
            if user_is_admin:
                if not await DataDeskEntry().open(auth_token):
                    await page.push_route(URLs.Frontend.login)
            else:
                await page.push_route(URLs.Frontend.collections)
        else:
            await page.push_route(URLs.Frontend.login)
        return

    # A screen that can show the new route in place keeps what it has — the
    # header, the breadcrumb, its keys — and swaps only its body. Moving between
    # the series of one collection is a parameter change, not a new screen, and
    # rebuilding it is what made it flash. Any other route is a rebuild.
    current = page.views[-1] if page.views else None
    takes_route = getattr(current, "takes_route", None)
    if takes_route is not None and takes_route(route):
        await current.open_route(route)
        return

    page.views.clear()
    # A screen that owns the keyboard takes it in its constructor; leaving it
    # without clearing would keep its keys alive on the next screen.
    page.on_keyboard_event = None
    handler = ROUTE_HANDLERS.get(route)
    view = handler(page) if handler else RouteResolver.view(route, page)

    if view is not None:
        page.views.append(view)
    elif route == URLs.Frontend.logout:
        logout = BaseUI()

        await logout._delete_user()
        await page.push_route(URLs.Frontend.login)
    else:
        page.views.append(NotFoundPage(page))

    page.update()


async def view_pop(e: ft.ViewPopEvent):
    """Handle browser back button navigation."""
    page = e.page
    if e.view is not None:
        page.views.remove(e.view)
        if page.views:
            top_view = page.views[-1]
            await page.push_route(top_view.route)


async def main(page: ft.Page):
    """Main async entry point for the Flet application."""
    configure_page(page)

    prefs = ft.SharedPreferences()
    await EditMode.load(prefs)

    await _read_client_timezone()

    try:
        await init_language()
    except Exception as e:
        page.add(ft.Text(f"Failed to initialize language: {e}"))
        page.update()

    # Sync locale after language init — init_language() may have loaded
    # a persisted language preference different from the default.
    page.locale_configuration = _locale_config(get_language())

    page.on_route_change = route_change
    page.on_view_pop = view_pop
    
    # A browser sent here by DataDesk's sign out lands on /logout: clear the
    # saved session and move the browser to the login route before building it.
    initial_route = (
        page.route if isinstance(page.route, str) else URLs.Frontend.root
    )
    initial_route = (initial_route.split("?", 1)[0] or URLs.Frontend.root)
    if len(initial_route) > 1:
        initial_route = initial_route.rstrip("/")
    if initial_route == URLs.Frontend.logout:
        logout = BaseUI()
        await logout._delete_user()
        await page.push_route(URLs.Frontend.login)
        return

    # Handle initial route directly
    route = URLs.Frontend.root
    if initial_route == URLs.Frontend.login:
        route = URLs.Frontend.login

    # Development only: skip the login form and enter with the `MOCK_LOGIN_*`
    # credentials. `MOCK_LOGIN` is false by default and in `.env.example`.
    if MOCK_LOGIN and route == URLs.Frontend.root:
        mock_route = await MockLogin().run()
        if mock_route is not None:
            route = mock_route

    if route == URLs.Frontend.root:
        auth_token = await prefs.get(USER_JWT_TOKEN)
        if validate_jwt_token(auth_token):
            user_is_admin = await prefs.get(USER_IS_ADMIN)
            if user_is_admin:
                route = URLs.Frontend.stamps_manager
            else:
                route = URLs.Frontend.collections
        else:
            route = URLs.Frontend.login

    if route == URLs.Frontend.stamps_manager:
        auth_token = await prefs.get(USER_JWT_TOKEN)
        if auth_token:
            await DataDeskEntry().open(auth_token)
        route = URLs.Frontend.login

    page.route = route
    handler = ROUTE_HANDLERS.get(route)
    if handler:
        page.views.append(handler(page))
    else:
        page.views.append(NotFoundPage(page))
    page.update()


if __name__ == "__main__":
    """Script entry point - sets up logging and launches the app."""
    log_setup()
    flet_app = ft.run(
        main,
        assets_dir=ASSETS_DIR,
        export_asgi_app=True,
    )
    FrontendApp(flet_app, backend_url=BACKEND_SERVER_URL).serve(FRONTEND_PORT)