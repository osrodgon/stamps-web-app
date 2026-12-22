"""`Collections › Test › Isabel II`, written for the dark header (plan D1).

The collection screens used to spend a whole row under the header on the breadcrumb,
and the header itself only said "Collections" — the same word the breadcrumb
repeated. This component moves the path into the header, at 14px instead of 12, and
keeps the current screen in white so the eye lands on it.

It is fed with `(text, handler)` pairs: a pair with a handler is a link, the last one
is the current screen and is not. The pages keep the texts up to date with `set_text`,
which is what fills the collection's name when the API answers.

On narrow viewports (below `md`, 768 px) the row switches to the compact form: a
back button for the nearest parent step and only the current screen's text, so the
header fits a phone and going back does not depend on the keyboard.
"""

from __future__ import annotations

import asyncio
from typing import Callable, Optional

import flet as ft

from components.buttons.icon_button import IconButton
from components.buttons.link_button import LinkButton
from components.colors import DARK_BLUE_GREY
from core.viewport import Breakpoints, Viewport

#: The colour of a crate in the header: a light blue over DARK_BLUE_GREY.
LINK_COLOR: str = ft.Colors.BLUE_200
#: The separator and the muted parts.
SEPARATOR_COLOR: str = ft.Colors.BLUE_GREY_200


