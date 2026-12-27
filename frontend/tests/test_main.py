"""Unit tests for main.py — entry point, routing, and page configuration."""

from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import flet as ft
import pytest

from components.constants import FONT_FAMILY_SMALL_CAPS, FONT_FAMILY_SMALL_CAPS_BOLD
from main import (
    ROUTE_HANDLERS,
    _locale_config,
    configure_page,
    handle_resize,
    main as app_main,
    route_change,
    view_pop,
)
from core.urls import URLs
from core.viewport import Viewport
from settings import ASSETS_DIR, FONT_SMALL_CAPS, FONT_SMALL_CAPS_BOLD


class TestROUTE_HANDLERS:
    """Tests for the ROUTE_HANDLERS dictionary."""

    def test_is_dict(self) -> None:
        assert isinstance(ROUTE_HANDLERS, dict)

    def test_has_login_key(self) -> None:
        assert URLs.Frontend.login in ROUTE_HANDLERS

    def test_has_signup_key(self) -> None:
        assert URLs.Frontend.signup in ROUTE_HANDLERS

    def test_has_collections_key(self) -> None:
        assert URLs.Frontend.collections in ROUTE_HANDLERS

    def test_has_stamps_manager_key(self) -> None:
        assert URLs.Frontend.stamps_manager in ROUTE_HANDLERS

    def test_has_settings_key(self) -> None:
        assert URLs.Frontend.settings in ROUTE_HANDLERS

    def test_has_profile_key(self) -> None:
        assert URLs.Frontend.profile in ROUTE_HANDLERS

    def test_logout_not_mapped(self) -> None:
        assert URLs.Frontend.logout not in ROUTE_HANDLERS


class TestConfigurePage:
    """Tests for configure_page function."""

    def test_sets_title(self) -> None:
        page = MagicMock()
        configure_page(page)
        assert page.title is not None

    def test_sets_expand_true(self) -> None:
        page = MagicMock()
        configure_page(page)
        assert page.expand is True

    def test_sets_fonts(self) -> None:
        page = MagicMock()
        configure_page(page)
        assert page.fonts is not None

    def test_sets_theme(self) -> None:
        page = MagicMock()
        configure_page(page)
        assert page.theme is not None

    def test_pins_the_light_theme(self) -> None:
        """Hardcoded light surfaces must not meet a dark Material scheme."""
        page = MagicMock()
        configure_page(page)
        assert page.theme_mode == ft.ThemeMode.LIGHT

    def test_theme_has_date_picker_theme(self) -> None:
        page = MagicMock()
        configure_page(page)
        assert page.theme.date_picker_theme is not None
        assert page.theme.date_picker_theme.confirm_button_style is not None
        assert page.theme.date_picker_theme.cancel_button_style is not None

    def test_theme_date_picker_has_shape(self) -> None:
        page = MagicMock()
        configure_page(page)
        assert page.theme.date_picker_theme.shape is not None

    def test_sets_window_icon(self) -> None:
        page = MagicMock()
        configure_page(page)
        assert page.window.icon is not None

    def test_sets_locale_configuration(self) -> None:
        page = MagicMock()
        configure_page(page)
        assert page.locale_configuration is not None

    def test_installs_the_single_resize_handler(self) -> None:
        page = MagicMock()
        configure_page(page)
        assert page.on_resize is handle_resize

    def test_locale_configuration_has_supported_locales(self) -> None:
        page = MagicMock()
        configure_page(page)
        assert len(page.locale_configuration.supported_locales) == 2

    def test_fonts_contain_roboto_keys(self) -> None:
        page = MagicMock()
        configure_page(page)
        assert "Roboto" in page.fonts
        assert "Roboto-Bold" in page.fonts
        assert "Roboto-Black" in page.fonts

    def test_fonts_contain_the_small_caps_faces(self) -> None:
        """A label asking for a family nobody serves is painted in Roboto."""
        page = MagicMock()
        configure_page(page)

        assert page.fonts[FONT_FAMILY_SMALL_CAPS] == FONT_SMALL_CAPS
        assert page.fonts[FONT_FAMILY_SMALL_CAPS_BOLD] == FONT_SMALL_CAPS_BOLD

    def test_every_registered_font_is_a_file(self) -> None:
        page = MagicMock()
        configure_page(page)

        missing = [
            path
            for path in page.fonts.values()
            if not (Path(ASSETS_DIR) / path).is_file()
        ]
        assert missing == []


