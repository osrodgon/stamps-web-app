"""The series of one collection, paginated and filtered (plan step B3).

The second screen: from a collection card to its series. It mirrors the admin's
issues table — a name filter, a year range, a sort selector and the shared
paginator — but the rows carry the collection's figures: how many stamps of the series
the user owns, what they paid and what the catalogue says it is worth.

The header band takes its completeness from the overview row (`GET /collections/`) and
its money from the valuation summary (`GET /collections/<pk>/valuation/`), which is
the only place that knows the condition and the quantity of each copy.
"""

from __future__ import annotations

import asyncio
from typing import Optional

import flet as ft

from components.buttons.icon_button import IconButton
from components.buttons.primary_button import PrimaryButton
from components.collection.collection_summary_band import CollectionSummaryBand
from components.collection.collection_valuation_bar import CollectionValuationBar
from components.collection.collection_valuation_card import CollectionValuationCard
from components.collection.completion_chips import CompletionChips
from components.collection.issue_progress_card import IssueProgressCard
from components.colors import DARK_BLUE_GREY, GREY_700, ROW_BORDER, SKY_BLUE
from components.constants import (
    CARD_BORDER_RADIUS,
    DEBOUNCE_DELAY,
    FONT_FAMILY_SMALL_CAPS,
    FONT_SIZE_DEFAULT,
    HEADER_HEIGHT,
    PAGE_PADDING,
    PAGE_SCROLL_GUTTER,
)
from components.form.dialogs.add_stamps_dialog import AddStampsDialog
from components.form.dropdown import Dropdown
from components.form.text_field import TextField
from components.layout.app_drawer import AppDrawer
from components.collection.remove_series_dialog import RemoveSeriesDialog
from components.layout.app_header import AppHeader
from components.layout.header_crumbs import HeaderCrumbs
from core.collection_names import CollectionNames
from core.dialogs import Dialogs
from components.table.table_pagination import TablePagination
from components.templates.standard_page import StandardPage
from core.severity import Severity
from core.translations import _, get_language
from core.urls import URLs
from services.catalogue_service import CatalogueService
from services.collection_item_service import CollectionItemService
from services.collection_service import CollectionService
from services.collection_valuation_service import CollectionValuationService
from settings import (
    USER_EMAIL,
    USER_FIRST_NAME,
    USER_JWT_TOKEN,
    USER_LAST_NAME,
)


