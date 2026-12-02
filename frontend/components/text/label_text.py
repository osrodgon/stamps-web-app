"""The house label: small capitals, because a label is not a sentence.

Flet cannot ask for an OpenType feature, so the small capitals live in the font
itself (`assets/fonts/Roboto-SmallCaps-*.ttf`, built by `tools/make_small_caps`).
A label is written in the case the catalogue gives it — "País de emisión" — and
the face turns it into `País de emisión` with a real initial; there is no
`.upper()` anywhere.

The size is the body step (14) and the tracking is short: capitals need air to
be told apart, small capitals do not, and the pair is what separates a label from
the text around it.
"""

from typing import Any

import flet as ft

from components.colors import GREY_700
from components.constants import (
    FONT_FAMILY_SMALL_CAPS,
    FONT_FAMILY_SMALL_CAPS_BOLD,
    FONT_SIZE_DEFAULT,
    LABEL_LETTER_SPACING,
)


class LabelText(ft.Text):
    """A label of a field, a figure or a table column, in small capitals.

    Attributes:
        bold: Whether the label wears the bold face (table headers, keys that
            have to hold their ground over a value).
    """

    def __init__(
        self,
        text: str,
        *,
        bold: bool = False,
        size: int = FONT_SIZE_DEFAULT,
        color: str = GREY_700,
        **kwargs: Any,
    ) -> None:
        """Builds a label.

        Args:
            text: The label as the catalogue writes it, in sentence case.
            bold: Use the bold face instead of the regular one.
            size: Font size, `FONT_SIZE_DEFAULT` (14) by default.
            color: Label colour, `GREY_700` by default.
            **kwargs: Any other `ft.Text` property (`text_align`, `max_lines`…).
        """
        self.bold = bold
        super().__init__(
            value=text,
            size=size,
            color=color,
            font_family=self.family(bold),
            style=ft.TextStyle(letter_spacing=LABEL_LETTER_SPACING),
            **kwargs,
        )

    @staticmethod
    def family(bold: bool = False) -> str:
        """The family of the label faces, which is one file per weight."""
        return FONT_FAMILY_SMALL_CAPS_BOLD if bold else FONT_FAMILY_SMALL_CAPS

    @classmethod
    def style(
        cls,
        *,
        bold: bool = False,
        size: int = FONT_SIZE_DEFAULT,
        color: str = GREY_700,
        **kwargs: Any,
    ) -> ft.TextStyle:
        """The same look as a `TextStyle`, for the `label_style` of a field.

        A text field paints its own label, so the house field hands it this
        instead of a `LabelText`.
        """
        return ft.TextStyle(
            size=size,
            color=color,
            font_family=cls.family(bold),
            letter_spacing=LABEL_LETTER_SPACING,
            **kwargs,
        )
