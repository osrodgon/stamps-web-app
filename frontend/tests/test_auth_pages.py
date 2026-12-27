"""Responsive layout and busy-state tests for the auth pages (M2)."""

from unittest.mock import AsyncMock, MagicMock, patch

import flet as ft
import pytest
import requests

from main import handle_resize
from pages.auth.login_page import LoginPage
from pages.auth.signup_page import SignupPage


class AuthPageTest:
    """Builds the login/signup views on a mocked page."""

    @staticmethod
    def page(width: int = 390, height: int = 844, route: str = "/login") -> MagicMock:
        page = MagicMock(spec=ft.Page)
        page.width = width
        page.height = height
        page.route = route
        page.overlay = []
        page.update = MagicMock()
        page.push_route = AsyncMock()
        return page

    @staticmethod
    def login(width: int = 390, height: int = 844) -> tuple[LoginPage, MagicMock]:
        page = AuthPageTest.page(width, height, "/login")
        return LoginPage(page), page

    @staticmethod
    def signup(width: int = 390, height: int = 844) -> tuple[SignupPage, MagicMock]:
        page = AuthPageTest.page(width, height, "/signup")
        return SignupPage(page), page


class TestLoginPageLayout:
    """Login switches between the desktop stack and the compact flow."""

    def test_phone_uses_the_scroll_flow_and_compact_sizes(self) -> None:
        view, _ = AuthPageTest.login(390, 844)
        layout = view.auth_layout

        assert view.viewport.is_phone
        assert view.controls == [layout]
        assert layout._scroll.controls == [view.login_card, layout.flow_brand]
        assert layout.desktop_brand.visible is False
        assert view.login_card.width == 358
        assert layout.flow_brand.collectibles_text.size == 28
        assert layout.body.padding.left == 16
        assert layout.body.padding.top == 56
        assert view.lang_button.top == 8
        assert view.lang_button.right == 8
        assert view.lang_button.padding.left == 4
        assert view.lang_button.content.height == 44

    def test_resize_to_desktop_and_back_in_place(self) -> None:
        view, page = AuthPageTest.login(390, 844)
        layout = view.auth_layout
        card = view.login_card
        page.update.reset_mock()

        view.apply_viewport(1440, 900)

        assert view.viewport.is_desktop
        assert view.login_card is card
        assert layout._scroll.controls == [card]
        assert layout.desktop_brand.visible is True
        assert card.width == 420
        assert layout.body.padding.left == 0
        assert layout.body.padding.top == 0
        assert view.lang_button.top == 0
        assert view.lang_button.right == 0
        assert view.lang_button.padding.left == 10
        page.update.assert_called_once()

        view.apply_viewport(390, 844)

        assert view.viewport.is_phone
        assert layout._scroll.controls == [card, layout.flow_brand]
        assert layout.desktop_brand.visible is False
        assert card.width == 358

    def test_same_layout_class_does_not_reflow(self) -> None:
        view, page = AuthPageTest.login(390, 844)
        page.update.reset_mock()

        view.apply_viewport(360, 800)

        assert view.viewport.width == 360.0
        page.update.assert_not_called()

    def test_main_resize_handler_reflows_login(self) -> None:
        view, page = AuthPageTest.login(390, 844)
        page.views = [view]
        event = MagicMock()
        event.page = page
        event.width = 1440
        event.height = 900

        handle_resize(event)

        assert view.viewport.is_desktop
        assert view.login_card.width == 420

    @pytest.mark.asyncio
    async def test_login_disables_the_button_while_the_request_runs(self) -> None:
        view, _ = AuthPageTest.login(390, 844)
        card = view.login_card
        card.username.value = "carmen"
        card.password.value = "secret"
        observed: list[bool] = []

        async def login(payload: dict) -> None:
            observed.append(card.sign_in.disabled)
            return None

        view.auth_service.login = login
        view.show_notification = AsyncMock()

        await view.on_login(MagicMock())

        assert observed == [True]
        assert card.sign_in.disabled is False
        view.show_notification.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_admin_login_opens_datadesk(self) -> None:
        view, page = AuthPageTest.login(390, 844)
        card = view.login_card
        card.username.value = "admin"
        card.password.value = "secret"
        response = MagicMock(spec=requests.Response)
        response.status_code = requests.codes.ok
        response.json.return_value = {
            "data": {
                "token": "admin-jwt",
                "payload": {"is_admin": True},
            }
        }
        view.auth_service.login = AsyncMock(return_value=response)
        view._save_user = AsyncMock()
        view.data_desk.open = AsyncMock(return_value=True)

        await view.on_login(MagicMock())

        view.data_desk.open.assert_awaited_once_with("admin-jwt")
        page.push_route.assert_not_awaited()

    @pytest.mark.asyncio
    async def test_admin_login_notifies_when_datadesk_does_not_open(self) -> None:
        view, page = AuthPageTest.login(390, 844)
        card = view.login_card
        card.username.value = "admin"
        card.password.value = "secret"
        response = MagicMock(spec=requests.Response)
        response.status_code = requests.codes.ok
        response.json.return_value = {
            "data": {
                "token": "admin-jwt",
                "payload": {"is_admin": True},
            }
        }
        view.auth_service.login = AsyncMock(return_value=response)
        view._save_user = AsyncMock()
        view.data_desk.open = AsyncMock(return_value=False)
        view.show_notification = AsyncMock()

        await view.on_login(MagicMock())

        view.show_notification.assert_awaited_once()
        page.push_route.assert_not_awaited()

    @pytest.mark.asyncio
    async def test_regular_login_goes_to_collections(self) -> None:
        view, page = AuthPageTest.login(390, 844)
        card = view.login_card
        card.username.value = "carmen"
        card.password.value = "secret"
        response = MagicMock(spec=requests.Response)
        response.status_code = requests.codes.ok
        response.json.return_value = {
            "data": {
                "token": "user-jwt",
                "payload": {"is_admin": False},
            }
        }
        view.auth_service.login = AsyncMock(return_value=response)
        view._save_user = AsyncMock()
        view.data_desk.open = AsyncMock()

        await view.on_login(MagicMock())

        view.data_desk.open.assert_not_awaited()
        page.push_route.assert_awaited_once_with("/collections")


