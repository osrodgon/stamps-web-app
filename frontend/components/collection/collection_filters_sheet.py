"""The phone filter sheet of a collection's series screen.

The series screen keeps its full filter grid in the summary band on tablets
and desktops. On phones that grid is taller than the space before the first
row, so all the filters — the four controls and the completion pills — open
in a modal bottom sheet. The controls are the same objects the band uses on
wider screens, owned by the page and mounted in one place at a time.
"""

from __future__ import annotations

from typing import Callable, Optional

import flet as ft

from components.layout.form_sheet import FormSheet
from core.translations import _


class CollectionFiltersSheet(FormSheet):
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
        super().__init__(
            page,
            form,
            title=_("collections.filters"),
            on_dismiss=on_dismiss,
        )
