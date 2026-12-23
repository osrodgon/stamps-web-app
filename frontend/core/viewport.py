"""Viewport size classification for responsive Flet screens.

Breakpoints mirror Flet's ``ResponsiveRow`` defaults so the page shell and the
components that use ``col`` dictionaries agree on where the layout changes.
Everything at or above ``Breakpoints.XL`` is the desktop layout and stays as it
was before the responsive work.
"""

from __future__ import annotations

import math
import numbers
from dataclasses import dataclass
from typing import Any, ClassVar, Optional


class Breakpoints:
    """Width thresholds shared with Flet's ``ResponsiveRow`` defaults."""

    XS: int = 0
    SM: int = 576
    MD: int = 768
    LG: int = 992
    XL: int = 1200
    XXL: int = 1400
    #: At or above this width the app is desktop and stays unchanged.
    DESKTOP: int = XL
    #: From here the collection series list uses two columns of compact cards.
    SERIES_GRID: int = 1024


@dataclass(frozen=True)
class Viewport:
    """A classified viewport width and height in logical pixels.

    Attributes:
        width: usable viewport width in logical pixels.
        height: viewport height in logical pixels.
    """

    width: float
    height: float

    #: Used when a page or a test does not expose a numeric size. It is a
    #: desktop width so existing mocked pages keep the desktop layout.
    DEFAULT_WIDTH: ClassVar[float] = 1280.0
    DEFAULT_HEIGHT: ClassVar[float] = 800.0

    @classmethod
    def from_width(
        cls,
        width: Any,
        height: Any = None,
    ) -> "Viewport":
        """Build a viewport from arbitrary values, falling back to desktop.

        ``None``, ``MagicMock`` and other non-numeric values are common while
        Flet has not laid the page out yet and in unit tests. They are treated
        as a desktop viewport instead of raising or guessing a phone size.

        Args:
            width: reported viewport width, if any.
            height: reported viewport height, if any.

        Returns:
            A validated ``Viewport`` with finite positive dimensions.
        """
        return cls(
            width=cls._number(width, cls.DEFAULT_WIDTH),
            height=cls._number(height, cls.DEFAULT_HEIGHT),
        )

    @classmethod
    def from_page(cls, page: Any) -> "Viewport":
        """Read the viewport from a Flet page or a page-like mock.

        Args:
            page: the Flet page (or a mock standing in for one).

        Returns:
            A ``Viewport`` built from the page's reported size.
        """
        return cls.from_width(
            getattr(page, "width", None),
            getattr(page, "height", None),
        )

    @staticmethod
    def _number(value: Any, fallback: float) -> float:
        """Return a positive finite float, or ``fallback`` for unusable input."""
        if isinstance(value, bool) or not isinstance(value, numbers.Real):
            return fallback
        number = float(value)
        if not math.isfinite(number) or number <= 0:
            return fallback
        return number

    @property
    def scroll_gutter(self) -> int:
        """Right padding reserved for the scrollbar.

        Lists use an auto-hiding scrollbar, so no permanent gutter is kept on
        any viewport: the page padding already separates the bar from the cards
        while scrolling, and the cards align with the bands above them.
        """
        return 0

    @property
    def is_phone(self) -> bool:
        """Whether the width is below the ``sm`` breakpoint."""
        return self.width < Breakpoints.SM

    @property
    def is_tablet(self) -> bool:
        """Whether the width is from ``sm`` up to just below ``xl``."""
        return Breakpoints.SM <= self.width < Breakpoints.XL

    @property
    def is_desktop(self) -> bool:
        """Whether the width is ``xl`` or wider (the unchanged layout)."""
        return self.width >= Breakpoints.XL

    @property
    def layout_class(self) -> str:
        """``"phone"``, ``"tablet"`` or ``"desktop"`` for this width."""
        if self.is_phone:
            return "phone"
        if self.is_tablet:
            return "tablet"
        return "desktop"

    @property
    def series_columns(self) -> int:
        """How many compact series cards fit per row (1, 2 or 3)."""
        if self.width >= Breakpoints.XXL:
            return 3
        if self.width >= Breakpoints.SERIES_GRID:
            return 2
        return 1

    def available_width(
        self,
        preferred: Optional[float] = None,
        margin: float = 0.0,
    ) -> float:
        """Usable width after subtracting equal horizontal margins.

        Args:
            preferred: optional width cap (for example a card or dialog width).
            margin: horizontal margin on each side.

        Returns:
            ``width - 2 * margin``, capped by ``preferred`` when it is given,
            and never negative.
        """
        usable = max(0.0, self.width - 2 * margin)
        if preferred is None:
            return usable
        return min(float(preferred), usable)
