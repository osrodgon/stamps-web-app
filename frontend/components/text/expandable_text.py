"""A paragraph clamped to a few lines, with a more/less link (plan step D1).

Flet cannot put a clickable span inside a `Text`, so the link sits under the
paragraph. The full text travels in the tooltip; the link only appears when the
text is long enough to be worth expanding.
"""

from __future__ import annotations

import flet as ft

from components.buttons.link_button import LinkButton
from components.constants import FONT_SIZE_DEFAULT
from core.translations import _


class ExpandableText(ft.Column):
    """A clamped paragraph and the link that opens and closes it.

    Args:
        text: the paragraph; an empty string paints nothing.
        max_lines: the lines shown while collapsed; two by default.
        size: the text size, 14 by default.
        text_align: justified by default, as the admin's description.
    """

    #: Flet cannot measure lines, so the link appears from this length on.
    LONG_TEXT: int = 160

    def __init__(
        self,
        text: str,
        max_lines: int = 2,
        size: int = FONT_SIZE_DEFAULT,
        text_align: ft.TextAlign = ft.TextAlign.JUSTIFY,
    ) -> None:
        super().__init__()
        self._full_text: str = text or ""
        self._max_lines: int = max_lines
        self._expanded: bool = False
        self._text: ft.Text = ft.Text(
            self._full_text,
            size=size,
            max_lines=max_lines,
            overflow=ft.TextOverflow.ELLIPSIS,
            tooltip=self._full_text,
            text_align=text_align,
        )
        self._link: LinkButton = LinkButton(
            text=_("common.more"),
            on_click=self._toggle,
            size=size,
            underline=False,
            padding=ft.Padding.all(0),
        )
        self._link.visible = len(self._full_text) > self.LONG_TEXT
        #: A TextButton's default height is a row of its own; the link is a link.
        self._link.height = 20
        self.controls = [self._text, self._link]
        self.spacing = 0
        self.tight = True

    def _toggle(self, event: ft.ControlEvent) -> None:
        """Show every line, or clamp them again."""
        self._expanded = not self._expanded
        #: Flet treats a property set to None as "unchanged", so the clamp is
        #: cleared with a number large enough to fit any paragraph.
        self._text.max_lines = 1000 if self._expanded else self._max_lines
        self._link.content.value = (
            _("common.less") if self._expanded else _("common.more")
        )
        self.update()
