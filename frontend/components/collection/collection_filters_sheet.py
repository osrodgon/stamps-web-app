"""The phone filter sheet of a collection's series screen.

The series screen keeps its full filter grid in the summary band on tablets
and desktops. On phones that grid is taller than the space before the first
row, so the four controls open in a modal bottom sheet while the completion
chips stay visible in the band. The controls are the same objects the band
uses on wider screens, owned by the page and mounted in one place at a time.
"""

from __future__ import annotations

from typing import Callable, Optional

import flet as ft

from components.buttons.primary_button import PrimaryButton
from components.buttons.touch_target import TouchTarget
from components.colors import DARK_BLUE_GREY
from components.constants import CARD_BORDER_RADIUS
from core.base_ui import BaseUI
from core.translations import _
from core.viewport import Viewport


class CollectionFiltersSheet(BaseUI):
    """A bottom sheet carrying the series filters on phones.

    Args:
        page: the Flet page, where the sheet is shown.
        form: the filter grid built by the page (it is mounted inside the sheet).
        on_dismiss: called after the sheet closes or is dismissed.
    """

    def __init__(
        self,
        page: ft.Page,
        form: ft.Control,
        on_dismiss: Optional[Callable[[], None]] = None,
    ) -> None:
        super().__init__()
        self._page = page
        self._form = form
        self._on_dismiss = on_dismiss
        self._viewport = Viewport.from_page(page)
        self._sheet: Optional[ft.BottomSheet] = None
        self._open: bool = False
        self._notified: bool = False
        self._title: ft.Text = ft.Text(
            _("collections.filters"),
            size=20,
            font_family="Roboto-Bold",
            color=DARK_BLUE_GREY,
        )
        self._done: PrimaryButton = PrimaryButton(
            text=_("ui.done"),
            on_click=self._close,
            expand=False,
        )
        self._content: ft.Column = ft.Column(
            controls=[self._title, self._form, self._done],
            spacing=16,
            tight=True,
        )
        self._box: ft.Container = ft.Container(
            content=self._content,
            padding=ft.Padding.only(left=16, right=16, top=16, bottom=24),
            bgcolor=ft.Colors.WHITE,
        )
        TouchTarget.apply_button(self._done, self._viewport)

    @property
    def is_open(self) -> bool:
        """Whether the sheet is currently shown."""
        return self._open

    def show(self) -> None:
        """Open the bottom sheet, sized to the current phone viewport."""
        if self._open:
            return
        self._viewport = Viewport.from_page(self._page)
        self._box.width = int(self._viewport.width)
        self._done.width = max(0, int(self._viewport.width) - 32)
        TouchTarget.apply_button(self._done, self._viewport)
        self._sheet = ft.BottomSheet(
            content=self._box,
            bgcolor=ft.Colors.WHITE,
            shape=ft.RoundedRectangleBorder(
                radius=ft.BorderRadius.only(
                    top_left=CARD_BORDER_RADIUS,
                    top_right=CARD_BORDER_RADIUS,
                )
            ),
            scrollable=True,
            show_drag_handle=True,
            dismissible=True,
            on_dismiss=self._dismissed,
        )
        self._open = True
        self._notified = False
        self._page.show_dialog(self._sheet)

    def close(self) -> None:
        """Close the sheet, if it is open."""
        if not self._open or self._sheet is None:
            return
        self._open = False
        self._sheet.open = False
        self._notify_dismissed()
        update = getattr(self._page, "update", None)
        if callable(update):
            update()

    def _notify_dismissed(self) -> None:
        """Tell the page once, whether Done or Flutter's dismiss got here first."""
        if self._notified:
            return
        self._notified = True
        if self._on_dismiss is not None:
            self._on_dismiss()

    def _close(self, event: Optional[ft.ControlEvent] = None) -> None:
        """Run the Done button."""
        self.close()

    def _dismissed(self, event: Optional[ft.ControlEvent] = None) -> None:
        """Forget the sheet after a swipe, scrim tap or programmatic close."""
        self._open = False
        self._sheet = None
        self._notify_dismissed()
