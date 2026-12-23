"""One series of a collection, as a row of the second screen (plan step B3).

The row is what `/collections/<id>` repeats: the cover, when the series is, how much of
it the user owns and what it cost, next to what the catalogue says it is worth.

It is a link when the page gives it `on_open`: a row that looks clickable and does
nothing is worse than one that does not.
"""

from __future__ import annotations

import os
from typing import Callable, Optional

import flet as ft

from components.buttons.action_icon import ActionIcon
from components.colors import (
    AMBER_BG,
    AMBER_INK,
    BG_ALT,
    DARK_IMG_BG,
    DARK_BLUE_GREY,
    GREY_700,
    MINT_BG,
    MINT_INK,
    ROW_BORDER,
    SKY_BLUE,
)
from components.constants import (
    CARD_BORDER_RADIUS,
    ISSUE_ACTION_ICON_SIZE,
    SOFT_SHADOW_BLUR,
    SOFT_SHADOW_OPACITY,
    FONT_SIZE_DEFAULT,
    FONT_SIZE_SMALL_HEADING,
    FONT_SIZE_XS,
    STANDARD_PADDING,
    TOUCH_TARGET,
)
from components.table.column_def import fmt_currency, fmt_date, fmt_number
from core.translations import _
from core.viewport import Viewport
from settings import ASSETS_DIR, IMAGE_DIR, NO_STAMP