class HeaderCrumbs(ft.Row):
    """The path of the screen, in the header, one step per pair.

    The type is the header's own — 20px, the size the title had before it carried
    a path. The last step is the one that takes the leftover width, with an ellipsis
    and a tooltip, so a long collection name truncates instead of pushing the
    header's right side out of the window and the path stays contiguous.

    Below `md` the row is compact: an optional back button (the nearest earlier
    step with a handler, or ``on_back``) and the current step at 16px.

    Args:
        parts: `(text, on_click)` for each step; `None` as the handler makes it a
            label instead of a link. The last one is always the current screen.
        on_back: optional callback for the compact back button, receiving the click
            event. When omitted, the nearest earlier step with a callback is used.
        compact: start in compact mode (the default is the full path).
    """

    SIZE: int = 20
    COMPACT_SIZE: int = 16
    SPACING: int = 6
    COMPACT_SPACING: int = 2

    def __init__(
        self,
        parts: list[tuple[str, Optional[Callable]]],
        on_back: Optional[Callable] = None,
        compact: bool = False,
    ) -> None:
        """Build the row from the steps it is given."""
        self._back_handler: Optional[Callable] = on_back or self._derive_back(parts)
        self._compact: bool = compact
        #: Every step by index: a `Text` for a label, a `LinkButton` for a link.
        self._steps: dict[int, ft.Control] = {}
        self._normal_controls: list[ft.Control] = []
        self._compact_controls: list[ft.Control] = []
        self._compact_label: Optional[ft.Text] = None
        self._back_button: Optional[IconButton] = None
        super().__init__(
            spacing=self.SPACING,
            expand=True,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
        )
        self._paint(parts)

    @staticmethod
    def _derive_back(
        parts: list[tuple[str, Optional[Callable]]],
    ) -> Optional[Callable]:
        """The nearest earlier step that has a handler, if any."""
        for _text, handler in reversed(parts[:-1]):
            if callable(handler):
                return handler
        return None

    def _paint(self, parts: list[tuple[str, Optional[Callable]]]) -> None:
        """Turn the pairs into links, labels and separators."""
        controls: list[ft.Control] = []
        for index, (text, handler) in enumerate(parts):
            last = index == len(parts) - 1
            if last or handler is None:
                label = ft.Text(
                    text,
                    size=self.SIZE,
                    color=ft.Colors.WHITE if last else SEPARATOR_COLOR,
                    weight=(
                        ft.FontWeight.BOLD if last else ft.FontWeight.NORMAL
                    ),
                    max_lines=1,
                    overflow=ft.TextOverflow.ELLIPSIS,
                    tooltip=text or None,
                )
                self._steps[index] = label
                controls.append(
                    ft.Container(
                        expand=last,
                        alignment=ft.Alignment.CENTER_LEFT,
                        content=label,
                    )
                )
            else:
                link = LinkButton(
                    text,
                    on_click=handler,
                    size=self.SIZE,
                    underline=False,
                    padding=ft.Padding.all(0),
                    color=LINK_COLOR,
                )
                link.content.max_lines = 1
                link.content.overflow = ft.TextOverflow.ELLIPSIS
                self._steps[index] = link
                controls.append(
                    ft.Container(
                        expand=last,
                        alignment=ft.Alignment.CENTER_LEFT,
                        content=link,
                    )
                )
            if not last:
                controls.append(
                    ft.Text("›", size=self.SIZE, color=SEPARATOR_COLOR)
                )
        self._normal_controls = controls
        self._build_compact(parts)
        self._show_mode()

    def _build_compact(
        self,
        parts: list[tuple[str, Optional[Callable]]],
    ) -> None:
        """Build the compact row: back button plus the current step's label."""
        current = parts[-1][0] if parts else ""
        self._compact_label = ft.Text(
            current,
            size=self.COMPACT_SIZE,
            color=ft.Colors.WHITE,
            weight=ft.FontWeight.BOLD,
            max_lines=1,
            overflow=ft.TextOverflow.ELLIPSIS,
            tooltip=current or None,
        )
        controls: list[ft.Control] = []
        if self._back_handler is not None:
            self._back_button = IconButton(
                icon=ft.Icons.ARROW_BACK,
                bgcolor=DARK_BLUE_GREY,
                on_click=self._handle_back,
            )
            controls.append(self._back_button)
        controls.append(
            ft.Container(
                expand=True,
                alignment=ft.Alignment.CENTER_LEFT,
                content=self._compact_label,
            )
        )
        self._compact_controls = controls

    def _show_mode(self) -> None:
        """Put the normal or compact controls in the row."""
        self.controls = (
            self._compact_controls if self._compact else self._normal_controls
        )
        self.spacing = self.COMPACT_SPACING if self._compact else self.SPACING

    def _handle_back(self, event: Optional[ft.ControlEvent] = None) -> None:
        """Run the back callback of the compact row.

        Page navigation handlers are async; schedule their coroutine the same
        way the paginator and the other non-Flet callbacks do.
        """
        if self._back_handler is None:
            return
        result = self._back_handler(event)
        if asyncio.iscoroutine(result):
            asyncio.create_task(result)

    def apply_viewport(self, viewport: Viewport) -> None:
        """Switch between the full path and the compact row at ``md``.

        Args:
            viewport: the current viewport classification.
        """
        self.set_compact(viewport.width < Breakpoints.MD)
        if self._back_button is not None:
            self._back_button.apply_viewport(viewport)

    def set_compact(self, compact: bool) -> None:
        """Show the compact row (below ``md``) or the full path."""
        if compact == self._compact:
            return
        self._compact = compact
        self._show_mode()

    def text(self, index: int) -> str:
        """What one step says right now.

        Args:
            index: which step, from zero.

        Returns:
            The step's text, or an empty string when there is no such step.
        """
        step = self._steps.get(index)
        if isinstance(step, ft.Text):
            return step.value or ""
        if isinstance(step, LinkButton):
            return step.content.value or ""
        return ""

    def set_text(self, index: int, text: str) -> None:
        """Write one step, for a name that only arrives when the API answers.

        A step can be a link — the collection's own crumb opens its list — so the
        text is written where that kind of control keeps it.

        Args:
            index: which step, from zero.
            text: what to show; an empty text hides the tooltip.
        """
        step = self._steps.get(index)
        if isinstance(step, ft.Text):
            step.value = text
            step.tooltip = text or None
        elif isinstance(step, LinkButton):
            step.content.value = text
            step.tooltip = text or None
        if index == len(self._steps) - 1 and self._compact_label is not None:
            self._compact_label.value = text
            self._compact_label.tooltip = text or None
