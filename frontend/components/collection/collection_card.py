"""A collection card: collage, name, counters and progress (plan step A4).

The card is what the overview screen repeats: up to five stamps of the collection as
its cover — one big and up to four small ones, piled on a tile — the name, how many
series and stamps it holds, and a bar that says how much of those series is already in it.

The pictures are files on the frontend (`assets/stamps/<year>/<code>.webp`), so the
component is the one that decides which of the covers the API sent can be painted —
that is why the API sends twelve for a collage of five.
"""

from __future__ import annotations

import os
from typing import Callable, List, Optional, Tuple

import flet as ft

from components.buttons.action_icon import ActionIcon
from components.colors import BG_ALT, DARK_IMG_BG, GREY_700, ROW_BORDER, SKY_BLUE
from components.constants import (
    CARD_BORDER_RADIUS,
    CARD_SHADOW_BLUR,
    CARD_SHADOW_OPACITY,
    FONT_SIZE_SMALL_HEADING,
    FONT_SIZE_XS,
)
from components.table.column_def import fmt_number
from core.translations import _
from settings import ASSETS_DIR, IMAGE_DIR, NO_STAMP


class CollectionCard(ft.Container):
    """One collection of the overview, as a card.

    Args:
        data: the overview row (`id`, `name`, `series`, `stamps`, `total`, `covers`).
        lang: the active language, for the numbers.
        on_open: called with the collection's id when the card is clicked. When
            it is None the card is not clickable, which is what the earlier steps
            needed.
        on_rename: when given, the card shows a menu with "Rename".
        on_delete: when given, the menu also offers "Delete".
    """

    #: The collage never paints more than this, however many covers the API sends.
    MAX_COVERS: int = 5
    COVER_HEIGHT: int = 260
    COVER_PADDING: int = 0
    COVER_TILE_WIDTH: int = 264
    COVER_TILE_HEIGHT: int = 244
    SINGLE_THUMBNAIL_HEIGHT: int = 124
    BODY_SPACING: int = 4
    BODY_PADDING_H: int = 12
    BODY_PADDING_V: int = 14
    PROGRESS_HEIGHT: int = 6

    def __init__(
        self,
        data: dict,
        lang: str,
        on_open: Optional[Callable[[int], None]] = None,
        on_rename: Optional[Callable[[dict], None]] = None,
        on_delete: Optional[Callable[[dict], None]] = None,
    ) -> None:
        super().__init__()
        self._data: dict = data
        self._lang: str = lang
        self._on_open: Optional[Callable[[int], None]] = on_open
        self._on_rename: Optional[Callable[[dict], None]] = on_rename
        self._on_delete: Optional[Callable[[dict], None]] = on_delete

        # Exposed to the tests and to B3: what the card painted and what it says.
        self._images: List[ft.Image] = []
        self._summary: ft.Text = ft.Text("")
        self._percentage: ft.Text = ft.Text("")
        self._progress: ft.ProgressBar = ft.ProgressBar()
        self._actions: List[ActionIcon] = self._action_icons()

        self.content = ft.Column(
            controls=[self._cover(), self._body()],
            spacing=0,
            tight=True,
        )
        self.bgcolor = ft.Colors.WHITE
        self.border = ft.Border.all(1, ROW_BORDER)
        self.border_radius = CARD_BORDER_RADIUS
        self.clip_behavior = ft.ClipBehavior.ANTI_ALIAS
        self.shadow = ft.BoxShadow(
            blur_radius=CARD_SHADOW_BLUR,
            color=ft.Colors.with_opacity(CARD_SHADOW_OPACITY, ft.Colors.BLACK),
            offset=ft.Offset(0, 2),
        )
        if on_open is not None:
            self.on_click = self._handle_open

    def _handle_open(self, event: ft.ControlEvent) -> None:
        """Open the series of this collection."""
        if self._on_open is not None:
            self._on_open(int(self._data.get("id") or 0))

    # ------------------------------------------------------------------
    # Cover
    # ------------------------------------------------------------------

    def _cover(self) -> ft.Container:
        """One big stamp and its small neighbours, piled on a fixed tile.

        The collage is a plate of its own (`COVER_TILE_WIDTH` × `COVER_TILE_HEIGHT`)
        centred on the card, not a band that fills it: the covers are placed at
        pixel offsets so they overlap a couple of pixels and read as a pile. The big
        one is painted last, on top of the right column and of the small stamp under
        it. A collection with a single cover is the special case: that one stamp
        fills the whole tile.
        """
        sources = self._existing_covers()

        if not sources:
            content: ft.Control = self._image(
                NO_STAMP, self.SINGLE_THUMBNAIL_HEIGHT, faded=True
            )
        else:
            content = self._tile(sources)

        return ft.Container(
            content=content,
            height=self.COVER_HEIGHT,
            padding=self.COVER_PADDING,
            bgcolor=ft.Colors.WHITE,
            alignment=ft.Alignment.CENTER,
        )

    def _tile(self, sources: List[Tuple[str, str]]) -> ft.Container:
        """The plate with the covers placed by `_slots()`."""
        slots = self._slots(len(sources))
        cells: List[ft.Control] = []
        for (left, top, width, height), (year, code) in zip(slots, sources):
            image = ft.Image(
                src=self._source(year, code),
                width=width,
                height=height,
                fit=ft.BoxFit.CONTAIN,
            )
            self._images.append(image)
            cells.append(
                ft.Container(
                    content=image,
                    left=left,
                    top=top,
                    width=width,
                    height=height,
                )
            )

        return ft.Container(
            content=ft.Stack(
                controls=cells,
                width=self.COVER_TILE_WIDTH,
                height=self.COVER_TILE_HEIGHT,
            ),
            width=self.COVER_TILE_WIDTH,
            height=self.COVER_TILE_HEIGHT,
            bgcolor=DARK_IMG_BG,
            border_radius=CARD_BORDER_RADIUS,
            clip_behavior=ft.ClipBehavior.ANTI_ALIAS,
            shadow=ft.BoxShadow(
                blur_radius=16,
                color=ft.Colors.with_opacity(0.18, ft.Colors.BLACK),
                offset=ft.Offset(0, 6),
            ),
        )

    @staticmethod
    def _slots(count: int) -> List[Tuple[int, int, int, int]]:
        """`(left, top, width, height)` per cover, in paint order.

        The big stamp sits on the left and the rest are placed so the big one covers
        their inner edges: the right column starts 50 px inside it and the small
        stamp under it starts 22 px inside. The big is painted last, which is what
        makes the pile read on the plate.
        """
        big = (6, 6, 154, 148)
        big_full = (6, 6, 154, 232)
        left_small = (6, 132, 154, 106)
        right_x, right_w = 104, 154

        if count == 1:
            return [(6, 6, 252, 232)]
        if count == 2:
            return [(right_x, 6, right_w, 232), big_full]
        if count == 3:
            return [
                (right_x, 6, right_w, 116),
                (right_x, 120, right_w, 116),
                big_full,
            ]

        right = [
            (right_x, 6, right_w, 116),
            (right_x, 120, right_w, 116),
        ]
        if count >= 5:
            right = [
                (right_x, 6, right_w, 78),
                (right_x, 82, right_w, 78),
                (right_x, 158, right_w, 78),
            ]
        return [*right, left_small, big]

    def _existing_covers(self) -> List[Tuple[str, str]]:
        """The first covers whose picture file exists, up to `MAX_COVERS`."""
        found: List[Tuple[str, str]] = []
        for cover in self._data.get("covers") or []:
            year = cover.get("year")
            code = cover.get("code")
            if year is None or not code:
                continue
            if os.path.exists(os.path.join(IMAGE_DIR, str(year), f"{code}.webp")):
                found.append((str(year), str(code)))
            if len(found) == self.MAX_COVERS:
                break
        return found

    def _image(self, src: str, height: int, faded: bool = False) -> ft.Image:
        """One picture of the collage, remembered for the tests."""
        # Square cells: the mosaic lines up whatever the stamp's aspect ratio,
        # and `fit=CONTAIN` keeps the piece itself undistorted. The admin's cards
        # also set both sides.
        image = ft.Image(
            src=src,
            width=height,
            height=height,
            fit=ft.BoxFit.CONTAIN,
            opacity=0.55 if faded else 1,
        )
        self._images.append(image)
        return image

    @staticmethod
    def _source(year: str, code: str) -> str:
        """The Flet source of a cover, relative to the assets folder."""
        return os.path.join(
            os.path.relpath(IMAGE_DIR, ASSETS_DIR), year, f"{code}.webp"
        )

    # ------------------------------------------------------------------
    # Body
    # ------------------------------------------------------------------

    def _body(self) -> ft.Container:
        """The name, the summary and the progress line."""
        series = int(self._data.get("series") or 0)
        stamps = int(self._data.get("stamps") or 0)
        total = int(self._data.get("total") or 0)

        self._summary = ft.Text(
            _(
                "collections.summary",
                series=fmt_number(series, self._lang, zero="0"),
                stamps=fmt_number(stamps, self._lang, zero="0"),
            ),
            size=FONT_SIZE_XS,
            color=GREY_700,
        )
        self._percentage = ft.Text(
            self._percentage_text(stamps, total),
            size=FONT_SIZE_XS,
            weight=ft.FontWeight.BOLD,
        )
        self._progress = ft.ProgressBar(
            value=(stamps / total) if total else 0,
            color=SKY_BLUE,
            bgcolor=BG_ALT,
            bar_height=self.PROGRESS_HEIGHT,
            border_radius=self.PROGRESS_HEIGHT // 2,
            expand=True,
        )

        name = ft.Text(
            self._data.get("name") or "",
            size=FONT_SIZE_SMALL_HEADING,
            weight=ft.FontWeight.BOLD,
            max_lines=1,
            overflow=ft.TextOverflow.ELLIPSIS,
            expand=True,
        )
        title = (
            ft.Row(
                controls=[name, *self._actions],
                alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                spacing=4,
            )
            if self._actions
            else name
        )

        return ft.Container(
            content=ft.Column(
                controls=[
                    title,
                    self._summary,
                    ft.Row(
                        controls=[self._progress, self._percentage],
                        spacing=self.BODY_SPACING,
                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    ),
                ],
                spacing=self.BODY_SPACING,
                tight=True,
            ),
            padding=ft.Padding.symmetric(
                horizontal=self.BODY_PADDING_H, vertical=self.BODY_PADDING_V
            ),
        )

    # ------------------------------------------------------------------
    # Actions
    # ------------------------------------------------------------------

    def _action_icons(self) -> List[ActionIcon]:
        """Rename and delete, as the grey icons the rest of the app uses.

        The popup menu this card had is gone: the admin header and the stamp card
        act with a pencil and a bin, so the collection card does the same. Each one
        appears only when the page gives it a handler.
        """
        actions: List[ActionIcon] = []
        if self._on_rename is not None:
            actions.append(
                ActionIcon(
                    icon=ft.Icons.EDIT,
                    tooltip=_("collections.rename"),
                    hover_color=ft.Colors.ORANGE_700,
                    on_click=self._handle_rename,
                )
            )
        if self._on_delete is not None:
            actions.append(
                ActionIcon(
                    icon=ft.Icons.DELETE,
                    tooltip=_("collections.delete_title"),
                    hover_color=ft.Colors.RED_700,
                    on_click=self._handle_delete,
                )
            )
        return actions

    def _handle_rename(self, event: ft.ControlEvent) -> None:
        """Ask the page to rename this collection."""
        if self._on_rename is not None:
            self._on_rename(self._data)

    def _handle_delete(self, event: ft.ControlEvent) -> None:
        """Ask the page to delete this collection."""
        if self._on_delete is not None:
            self._on_delete(self._data)

    @staticmethod
    def _percentage_text(stamps: int, total: int) -> str:
        """`64%`, or `—` when there is nothing to complete."""
        if not total:
            return "—"
        return f"{round(stamps * 100 / total)}%"
