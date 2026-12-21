"""Unit tests for components/auth/signup_card.py — responsive signup card."""

from unittest.mock import MagicMock

import flet as ft

from components.auth.signup_card import SignupCard
from components.buttons.default_button import DefaultButton
from components.buttons.primary_button import PrimaryButton
from core.viewport import Viewport


class Build:
    """A signup card with mocked callbacks."""

    @staticmethod
    def card(viewport: Viewport | None = None) -> SignupCard:
        return SignupCard(
            on_sign_up_click=MagicMock(),
            on_sign_up_cancel=MagicMock(),
            viewport=viewport,
        )

    @staticmethod
    def fill(card: SignupCard) -> None:
        card.first_name.value = "Carmen"
        card.last_name.value = "García"
        card.username.value = "carmen"
        card.email.value = "carmen@ejemplo.es"
        card.password.value = "SecurePass1!"
        card.confirm_password.value = "SecurePass1!"


class TestLayout:
    """The card is one bounded column that adapts its slots to the viewport."""

    def test_columns_and_slots(self) -> None:
        card = Build.card()

        assert isinstance(card.content, ft.Column)
        assert card.content.intrinsic_width is not True
        assert card.content.horizontal_alignment == ft.CrossAxisAlignment.STRETCH
        assert card.username in card.content.controls
        assert card.email in card.content.controls
        assert card.password in card.content.controls
        assert card.confirm_password in card.content.controls
        assert isinstance(card.sign_up, PrimaryButton)
        assert isinstance(card.cancel, DefaultButton)

    def test_description_wraps(self) -> None:
        card = Build.card()

        assert card.sign_in_desc.no_wrap is not True

    def test_input_hints(self) -> None:
        card = Build.card()

        assert card.username.capitalization == ft.TextCapitalization.NONE
        assert card.username.autocorrect is False
        assert card.email.keyboard_type == ft.KeyboardType.EMAIL
        assert card.email.autocorrect is False
        assert card.email.autofill_hints == ft.AutofillHint.EMAIL
        assert card.password.autofill_hints == ft.AutofillHint.NEW_PASSWORD

    def test_width_is_capped_by_the_viewport(self) -> None:
        card = Build.card()

        assert card.width == 420
        card.apply_viewport(Viewport.from_width(768))
        assert card.width == 380
        card.apply_viewport(Viewport.from_width(390))
        assert card.width == 358
        card.apply_viewport(Viewport.from_width(320))
        assert card.width == 288

    def test_phone_stacks_names_and_buttons(self) -> None:
        card = Build.card(Viewport.from_width(390))
        names = card._name_slot.content
        buttons = card._buttons_slot.content

        assert isinstance(names, ft.Column)
        assert names.controls == [card.first_name, card.last_name]
        assert card.first_name.expand is False
        assert card.last_name.expand is False
        assert isinstance(buttons, ft.Column)
        assert buttons.controls == [card.sign_up, card.cancel]
        assert card.sign_up.expand is False
        assert card.cancel.expand is False

    def test_tablet_and_desktop_put_names_and_buttons_in_rows(self) -> None:
        card = Build.card(Viewport.from_width(768))
        names = card._name_slot.content
        buttons = card._buttons_slot.content

        assert isinstance(names, ft.Row)
        assert names.controls == [card.first_name, card.last_name]
        assert card.first_name.expand is True
        assert card.last_name.expand is True
        assert isinstance(buttons, ft.Row)
        assert buttons.controls == [card.sign_up, card.cancel]
        assert card.sign_up.expand is True
        assert card.cancel.expand is True

    def test_resize_keeps_the_same_fields_and_their_values(self) -> None:
        card = Build.card(Viewport.from_width(1440))
        Build.fill(card)
        first_name = card.first_name

        card.apply_viewport(Viewport.from_width(390))

        assert card.first_name is first_name
        assert card.first_name.value == "Carmen"
        assert isinstance(card._name_slot.content, ft.Column)
        assert isinstance(card._buttons_slot.content, ft.Column)

    def test_button_heights_follow_the_viewport(self) -> None:
        card = Build.card()

        assert card.sign_up.height == 40
        assert card.cancel.height == 40
        card.apply_viewport(Viewport.from_width(390))
        assert card.sign_up.height == 44
        assert card.cancel.height == 44
        card.apply_viewport(Viewport.from_width(1440))
        assert card.sign_up.height == 40
        assert card.cancel.height == 40


class TestValidation:
    """Validation and busy state still disable the submit button."""

    def test_sign_up_starts_disabled_and_enables_when_filled(self) -> None:
        card = Build.card()

        assert card.sign_up.disabled is True
        Build.fill(card)
        assert card._validate() is True
        assert card.sign_up.disabled is False

    def test_busy_keeps_the_button_disabled_even_when_filled(self) -> None:
        card = Build.card()
        Build.fill(card)

        card.set_busy(True)
        assert card.sign_up.disabled is True
        assert card._validate() is True
        assert card.sign_up.disabled is True

        card.set_busy(False)
        assert card.sign_up.disabled is False

    def test_busy_releases_disabled_only_when_fields_are_filled(self) -> None:
        card = Build.card()
        card.set_busy(True)

        card.set_busy(False)

        assert card.sign_up.disabled is True

    def test_is_valid_checks_email_password_and_match(self) -> None:
        card = Build.card()
        Build.fill(card)
        assert card.is_valid() is True

        card.email.value = "not-an-email"
        assert card.is_valid() is False

    def test_payload_uses_the_expected_keys(self) -> None:
        card = Build.card()
        Build.fill(card)

        payload = card.get_payload()

        assert payload == {
            "username": "carmen",
            "email": "carmen@ejemplo.es",
            "password": "SecurePass1!",
            "first_name": "Carmen",
            "last_name": "García",
        }