class TestLocaleConfig:
    """Tests for the _locale_config helper."""

    def test_returns_locale_configuration(self) -> None:
        result = _locale_config("en")
        assert isinstance(result, ft.LocaleConfiguration)

    def test_en_current_locale(self) -> None:
        result = _locale_config("en")
        assert result.current_locale.language_code == "en"

    def test_es_current_locale(self) -> None:
        result = _locale_config("es")
        assert result.current_locale.language_code == "es"

    def test_unknown_falls_back_to_en(self) -> None:
        result = _locale_config("fr")
        assert result.current_locale.language_code == "en"

    def test_supported_locales_contains_en_and_es(self) -> None:
        result = _locale_config("en")
        codes = {loc.language_code for loc in result.supported_locales}
        assert codes == {"en", "es"}


class TestRouteChange:
    """Tests for the route_change async handler."""

    @pytest.fixture
    def page_mock(self) -> MagicMock:
        page = MagicMock()
        page.push_route = AsyncMock()
        page.route = URLs.Frontend.login
        page.views = []
        return page

    @pytest.fixture
    def event_mock(self, page_mock: MagicMock) -> MagicMock:
        event = MagicMock()
        event.page = page_mock
        return event

    @pytest.mark.asyncio
    async def test_root_route_no_auth_redirects_to_login(self, event_mock: MagicMock) -> None:
        event_mock.page.route = URLs.Frontend.root
        with patch.object(ft, "SharedPreferences") as mock_prefs:
            prefs_instance = MagicMock()
            prefs_instance.get = AsyncMock(return_value=None)
            mock_prefs.return_value = prefs_instance

            await route_change(event_mock)

        event_mock.page.push_route.assert_called_once_with(URLs.Frontend.login)

    @pytest.mark.asyncio
    async def test_root_route_admin_opens_datadesk(self, event_mock: MagicMock) -> None:
        event_mock.page.route = URLs.Frontend.root
        with patch.object(ft, "SharedPreferences") as mock_prefs, \
             patch("main.DataDeskEntry") as mock_entry:
            prefs_instance = MagicMock()
            prefs_instance.get = AsyncMock(side_effect=["token123", True])
            mock_prefs.return_value = prefs_instance
            mock_entry.return_value.open = AsyncMock(return_value=True)

            await route_change(event_mock)

        mock_entry.return_value.open.assert_awaited_once_with("token123")
        event_mock.page.push_route.assert_not_awaited()

    @pytest.mark.asyncio
    async def test_root_route_admin_falls_back_to_login_when_datadesk_is_off(
        self, event_mock: MagicMock
    ) -> None:
        event_mock.page.route = URLs.Frontend.root
        with patch.object(ft, "SharedPreferences") as mock_prefs, \
             patch("main.DataDeskEntry") as mock_entry:
            prefs_instance = MagicMock()
            prefs_instance.get = AsyncMock(side_effect=["token123", True])
            mock_prefs.return_value = prefs_instance
            mock_entry.return_value.open = AsyncMock(return_value=False)

            await route_change(event_mock)

        event_mock.page.push_route.assert_awaited_once_with(URLs.Frontend.login)

    @pytest.mark.asyncio
    async def test_root_route_user_redirects_to_collections(self, event_mock: MagicMock) -> None:
        event_mock.page.route = URLs.Frontend.root
        with patch.object(ft, "SharedPreferences") as mock_prefs:
            prefs_instance = MagicMock()
            prefs_instance.get = AsyncMock(side_effect=["token123", False])
            mock_prefs.return_value = prefs_instance

            await route_change(event_mock)

        event_mock.page.push_route.assert_called_once_with(URLs.Frontend.collections)

    @pytest.mark.asyncio
    async def test_known_route_appends_handler(self, event_mock: MagicMock) -> None:
        event_mock.page.route = URLs.Frontend.login
        with patch.object(ft, "SharedPreferences") as mock_prefs:
            mock_prefs.return_value = MagicMock()
            mock_prefs.return_value.get = AsyncMock(return_value=None)

            await route_change(event_mock)

        assert len(event_mock.page.views) == 1

    @pytest.mark.asyncio
    async def test_logout_route_deletes_user_and_redirects(self, event_mock: MagicMock) -> None:
        event_mock.page.route = URLs.Frontend.logout
        with patch.object(ft, "SharedPreferences") as mock_prefs, \
             patch("main.BaseUI") as mock_base:
            mock_prefs.return_value = MagicMock()
            base_instance = MagicMock()
            base_instance._delete_user = AsyncMock()
            mock_base.return_value = base_instance

            await route_change(event_mock)

        base_instance._delete_user.assert_called_once()
        event_mock.page.push_route.assert_called_once_with(URLs.Frontend.login)

    @pytest.mark.asyncio
    async def test_unknown_route_shows_not_found(self, event_mock: MagicMock) -> None:
        event_mock.page.route = "/nonexistent"
        with patch.object(ft, "SharedPreferences") as mock_prefs, \
             patch("main.NotFoundPage") as mock_not_found:
            mock_prefs.return_value = MagicMock()
            mock_prefs.return_value.get = AsyncMock(return_value=None)
            mock_not_found.return_value = MagicMock()

            await route_change(event_mock)

            mock_not_found.assert_called_once_with(event_mock.page)
            assert len(event_mock.page.views) == 1

    @pytest.mark.asyncio
    async def test_known_route_clears_views(self, event_mock: MagicMock) -> None:
        event_mock.page.route = URLs.Frontend.login
        event_mock.page.views = [MagicMock(spec=ft.View), MagicMock(spec=ft.View)]
        with patch.object(ft, "SharedPreferences") as mock_prefs:
            mock_prefs.return_value = MagicMock()
            mock_prefs.return_value.get = AsyncMock(return_value=None)

            await route_change(event_mock)

        assert len(event_mock.page.views) == 1

    @pytest.mark.asyncio
    async def test_a_screen_that_takes_the_route_keeps_its_frame(
        self, event_mock: MagicMock
    ) -> None:
        """Moving between series is a parameter change, not a new screen."""
        event_mock.page.route = "/collections/7/issues/4"
        detail = MagicMock(spec=ft.View)
        detail.takes_route = MagicMock(return_value=True)
        detail.open_route = AsyncMock()
        event_mock.page.views = [detail]
        event_mock.page.on_keyboard_event = "the detail's keys"
        with patch.object(ft, "SharedPreferences") as mock_prefs:
            mock_prefs.return_value = MagicMock()
            mock_prefs.return_value.get = AsyncMock(return_value=None)

            await route_change(event_mock)

        detail.takes_route.assert_called_once_with("/collections/7/issues/4")
        detail.open_route.assert_awaited_once_with("/collections/7/issues/4")
        assert event_mock.page.views == [detail]
        assert event_mock.page.on_keyboard_event == "the detail's keys"

    @pytest.mark.asyncio
    async def test_a_screen_that_refuses_the_route_is_rebuilt(
        self, event_mock: MagicMock
    ) -> None:
        event_mock.page.route = "/collections/7/issues/4"
        detail = MagicMock(spec=ft.View)
        detail.takes_route = MagicMock(return_value=False)
        detail.open_route = AsyncMock()
        event_mock.page.views = [detail]
        with patch.object(ft, "SharedPreferences") as mock_prefs:
            mock_prefs.return_value = MagicMock()
            mock_prefs.return_value.get = AsyncMock(return_value=None)

            await route_change(event_mock)

        detail.open_route.assert_not_called()
        assert len(event_mock.page.views) == 1
        assert event_mock.page.views[0] is not detail

    @pytest.mark.asyncio
    async def test_a_new_screen_drops_the_previous_screens_keys(
        self, event_mock: MagicMock
    ) -> None:
        """The series list owns `[` and `]`; the next screen must not inherit them."""
        event_mock.page.route = URLs.Frontend.login
        event_mock.page.on_keyboard_event = "the series list's handler"
        with patch.object(ft, "SharedPreferences") as mock_prefs:
            mock_prefs.return_value = MagicMock()
            mock_prefs.return_value.get = AsyncMock(return_value=None)

            await route_change(event_mock)

        assert event_mock.page.on_keyboard_event is None

    @pytest.mark.asyncio
    async def test_calls_page_update(self, event_mock: MagicMock) -> None:
        event_mock.page.route = URLs.Frontend.login
        with patch.object(ft, "SharedPreferences") as mock_prefs:
            mock_prefs.return_value = MagicMock()
            mock_prefs.return_value.get = AsyncMock(return_value=None)

            await route_change(event_mock)

        event_mock.page.update.assert_called_once()

    @pytest.mark.asyncio
    async def test_keeps_the_resize_handler_on_a_new_screen(
        self, event_mock: MagicMock
    ) -> None:
        event_mock.page.route = URLs.Frontend.login
        event_mock.page.on_resize = handle_resize
        with patch.object(ft, "SharedPreferences") as mock_prefs:
            mock_prefs.return_value = MagicMock()
            mock_prefs.return_value.get = AsyncMock(return_value=None)

            await route_change(event_mock)

        assert event_mock.page.on_resize is handle_resize


