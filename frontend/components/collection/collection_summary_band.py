"""The summary band of one collection, above its series (plan step L3).

The head says the name and a bare `Series · Stamps` line; this band answers the
question the screen exists for: how complete the collection is, what is still
missing, what it cost and what the catalogue says. The figures come from the same
overview row the page already asks for, so the band costs no extra request.
"""

from __future__ import annotations

from typing import Optional

import flet as ft

from components.colors import (
    BG_ALT,
    DARK_BLUE_GREY,
    GREY_700,
    MINT_INK,
    ROW_BORDER,
    SKY_BLUE,
)
from components.constants import (
    CARD_BORDER_RADIUS,
    SOFT_SHADOW_BLUR,
    SOFT_SHADOW_OPACITY,
    FONT_SIZE_SMALL_HEADING,
    FONT_SIZE_XS,
)
from components.table.column_def import fmt_currency, fmt_number
from core.translations import _


class CollectionSummaryBand(ft.Container):
    """Ring, series, stamps, paid and catalogue of one collection.

    Args:
        summary: the overview row (`series`, `stamps`, `total`, `complete`, `open`,
            `paid`, `catalogue`). Missing values are read as zero.
        lang: the active language, for separators and the money.
        filters: an optional filter row drawn under the figures, inside the same
            card (plan L3b). The band owns the frame; the page owns the controls.
    """

    RING_SIZE: int = 66
    RING_STROKE: int = 8
    HAIRLINE_HEIGHT: int = 40
    BAND_SPACING: int = 22

    def __init__(
        self,
        summary: dict,
        lang: str,
        filters: Optional[ft.Control] = None,
    ) -> None:
        super().__init__()
        self._summary: dict = summary or {}
        self._lang: str = lang

        self._series: int = int(self._summary.get("series") or 0)
        self._stamps: int = int(self._summary.get("stamps") or 0)
        self._total: int = int(self._summary.get("total") or 0)
        self._complete: int = int(self._summary.get("complete") or 0)
        self._open: int = int(self._summary.get("open") or 0)
        self._paid = self._summary.get("paid")
        self._catalogue = self._summary.get("catalogue")

        self._ring: ft.ProgressRing = self.__ring()
        self._percentage: ft.Text = self.__percentage()
        self._series_value: ft.Text = self.__value(
            fmt_number(self._series, self._lang, zero="0")
        )
        self._split: ft.Text = self.__sub(
            _(
                "collections.summary_split",
                complete=fmt_number(self._complete, self._lang, zero="0"),
                open=fmt_number(self._open, self._lang, zero="0"),
            )
        )
        self._stamps_value: ft.Text = self.__value(
            f"{fmt_number(self._stamps, self._lang, zero='0')} / "
            f"{fmt_number(self._total, self._lang, zero='0')}"
        )
        self._to_find: ft.Text = self.__sub(
            _(
                "collections.summary_to_find",
                count=fmt_number(max(self._total - self._stamps, 0), self._lang, zero="0"),
            )
        )
        self._paid_value: ft.Text = self.__value(
            fmt_currency(self._paid, self._lang)
        )
        self._catalogue_value: ft.Text = self.__value(
            fmt_currency(self._catalogue, self._lang)
        )
        self._over_paid: ft.Text = self.__over_paid()

        stats = ft.Row(
            controls=[
                ft.Stack(
                    controls=[self._ring, self._percentage],
                    width=self.RING_SIZE,
                    height=self.RING_SIZE,
                    alignment=ft.Alignment.CENTER,
                ),
                self.__hairline(),
                self.__stat(
                    _("collections.summary_series").upper(), self._series_value, self._split
                ),
                self.__hairline(),
                self.__stat(
                    _("collections.summary_stamps").upper(), self._stamps_value, self._to_find
                ),
                self.__hairline(),
                self.__stat(_("collections.paid").upper(), self._paid_value),
                self.__hairline(),
                self.__stat(
                    _("collections.catalogue").upper(),
                    self._catalogue_value,
                    self._over_paid if self._over_paid.value else None,
                ),
            ],
            spacing=self.BAND_SPACING,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
        )
        body: list = [stats]
        if filters is not None:
            body.append(ft.Container(height=1, bgcolor=ROW_BORDER))
            body.append(filters)
        self.content = ft.Column(
            controls=body,
            spacing=10,
            tight=True,
            horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
        )
        self.padding = ft.Padding.symmetric(horizontal=20, vertical=12)
        self.bgcolor = ft.Colors.WHITE
        self.border = ft.Border.all(1, ROW_BORDER)
        self.border_radius = CARD_BORDER_RADIUS
        self.shadow = ft.BoxShadow(
            blur_radius=SOFT_SHADOW_BLUR,
            color=ft.Colors.with_opacity(SOFT_SHADOW_OPACITY, ft.Colors.BLACK),
            offset=ft.Offset(0, 2),
        )
        self.visible = self._total > 0

    # ------------------------------------------------------------------
    # Pieces
    # ------------------------------------------------------------------

    def __ring(self) -> ft.ProgressRing:
        """The completeness ring; determinate, so it paints a share, not a spin."""
        value = (self._stamps / self._total) if self._total else 0
        return ft.ProgressRing(
            value=value,
            width=self.RING_SIZE,
            height=self.RING_SIZE,
            stroke_width=self.RING_STROKE,
            color=SKY_BLUE,
            bgcolor=BG_ALT,
        )

    def __percentage(self) -> ft.Text:
        """`72%` in the middle of the ring."""
        text = f"{round(self._stamps * 100 / self._total)}%" if self._total else "—"
        return ft.Text(
            text,
            size=FONT_SIZE_SMALL_HEADING,
            weight=ft.FontWeight.BOLD,
        )

    def __value(self, text: str) -> ft.Text:
        """One of the four figures."""
        return ft.Text(
            text,
            size=FONT_SIZE_SMALL_HEADING,
            weight=ft.FontWeight.BOLD,
            color=DARK_BLUE_GREY,
        )

    @staticmethod
    def __sub(text: str, color: str = GREY_700) -> ft.Text:
        """The line under a figure."""
        return ft.Text(text, size=FONT_SIZE_XS, color=color)

    def __stat(
        self,
        label: str,
        value: ft.Text,
        sub: Optional[ft.Text] = None,
    ) -> ft.Column:
        """A label, its figure and the line under it.

        The third line is always there, blank when the figure has nothing to add.
        Without it that column was a line shorter and, centred with its neighbours,
        its label did not sit on the same height as theirs — which is what happened
        to `Paid`, the only figure that never has a line below.
        """
        return ft.Column(
            controls=[
                ft.Text(label, size=FONT_SIZE_XS, color=GREY_700),
                value,
                sub if sub is not None else self.__sub(" "),
            ],
            spacing=2,
            tight=True,
        )

    def __hairline(self) -> ft.Container:
        """A separator between two figures."""
        return ft.Container(
            width=1,
            height=self.HAIRLINE_HEIGHT,
            bgcolor=ROW_BORDER,
        )

    def __over_paid(self) -> ft.Text:
        """How much the catalogue is above what was paid, when both are known."""
        try:
            catalogue = float(self._catalogue or 0)
            paid = float(self._paid or 0)
        except (TypeError, ValueError):
            return self.__sub("")
        difference = catalogue - paid
        if catalogue <= 0 or paid <= 0 or difference <= 0:
            return self.__sub("")
        return self.__sub(
            _(
                "collections.summary_over_paid",
                value=fmt_currency(difference, self._lang),
            ),
            MINT_INK,
        )