class TestLoginPrefill:
    """The login page forces empty fields even if the browser fills them."""

    def test_prefilled_fields_are_forced_empty(self) -> None:
        view, page = AuthPageTest.login(390, 844)
        view.login_card.username.value = "admin"
        view.login_card.password.value = "secret"

        view._force_clear_fields()

        assert view.login_card.username.value == ""
        assert view.login_card.password.value == ""
        assert page.update.call_count == 2

    @pytest.mark.asyncio
    async def test_focus_clears_autofill_that_arrives_on_tap(self) -> None:
        view, _ = AuthPageTest.login(390, 844)
        view.login_card.username.value = "admin"
        view.login_card.password.value = "secret"
        with patch(
            "pages.auth.login_page.asyncio.sleep",
            new_callable=AsyncMock,
        ):
            view._on_field_focus()
            await view._clear_after_focus()

        assert view.login_card.username.value == ""
        assert view.login_card.password.value == ""
        assert view._field_focused is True

    @pytest.mark.asyncio
    async def test_watch_stops_once_the_user_focuses_a_field(self) -> None:
        view, page = AuthPageTest.login(390, 844)
        view._field_focused = True

        await view._watch_prefilled_fields()

        page.update.assert_not_called()


class TestSignupPageLayout:
    """Signup shares the auth flow and stacks its fields/buttons on phones."""

    def test_phone_stacks_names_and_buttons_in_the_flow(self) -> None:
        view, _ = AuthPageTest.signup(390, 844)
        layout = view.auth_layout
        card = view.sign_up_card

        assert view.viewport.is_phone
        assert layout._scroll.controls == [card, layout.flow_brand]
        assert layout.desktop_brand.visible is False
        assert card.width == 358
        assert isinstance(card._name_slot.content, ft.Column)
        assert isinstance(card._buttons_slot.content, ft.Column)

    def test_resize_to_tablet_and_desktop_updates_card_and_brand(self) -> None:
        view, page = AuthPageTest.signup(390, 844)
        layout = view.auth_layout
        card = view.sign_up_card
        page.update.reset_mock()

        view.apply_viewport(768, 1024)

        assert view.viewport.is_tablet
        assert card.width == 380
        assert isinstance(card._name_slot.content, ft.Row)
        assert isinstance(card._buttons_slot.content, ft.Row)
        assert layout._scroll.controls == [card, layout.flow_brand]
        assert layout.flow_brand.collectibles_text.size == 34
        page.update.assert_called_once()

        view.apply_viewport(1440, 900)

        assert view.viewport.is_desktop
        assert card.width == 420
        assert layout._scroll.controls == [card]
        assert layout.desktop_brand.visible is True

    @pytest.mark.asyncio
    async def test_signup_disables_the_button_while_the_request_runs(self) -> None:
        view, _ = AuthPageTest.signup(390, 844)
        card = view.sign_up_card
        card.first_name.value = "Carmen"
        card.last_name.value = "García"
        card.username.value = "carmen"
        card.email.value = "carmen@ejemplo.es"
        card.password.value = "SecurePass1!"
        card.confirm_password.value = "SecurePass1!"
        observed: list[bool] = []

        async def signup(payload: dict) -> None:
            observed.append(card.sign_up.disabled)
            return None

        view.auth_service.signup = signup
        view.show_notification = AsyncMock()

        await view.on_sign_up()

        assert observed == [True]
        assert card.sign_up.disabled is False
        view.show_notification.assert_awaited_once()