class CollectionSeriesPage(StandardPage):
    """The series of one collection.

    Args:
        page: the Flet page.
        collection_id: the collection to show.
        collection_service: injected for tests; built from the stored JWT otherwise.
        item_service: injected for tests; built from the stored JWT otherwise.
        catalogue_service: injected for tests; built from the stored JWT otherwise.
    """

    PAGE_SIZE: int = 15
    DEFAULT_SORT: str = "date_asc"
    #: The keyboard's page keys, as in DataDesk's lists.
    PAGE_KEYS: dict = {"[": -1, "]": 1}
    #: The sort selector's values and what each means for the API.
    SORT_OPTIONS: dict = {
        "date_asc": ("date", "asc"),
        "date_desc": ("date", "desc"),
        "name": ("name", "asc"),
    }

    def __init__(
        self,
        page: ft.Page,
        collection_id: int,
        collection_service: Optional[CollectionService] = None,
        item_service: Optional[CollectionItemService] = None,
        catalogue_service: Optional[CatalogueService] = None,
        valuation_service: Optional[CollectionValuationService] = None,
    ) -> None:
        super().__init__(page=page, header_height=HEADER_HEIGHT)

        self._collection_id: int = collection_id
        self._collection_service: Optional[CollectionService] = collection_service
        self._item_service: Optional[CollectionItemService] = item_service
        self._catalogue_service: Optional[CatalogueService] = catalogue_service
        self._valuation_service: Optional[CollectionValuationService] = (
            valuation_service
        )
        self._collection: Optional[dict] = None
        self._valuation_summary: Optional[dict] = None
        self._valuation_open: bool = False
        self._valuation_bar: ft.Container = ft.Container(visible=False)
        self._valuation_series: Optional[list] = None
        self._valuation_series_page: int = 1
        self._valuation_series_size: int = 10
        self._valuation_series_total: int = 0
        self._valuation_stamps: Optional[list] = None
        self._valuation_stamps_page: int = 1
        self._valuation_stamps_size: int = 25
        self._valuation_stamps_total: int = 0
        self._valuation_lists_error: bool = False
        self._valuation_loading: bool = False
        self._lang: str = get_language()

        self._page_number: int = 1
        self._page_size: int = self.PAGE_SIZE
        self._total: int = 0
        self._sort_key: str = self.DEFAULT_SORT
        self._name_filter: str = ""
        self._year_filter: str = ""
        self._completion: str = "all"
        self._name_task: Optional[asyncio.Task] = None
        self._year_task: Optional[asyncio.Task] = None

        self.header = self.set_app_header(AppHeader())
        menu = IconButton(
            icon=ft.Icons.MENU,
            bgcolor=DARK_BLUE_GREY,
            on_click=self.menu_clicked,
        )
        #: The path lives in the header (plan D1), so the page saves a row.
        self._crumbs: HeaderCrumbs = HeaderCrumbs(
            [
                (_("collections.title"), self._back),
                (CollectionNames.get(collection_id) or "", None),
            ]
        )
        self.header.add_left(menu)
        # The path takes the middle, which is the space that stretches, so the
        # long names truncate instead of growing the bar.
        self.header.center_area.alignment = ft.MainAxisAlignment.START
        self.header.add_center(self._crumbs)
        #: The primary action lives in the header, as the overview's new collection.
        self.header.add_right(
            IconButton(
                icon=ft.Icons.ADD,
                bgcolor=DARK_BLUE_GREY,
                on_click=self._open_add_dialog,
                tooltip=_("collections.add_stamps_action"),
            )
        )

        self.drawer = AppDrawer(on_logout=self.request_logout)

        self._name_field: TextField = TextField(
            label=_("collections.filter_series"),
            hint_text=_("collections.filter_name"),
            on_change=self._on_name_change,
            on_focus=self._has_focus,
            on_blur=self._lost_focus,
            expand=True,
            label_style=ft.TextStyle(color=ft.Colors.GREY_500, font_family=FONT_FAMILY_SMALL_CAPS),
        )
        #: The two year boxes of the mockup. Typed, not dragged: a series may be
        #: catalogued under a year that no other series uses, so nothing limits it.
        self._from_year: TextField = self._year_field(
            "collections.filter_from_year"
        )
        self._to_year: TextField = self._year_field("collections.filter_to_year")
        self._sort: ft.Dropdown = self._build_sort()
        self._chips: CompletionChips = CompletionChips(
            on_change=self._on_completion_change, lang=self._lang
        )
        self._filters: ft.Row = self._build_filters()

        #: `[` and `]` walk the pages, as DataDesk walks its lists. A field with
        #: the cursor keeps its brackets, so the handler is off while one is focused.
        self._field_focused: bool = False
        self.main_page.on_keyboard_event = self._on_key

        self._loading: ft.ProgressBar = ft.ProgressBar(color=SKY_BLUE, visible=False)
        self._empty_text: ft.Text = ft.Text(
            _("collections.empty_series"), size=FONT_SIZE_DEFAULT, color=GREY_700
        )
        self._empty_text.visible = False
        self._empty_action: PrimaryButton = PrimaryButton(
            text=_("collections.add_first_stamp"),
            on_click=self._open_add_dialog,
            expand=False,
        )
        self._empty_box: ft.Column = ft.Column(
            controls=[self._empty_text, self._empty_action],
            spacing=8,
            tight=True,
            visible=False,
        )
        self._error_text: ft.Text = ft.Text(
            _("collections.load_failed"), size=FONT_SIZE_DEFAULT, color=GREY_700
        )
        self._error_box: ft.Column = ft.Column(
            controls=[
                self._error_text,
                PrimaryButton(
                    text=_("collections.retry"),
                    icon=ft.Icons.REFRESH,
                    on_click=self._retry,
                    expand=False,
                ),
            ],
            spacing=8,
            tight=True,
            visible=False,
        )

        #: One card per series, as the mockup draws them, with a gap between.
        self._rows_column: ft.Column = ft.Column(
            controls=[], spacing=10, tight=True
        )
        self._rows_box: ft.Container = ft.Container(
            visible=False, content=self._rows_column
        )
        self._pagination: TablePagination = TablePagination(
            page=1,
            page_size=self._page_size,
            total=0,
            on_page_change=self._on_page_change,
            on_page_size_change=self._on_page_size_change,
            page_size_options=[15, 30, 50],
            label=_("pagination.series_per_page"),
        )
        self._pagination.visible = False
        self._pagination.bgcolor = ft.Colors.WHITE
        self._pagination.border = ft.Border.all(1, ROW_BORDER)
        self._pagination.border_radius = CARD_BORDER_RADIUS
        self._pagination.padding = ft.Padding.symmetric(horizontal=16, vertical=10)

        #: The rows are the only thing that scrolls: the head and the filters stay
        #: above and the paginator is a sibling at the bottom, always in view. The
        #: gutter lives on this list so the floating scrollbar sits beside the rows.
        self._rows_list: ft.ListView = ft.ListView(
            padding=ft.Padding.only(right=PAGE_SCROLL_GUTTER),
            controls=[
                self._loading,
                self._error_box,
                self._empty_box,
                self._rows_box,
            ],
            expand=True,
            scroll=ft.ScrollMode.ADAPTIVE,
            spacing=10,
            animate_opacity=180,
        )
        self._pagination.margin = 0
        #: The band is filled once the overview row arrives, so the first paint
        #: does not show a 0% ring.
        self._summary_band: ft.Container = ft.Container(visible=False)
        #: The valuation takes the series list's place while it is open; the bar
        #: is the one-line state that opens it.
        self._valuation_list: ft.ListView = ft.ListView(
            controls=[],
            expand=True,
            visible=False,
            spacing=10,
        )
        self._valuation_card: Optional[CollectionValuationCard] = None
        self._column: ft.Column = ft.Column(
            controls=[
                self._summary_band,
                self._valuation_bar,
                self._valuation_list,
                self._rows_list,
                self._pagination,
            ],
            expand=True,
            spacing=16,
        )
        self.content_area = ft.Container(
            expand=True,
            padding=PAGE_PADDING,
            content=self._column,
        )

        self.main.content = ft.Stack(
            controls=[self.content_area, self.drawer],
            expand=True,
        )

        page.run_task(self.read_prefs)

    # ------------------------------------------------------------------
    # Layout
    # ------------------------------------------------------------------

    def _build_filters(self) -> ft.Row:
        """The filter row, hosted by the summary band (plan L3b).

        The controls are the house text field and dropdown, so this screen does not
        invent a second way of drawing a filter. No `wrap`: Flet wraps an `expand`
        child in an `Expanded`, which is invalid inside a Wrap and leaves Flutter
        painting its error placeholder over the content.
        """
        return ft.Row(
            controls=[
                self._name_field,
                self._from_year,
                self._to_year,
                self._sort,
                self._chips,
            ],
            spacing=12,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
        )

    def _year_field(self, label_key: str) -> TextField:
        """One year box: a number, as wide as four digits and its label."""
        return TextField(
            label=_(label_key),
            on_change=self._on_year_change,
            on_focus=self._has_focus,
            on_blur=self._lost_focus,
            expand=False,
            width=140,
            keyboard_type=ft.KeyboardType.NUMBER,
            label_style=ft.TextStyle(color=ft.Colors.GREY_500, font_family=FONT_FAMILY_SMALL_CAPS),
        )

    def _build_sort(self) -> Dropdown:
        """The sort selector: date up, date down or name.

        The house dropdown, not `ft.Dropdown`: it wears the same underline and
        the same label as the name and year fields beside it, so the card does not
        put three controls of two shapes on one line.
        """
        return Dropdown(
            label=_("collections.filter_sort"),
            options=[
                ft.dropdown.Option(
                    key="date_asc", text=_("collections.sort_date_asc")
                ),
                ft.dropdown.Option(
                    key="date_desc", text=_("collections.sort_date_desc")
                ),
                ft.dropdown.Option(key="name", text=_("collections.sort_name")),
            ],
            value=self.DEFAULT_SORT,
            width=170,
            expand=False,
            on_change=self._on_sort_change,
            label_style=ft.TextStyle(color=ft.Colors.GREY_500, font_family=FONT_FAMILY_SMALL_CAPS),
        )

    # ------------------------------------------------------------------
    # Data
    # ------------------------------------------------------------------

    async def read_prefs(self) -> None:
        """Read the session, fill the drawer and load the screen."""
        prefs = ft.SharedPreferences()

        first_name = await prefs.get(USER_FIRST_NAME)
        last_name = await prefs.get(USER_LAST_NAME)
        email = await prefs.get(USER_EMAIL)
        self.drawer.update_data(first_name, last_name, email)

        if self._collection_service is None or self._item_service is None:
            token = await prefs.get(USER_JWT_TOKEN)
            self._collection_service = CollectionService(token or "")
            self._item_service = CollectionItemService(token or "")
        if self._catalogue_service is None:
            token = await prefs.get(USER_JWT_TOKEN)
            self._catalogue_service = CatalogueService(token or "")
        if self._valuation_service is None:
            token = await prefs.get(USER_JWT_TOKEN)
            self._valuation_service = CollectionValuationService(token or "")

        await self.load()

    async def load(self) -> None:
        """Load the collection and its series."""
        await self._load_collection()
        if self._collection is None:
            return
        await self.load_series()

    async def _load_collection(self) -> None:
        """The collection's name and counters, from the overview list."""
        self._error_box.visible = False
        self._set_loading(True)
        self.main_page.update()

        if self._collection_service is None:
            self._set_loading(False)
            self._show_error()
            return

        response = await self._collection_service.get_collections()
        self._set_loading(False)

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
            await self.show_notification(
                _("collections.load_failed"), Severity.ERROR
            )
            await self.main_page.push_route(URLs.Frontend.collections)
            return

        self._collection = collection
        self._reset_valuation_lists()
        self._valuation_summary = await self._load_valuation()
        self._summary_band = CollectionSummaryBand(
            collection,
            self._lang,
            valuation=self._valuation_summary,
            filters=self._filters,
        )
        self._summary_band.show_filters(not self._valuation_open)
        self._column.controls[0] = self._summary_band
        self._build_valuation()
        self._chips.update_counts(collection)
        self._chips.set_selected(self._completion)
        CollectionNames.remember(collection.get("id"), collection.get("name") or "")
        self._crumbs.set_text(1, collection.get("name") or "")
        self.main_page.update()

    async def _load_valuation(self) -> Optional[dict]:
        """The valuation summary, or None when it cannot be read."""
        if self._valuation_service is None:
            return None
        response = await self._valuation_service.summary(self._collection_id)
        if response is None or response.status_code not in (200, 403):
            return None
        if response.status_code == 403:
            await self._expire_session()
            return None
        return response.json().get("data") or None

    def _reset_valuation_lists(self) -> None:
        """Forget the two lists: the next open asks for their first page again."""
        self._valuation_series = None
        self._valuation_stamps = None
        self._valuation_lists_error = False
        self._valuation_series_page = 1
        self._valuation_stamps_page = 1
        self._valuation_series_total = 0
        self._valuation_stamps_total = 0

    def _build_valuation(self) -> None:
        """Paint the collapsed bar and, if it is open, the card again."""
        summary = self._valuation_summary
        self._valuation_bar = CollectionValuationBar(
            summary or {},
            self._lang,
            on_open=self._open_valuation,
        )
        self._column.controls[1] = self._valuation_bar
        if self._valuation_open and summary:
            self._render_valuation_card()

    def _render_valuation_card(self) -> None:
        """Rebuild the card from the summary and the two lists as they stand."""
        summary = self._valuation_summary
        if not summary:
            return
        self._valuation_card = CollectionValuationCard(
            summary,
            self._lang,
            on_close=self._close_valuation,
            series=self._valuation_series,
            series_pagination={
                "page": self._valuation_series_page,
                "page_size": self._valuation_series_size,
                "total": self._valuation_series_total,
            },
            stamps=self._valuation_stamps,
            stamps_pagination={
                "page": self._valuation_stamps_page,
                "page_size": self._valuation_stamps_size,
                "total": self._valuation_stamps_total,
            },
            on_series_page=self._on_valuation_series_page,
            on_series_page_size=self._on_valuation_series_size,
            on_stamps_page=self._on_valuation_stamps_page,
            on_stamps_page_size=self._on_valuation_stamps_size,
            lists_error=self._valuation_lists_error,
        )
        self._valuation_list.controls = [self._valuation_card]

    def _open_valuation(self) -> None:
        """Give the valuation the screen: hide the series, its filters and pager."""
        summary = self._valuation_summary
        if not summary or not int(summary.get("physical_copies") or 0):
            return
        self._valuation_open = True
        if self._valuation_series is None or self._valuation_stamps is None:
            self._valuation_list.controls = [self._valuation_wait()]
        else:
            self._render_valuation_card()
        self._valuation_list.visible = True
        self._valuation_bar.visible = False
        self._summary_band.show_filters(False)
        self._rows_list.visible = False
        self._pagination.visible = False
        self.main_page.update()
        if (
            self._valuation_series is None or self._valuation_stamps is None
        ) and not self._valuation_loading:
            self.main_page.run_task(self._load_valuation_lists)

    @staticmethod
    def _valuation_wait() -> ft.Container:
        """What the card shows while its two lists are on their way."""
        return ft.Container(
            content=ft.Row(
                controls=[
                    ft.ProgressRing(width=16, height=16, stroke_width=2),
                    ft.Text(_("common.loading")),
                ],
                spacing=10,
                alignment=ft.MainAxisAlignment.CENTER,
            ),
            padding=ft.Padding.symmetric(vertical=24),
        )

    def _close_valuation(self) -> None:
        """Put the series list, its filters and its pager back."""
        self._valuation_open = False
        self._valuation_list.visible = False
        self._valuation_bar.visible = bool(
            self._valuation_summary
            and int(self._valuation_summary.get("physical_copies") or 0)
        )
        self._summary_band.show_filters(True)
        self._rows_list.visible = True
        self._pagination.visible = self._total > 0
        self.main_page.update()

    # ------------------------------------------------------------------
    # The two lists of the valuation
    # ------------------------------------------------------------------

    async def _load_valuation_lists(self) -> None:
        """Read both lists at once, once, when the card is first opened.

        The card is painted after both have answered: building it per response
        mounted its two paginators twice, and their mount event echoed the page
        size back as a choice.
        """
        if self._valuation_service is None:
            return
        self._valuation_loading = True
        self._valuation_lists_error = False
        try:
            await asyncio.gather(
                self._load_valuation_series(),
                self._load_valuation_stamps(),
            )
            self._repaint_valuation()
        finally:
            self._valuation_loading = False

    async def _load_valuation_series(self) -> None:
        """Read one page of the series and paint it if the card is open."""
        response = await self._valuation_service.series_page(
            self._collection_id,
            page=self._valuation_series_page,
            page_size=self._valuation_series_size,
        )
        if response is None:
            self._valuation_lists_error = True
        elif response.status_code == 403:
            await self._expire_session()
            return
        elif response.status_code != 200:
            self._valuation_lists_error = True
        else:
            payload = response.json().get("data") or {}
            pagination = payload.get("pagination") or {}
            self._valuation_series = payload.get("series") or []
            self._valuation_series_page = int(pagination.get("page") or 1)
            self._valuation_series_size = int(
                pagination.get("page_size") or self._valuation_series_size
            )
            self._valuation_series_total = int(pagination.get("total") or 0)

    async def _load_valuation_stamps(self) -> None:
        """Read one page of the individual copies and paint it."""
        response = await self._valuation_service.stamps_page(
            self._collection_id,
            page=self._valuation_stamps_page,
            page_size=self._valuation_stamps_size,
        )
        if response is None:
            self._valuation_lists_error = True
        elif response.status_code == 403:
            await self._expire_session()
            return
        elif response.status_code != 200:
            self._valuation_lists_error = True
        else:
            payload = response.json().get("data") or {}
            pagination = payload.get("pagination") or {}
            self._valuation_stamps = payload.get("stamps") or []
            self._valuation_stamps_page = int(pagination.get("page") or 1)
            self._valuation_stamps_size = int(
                pagination.get("page_size") or self._valuation_stamps_size
            )
            self._valuation_stamps_total = int(pagination.get("total") or 0)

    def _repaint_valuation(self) -> None:
        """Show the new page of a list when the card is the screen."""
        if not self._valuation_open or not self._valuation_summary:
            return
        self._render_valuation_card()
        self.main_page.update()

    async def _on_valuation_series_page(self, page: int) -> None:
        """The series paginator asks for another page."""
        self._valuation_series_page = page
        await self._load_valuation_series()
        self._repaint_valuation()

    async def _on_valuation_series_size(self, page_size: int) -> None:
        """The series paginator asks for another page size."""
        if page_size:
            self._valuation_series_size = page_size
        self._valuation_series_page = 1
        await self._load_valuation_series()
        self._repaint_valuation()

    async def _on_valuation_stamps_page(self, page: int) -> None:
        """The stamps paginator asks for another page."""
        self._valuation_stamps_page = page
        await self._load_valuation_stamps()
        self._repaint_valuation()

    async def _on_valuation_stamps_size(self, page_size: int) -> None:
        """The stamps paginator asks for another page size."""
        if page_size:
            self._valuation_stamps_size = page_size
        self._valuation_stamps_page = 1
        await self._load_valuation_stamps()
        self._repaint_valuation()

    async def load_series(self) -> None:
        """Fetch and paint the current page of series."""
        if self._item_service is None:
            self._show_error()
            return

        self._error_box.visible = False
        self._set_loading(True)
        self.main_page.update()

        sort_by, order = self.SORT_OPTIONS[self._sort_key]
        response = await self._item_service.get_series(
            self._collection_id,
            page=self._page_number,
            page_size=self._page_size,
            name=self._name_filter,
            year=self._year_filter,
            sort_by=sort_by,
            order=order,
            completion=self._completion,
        )
        self._set_loading(False)

        if response is None or response.status_code not in (200, 403):
            self._show_error()
            return
        if response.status_code == 403:
            await self._expire_session()
            return

        payload = response.json().get("data") or {}
        pagination = payload.get("pagination") or {}
        self._total = int(pagination.get("total") or 0)
        self._page_number = int(pagination.get("page") or self._page_number)
        self._page_size = int(pagination.get("page_size") or self._page_size)
        self._render(payload.get("issues") or [])

    def _render(self, rows: list) -> None:
        """Paint the rows, the empty state and the paginator."""
        self._lang = get_language()
        self._rows_column.controls = [
            IssueProgressCard(
                row,
                self._lang,
                on_open=self._open_issue,
                on_remove=self._ask_remove,
            )
            for row in rows
        ]
        self._rows_box.visible = bool(rows)
        filtered = bool(
            self._name_filter
            or self._year_filter
            or self._completion != "all"
        )
        self._empty_text.value = (
            _("collections.empty_series")
            if filtered
            else _("collections.no_series_yet")
        )
        #: "Add your first stamp" only makes sense when the collection is empty,
        #: not when the filters matched nothing.
        self._empty_action.visible = not filtered
        self._empty_text.visible = not rows
        self._empty_box.visible = not rows
        self._pagination.visible = self._total > 0 and not self._valuation_open
        self._pagination.update_state(
            page=self._page_number,
            page_size=self._page_size,
            total=self._total,
        )
        self.main_page.update()

    def _set_loading(self, loading: bool) -> None:
        """Say a request is running without moving the rows.

        The rule is the shared one (`StandardPage.show_loading`): the thin bar
        only on a blank screen, the rows faded when there is something to read.
        """
        has_content = bool(self._rows_column.controls) or self._empty_box.visible
        self.show_loading(self._loading, self._rows_list, loading, has_content)

    def _show_error(self) -> None:
        """Show the message and the retry button."""
        self._error_box.visible = True
        self._rows_box.visible = False
        self._empty_text.visible = False
        self.main_page.update()

    # ------------------------------------------------------------------
    # Filters and navigation
    # ------------------------------------------------------------------

    def _on_completion_change(self, key: str) -> None:
        """The chips ask for the list of that completion, from the first page."""
        self._completion = key
        self._page_number = 1
        self.main_page.run_task(self.load_series)

    async def _on_name_change(self, event: ft.ControlEvent) -> None:
        """Debounce the name filter."""
        if self._name_task is not None:
            self._name_task.cancel()
        self._name_task = asyncio.create_task(
            self._debounced_name(event.control.value)
        )

    async def _debounced_name(self, value: str) -> None:
        """Apply the name filter after the typing stops."""
        await asyncio.sleep(DEBOUNCE_DELAY)
        self._name_filter = (value or "").strip()
        self._page_number = 1
        await self.load_series()

    async def _on_year_change(self, event: ft.ControlEvent) -> None:
        """Debounce the year range while either box is being typed in."""
        if self._year_task is not None:
            self._year_task.cancel()
        self._year_task = asyncio.create_task(self._debounced_year())

    async def _debounced_year(self) -> None:
        """Apply the two boxes after the typing stops."""
        await asyncio.sleep(DEBOUNCE_DELAY)
        self._year_filter = self.year_filter(
            self._from_year.value, self._to_year.value
        )
        self._page_number = 1
        await self.load_series()

    @staticmethod
    def year_filter(from_value: Optional[str], to_value: Optional[str]) -> str:
        """The `year` parameter of the endpoint, from the two boxes.

        `1850`, `1850-1860`, `1850-` and `-1860` are all understood by the API: an
        open end is a bound, not a missing number. What is not a number is dropped,
        so half-typed input asks for nothing instead of asking for the year zero.
        """
        start = CollectionSeriesPage.__year(from_value)
        end = CollectionSeriesPage.__year(to_value)

        if start is not None and end is not None:
            return f"{start}-{end}"
        if start is not None:
            return f"{start}-"
        if end is not None:
            return f"-{end}"
        return ""

    @staticmethod
    def __year(value: Optional[str]) -> Optional[int]:
        """One box as a year, or None when it is empty or not a number."""
        text = (value or "").strip()
        if not text.isdigit():
            return None
        return int(text)

    async def _on_sort_change(self, event: ft.ControlEvent) -> None:
        """Apply the chosen order and go back to the first page.

        The dropdown fires `on_select`, which carries the key of the option in
        `event.data`; reading only `event.control.value` left the sort mute.
        """
        chosen = str(event.data or event.control.value or "")
        if chosen in self.SORT_OPTIONS:
            self._sort_key = chosen
        self._page_number = 1
        await self.load_series()

    def _has_focus(self, event: ft.ControlEvent) -> None:
        """A filter field has the cursor, so the brackets belong to it."""
        self._field_focused = True

    def _lost_focus(self, event: ft.ControlEvent) -> None:
        """The cursor left the field and the brackets page the list again."""
        self._field_focused = False

    def _on_key(self, event: ft.KeyboardEvent) -> None:
        """`[` and `]` walk the pages and `Esc` goes back to the overview.

        The two keys are taken with or without modifiers because a Spanish
        keyboard types them with AltGr, which arrives as Ctrl+Alt; the guard that
        matters is the cursor: a focused filter field keeps its keys. `Esc`
        closes the dialog on screen first, and a field being typed in keeps it.
        """
        if event.key == "Escape":
            if self._field_focused:
                return
            if Dialogs.close(self.main_page):
                return
            if self._valuation_open:
                self._close_valuation()
                return
            self.main_page.run_task(
                self.main_page.push_route, URLs.Frontend.collections
            )
            return

        if (
            self._field_focused
            or self._valuation_open
            or Dialogs.is_open(self.main_page)
        ):
            return
        if event.key not in self.PAGE_KEYS:
            return

        step = self.PAGE_KEYS[event.key]
        target = self._page_number + step
        pages = self._page_count()
        if target < 1 or target > pages or target == self._page_number:
            return

        self.main_page.run_task(self._on_page_change, target)

    def _page_count(self) -> int:
        """How many pages the current filter has."""
        if self._page_size <= 0:
            return 1
        return max(1, (self._total + self._page_size - 1) // self._page_size)

    async def _on_page_change(self, page: int) -> None:
        """Ask for another page."""
        self._page_number = page
        await self.load_series()

    async def _on_page_size_change(self, page_size: int) -> None:
        """Change the page size and go back to the first page."""
        self._page_size = page_size or self.PAGE_SIZE
        self._page_number = 1
        await self.load_series()

    def _open_add_dialog(self, event: Optional[ft.ControlEvent] = None) -> None:
        """Open the catalogue and add stamps from there."""
        if self._catalogue_service is None:
            return

        AddStampsDialog(
            self.main_page,
            self._catalogue_service,
            self._collection_id,
            collection_name=(self._collection or {}).get("name") or "",
            on_added=self._after_add,
            on_forbidden=self._session_expired,
            item_service=self._item_service,
        ).show()

    def _after_add(self, created: int, skipped: int) -> None:
        """Reload the series and the collection's figures behind the dialog."""
        self._page_number = 1
        self.main_page.run_task(self._load_collection)
        self.main_page.run_task(self.load_series)

    def _ask_remove(self, row: dict) -> None:
        """Ask once before the series leaves the collection."""
        if self._item_service is None:
            return
        RemoveSeriesDialog(
            self.main_page,
            self._item_service,
            self._collection_id,
            int(row.get("id") or 0),
            name=row.get("name") or "",
            count=int(row.get("owned_stamps") or 0),
            on_removed=self._after_remove,
            on_forbidden=self._session_expired,
        ).show()

    def _after_remove(self, deleted: int) -> None:
        """Say what left and read the page again with the series gone."""
        self.main_page.run_task(self._say_removed, deleted)

    async def _say_removed(self, deleted: int) -> None:
        await self.show_notification(
            _("collections.series_removed", count=deleted), Severity.SUCCESS
        )
        self._page_number = 1
        await self.load_series()

    def _open_issue(self, issue_id: int) -> None:
        """Open one series of this collection."""
        self.main_page.run_task(self._push_issue, issue_id)

    async def _push_issue(self, issue_id: int) -> None:
        """Navigate to the series' detail."""
        await self.main_page.push_route(
            f"{URLs.Frontend.collections}/{self._collection_id}/issues/{issue_id}"
        )

    def _retry(self, event: ft.ControlEvent) -> None:
        """Load the screen again after an error."""
        self.main_page.run_task(self.load)

    async def _back(self, event: ft.ControlEvent) -> None:
        """Go back to the overview."""
        await self.main_page.push_route(URLs.Frontend.collections)

    def _session_expired(self) -> None:
        """Leave for the login, after a 403."""
        self.main_page.run_task(self._expire_session)

    async def _expire_session(self) -> None:
        """Say why and go to the login."""
        await self.show_notification(
            _("collections.session_expired"), Severity.WARNING
        )
        await self.main_page.push_route(URLs.Frontend.login)

    async def menu_clicked(self, event: ft.ControlEvent) -> None:
        """Open or close the drawer."""
        if self.drawer.offset.x == 0:
            self.drawer.offset = ft.Offset(-1, 0)
        else:
            self.drawer.offset = ft.Offset(0, 0)
        self.drawer.update()
