"""A collection card: its band of stamps, name, counters and progress (plan A4).

The card is what the overview screen repeats: up to three stamps lying on the card's
white band — one from the first series, one from the middle and one from the last,
turned a little, none of them covering another (2026-12-14, variant D of the cover
comparison) — the name, how many series and stamps it holds, and a bar that says how
much of those series is already in it. Only stamps: the backend leaves out series
that are blocks, booklets or philatelic sets.

The pictures are files on the frontend (`assets/stamps/<year>/<code>.webp`), so the
component is the one that decides which of the covers the API sent can be painted.
"""

from __future__ import annotations

import os
from typing import Callable, Dict, List, Optional, Tuple

import flet as ft
from PIL import Image as Picture

from components.buttons.action_icon import ActionIcon
from components.colors import BG_ALT, GREY_700, ROW_BORDER, SKY_BLUE
from components.constants import (
    CARD_BORDER_RADIUS,
    FONT_FAMILY_SMALL_CAPS,
    FONT_SIZE_DEFAULT,
    ISSUE_ACTION_ICON_SIZE,
    SOFT_SHADOW_BLUR,
    SOFT_SHADOW_OPACITY,
    FONT_SIZE_SMALL_HEADING,
    FONT_SIZE_XS,
    TOUCH_TARGET,
)
from components.table.column_def import fmt_number
from core.translations import _
from core.viewport import Viewport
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

    #: The band never paints more than this; the API sends at most three.
    MAX_COVERS: int = 3
    #: How far the shadow of a stamp sits below it, in pixels.
    SHADOW_OFFSET: int = 2
    #: Width / height assumed when a picture cannot be read (the usual stamp).
    DEFAULT_ASPECT: float = 0.78
    #: The extremes are tamed: a series mixes very tall stamps (0.62) with wide
    #: ones (1.4), and their true ratio would turn one into a giant.
    MIN_ASPECT: float = 0.72
    MAX_ASPECT: float = 1.15
    #: How much a piece grows over its cell. Over 1 it spills, which is the overlap.
    ZOOM: float = 1.4
    #: The height of the cell the three pieces divide; the band is taller.
    COVER_CELL_HEIGHT: int = 216
    #: Aspect ratio of each file, read once per path.
    _ASPECTS: Dict[str, float] = {}
    COVER_HEIGHT: int = 260
    COVER_PADDING: int = 14
    COVER_TILE_HEIGHT: int = 244
    SINGLE_THUMBNAIL_HEIGHT: int = 124
    #: Compact values: phone (xs) and tablet (sm-lg), desktop keeps the rest.
    PHONE_COVER_HEIGHT: int = 190
    TABLET_COVER_HEIGHT: int = 220
    PHONE_COVER_CELL_HEIGHT: int = 150
    TABLET_COVER_CELL_HEIGHT: int = 180
    PHONE_ZOOM: float = 1.2
    TABLET_ZOOM: float = 1.3
    PHONE_SINGLE_THUMBNAIL_HEIGHT: int = 100
    TABLET_SINGLE_THUMBNAIL_HEIGHT: int = 108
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
        viewport: Optional[Viewport] = None,
    ) -> None:
        super().__init__()
        self._data: dict = data
        self._lang: str = lang
        self._on_open: Optional[Callable[[int], None]] = on_open
        self._on_rename: Optional[Callable[[dict], None]] = on_rename
        self._on_delete: Optional[Callable[[dict], None]] = on_delete
        self._zoom_factor: float = self.ZOOM
        self._cover_cells: List[ft.Container] = []
        self._pieces: List[Tuple[ft.Scale, float]] = []
        self._single_image: Optional[ft.Image] = None

        # Exposed to the tests and to B3: what the card painted and what it says.
        self._images: List[ft.Image] = []
        self._summary: ft.Text = ft.Text("")
        self._percentage: ft.Text = ft.Text("")
        self._progress: ft.ProgressBar = ft.ProgressBar()
        self._actions: List[ActionIcon] = self._action_icons()

        self._cover_box: ft.Container = self._cover()
        self._body_box: ft.Container = self._body()
        self.content = ft.Column(
            controls=[self._cover_box, self._body_box],
            spacing=0,
            tight=True,
            # The band of stamps fills the card's width; its three cells divide
            # it, so the stamps grow with the card and not with a fixed tile.
            horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
        )
        self.apply_viewport(viewport or Viewport.from_width(None))
        self.bgcolor = ft.Colors.WHITE
        self.border = ft.Border.all(1, ROW_BORDER)
        self.border_radius = CARD_BORDER_RADIUS
        self.clip_behavior = ft.ClipBehavior.ANTI_ALIAS
        self.shadow = ft.BoxShadow(
            blur_radius=SOFT_SHADOW_BLUR,
            color=ft.Colors.with_opacity(SOFT_SHADOW_OPACITY, ft.Colors.BLACK),
            offset=ft.Offset(0, 2),
        )
        if on_open is not None:
            self.on_click = self._handle_open

    def _handle_open(self, event: ft.ControlEvent) -> None:
        """Open the series of this collection."""
        if self._on_open is not None:
            self._on_open(int(self._data.get("id") or 0))

    def apply_viewport(self, viewport: Viewport) -> None:
        """Resize the cover band, cells, zoom and action targets.

        Args:
            viewport: the current viewport classification.
        """
        if viewport.is_phone:
            band, cell, zoom, thumb = (
                self.PHONE_COVER_HEIGHT,
                self.PHONE_COVER_CELL_HEIGHT,
                self.PHONE_ZOOM,
                self.PHONE_SINGLE_THUMBNAIL_HEIGHT,
            )
        elif viewport.is_tablet:
            band, cell, zoom, thumb = (
                self.TABLET_COVER_HEIGHT,
                self.TABLET_COVER_CELL_HEIGHT,
                self.TABLET_ZOOM,
                self.TABLET_SINGLE_THUMBNAIL_HEIGHT,
            )
        else:
            band, cell, zoom, thumb = (
                self.COVER_HEIGHT,
                self.COVER_CELL_HEIGHT,
                self.ZOOM,
                self.SINGLE_THUMBNAIL_HEIGHT,
            )
        self._zoom_factor = zoom
        self._cover_box.height = band
        for cover_cell in self._cover_cells:
            cover_cell.height = cell
        for scale, aspect in self._pieces:
            scale.scale = self._zoom(aspect, zoom)
        if self._single_image is not None:
            self._single_image.width = thumb
            self._single_image.height = thumb
        side = (
            ISSUE_ACTION_ICON_SIZE
            if viewport.is_desktop
            else TOUCH_TARGET
        )
        for action in self._actions:
            action.width = side
            action.height = side
            action.icon_size = ISSUE_ACTION_ICON_SIZE

    # ------------------------------------------------------------------
    # Cover
    # ------------------------------------------------------------------

    def _cover(self) -> ft.Container:
        """Up to three stamps lying on the white band, each one whole (2026-11-30).

        Chosen over the pile of the earlier steps because the covers overlapped
        and hid the perforation of the ones underneath, which is the first thing a
        collector looks at.

        The band is a row of one, two or three cells that divide the card's width:
        the stamp takes what its cell gives it, capped by the band's height, so it
        grows with the card instead of sitting on a fixed tile (the first version
        did, and at three cards per row the stamps looked lost). The angles are
        **fixed per position**, never random: four cards in a row with a different
        turn on every load would make the grid look like it was moving.
        """
        sources = self._existing_covers()

        if not sources:
            self._single_image = self._image(
                NO_STAMP, self.SINGLE_THUMBNAIL_HEIGHT, faded=True
            )
            content: ft.Control = ft.Row(
                controls=[self._single_image],
                alignment=ft.MainAxisAlignment.CENTER,
            )
        else:
            self._single_image = None
            content = self._dropped(sources)

        return ft.Container(
            content=content,
            height=self.COVER_HEIGHT,
            padding=ft.Padding.symmetric(horizontal=self.COVER_PADDING),
            bgcolor=ft.Colors.WHITE,
            alignment=ft.Alignment.CENTER,
        )

    def _dropped(self, sources: List[Tuple[str, str]]) -> ft.Control:
        """One cell per cover, sized by `_placements()` and bottom-aligned."""
        cells: List[ft.Control] = []
        for (angle, down, align), (year, code) in zip(
            self._placements(len(sources)), sources
        ):
            cells.append(self._stamp(year, code, angle, down, align))

        return ft.Row(
            controls=cells,
            spacing=6,
            vertical_alignment=ft.CrossAxisAlignment.END,
        )

    def _stamp(
        self,
        year: str,
        code: str,
        angle: float,
        down: int,
        align: ft.Alignment,
    ) -> ft.Container:
        """One piece: the picture over a blurred copy of itself.

        The shadow is the stamp's own silhouette tinted black, blurred and moved a
        few pixels down — the only shape Flet can give a shadow that is not the
        container's rectangle (a `BoxShadow` painted a grey box around each piece,
        reported twice, 2026-11-30).

        A cell cannot let its child be wider than itself, so the piece is drawn at
        the cell's size and then **scaled** by `_zoom()`: the paint spills over the
        neighbours, which is what makes the three overlap, while the layout stays
        inside its third of the band at any width. The zoom also carries the aspect
        ratio, so a portrait and a landscape end with the same area — sizing by
        width made the flat ones look tiny and sizing by height made them huge.
        """
        source = self._source(year, code)
        aspect = self._aspect(year, code)
        shadow = ft.Container(
            content=ft.Image(
                src=source,
                fit=ft.BoxFit.CONTAIN,
                expand=True,
                color=ft.Colors.with_opacity(0.25, ft.Colors.BLACK),
                color_blend_mode=ft.BlendMode.SRC_IN,
            ),
            margin=ft.Margin.only(top=self.SHADOW_OFFSET),
        )
        image = ft.Image(src=source, fit=ft.BoxFit.CONTAIN, expand=True)
        self._images.append(image)
        scale = ft.Scale(
            scale=self._zoom(aspect, self._zoom_factor),
            alignment=align,
        )
        self._pieces.append((scale, aspect))
        cell = ft.Container(
            content=ft.Container(
                content=ft.Stack(controls=[shadow, image], expand=True),
                # Scaling from the piece's outer edge: the growth goes inwards,
                # so the three cover each other and never the card's border.
                scale=scale,
            ),
            expand=1,
            height=self.COVER_CELL_HEIGHT,
            alignment=align,
            rotate=ft.Rotate(angle=angle),
            # `down` is the stagger: the middle piece sits higher than the sides,
            # so the three read as dropped instead of lined up.
            margin=ft.Margin.only(top=down),
        )
        self._cover_cells.append(cell)
        return cell

    @classmethod
    def _zoom(cls, aspect: float, base: Optional[float] = None) -> float:
        """How much the piece grows over its cell to overlap and keep its area.

        The square root of the ratio to the average stamp: two pieces of different
        shapes then cover a similar surface, and the base zoom (``ZOOM`` by default)
        is what pushes each one over the edge of its cell.
        """
        aspect = min(cls.MAX_ASPECT, max(cls.MIN_ASPECT, aspect))
        factor = cls.ZOOM if base is None else base
        return factor * (aspect / cls.DEFAULT_ASPECT) ** 0.5

    @classmethod
    def _aspect(cls, year: str, code: str) -> float:
        """The picture's width / height, read once per file."""
        path = os.path.join(IMAGE_DIR, str(year), f"{code}.webp")
        remembered = cls._ASPECTS.get(path)
        if remembered is not None:
            return remembered
        try:
            with Picture.open(path) as picture:
                width, height = picture.size
            aspect = width / height if height else cls.DEFAULT_ASPECT
        except (OSError, ValueError):
            aspect = cls.DEFAULT_ASPECT
        cls._ASPECTS[path] = aspect
        return aspect

    @staticmethod
    def _placements(count: int) -> List[Tuple[int, int, float]]:
        """`(angle, down, alignment)` per cover.

        The three cells share the width equally; what changes is the turn and how
        far each sits below the top (`down`), which is what makes them read as
        dropped instead of lined up. The outer ones are anchored to their **outer**
        edge and the middle one is centred, so the growth that makes them overlap
        spills inwards: the pieces cover each other, never the card's border.
        """
        if count == 1:
            return [(-0.06, 0, ft.Alignment.CENTER)]
        if count == 2:
            return [
                (-0.07, 0, ft.Alignment.CENTER_LEFT),
                (0.07, 14, ft.Alignment.CENTER_RIGHT),
            ]
        return [
            (-0.17, 10, ft.Alignment.CENTER_LEFT),
            (0.0, 0, ft.Alignment.CENTER),
            (0.17, 16, ft.Alignment.CENTER_RIGHT),
        ]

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
            size=FONT_SIZE_DEFAULT,
            color=GREY_700,
            font_family=FONT_FAMILY_SMALL_CAPS,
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

    def apply_edit_mode(self, editing: bool) -> None:
        """Show or hide the rename/delete actions without rebuilding the card.

        Args:
            editing: whether edit mode is on.
        """
        for action in self._actions:
            action.visible = bool(editing)

    @staticmethod
    def _percentage_text(stamps: int, total: int) -> str:
        """`64%`, or `—` when there is nothing to complete."""
        if not total:
            return "—"
        return f"{round(stamps * 100 / total)}%"
