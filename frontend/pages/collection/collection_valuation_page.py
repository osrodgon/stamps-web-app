"""The valuation screens of a collection (plan V7–V9).

The old card kept the series and the stamps in one place. These screens separate
them: `/valuation/series` shows the series table, `/valuation/stamps` the copies,
with the same band, condition breakdown and tab pair. One page instance serves
both routes so each tab keeps its own page and size.
"""

from __future__ import annotations

from typing import Callable, Optional
from urllib.parse import urlencode

import flet as ft

from components.buttons.icon_button import IconButton
from components.buttons.link_button import LinkButton
from components.collection.collection_summary_band import CollectionSummaryBand
from components.collection.load_more_footer import LoadMoreFooter
from components.collection.valuation_table import ValuationColumn, ValuationTable
from components.colors import (
    AMBER_BG,
    AMBER_INK,
    DARK_BLUE_GREY,
    GREY_700,
    MINT_INK,
    RED,
    ROW_BORDER,
    SKY_BLUE,
)
from components.constants import (
    CARD_BORDER_RADIUS,
    FONT_SIZE_DEFAULT,
    FONT_SIZE_SMALL_HEADING,
    FONT_SIZE_XS,
    SCROLL_EVENT_INTERVAL,
    TOUCH_TARGET,
)
from components.layout.app_header import AppHeader
from components.layout.header_crumbs import HeaderCrumbs
from components.table.column_def import fmt_currency, fmt_number
from components.table.table_pagination import TablePagination
from components.templates.standard_page import StandardPage
from components.text.label_text import LabelText
from core.collection_names import CollectionNames
from core.collection_state import CollectionListState
from core.names import LocalizedName
from core.routing import RouteResolver
from core.severity import Severity
from core.translations import _, get_language
from core.urls import URLs
from core.viewport import Viewport
from services.collection_service import CollectionService
from services.collection_valuation_service import CollectionValuationService
from settings import (
    USER_EMAIL,
    USER_FIRST_NAME,
    USER_JWT_TOKEN,
    USER_LAST_NAME,
)


