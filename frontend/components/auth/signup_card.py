import flet as ft

from core.base_ui import BaseUI
from components.colors import GREY_700
from core.translations import _
from components.form.text_field import TextField
from components.buttons.primary_button import PrimaryButton
from components.buttons.default_button import DefaultButton
from core.utils import is_valid_email, is_strong_password
from core.viewport import Breakpoints, Viewport
from components.constants import (
    BUTTON_HEIGHT,
    CARD_BORDER_RADIUS,
    CARD_PADDING,
    CARD_SHADOW_BLUR,
    CARD_SHADOW_OPACITY,
    CARD_SPACING,
    FONT_SIZE_DEFAULT,
    FONT_SIZE_HEADING,
    TOUCH_TARGET,
)


class SignupCard(ft.Container, BaseUI):
    """
    A signup card with first name, last name, username, email, password,
    and confirm password fields.

    Provides a form for user registration with validation for all fields.
    The signup button is disabled until all required fields are filled.
    All translatable text is refreshed via update() when the locale changes.

    On phones (below ``sm``) the name fields and the two buttons stack; on
    tablets and wider they share a row. The card width is bounded by the
    viewport.

    Attributes:
        sign_up_header: Header text displaying 'Sign Up'.
        sign_up_description: Description text prompting for account details.
        first_name: Input field for the user's first name.
        last_name: Input field for the user's last name.
        username: Input field for the user's username.
        email: Input field for the user's email address.
        password: Input field for the user's password (masked).
        confirm_password: Input field for password confirmation (masked).
        sign_up: Primary button to submit the signup form.
        cancel: Default button to cancel and navigate back.
        size: Default font size for text elements.
    """

    sign_up_header: ft.Text
    sign_up_description: ft.Text
    first_name: TextField
    last_name: TextField
    username: TextField
    email: TextField
    password: TextField
    confirm_password: TextField
    sign_up: PrimaryButton
    cancel: DefaultButton
    busy: bool = False
    size = FONT_SIZE_DEFAULT

    DESKTOP_WIDTH: int = 420
    COMPACT_WIDTH: int = 380
    MARGIN: int = 16

    def __init__(
        self,
        on_sign_up_click,
        on_sign_up_cancel,
        viewport: Viewport | None = None,
    ) -> None:
        """
        Build the signup card with text fields, buttons, and layout.

        Creates all form fields and sets up validation handlers.
        The signup button is initially disabled until all fields have content.

        Args:
            on_sign_up_click: Called when the sign-up button is clicked.
            on_sign_up_cancel: Called when the cancel button is clicked.
            viewport: initial viewport classification (desktop by default).
        """
        self.log.debug("Initializing SignupCard...")

        super().__init__()

        self.on_sign_up_click = on_sign_up_click
        self.on_sign_up_cancel = on_sign_up_cancel
        self.busy = False

        self.sign_in_header = ft.Text(
            _("auth.sign_up"),
            size=FONT_SIZE_HEADING,
            font_family="Roboto-Bold",
            color=ft.Colors.BLACK,
        )
        self.sign_in_desc = ft.Text(
            _("auth.account_details"),
            size=self.size,
            font_family="Roboto",
            color=GREY_700,
        )
        self.first_name = self._field(_("auth.first_name"))
        self.last_name = self._field(_("auth.last_name"))
        self.username = self._field(
            _("auth.username"),
            capitalization=ft.TextCapitalization.NONE,
            autocorrect=False,
            autofill_hints=ft.AutofillHint.NEW_USERNAME,
        )
        self.email = self._field(
            _("auth.email"),
            keyboard_type=ft.KeyboardType.EMAIL,
            capitalization=ft.TextCapitalization.NONE,
            autocorrect=False,
            autofill_hints=ft.AutofillHint.EMAIL,
        )
        self.password = self._field(
            _("auth.password"),
            password=True,
            can_reveal_password=True,
            autofill_hints=ft.AutofillHint.NEW_PASSWORD,
        )
        self.confirm_password = self._field(
            _("auth.confirm_password"),
            password=True,
            can_reveal_password=True,
            autofill_hints=ft.AutofillHint.NEW_PASSWORD,
        )
        self.sign_up = PrimaryButton(
            text=_("auth.sign_up").upper(),
            on_click=self.on_sign_up_click,
            expand=False,
        )
        self.sign_up.disabled = True
        self.cancel = DefaultButton(
            text=_("ui.cancel").upper(),
            on_click=self.on_sign_up_cancel,
            expand=False,
        )

        self._name_slot = ft.Container()
        self._buttons_slot = ft.Container()
        self.content = ft.Column(
            controls=[
                self.sign_in_header,
                self.sign_in_desc,
                self._name_slot,
                self.username,
                self.email,
                self.password,
                self.confirm_password,
                self._buttons_slot,
            ],
            spacing=CARD_SPACING,
            tight=True,
            horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
        )

        self.bgcolor = ft.Colors.WHITE
        self.padding = CARD_PADDING
        self.border_radius = CARD_BORDER_RADIUS
        self.shadow = ft.BoxShadow(
            blur_radius=CARD_SHADOW_BLUR,
            color=ft.Colors.with_opacity(CARD_SHADOW_OPACITY, ft.Colors.BLACK),
        )
        self.apply_viewport(viewport or Viewport.from_width(None))

    def _field(self, label: str, **kwargs: object) -> TextField:
        """Build a signup field that validates on change."""
        field = TextField(label=label, expand=False, **kwargs)
        field.on_change = self._validate
        return field

    def width_for(self, viewport: Viewport) -> int:
        """The card width for a viewport, capped by the available space."""
        preferred = (
            self.DESKTOP_WIDTH if viewport.is_desktop else self.COMPACT_WIDTH
        )
        return int(
            viewport.available_width(preferred=preferred, margin=self.MARGIN)
        )

    def apply_viewport(self, viewport: Viewport) -> None:
        """Resize the card and choose stacked or side-by-side rows."""
        self.width = self.width_for(viewport)
        stacked = viewport.width < Breakpoints.SM
        self._name_slot.content = self._name_group(side_by_side=not stacked)
        self._buttons_slot.content = self._buttons_group(side_by_side=not stacked)
        height = BUTTON_HEIGHT if viewport.is_desktop else TOUCH_TARGET
        self.sign_up.height = height
        self.cancel.height = height

    def _name_group(self, side_by_side: bool) -> ft.Control:
        """First and last name in one row or stacked, keeping the fields."""
        if side_by_side:
            self.first_name.expand = True
            self.last_name.expand = True
            return ft.Row(
                controls=[self.first_name, self.last_name],
                spacing=12,
                vertical_alignment=ft.CrossAxisAlignment.START,
            )
        self.first_name.expand = False
        self.last_name.expand = False
        return ft.Column(
            controls=[self.first_name, self.last_name],
            spacing=CARD_SPACING,
            tight=True,
            horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
        )

    def _buttons_group(self, side_by_side: bool) -> ft.Control:
        """Sign-up and cancel buttons in one row or stacked."""
        if side_by_side:
            self.sign_up.expand = True
            self.cancel.expand = True
            return ft.Row(
                controls=[self.sign_up, self.cancel],
                spacing=12,
            )
        self.sign_up.expand = False
        self.cancel.expand = False
        return ft.Column(
            controls=[self.sign_up, self.cancel],
            spacing=8,
            tight=True,
            horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
        )

    def _all_filled(self) -> bool:
        """Whether every signup field has a value."""
        return all(
            [
                self.first_name.value,
                self.last_name.value,
                self.username.value,
                self.email.value,
                self.password.value,
                self.confirm_password.value,
            ]
        )

    def set_busy(self, busy: bool) -> None:
        """Disable the submit button while a signup request is in flight."""
        self.busy = busy
        self.sign_up.disabled = busy or not self._all_filled()

    def _validate(self, event: ft.ControlEvent | None = None) -> bool:
        """
        Validate that all form fields are filled and enable or disable submit.

        Called on every field's on_change event to provide real-time feedback.

        Returns:
            True when all fields have a value.
        """
        self.log.debug("Validating form fields...")
        is_valid_form = self._all_filled()
        self.sign_up.disabled = self.busy or not is_valid_form
        try:
            if self.page:
                self.page.update()
        except RuntimeError:
            pass
        self.log.debug(f"Signup form validation result: {is_valid_form}")
        return is_valid_form

    def is_valid(self) -> bool:
        """
        Validate all form fields and set error messages for invalid fields.

        Performs comprehensive validation including:
        - Required field checks
        - Email format validation
        - Password strength validation
        - Password match verification

        Returns:
            bool: True if all fields are valid, False otherwise.
        """
        self.log.debug("Validating form fields...")

        self.first_name.error = _("ui.required") if not self.first_name.value else None
        self.last_name.error = _("ui.required") if not self.last_name.value else None
        self.username.error = _("ui.required") if not self.username.value else None

        if not self.email.value:
            self.email.error = _("ui.required")
        elif self.email.value and not is_valid_email(self.email.value):
            self.email.error = _("auth.invalid_email")
        else:
            self.email.error = None

        if not self.password.value:
            self.password.error = _("ui.required")
        elif self.password.value and not is_strong_password(self.password.value):
            self.password.error = _("auth.invalid_password")
        else:
            self.password.error = None

        if not self.confirm_password.value:
            self.confirm_password.error = _("ui.required")
        elif self.confirm_password.value != self.password.value:
            self.confirm_password.error = _("auth.password_not_match")
        else:
            self.confirm_password.error = None

        form_validated = all(
            [
                self.first_name.value,
                self.last_name.value,
                self.username.value,
                is_valid_email(self.email.value),
                is_strong_password(self.password.value),
                self.confirm_password.value == self.password.value,
            ]
        )
        try:
            if self.page:
                self.page.update()
        except RuntimeError:
            pass
        self.log.debug(f"Signup form validation result: {form_validated}")
        return form_validated

    def get_payload(self) -> dict[str, str]:
        """
        Return the current form data as a dictionary for API submission.

        Returns:
            dict: User registration data with keys: username, email,
            password, first_name, last_name.
        """
        self.log.debug("Getting signup form payload...")

        return {
            "username": self.username.value,
            "email": self.email.value,
            "password": self.password.value,
            "first_name": self.first_name.value,
            "last_name": self.last_name.value,
        }