class TestHandleResize:
    """handle_resize forwards layout and series-grid breakpoint changes."""

    def test_forwards_a_change_of_series_columns_inside_tablet(self) -> None:
        view = MagicMock()
        view.viewport = Viewport.from_width(1000, 800)
        page = MagicMock()
        page.views = [view]
        event = SimpleNamespace(page=page, width=1050, height=800)

        handle_resize(event)

        view.apply_viewport.assert_called_once_with(1050.0, 800.0)

    def test_ignores_a_width_change_that_keeps_both_classes(self) -> None:
        view = MagicMock()
        view.viewport = Viewport.from_width(1000, 800)
        page = MagicMock()
        page.views = [view]
        event = SimpleNamespace(page=page, width=1010, height=800)

        handle_resize(event)

        view.apply_viewport.assert_not_called()


class TestMainStartup:
    """The startup path loads edit mode before building the first view."""

    @pytest.mark.asyncio
    async def test_edit_mode_is_loaded_before_the_first_route_view(self) -> None:
        page = MagicMock()
        page.views = []
        page.update = MagicMock()
        page.add = MagicMock()
        calls: list[str] = []
        prefs = MagicMock()
        prefs.get = AsyncMock(side_effect=["token", False])

        async def load_mode(store) -> bool:
            assert store is prefs
            calls.append("load_mode")
            return False

        def build_view(p: MagicMock) -> str:
            calls.append("view")
            return "collections-view"

        with patch("main.configure_page"), \
             patch("main._read_client_timezone", AsyncMock()), \
             patch("main.init_language", AsyncMock()), \
             patch("main.get_language", return_value="en"), \
             patch("main.EditMode.load", side_effect=load_mode) as mock_load, \
             patch("main.ft.SharedPreferences", return_value=prefs), \
             patch("main.MOCK_LOGIN", False), \
             patch("main.validate_jwt_token", return_value=True), \
             patch.dict(
                 "main.ROUTE_HANDLERS",
                 {URLs.Frontend.collections: build_view},
             ):
            await app_main(page)

        mock_load.assert_awaited_once_with(prefs)
        assert calls == ["load_mode", "view"]
        assert page.views == ["collections-view"]

    @pytest.mark.asyncio
    async def test_logout_landing_clears_the_session_and_pushes_login(
        self,
    ) -> None:
        page = MagicMock()
        page.views = []
        page.update = MagicMock()
        page.route = URLs.Frontend.logout
        page.push_route = AsyncMock()
        prefs = MagicMock()

        with patch("main.configure_page"), \
             patch("main._read_client_timezone", AsyncMock()), \
             patch("main.init_language", AsyncMock()), \
             patch("main.get_language", return_value="en"), \
             patch("main.EditMode.load", AsyncMock(return_value=False)), \
             patch("main.ft.SharedPreferences", return_value=prefs), \
             patch("main.MOCK_LOGIN", True), \
             patch("main.MockLogin") as mock_login, \
             patch("main.BaseUI") as mock_base:
            base_instance = MagicMock()
            base_instance._delete_user = AsyncMock()
            mock_base.return_value = base_instance

            await app_main(page)

        base_instance._delete_user.assert_awaited_once()
        mock_login.assert_not_called()
        page.push_route.assert_awaited_once_with(URLs.Frontend.login)
        assert page.views == []


    @pytest.mark.asyncio
    async def test_explicit_login_route_does_not_auto_open_datadesk(self) -> None:
        page = MagicMock()
        page.views = []
        page.update = MagicMock()
        page.route = URLs.Frontend.login
        prefs = MagicMock()

        with patch("main.configure_page"), \
             patch("main._read_client_timezone", AsyncMock()), \
             patch("main.init_language", AsyncMock()), \
             patch("main.get_language", return_value="en"), \
             patch("main.EditMode.load", AsyncMock(return_value=False)), \
             patch("main.ft.SharedPreferences", return_value=prefs), \
             patch("main.MOCK_LOGIN", False), \
             patch("main.DataDeskEntry") as mock_entry, \
             patch.dict(
                 "main.ROUTE_HANDLERS",
                 {URLs.Frontend.login: MagicMock(return_value="login-view")},
             ):
            await app_main(page)

        mock_entry.assert_not_called()
        assert page.views == ["login-view"]

    @pytest.mark.asyncio
    async def test_logout_landing_with_trailing_slash_clears_the_session(
        self,
    ) -> None:
        page = MagicMock()
        page.views = []
        page.update = MagicMock()
        page.route = f"{URLs.Frontend.logout}/"
        page.push_route = AsyncMock()
        prefs = MagicMock()

        with patch("main.configure_page"), \
             patch("main._read_client_timezone", AsyncMock()), \
             patch("main.init_language", AsyncMock()), \
             patch("main.get_language", return_value="en"), \
             patch("main.EditMode.load", AsyncMock(return_value=False)), \
             patch("main.ft.SharedPreferences", return_value=prefs), \
             patch("main.BaseUI") as mock_base:
            base_instance = MagicMock()
            base_instance._delete_user = AsyncMock()
            mock_base.return_value = base_instance

            await app_main(page)

        base_instance._delete_user.assert_awaited_once()
        page.push_route.assert_awaited_once_with(URLs.Frontend.login)


