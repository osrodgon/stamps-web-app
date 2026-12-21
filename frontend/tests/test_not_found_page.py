"""Unit tests for pages/not_found_page.py — 404 Not Found page."""

import asyncio
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
import flet as ft

from main import handle_resize
from pages.common.not_found_page import NotFoundPage
from core.urls import URLs


class TestNotFoundPageInit:
    """Tests for NotFoundPage construction."""

    @pytest.fixture
    def page_mock(self) -> MagicMock:
        return MagicMock(route="/nonexistent")

    def test_sets_route(self, page_mock: MagicMock) -> None:
        with patch.object(ft.View, "__init__", return_value=None):
            page = NotFoundPage(page=page_mock)

        assert page.route == URLs.Frontend.not_found

    def test_sets_padding(self, page_mock: MagicMock) -> None:
        with patch.object(ft.View, "__init__", return_value=None):
            page = NotFoundPage(page=page_mock)

        assert page.padding == 0
        assert page._body.padding == NotFoundPage.DESKTOP_PADDING

    def test_stores_main_page(self, page_mock: MagicMock) -> None:
        with patch.object(ft.View, "__init__", return_value=None):
            page = NotFoundPage(page=page_mock)

        assert page.main_page is page_mock

    def test_content_has_controls(self, page_mock: MagicMock) -> None:
        with patch.object(ft.View, "__init__", return_value=None):
            page = NotFoundPage(page=page_mock)

        assert len(page.controls) > 0

    def test_first_control_is_the_scroll_body(self, page_mock: MagicMock) -> None:
        with patch.object(ft.View, "__init__", return_value=None):
            page = NotFoundPage(page=page_mock)

        assert page.controls[0] is page._body
        assert isinstance(page._body, ft.Container)
        assert isinstance(page._column, ft.Column)
        assert page._column.scroll == ft.ScrollMode.AUTO
        assert page._column.tight is True
        assert page._body.alignment == ft.Alignment.CENTER


@pytest.mark.asyncio
class TestNotFoundPageGoHome:
    """Tests for the _go_home navigation handler."""

    @pytest.fixture
    def page_mock(self) -> MagicMock:
        page = MagicMock(route="/nonexistent")
        page.push_route = AsyncMock()
        return page

    async def test_go_home_pushes_root_route(self, page_mock: MagicMock) -> None:
        with patch.object(ft.View, "__init__", return_value=None):
            page = NotFoundPage(page=page_mock)

        with patch.object(asyncio, "create_task", asyncio.ensure_future):
            page._go_home(None)
        await asyncio.sleep(0)

        page_mock.push_route.assert_called_once_with(URLs.Frontend.root)


class TestNotFoundPageViewport:
    """404 sizes and scroll follow the viewport class."""

    @staticmethod
    def page(width: int, height: int = 800) -> MagicMock:
        page = MagicMock(route="/nonexistent")
        page.width = width
        page.height = height
        page.update = MagicMock()
        page.push_route = AsyncMock()
        return page

    @staticmethod
    def build(width: int, height: int = 800) -> tuple[NotFoundPage, MagicMock]:
        page = TestNotFoundPageViewport.page(width, height)
        with patch.object(ft.View, "__init__", return_value=None):
            view = NotFoundPage(page=page)
        return view, page

    def test_phone_sizes(self) -> None:
        view, _ = self.build(390, 844)

        assert view.viewport.is_phone
        assert view._code.size == 112
        assert view._body.padding == 16
        assert view._message.margin.left == 16
        assert view._message.margin.right == 16
        assert view._message.margin.top == 12
        assert view._message.margin.bottom == 12
        assert view._home_button.height == 44

    def test_tablet_sizes(self) -> None:
        view, _ = self.build(768, 1024)

        assert view.viewport.is_tablet
        assert view._code.size == 150
        assert view._body.padding == 24
        assert view._message.margin.left == 24
        assert view._message.margin.top == 20
        assert view._home_button.height == 44

    def test_desktop_sizes_are_unchanged(self) -> None:
        view, _ = self.build(1440, 900)

        assert view.viewport.is_desktop
        assert view._code.size == 150
        assert view._body.padding == 20
        assert view._message.margin == 30
        assert view._home_button.height == 40

    def test_texts_are_centered_and_wrap(self) -> None:
        view, _ = self.build(390, 844)

        assert view._title.text_align == ft.TextAlign.CENTER
        assert view._title.no_wrap is not True
        assert view._message.alignment == ft.Alignment.CENTER

    def test_apply_viewport_reflows_from_desktop_to_phone(self) -> None:
        view, page = self.build(1440, 900)
        page.update.reset_mock()
        column = view._column

        view.apply_viewport(390, 844)

        assert view.viewport.is_phone
        assert view._column is column
        assert view._code.size == 112
        assert view._body.padding == 16
        assert view._message.margin.left == 16
        assert view._home_button.height == 44
        page.update.assert_called_once()

    def test_apply_viewport_reflows_tablet_to_desktop(self) -> None:
        view, page = self.build(768, 1024)
        page.update.reset_mock()

        view.apply_viewport(1440, 900)

        assert view.viewport.is_desktop
        assert view._body.padding == 20
        assert view._message.margin == 30
        assert view._home_button.height == 40
        page.update.assert_called_once()

    def test_same_layout_class_does_not_reflow(self) -> None:
        view, page = self.build(390, 844)
        page.update.reset_mock()

        view.apply_viewport(360, 800)

        assert view.viewport.width == 360.0
        page.update.assert_not_called()

    def test_main_resize_handler_reflows_the_404(self) -> None:
        view, page = self.build(390, 844)
        page.views = [view]
        event = MagicMock()
        event.page = page
        event.width = 1440
        event.height = 900

        handle_resize(event)

        assert view.viewport.is_desktop
        assert view._code.size == 150
        assert view._body.padding == 20
