"""Unit tests for components/templates/standard_page.py — base page template."""

from typing import Optional
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
import flet as ft

from components.templates.standard_page import StandardPage


class TestStandardPageInit:
    """Tests for StandardPage construction."""

    @pytest.fixture
    def page_mock(self) -> MagicMock:
        return MagicMock(route="/test")

    def test_stores_main_page(self, page_mock: MagicMock) -> None:
        with patch.object(ft.View, "__init__", return_value=None):
            sp = StandardPage(page=page_mock)

        assert sp.main_page is page_mock

    def test_header_created_with_height(self, page_mock: MagicMock) -> None:
        with patch.object(ft.View, "__init__", return_value=None):
            sp = StandardPage(page=page_mock)

        assert isinstance(sp.header, ft.Container)
        assert sp.header.height == 80
        assert sp.header.expand is False

    def test_main_created_with_expand(self, page_mock: MagicMock) -> None:
        with patch.object(ft.View, "__init__", return_value=None):
            sp = StandardPage(page=page_mock)

        assert isinstance(sp.main, ft.Container)
        assert sp.main.expand is True

    def test_custom_header_height(self, page_mock: MagicMock) -> None:
        with patch.object(ft.View, "__init__", return_value=None):
            sp = StandardPage(page=page_mock, header_height=100)

        assert sp.header.height == 100


class TestStandardPageSetAppHeader:
    """Tests for set_app_header."""

    @pytest.fixture
    def page_mock(self) -> MagicMock:
        return MagicMock(route="/test")

    @pytest.fixture
    def sp(self, page_mock: MagicMock) -> StandardPage:
        with patch.object(ft.View, "__init__", return_value=None):
            return StandardPage(page=page_mock)

    def test_sets_header_content(self, sp: StandardPage) -> None:
        app_header = MagicMock(spec=ft.Container)
        result = sp.set_app_header(app_header)
        assert sp.header.content is app_header
        assert result is app_header

    def test_returns_app_header(self, sp: StandardPage) -> None:
        app_header = MagicMock(spec=ft.Container)
        result = sp.set_app_header(app_header)
        assert result is app_header


class TestStandardPageLogMethods:
    """Tests for request_settings, request_profile, logout."""

    @pytest.fixture
    def page_mock(self) -> MagicMock:
        return MagicMock(route="/test")

    @pytest.fixture
    def sp(self, page_mock: MagicMock) -> StandardPage:
        with patch.object(ft.View, "__init__", return_value=None):
            sp = StandardPage(page=page_mock)
            sp._log = MagicMock()
            return sp

    def test_request_settings_logs(self, sp: StandardPage) -> None:
        sp.request_settings()
        sp._log.debug.assert_called_once()

    def test_request_profile_logs(self, sp: StandardPage) -> None:
        sp.request_profile()
        sp._log.debug.assert_called_once()

    @pytest.mark.asyncio
    async def test_logout_pushes_logout_route(self, sp: StandardPage) -> None:
        sp.main_page = AsyncMock()
        await sp.logout()
        sp.main_page.push_route.assert_called_once_with("/logout")

    @pytest.mark.asyncio
    async def test_logout_logs(self, sp: StandardPage) -> None:
        sp.main_page = AsyncMock()
        sp._log = MagicMock()
        await sp.logout()
        sp._log.debug.assert_called_once()