class TestViewPop:
    """Tests for the view_pop handler."""

    @pytest.fixture
    def page_mock(self) -> MagicMock:
        page = MagicMock()
        page.push_route = AsyncMock()
        return page

    @pytest.fixture
    def event_mock(self, page_mock: MagicMock) -> MagicMock:
        event = MagicMock()
        event.page = page_mock
        return event

    @pytest.mark.asyncio
    async def test_removes_view(self, event_mock: MagicMock) -> None:
        view = MagicMock(route="/previous")
        event_mock.view = view
        event_mock.page.views = [MagicMock(route="/first"), view]

        await view_pop(event_mock)

        assert len(event_mock.page.views) == 1

    @pytest.mark.asyncio
    async def test_pushes_top_view_route(self, event_mock: MagicMock) -> None:
        view = MagicMock(route="/previous")
        top_view = MagicMock(route="/current")
        event_mock.view = view
        event_mock.page.views = [MagicMock(route="/first"), top_view, view]

        await view_pop(event_mock)

        event_mock.page.push_route.assert_called_once_with("/current")

    @pytest.mark.asyncio
    async def test_noop_when_no_view(self, event_mock: MagicMock) -> None:
        event_mock.view = None
        event_mock.page.views = [MagicMock(route="/first")]

        await view_pop(event_mock)

        event_mock.page.push_route.assert_not_called()

    @pytest.mark.asyncio
    async def test_noop_when_no_views_left_after_remove(self, event_mock: MagicMock) -> None:
        view = MagicMock(route="/only")
        event_mock.view = view
        event_mock.page.views = [view]

        await view_pop(event_mock)

        assert len(event_mock.page.views) == 0
        event_mock.page.push_route.assert_not_called()