class CollectionValuationPage(StandardPage):
    """One valuation screen: the series table or the individual copies.

    Args:
        page: the Flet page.
        collection_id: the collection to value.
        mode: ``series`` or ``stamps``.
        collection_service: injected for tests; built from the JWT otherwise.
        valuation_service: injected for tests; built from the JWT otherwise.
    """

    MODES: tuple[str, str] = ("series", "stamps")
    SERIES_PAGE_SIZE: int = 15
    STAMPS_PAGE_SIZE: int = 15
    PAGE_SIZES: tuple[int, ...] = (10, 15, 25, 50)
    INCREMENTAL_BATCH: int = 20
    SCROLL_THRESHOLD: float = 320.0

    def __init__(
        self,
        page: ft.Page,
        collection_id: int,
        mode: str = "series",
        collection_service: Optional[CollectionService] = None,
        valuation_service: Optional[CollectionValuationService] = None,
    ) -> None:
        super().__init__(page=page)
        self._collection_id = collection_id
        self._mode = mode if mode in self.MODES else "series"
        self._collection_service = collection_service
        self._valuation_service = valuation_service
        self._lang = get_language()
        self._list_state = CollectionListState.from_page(page)

        self._collection: Optional[dict] = None
        self._summary: Optional[dict] = None
        self._series: Optional[list] = None
        self._stamps: Optional[list] = None
        self._pages = {
            "series": 1,
            "stamps": 1,
        }
        self._sizes = {
            "series": self.SERIES_PAGE_SIZE,
            "stamps": self.STAMPS_PAGE_SIZE,
        }
        self._totals = {"series": 0, "stamps": 0}
        self._errors = {"series": False, "stamps": False}
        self._incremental: bool = not self.viewport.is_desktop
        self._has_more = {"series": False, "stamps": False}
        self._loading_more: bool = False
        self._loading_mode: Optional[str] = None
        self._generation: int = 0
        self._tables: dict[str, Optional[ValuationTable]] = {
            "series": None,
            "stamps": None,
        }

        self.header = self.set_app_header(AppHeader())
        self._menu: IconButton = IconButton(
            icon=ft.Icons.MENU,
            bgcolor=DARK_BLUE_GREY,
            on_click=self.menu_clicked,
            viewport=self.viewport,
        )
        self._crumbs = HeaderCrumbs(
            [
                (_("collections.title"), self._back_collection),
                (CollectionNames.get(collection_id) or "", None),
                (_("collections.valuation"), None),
            ]
        )
        self._crumbs.apply_viewport(self.viewport)
        self.header.apply_viewport(self.viewport)
        self.header.add_left(self._menu)
        self.header.center_area.alignment = ft.MainAxisAlignment.START
        self.header.add_center(self._crumbs)
        self.drawer = self.build_drawer()

        self._loading = ft.ProgressBar(color=SKY_BLUE, visible=False)
        self._error_box = ft.Column(visible=False, tight=True)
        self._back = LinkButton(
            "‹ " + _("collections.back_to_collection"),
            on_click=lambda event: self.main_page.run_task(
                self._back_collection
            ),
            size=FONT_SIZE_XS,
            underline=False,
        )
        self._band: ft.Container = ft.Container(visible=False)
        self._tabs: ft.Row = ft.Row(spacing=24)
        self._table_view: ft.ListView = ft.ListView(
            controls=[],
            expand=True,
            spacing=0,
            scroll=ft.ScrollMode.AUTO,
            padding=ft.Padding.only(right=self.viewport.scroll_gutter),
            on_scroll=self._on_scroll,
            scroll_interval=SCROLL_EVENT_INTERVAL,
        )
        self._load_more_footer: LoadMoreFooter = LoadMoreFooter(
            on_load_more=self._on_load_more_clicked,
            viewport=self.viewport,
        )
        self._card = ft.Container(
            expand=True,
            bgcolor=ft.Colors.WHITE,
            border=ft.Border.all(1, ROW_BORDER),
            border_radius=CARD_BORDER_RADIUS,
            shadow=ft.BoxShadow(
                blur_radius=4,
                color=ft.Colors.with_opacity(0.06, ft.Colors.BLACK),
                offset=ft.Offset(0, 1),
            ),
            padding=ft.Padding.all(12 if self.viewport.is_phone else 16),
        )
        self._content = ft.Column(
            controls=[
                self._loading,
                self._back,
                self._band,
                self._tabs,
                self._card,
                self._error_box,
            ],
            expand=True,
            spacing=16,
        )
        self.content_area = ft.Container(
            expand=True,
            content=self._content,
        )
        self.register_content_area(self.content_area)
        self.main.content = ft.Stack(
            controls=[
                self.content_area,
                self.loading_feedback,
                self.drawer.scrim,
                self.drawer,
            ],
            expand=True,
        )
        self.main_page.on_keyboard_event = self._on_key
        page.run_task(self.read_prefs)

    def on_viewport_changed(self, viewport: Viewport) -> None:
        """Reflow the shell, layout and loading mode for the new viewport.

        Args:
            viewport: the new classified viewport.
        """
        self.header.apply_viewport(viewport)
        self._crumbs.apply_viewport(viewport)
        self.drawer.apply_viewport(viewport)
        self._menu.apply_viewport(viewport)
        self._load_more_footer.apply_viewport(viewport)
        band = getattr(self._band, "content", None)
        apply_band = getattr(band, "apply_viewport", None)
        if callable(apply_band):
            apply_band(viewport)
        self._card.padding = ft.Padding.all(12 if viewport.is_phone else 16)
        incremental = not viewport.is_desktop
        if incremental != self._incremental:
            self._change_loading_mode(incremental)
        elif self._collection is not None:
            self._render()

    def _change_loading_mode(self, incremental: bool) -> None:
        """Switch between the desktop pager and incremental loading."""
        self._incremental = incremental
        self._generation += 1
        self._loading_more = False
        self._loading_mode = None
        self._series = None
        self._stamps = None
        self._pages = {"series": 1, "stamps": 1}
        self._totals = {"series": 0, "stamps": 0}
        self._has_more = {"series": False, "stamps": False}
        self._errors = {"series": False, "stamps": False}
        self._tables = {"series": None, "stamps": None}
        self._table_view.controls = []
        self._load_more_footer.hide()
        if self._collection is not None:
            self.main_page.run_task(self._load_mode, self._mode)

    # ------------------------------------------------------------------
    # Data
    # ------------------------------------------------------------------

    async def read_prefs(self) -> None:
        """Read the session, fill the drawer and load the screen."""
        prefs = ft.SharedPreferences()
        self.drawer.update_data(
            await prefs.get(USER_FIRST_NAME),
            await prefs.get(USER_LAST_NAME),
            await prefs.get(USER_EMAIL),
        )
        if self._collection_service is None or self._valuation_service is None:
            token = await prefs.get(USER_JWT_TOKEN)
            self._collection_service = self._collection_service or CollectionService(
                token or ""
            )
            self._valuation_service = (
                self._valuation_service
                or CollectionValuationService(token or "")
            )
        await self.load()

    async def load(self) -> None:
        """Load the collection, its summary and the visible table."""
        await self._load_collection()
        if self._collection is None:
            return
        if self._list_for(self._mode) is None:
            await self._load_mode(self._mode)
        else:
            self._render()

    def _list_for(self, mode: str) -> Optional[list]:
        return self._series if mode == "series" else self._stamps

    async def _load_collection(self) -> None:
        """The collection row, the summary and the shared band."""
        if self._collection_service is None:
            self._show_error()
            return
        response = await self._collection_service.get_collections()
        if response is None or response.status_code not in (200, 403):
            self._show_error()
            return
        if response.status_code == 403:
            await self._expire_session()
            return
        rows = response.json().get("data") or []
        collection = next(
            (row for row in rows if int(row.get("id", 0)) == self._collection_id),
            None,
        )
        if collection is None:
            await self.main_page.push_route(URLs.Frontend.collections)
            return
        self._collection = collection
        self._summary = await self._load_summary()
        self._lang = get_language()
        self._band.content = CollectionSummaryBand(
            collection,
            self._lang,
            valuation=self._summary,
            viewport=self.viewport,
        )
        self._band.visible = True
        self._crumbs.set_text(1, collection.get("name") or "")
        CollectionNames.remember(
            collection.get("id"), collection.get("name") or ""
        )
        self._render()

    async def _load_summary(self) -> Optional[dict]:
        if self._valuation_service is None:
            return None
        response = await self._valuation_service.summary(self._collection_id)
        if response is None or response.status_code not in (200, 403):
            return None
        if response.status_code == 403:
            await self._expire_session()
            return None
        return response.json().get("data") or None

    async def _load_mode(self, mode: str, append: bool = False) -> None:
        """Read the first batch/page of a list, or append the next batch."""
        if self._valuation_service is None:
            self._errors[mode] = True
            self._render()
            return
        if append and (
            not self._incremental
            or self._loading_more
            or not self._has_more.get(mode, False)
        ):
            return
        if append:
            self._loading_more = True
            self._loading_mode = mode
            self._update_footer()
            self.main_page.update()
            page = self._pages[mode] + 1
            size = self.INCREMENTAL_BATCH
            generation = self._generation
            has_content = True
        else:
            self._generation += 1
            generation = self._generation
            self._loading_more = False
            self._loading_mode = None
            self._has_more[mode] = False
            page = 1 if self._incremental else self._pages[mode]
            size = (
                self.INCREMENTAL_BATCH
                if self._incremental
                else self._sizes[mode]
            )
            #: The house loading rule: the bar only on a blank screen; once there
            #: is something to read, the table fades instead, so a page change
            #: does not push the card down and back (2026-12-14).
            has_content = bool(self._table_view.controls)
            self.show_loading(self._loading, self._table_view, True, has_content)
            self.main_page.update()

        if mode == "series":
            response = await self._valuation_service.series_page(
                self._collection_id, page=page, page_size=size
            )
        else:
            response = await self._valuation_service.stamps_page(
                self._collection_id, page=page, page_size=size
            )
        if generation != self._generation:
            return
        if append:
            self._loading_more = False
            self._loading_mode = None
        else:
            self.show_loading(
                self._loading, self._table_view, False, has_content
            )
        if response is None:
            if append:
                self._update_footer()
                self.main_page.update()
                return
            self._errors[mode] = True
            self._render()
            return
        if response.status_code == 403:
            await self._expire_session()
            return
        if response.status_code != 200:
            if append:
                self._update_footer()
                self.main_page.update()
                return
            self._errors[mode] = True
            self._render()
            return

        payload = response.json().get("data") or {}
        pagination = payload.get("pagination") or {}
        rows = payload.get(mode) or []
        returned_page = int(pagination.get("page") or page)
        total = int(pagination.get("total") or 0)
        if append:
            target = self._list_for(mode)
            if target is None:
                target = []
                if mode == "series":
                    self._series = target
                else:
                    self._stamps = target
            target.extend(rows)
            self._pages[mode] = returned_page
            self._totals[mode] = total or self._totals[mode] or len(target)
            self._has_more[mode] = (
                bool(rows) and len(target) < self._totals[mode]
            )
            table = self._tables.get(mode)
            if mode == self._mode and isinstance(table, ValuationTable) and rows:
                table.append_rows(self.__rows_for(mode, rows))
            if mode == self._mode:
                self._update_footer()
                self.main_page.update()
            return

        self._errors[mode] = False
        if mode == "series":
            self._series = list(rows)
        else:
            self._stamps = list(rows)
        self._pages[mode] = returned_page
        if self._incremental:
            self._totals[mode] = total
            self._has_more[mode] = bool(rows) and len(rows) < total
        else:
            self._sizes[mode] = int(pagination.get("page_size") or size)
            self._totals[mode] = total
            self._has_more[mode] = False
        if mode == self._mode:
            self._render()

    async def _load_more(self) -> None:
        """Fetch the next batch of the active list and append it."""
        await self._load_mode(self._mode, append=True)

    def _on_load_more_clicked(
        self, event: Optional[ft.ControlEvent] = None
    ) -> None:
        """The «Cargar más» fallback schedules the next batch."""
        self.main_page.run_task(self._load_more)

    def _on_scroll(self, event: ft.ScrollEvent) -> None:
        """Ask for the next batch when the table nears its end."""
        # Flet auto-updates after an event when the handler does not call
        # `update()`; a scroll event must not serialise the table every tick.
        ft.context.disable_auto_update()
        if not self._incremental or self._loading_more:
            return
        if not self._has_more.get(self._mode, False):
            return
        pixels = float(getattr(event, "pixels", 0) or 0)
        maximum = float(getattr(event, "max_scroll_extent", 0) or 0)
        if maximum <= 0:
            return
        if maximum - pixels <= self.SCROLL_THRESHOLD:
            self.main_page.run_task(self._load_more)

    def _update_footer(self) -> None:
        """Paint the shared incremental footer for the active tab."""
        if not self._incremental:
            self._load_more_footer.hide()
            return
        mode = self._mode
        rows = self._list_for(mode) or []
        self._load_more_footer.set_status_key(
            "collections.series_loaded"
            if mode == "series"
            else "collections.stamps_loaded"
        )
        self._load_more_footer.update_state(
            shown=len(rows),
            total=self._totals[mode],
            loading=self._loading_more and self._loading_mode == mode,
            has_more=self._has_more[mode],
            has_rows=bool(rows),
            lang=self._lang,
        )

    # ------------------------------------------------------------------
    # Paint
    # ------------------------------------------------------------------

    def _render(self) -> None:
        """Paint the tabs, the shared header and the active table."""
        self._tabs.controls = [
            self.__tab("series", _("collections.summary_series")),
            self.__tab("stamps", _("collections.summary_stamps")),
        ]
        rows = self._list_for(self._mode)
        table_control = self.__table(rows)
        if isinstance(table_control, ValuationTable):
            self._tables[self._mode] = table_control
            if self._incremental:
                self._table_view.padding = None
                self._table_view.controls = [
                    table_control,
                    self._load_more_footer,
                ]
                self._update_footer()
            else:
                self._load_more_footer.hide()
                self._table_view.padding = ft.Padding.only(
                    right=self.viewport.scroll_gutter
                )
                self._table_view.controls = [table_control]
            table_region: ft.Control = self.__table_scroller(table_control)
        else:
            self._tables[self._mode] = None
            self._load_more_footer.hide()
            self._table_view.padding = ft.Padding.only(
                right=self.viewport.scroll_gutter
            )
            self._table_view.controls = [table_control]
            table_region = self._table_view
        controls: list[ft.Control] = [
            self.__head(),
            self.__breakdown(),
            self.__split_line(),
            table_region,
        ]
        pager = self.__pager(self._mode, rows)
        if pager is not None:
            controls.append(pager)
        controls.append(self.__foot())
        self._card.content = ft.Column(
            controls=controls,
            spacing=6 if self.viewport.is_phone else 10,
            expand=True,
        )
        self.main_page.update()

    def __rows_for(self, mode: str, rows: list) -> list[list[ft.Control]]:
        """The controls of the table rows, for building or appending."""
        if mode == "series":
            return [self.__series_row(row) for row in rows]
        return [self.__stamp_row(row) for row in rows]

    def __table_scroller(self, table: ValuationTable) -> ft.Control:
        """Keep the header fixed and scroll header and rows sideways together.

        The header lives above the vertical ``_table_view`` inside the same
        fixed-width inner column, so vertical scroll moves only the rows while
        the horizontal scroller carries both. It is used on every viewport, not
        only on touch screens.
        """
        width = max(table.minimum_width(), self.__available_table_width())
        inner = ft.Column(
            controls=[table.header, self._table_view],
            spacing=0,
            expand=True,
        )
        return ft.ListView(
            controls=[ft.Container(width=width, content=inner)],
            horizontal=True,
            expand=True,
            spacing=0,
            padding=0,
            scroll=ft.ScrollMode.AUTO,
        )

    def __available_table_width(self) -> int:
        """The card's inner width, for sizing the horizontally scrolling table."""
        card_padding = 12 if self.viewport.is_phone else 16
        width = (
            self.viewport.width
            - 2 * self.content_padding
            - 2 * card_padding
            - self.viewport.scroll_gutter
        )
        return max(1, int(width))

    def __tab(self, mode: str, label: str) -> ft.Control:
        """One tab, with the count of its own list."""
        active = mode == self._mode
        summary = self._summary or {}
        count = (
            int(summary.get("series") or 0)
            if mode == "series"
            else int(summary.get("physical_copies") or 0)
        )
        badge = ft.Container(
            content=ft.Text(
                fmt_number(count, self._lang, zero="0"),
                size=FONT_SIZE_XS,
                color=SKY_BLUE if active else GREY_700,
                weight=ft.FontWeight.BOLD,
            ),
            bgcolor=ft.Colors.BLUE_50 if active else ft.Colors.GREY_100,
            border_radius=999,
            padding=ft.Padding.symmetric(horizontal=7, vertical=1),
        )
        compact = not self.viewport.is_desktop
        return ft.Container(
            content=ft.Row(
                controls=[
                    ft.Text(
                        label,
                        size=FONT_SIZE_DEFAULT,
                        color=DARK_BLUE_GREY if active else GREY_700,
                        weight=(
                            ft.FontWeight.BOLD if active else ft.FontWeight.NORMAL
                        ),
                    ),
                    badge,
                ],
                spacing=7,
            ),
            height=TOUCH_TARGET if compact else None,
            alignment=ft.Alignment.BOTTOM_LEFT if compact else None,
            padding=ft.Padding.only(bottom=8),
            border=ft.Border.only(
                bottom=ft.BorderSide(2, SKY_BLUE if active else ft.Colors.TRANSPARENT)
            ),
            ink=True,
            on_click=lambda event: self._go_mode(mode),
        )

    def __head(self) -> ft.Control:
        """The shared title, hint and unvalued pill above the breakdown."""
        unvalued = int((self._summary or {}).get("unvalued") or 0)
        label = LabelText(_("collections.valuation"), bold=True)
        hint = ft.Text(
            _("collections.valuation_hint"),
            size=FONT_SIZE_XS,
            color=GREY_700,
        )
        pill: list[ft.Control] = []
        if unvalued:
            pill.append(
                ft.Container(
                    content=ft.Text(
                        _("collections.valuation_unvalued", count=unvalued),
                        size=FONT_SIZE_XS,
                        color=AMBER_INK,
                    ),
                    bgcolor=AMBER_BG,
                    padding=ft.Padding.symmetric(horizontal=8, vertical=2),
                    border_radius=999,
                )
            )
        if self.viewport.is_phone:
            return ft.Column(
                controls=[
                    ft.Row(
                        controls=[label, *pill],
                        spacing=8,
                        run_spacing=4,
                        wrap=True,
                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    ),
                    hint,
                ],
                spacing=4,
                tight=True,
                horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
            )
        return ft.Row(
            controls=[label, hint, *pill],
            spacing=10,
            run_spacing=4,
            wrap=not self.viewport.is_desktop,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
        )

    def __breakdown(self) -> ft.ResponsiveRow:
        """The condition columns, shared by both screens."""
        by_condition = (self._summary or {}).get("by_condition") or {}
        new = by_condition.get("new") or {}
        used = by_condition.get("used") or {}
        unvalued = int((self._summary or {}).get("unvalued") or 0)
        without_condition = int(
            (self._summary or {}).get("without_condition") or 0
        )
        without_price = int((self._summary or {}).get("without_price") or 0)
        note = (
            " · ".join(
                part
                for part in (
                    _(
                        "collections.valuation_without_condition",
                        count=without_condition,
                    )
                    if without_condition
                    else "",
                    _(
                        "collections.valuation_without_price",
                        count=without_price,
                    )
                    if without_price
                    else "",
                )
                if part
            )
            if unvalued
            else _("collections.valuation_all_valued")
        )
        return ft.ResponsiveRow(
            controls=[
                self.__mini(
                    _("collections.valuation_new"),
                    self.__money(new.get("value")),
                    self.__copies(new.get("copies")),
                    col={"xs": 4, "md": 4},
                ),
                self.__mini(
                    _("collections.valuation_used"),
                    self.__money(used.get("value")),
                    self.__copies(used.get("copies")),
                    col={"xs": 4, "md": 4},
                ),
                self.__mini(
                    _("collections.valuation_unvalued_label"),
                    "—",
                    note,
                    amber=True,
                    col={"xs": 4, "md": 4},
                ),
            ],
            spacing={"xs": 12, "sm": 12, "md": 24},
            run_spacing=10,
            vertical_alignment=ft.CrossAxisAlignment.START,
        )

    def __mini(
        self,
        label: str,
        value: str,
        note: str,
        amber: bool = False,
        col: Optional[dict] = None,
    ) -> ft.Column:
        cell = ft.Column(
            controls=[
                LabelText(label),
                ft.Text(
                    value,
                    size=FONT_SIZE_SMALL_HEADING,
                    weight=ft.FontWeight.BOLD,
                    color=DARK_BLUE_GREY,
                ),
                ft.Text(
                    note,
                    size=FONT_SIZE_XS,
                    color=AMBER_INK if amber else GREY_700,
                ),
            ],
            spacing=2,
            tight=True,
        )
        if col is not None:
            cell.col = col
        return cell

    def __split_line(self) -> ft.Control:
        valuation = self._summary or {}
        figures: list[ft.Control] = [
            self.__figure(
                "collections.valuation_series_count",
                valuation.get("series"),
            ),
            self.__figure(
                "collections.valuation_complete_copies",
                valuation.get("complete_copies"),
            ),
            self.__figure(
                "collections.valuation_copies",
                valuation.get("physical_copies"),
            ),
            self.__figure(
                "collections.valuation_loose_copies",
                valuation.get("loose_copies"),
            ),
        ]
        hint = ft.Text(
            _("collections.valuation_series_hint")
            if self._mode == "series"
            else _("collections.valuation_stamps_hint_short"),
            size=FONT_SIZE_XS,
            color=GREY_700,
            margin=ft.Margin.only(right=self.viewport.scroll_gutter),
        )
        if self.viewport.is_phone:
            return ft.Column(
                controls=[
                    ft.Row(
                        controls=figures,
                        spacing=14,
                        run_spacing=4,
                        wrap=True,
                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    ),
                    hint,
                ],
                spacing=4,
                tight=True,
                horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
            )
        return ft.Row(
            controls=[*figures, ft.Container(expand=True), hint],
            spacing=14,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
        )

    def __figure(self, key: str, value: object) -> ft.Text:
        return ft.Text(
            _(key, count=fmt_number(value, self._lang, zero="0")),
            size=FONT_SIZE_XS,
            color=GREY_700,
        )

    def __table(self, rows: Optional[list]) -> ft.Control:
        if self._errors[self._mode]:
            return self.__note(_("collections.valuation_error"))
        if rows is None:
            return self.__note(_("common.loading"))
        if not rows:
            return self.__note(
                _("collections.valuation_empty_series")
                if self._mode == "series"
                else _("collections.valuation_empty_stamps")
            )
        return (
            self.__series_table(rows)
            if self._mode == "series"
            else self.__stamps_table(rows)
        )

    def __series_table(self, rows: list) -> ValuationTable:
        columns = [
            ValuationColumn(
                _("collections.summary_series"), min_width=170
            ),
            ValuationColumn(
                _("collections.valuation_column_copies"),
                width=70,
                align=ft.TextAlign.RIGHT,
            ),
            ValuationColumn(
                _("collections.summary_stamps"),
                width=70,
                align=ft.TextAlign.RIGHT,
            ),
            ValuationColumn(
                _("collections.valuation_loose"),
                width=70,
                align=ft.TextAlign.RIGHT,
            ),
            ValuationColumn(
                _("collections.valuation_value"),
                width=95,
                align=ft.TextAlign.RIGHT,
            ),
            ValuationColumn(
                _("collections.paid"),
                width=95,
                align=ft.TextAlign.RIGHT,
            ),
            ValuationColumn(
                _("collections.valuation_difference"),
                width=100,
                align=ft.TextAlign.RIGHT,
            ),
        ]
        return ValuationTable(
            columns,
            self.__rows_for("series", rows),
            with_header=False,
        )

    def __series_row(self, row: dict) -> list[ft.Control]:
        return [
            self.__name(
                row.get("name") or "",
                bold=True,
                on_click=lambda event, issue_id=row.get("id"): self._open_issue(
                    issue_id
                ),
            ),
            self.__number(row.get("complete_copies")),
            self.__number(row.get("physical_copies")),
            self.__number(row.get("loose_copies")),
            self.__money_text(row.get("value")),
            self.__money_text(row.get("paid")),
            self.__difference_text(row.get("difference")),
        ]

    def __stamps_table(self, rows: list) -> ValuationTable:
        columns = [
            ValuationColumn(
                _("collections.valuation_column_stamp"), flex=2, min_width=150
            ),
            ValuationColumn(
                _("collections.summary_series"), flex=3, min_width=150
            ),
            ValuationColumn(
                _("collections.valuation_column_condition"), width=95
            ),
            ValuationColumn(
                _("collections.valuation_column_quantity"),
                width=75,
                align=ft.TextAlign.RIGHT,
            ),
            ValuationColumn(
                _("collections.valuation_value"),
                width=95,
                align=ft.TextAlign.RIGHT,
            ),
        ]
        return ValuationTable(
            columns,
            self.__rows_for("stamps", rows),
            with_header=False,
        )

    def __stamp_row(self, row: dict) -> list[ft.Control]:
        condition = row.get("condition_type") or {}
        label = LocalizedName.of(condition, self._lang) if condition else ""
        return [
            self.__name(
                row.get("name") or "",
                bold=True,
                on_click=lambda event, issue_id=row.get("issue"): self._open_issue(
                    issue_id
                ),
            ),
            self.__name(
                row.get("issue_name") or "",
                color=GREY_700,
                on_click=lambda event, issue_id=row.get("issue"): self._open_issue(
                    issue_id
                ),
            ),
            ft.Text(
                label or "—",
                size=FONT_SIZE_DEFAULT,
                color=AMBER_INK if not label else DARK_BLUE_GREY,
            ),
            self.__number(row.get("quantity")),
            self.__money_text(row.get("value")),
        ]

    def __name(
        self,
        text: str,
        bold: bool = False,
        color: str = DARK_BLUE_GREY,
        on_click: Optional[Callable] = None,
    ) -> ft.Control:
        label = ft.Text(
            text,
            size=FONT_SIZE_DEFAULT,
            weight=ft.FontWeight.BOLD if bold else ft.FontWeight.NORMAL,
            color=color,
            overflow=ft.TextOverflow.ELLIPSIS,
            max_lines=1,
        )
        if on_click is None:
            return label
        return ft.Container(
            content=label,
            on_click=on_click,
            ink=True,
            tooltip=text,
            expand=True,
        )

    def __number(self, value: object) -> ft.Text:
        return ft.Text(
            fmt_number(value, self._lang, zero="0"),
            size=FONT_SIZE_DEFAULT,
            color=DARK_BLUE_GREY,
            text_align=ft.TextAlign.RIGHT,
        )

    def __money_text(self, value: Optional[object]) -> ft.Text:
        return ft.Text(
            self.__money(value),
            size=FONT_SIZE_DEFAULT,
            color=DARK_BLUE_GREY if value is not None else GREY_700,
            text_align=ft.TextAlign.RIGHT,
        )

    def __difference_text(self, value: Optional[object]) -> ft.Text:
        return ft.Text(
            self.__signed(value),
            size=FONT_SIZE_DEFAULT,
            color=self.__difference_color(value),
            text_align=ft.TextAlign.RIGHT,
        )

    def __pager(self, mode: str, rows: Optional[list]) -> Optional[TablePagination]:
        total = self._totals[mode]
        if self._incremental or not rows or total <= 0:
            return None
        return TablePagination(
            page=self._pages[mode],
            page_size=self._sizes[mode],
            total=total,
            on_page_change=(
                self._on_series_page
                if mode == "series"
                else self._on_stamps_page
            ),
            on_page_size_change=(
                self._on_series_size
                if mode == "series"
                else self._on_stamps_size
            ),
            page_size_options=list(self.PAGE_SIZES),
            label=_(
                "collections.valuation_page_series"
                if mode == "series"
                else "collections.valuation_page_stamps"
            ),
        )

    def __foot(self) -> ft.Container:
        valuation = self._summary or {}
        if self._mode == "series":
            left = _("collections.valuation_footnote")
            right = _(
                "collections.valuation_coverage",
                valued=fmt_number(valuation.get("valued"), self._lang, zero="0"),
                total=fmt_number(
                    valuation.get("physical_copies"), self._lang, zero="0"
                ),
            )
        else:
            left = _("collections.valuation_unpriced_footnote")
            right = _(
                "collections.valuation_totals",
                value=self.__money(valuation.get("value")),
                paid=self.__money(valuation.get("paid")),
                difference=self.__signed(valuation.get("difference")),
            )
        left_text = ft.Text(left, size=FONT_SIZE_XS, color=GREY_700)
        right_text = ft.Text(right, size=FONT_SIZE_XS, color=GREY_700)
        if self.viewport.is_phone:
            content: ft.Control = ft.Column(
                controls=[left_text, right_text],
                spacing=4,
                tight=True,
                horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
            )
        else:
            content = ft.Row(
                controls=[
                    left_text,
                    ft.Container(expand=True),
                    right_text,
                ],
                spacing=10,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
            )
        return ft.Container(
            content=content,
            border=ft.Border.only(
                top=ft.BorderSide(
                    1, ft.Colors.with_opacity(0.45, ROW_BORDER)
                )
            ),
            padding=ft.Padding.only(top=8),
        )

    @staticmethod
    def __note(text: str) -> ft.Text:
        return ft.Text(text, size=FONT_SIZE_XS, color=GREY_700)

    def __money(self, value: Optional[object]) -> str:
        return "—" if value is None else fmt_currency(value, self._lang)

    def __signed(self, value: Optional[object]) -> str:
        if value is None:
            return "—"
        amount = float(value)
        if amount == 0:
            return "—"
        formatted = fmt_currency(abs(amount), self._lang)
        return f"+{formatted}" if amount > 0 else f"−{formatted}"

    def __difference_color(self, value: Optional[object]) -> str:
        if value is None:
            return GREY_700
        amount = float(value)
        if amount > 0:
            return MINT_INK
        if amount < 0:
            return RED
        return DARK_BLUE_GREY

    def __copies(self, copies: object) -> str:
        count = int(copies or 0)
        if not count:
            return " "
        return _(
            "collections.valuation_copies",
            count=fmt_number(count, self._lang, zero="0"),
        )

    # ------------------------------------------------------------------
    # Navigation
    # ------------------------------------------------------------------

    def _issue_route(self, issue_id: int) -> str:
        """The series detail, with the valuation screen as its way back."""
        back = self._list_state.valuation_route(self._collection_id, self._mode)
        return (
            f"{URLs.Frontend.collections}/{self._collection_id}"
            f"/issues/{issue_id}?"
            f"{urlencode({'back': CollectionListState.encode_route(back)})}"
        )

    def _open_issue(self, issue_id: object) -> None:
        """Open the series whose name was clicked."""
        try:
            pk = int(issue_id)
        except (TypeError, ValueError):
            return
        self.main_page.run_task(
            self.main_page.push_route, self._issue_route(pk)
        )

    def _go_mode(self, mode: str) -> None:
        if mode == self._mode:
            return
        self.main_page.run_task(
            self.main_page.push_route,
            self._list_state.valuation_route(self._collection_id, mode),
        )

    def takes_route(self, route: str) -> bool:
        """Whether this page can show the valuation route in place."""
        ids = RouteResolver.valuation_ids(route)
        if ids is not None and ids[0] == self._collection_id:
            return True
        return RouteResolver.valuation_root_id(route) == self._collection_id

    async def open_route(self, route: str) -> None:
        """Switch between the two valuation screens without rebuilding."""
        ids = RouteResolver.valuation_ids(route)
        mode = ids[1] if ids is not None else "series"
        if mode != self._mode:
            self._generation += 1
            self._loading_more = False
            self._loading_mode = None
        self._mode = mode
        self.route = route
        if self._list_for(mode) is None:
            await self._load_mode(mode)
        else:
            self._render()

    async def _back_collection(self, event=None) -> None:
        await self.main_page.push_route(
            self._list_state.collection_route(self._collection_id)
        )

    def _on_key(self, event: ft.KeyboardEvent) -> None:
        if event.key != "Escape":
            return
        if self._mode == "stamps":
            self._go_mode("series")
        else:
            self.main_page.run_task(self._back_collection)

    async def _on_series_page(self, page: int) -> None:
        self._pages["series"] = page
        await self._load_mode("series")

    async def _on_series_size(self, size: int) -> None:
        if size:
            self._sizes["series"] = size
        self._pages["series"] = 1
        await self._load_mode("series")

    async def _on_stamps_page(self, page: int) -> None:
        self._pages["stamps"] = page
        await self._load_mode("stamps")

    async def _on_stamps_size(self, size: int) -> None:
        if size:
            self._sizes["stamps"] = size
        self._pages["stamps"] = 1
        await self._load_mode("stamps")

    def _show_error(self) -> None:
        self._error_box.visible = True
        self._error_box.controls = [
            ft.Text(_("collections.load_failed"), size=FONT_SIZE_DEFAULT),
        ]
        self.main_page.update()

    async def _expire_session(self) -> None:
        await self.show_notification(
            _("collections.session_expired"), Severity.WARNING
        )
        await self.main_page.push_route(URLs.Frontend.login)

    async def menu_clicked(self, event: ft.ControlEvent) -> None:
        """Open or close the drawer, with its scrim on narrow screens."""
        self.drawer.toggle()
        self.main_page.update()