class TestStandardPageResponsive:
    """Shell sizes follow the viewport class and the resize hook."""

    @staticmethod
    def page(width: int = 1440, height: int = 900) -> MagicMock:
        page = MagicMock(route="/test")
        page.width = width
        page.height = height
        page.update = MagicMock()
        return page

    @staticmethod
    def build(
        width: int = 1440,
        height: int = 900,
        header_height: Optional[int] = None,
    ) -> tuple[StandardPage, MagicMock]:
        page = TestStandardPageResponsive.page(width, height)
        with patch.object(ft.View, "__init__", return_value=None):
            sp = StandardPage(page=page, header_height=header_height)
        return sp, page

    def test_phone_header_and_padding(self) -> None:
        sp, _ = self.build(width=390, height=844)
        area = ft.Container()

        sp.register_content_area(area)

        assert sp.viewport.is_phone
        assert sp.header.height == 56
        assert sp.content_padding == 12
        assert area.padding == 12

    def test_tablet_header_and_padding(self) -> None:
        sp, _ = self.build(width=768, height=1024)
        area = ft.Container()

        sp.register_content_area(area)

        assert sp.viewport.is_tablet
        assert sp.header.height == 64
        assert sp.content_padding == 16
        assert area.padding == 16

    def test_desktop_header_and_padding_are_unchanged(self) -> None:
        sp, _ = self.build(width=1440, height=900)
        area = ft.Container()

        sp.register_content_area(area)

        assert sp.viewport.is_desktop
        assert sp.header.height == 80
        assert sp.content_padding == 24
        assert area.padding == 24

    def test_register_content_area_returns_the_same_control(self) -> None:
        sp, _ = self.build(width=390, height=844)
        area = ft.Container()

        assert sp.register_content_area(area) is area

    def test_set_app_header_takes_the_shell_height(self) -> None:
        sp, _ = self.build(width=390, height=844)
        app_header = MagicMock(spec=ft.Container)

        sp.set_app_header(app_header)

        assert app_header.height == 56

    def test_apply_viewport_reflows_in_place(self) -> None:
        sp, page = self.build(width=1440, height=900)
        area = ft.Container()
        sp.register_content_area(area)
        hook = MagicMock()
        sp.on_viewport_changed = hook

        sp.apply_viewport(390, 844)

        assert sp.viewport.is_phone
        assert sp.header.height == 56
        assert sp.content_padding == 12
        assert area.padding == 12
        hook.assert_called_once_with(sp.viewport)
        page.update.assert_called_once()

    def test_apply_viewport_updates_the_header_content(self) -> None:
        sp, _ = self.build(width=1440, height=900)
        app_header = MagicMock(spec=ft.Container)
        sp.set_app_header(app_header)

        sp.apply_viewport(768, 1024)

        assert sp.header.height == 64
        assert app_header.height == 64

    def test_apply_viewport_ignores_same_layout_class(self) -> None:
        sp, page = self.build(width=1440, height=900)
        hook = MagicMock()
        sp.on_viewport_changed = hook

        sp.apply_viewport(1400, 900)

        assert sp.viewport.width == 1400.0
        assert sp.header.height == 80
        assert sp.content_padding == 24
        hook.assert_not_called()
        page.update.assert_not_called()

    def test_explicit_header_height_stays_fixed(self) -> None:
        sp, _ = self.build(width=390, height=844, header_height=100)
        app_header = MagicMock(spec=ft.Container)
        sp.set_app_header(app_header)

        sp.apply_viewport(1440, 900)

        assert sp.viewport.is_desktop
        assert sp.content_padding == 24
        assert sp.header.height == 100
        assert app_header.height == 100


class TestStandardPageEditMode:
    """The base edit-mode hook repaints in place and lets screens override it."""

    @staticmethod
    def build() -> tuple[StandardPage, MagicMock]:
        page = MagicMock(route="/test")
        page.width = 1440
        page.height = 900
        page.update = MagicMock()
        with patch.object(ft.View, "__init__", return_value=None):
            sp = StandardPage(page=page)
        return sp, page

    def test_apply_edit_mode_calls_the_screen_hook_and_updates(self) -> None:
        sp, page = self.build()
        hook = MagicMock()
        sp.on_edit_mode_changed = hook

        sp.apply_edit_mode(True)

        hook.assert_called_once_with(True)
        page.update.assert_called_once()

    def test_the_base_hook_is_a_noop(self) -> None:
        sp, page = self.build()

        result = sp.on_edit_mode_changed(True)

        assert result is None
        page.update.assert_not_called()

    def test_apply_viewport_reflows_when_series_columns_change(self) -> None:
        page = MagicMock(route="/test")
        page.width = 1300
        page.height = 900
        page.update = MagicMock()
        with patch.object(ft.View, "__init__", return_value=None):
            sp = StandardPage(page=page)
        hook = MagicMock()
        sp.on_viewport_changed = hook

        sp.apply_viewport(1450, 900)

        assert sp.viewport.series_columns == 3
        hook.assert_called_once_with(sp.viewport)
        page.update.assert_called_once()
