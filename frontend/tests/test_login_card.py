"""Unit tests for components/auth/login_card.py — responsive login card."""

from unittest.mock import AsyncMock, MagicMock

import flet as ft
import pytest

from components.auth.login_card import LoginCard
from components.buttons.primary_button import PrimaryButton
from components.colors import DELETE_RED
from core.viewport import Viewport


class Build:
    """A card with mocked callbacks."""

    @staticmethod
    def card(viewport: Viewport | None = None) -> LoginCard:
        return LoginCard(
            on_login_click=AsyncMock(),
            on_sign_up_click=MagicMock(),
            viewport=viewport,
        )


class TestLayout:
    """The card is one bounded column with direct fields and no intrinsic width."""

    def test_fields_and_button_are_direct_column_children(self) -> None:
        card = Build.card()
        controls = card.content.controls

        assert isinstance(card.content, ft.Column)
        assert card.content.intrinsic_width is not True
        assert card.content.horizontal_alignment == ft.CrossAxisAlignment.STRETCH
        assert controls[2] is card.username
        assert controls[3] is card.password
        assert controls[5] is card.sign_in
        assert card.username.expand is False
        assert card.password.expand is False
        assert isinstance(card.sign_in, PrimaryButton)

    def test_description_wraps_instead_of_no_wrap(self) -> None:
        card = Build.card()

        assert card.sign_in_desc.no_wrap is not True

    def test_sign_up_prompt_can_wrap(self) -> None:
        card = Build.card()
        prompt = card.content.controls[-1]

        assert isinstance(prompt, ft.Row)
        assert prompt.wrap is True
        assert prompt.controls == [card.sign_up_text, card.sign_up_button]

    def test_username_input_hints(self) -> None:
        card = Build.card()

        assert card.username.capitalization == ft.TextCapitalization.NONE
        assert card.username.autocorrect is False
        assert card.username.autofill_hints == ft.AutofillHint.USERNAME
        assert card.password.autofill_hints == ft.AutofillHint.PASSWORD

    def test_width_is_capped_by_the_viewport(self) -> None:
        card = Build.card()

        assert card.width == 420
        card.apply_viewport(Viewport.from_width(768))
        assert card.width == 380
        card.apply_viewport(Viewport.from_width(390))
        assert card.width == 358
        card.apply_viewport(Viewport.from_width(320))
        assert card.width == 288

    def test_button_height_is_touch_sized_on_phone_and_tablet(self) -> None:
        card = Build.card()

        assert card.sign_in.height == 40
        card.apply_viewport(Viewport.from_width(390))
        assert card.sign_in.height == 44
        card.apply_viewport(Viewport.from_width(768))
        assert card.sign_in.height == 44
        card.apply_viewport(Viewport.from_width(1440))
        assert card.sign_in.height == 40


class TestBusyState:
    """The sign-in action is disabled while a request is in flight."""

    def test_set_busy_toggles_the_button(self) -> None:
        card = Build.card()

        card.set_busy(True)
        assert card.sign_in.disabled is True
        assert card.busy is True

        card.set_busy(False)
        assert card.sign_in.disabled is False
        assert card.busy is False

    @pytest.mark.asyncio
    async def test_busy_click_does_not_call_the_service(self) -> None:
        card = Build.card()
        card.username.value = "carmen"
        card.password.value = "secret"
        card.set_busy(True)

        await card._handle_login_click(MagicMock())

        card.on_login_click.assert_not_awaited()

    @pytest.mark.asyncio
    async def test_valid_click_calls_the_callback(self) -> None:
        card = Build.card()
        card.username.value = "carmen"
        card.password.value = "secret"

        await card._handle_login_click(MagicMock())

        card.on_login_click.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_empty_fields_are_marked_invalid(self) -> None:
        card = Build.card()

        await card._handle_login_click(MagicMock())

        assert card.on_login_click.await_count == 0
        assert card.username.border_color == DELETE_RED
        assert card.password.border_color == DELETE_RED