class IssueProgressCard(ft.Container):
    """A series with its cover, its progress and its two figures.

    Args:
        data: one row of the series endpoint (`year`, `date`, `name`, `country`,
            `stamp_type`, `cover`, `total_stamps`, `owned_stamps`, `paid`,
            `catalogue_mnh`).
        lang: the active language, for the numbers and the date.
        on_open: called with the series' id when the row is clicked; when it is
            None the row is not clickable.
        on_remove: called with the row when its bin is clicked; when it is None
            there is no bin. The bin sits outside the clickable area, so it
            cannot open the series by mistake (plan D3).
    """

    THUMBNAIL_SIZE: int = 104
    PHONE_THUMBNAIL_SIZE: int = 68
    TABLET_THUMBNAIL_SIZE: int = 84
    THUMBNAIL_PADDING: int = 4
    PROGRESS_WIDTH: int = 240
    BAR_HEIGHT: int = 6
    FIGURES_SPACING: int = 24

    def __init__(
        self,
        data: dict,
        lang: str,
        on_open: Optional[Callable[[int], None]] = None,
        on_remove: Optional[Callable[[dict], None]] = None,
        viewport: Optional[Viewport] = None,
    ) -> None:
        super().__init__()
        self._data: dict = data
        self._lang: str = lang
        self._on_open: Optional[Callable[[int], None]] = on_open
        self._on_remove: Optional[Callable[[dict], None]] = on_remove
        self._remove_icon: Optional[ActionIcon] = None
        self._bar: Optional[ft.Container] = None

        # Exposed to the tests: what the row painted and what it says.
        self._image: ft.Image = self.__image()
        self._progress_bar: ft.ProgressBar = self.__progress_bar()
        self._progress_text: ft.Text = self.__progress_text()
        self._percentage: ft.Text = self.__percentage()
        self._completion: Optional[ft.Container] = self.__completion()

        self._thumbnail_box: ft.Container = self.__thumbnail()
        self._identity_box: ft.Container = self.__identity()
        self._progress_box: ft.Container = self.__progress()
        self._figures_row: ft.Row = self.__figures()

        #: The five columns that open the series. The bin lives outside it, so a
        #: click on the bin can never be a click on the row.
        self._open_area: ft.Container = ft.Container(
            expand=True,
            content=self._desktop_row(),
            on_click=self._handle_open if on_open is not None else None,
        )
        controls: list[ft.Control] = [self._open_area]
        if on_remove is not None:
            self._remove_icon = ActionIcon(
                icon=ft.Icons.DELETE,
                tooltip=_("collections.remove_series"),
                hover_color=ft.Colors.RED_700,
                on_click=self._handle_remove,
            )
            controls.append(self._remove_icon)
        is_open = 0 < self.__owned() < self.__total()
        self._body_row: ft.Row = ft.Row(
            controls=controls,
            spacing=8,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
        )
        body = ft.Container(
            content=self._body_row,
            padding=ft.Padding.symmetric(
                horizontal=STANDARD_PADDING, vertical=STANDARD_PADDING
            ),
        )
        if is_open:
            #: The amber edge is a strip inside the card, not a border: a border
            #: keeps its square ends and would step out of the rounded corners.
            self._bar = ft.Container(
                left=0,
                top=0,
                bottom=0,
                width=3,
                bgcolor=AMBER_INK,
                border_radius=ft.BorderRadius.only(
                    top_left=CARD_BORDER_RADIUS,
                    bottom_left=CARD_BORDER_RADIUS,
                ),
            )
            self.content = ft.Stack(controls=[self._bar, body])
        else:
            self.content = body
        self.padding = 0
        self.bgcolor = ft.Colors.WHITE
        self.border = ft.Border.all(1, ROW_BORDER)
        self.border_radius = CARD_BORDER_RADIUS
        self.clip_behavior = ft.ClipBehavior.ANTI_ALIAS
        self.shadow = ft.BoxShadow(
            blur_radius=SOFT_SHADOW_BLUR,
            color=ft.Colors.with_opacity(SOFT_SHADOW_OPACITY, ft.Colors.BLACK),
            offset=ft.Offset(0, 1),
        )
        if on_open is not None:
            #: No chevron: the row is the link, and the hover is what says so.
            self.mouse_cursor = ft.MouseCursor.CLICK
            self.on_hover = self._handle_hover
        self.apply_viewport(viewport or Viewport.from_width(None))

    def _desktop_row(self) -> ft.Row:
        """The original desktop row: thumbnail, identity, progress, figures."""
        return ft.Row(
            controls=[
                self._thumbnail_box,
                self._identity_box,
                self._progress_box,
                self._figures_row,
            ],
            spacing=STANDARD_PADDING,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
        )

    def apply_viewport(self, viewport: Viewport) -> None:
        """Switch between the desktop row and the compact mobile layout.

        Args:
            viewport: the current viewport classification.
        """
        if viewport.is_phone:
            thumb = self.PHONE_THUMBNAIL_SIZE
        elif viewport.is_tablet:
            thumb = self.TABLET_THUMBNAIL_SIZE
        else:
            thumb = self.THUMBNAIL_SIZE
        self._thumbnail_box.width = thumb
        self._thumbnail_box.height = thumb
        self._image.width = thumb - 2 * self.THUMBNAIL_PADDING
        self._image.height = thumb - 2 * self.THUMBNAIL_PADDING
        compact = not viewport.is_desktop
        if compact:
            self._progress_box.width = None
            self._open_area.content = ft.Column(
                controls=[
                    ft.Row(
                        controls=[self._thumbnail_box, self._identity_box],
                        spacing=10,
                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    ),
                    self._progress_box,
                    self._figures_row,
                ],
                spacing=8,
                tight=True,
                horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
            )
            self._body_row.vertical_alignment = ft.CrossAxisAlignment.START
        else:
            self._progress_box.width = self.PROGRESS_WIDTH
            self._open_area.content = self._desktop_row()
            self._body_row.vertical_alignment = ft.CrossAxisAlignment.CENTER
        self._align_figures(end=not compact)
        if self._remove_icon is not None:
            side = TOUCH_TARGET if compact else ISSUE_ACTION_ICON_SIZE
            self._remove_icon.width = side
            self._remove_icon.height = side
            self._remove_icon.icon_size = ISSUE_ACTION_ICON_SIZE

    def _align_figures(self, end: bool) -> None:
        """Right-align the figures on desktop and left-align them compact."""
        alignment = (
            ft.CrossAxisAlignment.END if end else ft.CrossAxisAlignment.START
        )
        text_align = ft.TextAlign.RIGHT if end else ft.TextAlign.LEFT
        for column in self._figures_row.controls:
            column.horizontal_alignment = alignment
            for text in column.controls:
                text.text_align = text_align


    def _handle_hover(self, event: ft.HoverEvent) -> None:
        """Lift the row's shadow while the pointer is over it."""
        #: Flet has sent this as a bool and as the strings "true"/"false".
        hovered = str(event.data).lower() == "true"
        self.bgcolor = BG_ALT if hovered else ft.Colors.WHITE
        self.shadow = ft.BoxShadow(
            blur_radius=SOFT_SHADOW_BLUR + (4 if hovered else 0),
            color=ft.Colors.with_opacity(
                SOFT_SHADOW_OPACITY + (0.04 if hovered else 0), ft.Colors.BLACK
            ),
            offset=ft.Offset(0, 2 if hovered else 1),
        )
        self.update()

    def _handle_open(self, event: Optional[ft.ControlEvent]) -> None:
        """Open the series."""
        if self._on_open is not None:
            self._on_open(int(self._data.get("id") or 0))

    def _handle_remove(self, event: ft.ControlEvent) -> None:
        """Ask the page to remove the series; the row does not open."""
        if self._on_remove is not None:
            self._on_remove(self._data)

    def apply_edit_mode(self, editing: bool) -> None:
        """Show or hide the remove-series bin without rebuilding the row.

        Args:
            editing: whether edit mode is on.
        """
        if self._remove_icon is not None:
            self._remove_icon.visible = bool(editing)

    # ------------------------------------------------------------------
    # Cover
    # ------------------------------------------------------------------

    def __image(self) -> ft.Image:
        """The picture of the cover, or the placeholder."""
        cover = self._data.get("cover") or {}
        year = cover.get("year")
        code = cover.get("code")
        source = NO_STAMP
        faded = True

        if year is not None and code:
            path = os.path.join(IMAGE_DIR, str(year), f"{code}.webp")
            if os.path.exists(path):
                source = os.path.join(
                    os.path.relpath(IMAGE_DIR, ASSETS_DIR), str(year), f"{code}.webp"
                )
                faded = False

        return ft.Image(
            src=source,
            width=self.THUMBNAIL_SIZE - 2 * self.THUMBNAIL_PADDING,
            height=self.THUMBNAIL_SIZE - 2 * self.THUMBNAIL_PADDING,
            fit=ft.BoxFit.CONTAIN,
            opacity=0.55 if faded else 1,
        )

    def __thumbnail(self) -> ft.Container:
        """The plate behind the picture."""
        return ft.Container(
            width=self.THUMBNAIL_SIZE,
            height=self.THUMBNAIL_SIZE,
            padding=self.THUMBNAIL_PADDING,
            bgcolor=DARK_IMG_BG,
            border_radius=CARD_BORDER_RADIUS,
            alignment=ft.Alignment.CENTER,
            content=self._image,
        )

    # ------------------------------------------------------------------
    # Identity
    # ------------------------------------------------------------------

    def __identity(self) -> ft.Container:
        """When the series is and what it is called."""
        year = self._data.get("year") or ""
        issued = fmt_date(self._data.get("date") or "", self._lang)
        country = self._data.get("country") or "-"
        stamp_type = self._data.get("stamp_type") or "-"

        return ft.Container(
            expand=True,
            content=ft.Column(
                controls=[
                    ft.Text(
                        f"{year} · {issued}",
                        size=FONT_SIZE_XS,
                        color=GREY_700,
                    ),
                    ft.Text(
                        self._data.get("name") or "",
                        size=FONT_SIZE_SMALL_HEADING,
                        weight=ft.FontWeight.BOLD,
                        max_lines=1,
                        overflow=ft.TextOverflow.ELLIPSIS,
                    ),
                    ft.Text(
                        f"{country} · {stamp_type}",
                        size=FONT_SIZE_XS,
                        color=GREY_700,
                        max_lines=1,
                        overflow=ft.TextOverflow.ELLIPSIS,
                    ),
                    *([self._completion] if self._completion else []),
                ],
                spacing=2,
                tight=True,
            ),
        )

    # ------------------------------------------------------------------
    # Progress
    # ------------------------------------------------------------------

    def __owned(self) -> int:
        """How many stamps of the series the user owns."""
        return int(self._data.get("owned_stamps") or 0)

    def __total(self) -> int:
        """How many stamps the series has."""
        return int(self._data.get("total_stamps") or 0)

    def __completion(self) -> Optional[ft.Container]:
        """`Complete` or `N missing`, or nothing when the series has no stamps."""
        total = self.__total()
        if total == 0:
            return None
        owned = self.__owned()
        if owned >= total:
            text = _("collections.complete")
            bgcolor, color = MINT_BG, MINT_INK
        else:
            missing = fmt_number(total - owned, self._lang, zero="0")
            text = _("collections.missing_count", count=missing)
            bgcolor, color = AMBER_BG, AMBER_INK
        return ft.Container(
            content=ft.Text(text, size=FONT_SIZE_XS, color=color),
            bgcolor=bgcolor,
            padding=ft.Padding.symmetric(horizontal=8, vertical=2),
            border_radius=999,
            margin=ft.Margin.only(top=4),
        )

    def __progress_text(self) -> ft.Text:
        """`3 of 5 stamps`, from the locale key."""
        return ft.Text(
            _(
                "collections.progress",
                owned=fmt_number(self.__owned(), self._lang, zero="0"),
                total=fmt_number(self.__total(), self._lang, zero="0"),
            ),
            size=FONT_SIZE_XS,
            color=GREY_700,
        )

    def __percentage(self) -> ft.Text:
        """`60%`, or `—` when the series has no stamps."""
        total = self.__total()
        text = f"{round(self.__owned() * 100 / total)}%" if total else "—"
        return ft.Text(
            text, size=FONT_SIZE_XS, weight=ft.FontWeight.BOLD
        )

    def __progress_bar(self) -> ft.ProgressBar:
        """The bar, proportional to the owned stamps."""
        total = self.__total()
        return ft.ProgressBar(
            value=(self.__owned() / total) if total else 0,
            color=SKY_BLUE,
            bgcolor=BG_ALT,
            bar_height=self.BAR_HEIGHT,
            border_radius=self.BAR_HEIGHT // 2,
            expand=True,
        )

    def __progress(self) -> ft.Container:
        """`3 of 5 stamps` and its percentage, with the bar underneath.

        As the mockup: the two texts share a line and the bar takes the width, so a
        series at 0% and one at 100% paint the same bar.
        """
        return ft.Container(
            width=self.PROGRESS_WIDTH,
            content=ft.Column(
                controls=[
                    ft.Row(
                        controls=[
                            self._progress_text,
                            ft.Container(expand=True),
                            self._percentage,
                        ],
                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    ),
                    self._progress_bar,
                ],
                spacing=6,
                tight=True,
            ),
        )

    # ------------------------------------------------------------------
    # Figures
    # ------------------------------------------------------------------

    def __figure(self, label: str, value) -> ft.Column:
        """One label above its amount."""
        return ft.Column(
            controls=[
                ft.Text(
                    label,
                    size=FONT_SIZE_XS,
                    color=GREY_700,
                    text_align=ft.TextAlign.RIGHT,
                ),
                ft.Text(
                    fmt_currency(value, self._lang),
                    size=FONT_SIZE_DEFAULT,
                    weight=ft.FontWeight.BOLD,
                    color=DARK_BLUE_GREY,
                    text_align=ft.TextAlign.RIGHT,
                ),
            ],
            spacing=0,
            tight=True,
            horizontal_alignment=ft.CrossAxisAlignment.END,
        )

    def __figures(self) -> ft.Row:
        """What the user paid and what the catalogue says the series is worth."""
        return ft.Row(
            controls=[
                self.__figure(_("collections.paid"), self._data.get("paid")),
                self.__figure(
                    _("collections.catalogue"), self._data.get("catalogue_mnh")
                ),
            ],
            spacing=self.FIGURES_SPACING,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
        )
