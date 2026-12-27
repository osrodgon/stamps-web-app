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
from urllib.parse import urlencode

import flet as ft

from components.buttons.icon_button import IconButton
from components.buttons.link_button import LinkButton
from components.buttons.primary_button import PrimaryButton
from components.buttons.touch_target import TouchTarget
from components.collection.collection_filters_sheet import CollectionFiltersSheet
from components.collection.collection_summary_band import CollectionSummaryBand
from components.collection.collection_valuation_bar import CollectionValuationBar
from components.collection.completion_chips import CompletionChips
from components.collection.issue_progress_card import IssueProgressCard
from components.collection.load_more_footer import LoadMoreFooter
from components.colors import (
    AMBER_INK,
    DARK_BLUE_GREY,
    GREY_700,
    MINT_INK,
    ROW_BORDER,
    SKY_BLUE,
)
from components.constants import (
    CARD_BORDER_RADIUS,
    DEBOUNCE_DELAY,
    FONT_FAMILY_SMALL_CAPS,
    FONT_SIZE_DEFAULT,
    FONT_SIZE_XS,
    SCROLL_EVENT_INTERVAL,
)
from components.form.dialogs.add_stamps_dialog import AddStampsDialog
from components.form.dropdown import Dropdown
from components.form.text_field import TextField
from components.collection.remove_series_dialog import RemoveSeriesDialog
from components.layout.app_header import AppHeader
from components.layout.header_crumbs import HeaderCrumbs
from core.collection_names import CollectionNames
from core.collection_state import CollectionListState
from core.dialogs import Dialogs
from core.edit_mode import EditMode
from components.table.table_pagination import TablePagination
from components.templates.standard_page import StandardPage
from core.severity import Severity
from core.translations import _, get_language
from core.urls import URLs
from core.viewport import Viewport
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
    #: Rows per request in the phone/tablet incremental list.
    INCREMENTAL_BATCH: int = 20
    #: Distance from the bottom (px) that asks for the next batch.
    SCROLL_THRESHOLD: float = 320.0
    #: Wait for the restored rows to paint before scrolling back to the offset.
    RESTORE_SCROLL_DELAY: float = 0.12
    DEFAULT_SORT: str = "date_asc"
    #: The keyboard's page keys, as in DataDesk's lists.
    PAGE_KEYS: dict = {"[": -1, "]": 1}
    #: The sort selector's values and what each means for the API.
    SORT_OPTIONS: dict = {
        "date_asc": ("date", "asc"),
        "date_desc": ("date", "desc"),
        "name": ("name", "asc"),
    }
    #: 12-column spans for the series cards: one column below 1024 px, two
    #: columns from 1024 and three from 1400 (same thresholds as
    #: `Viewport.series_columns`).
    CARD_COLUMNS: dict = {
        "xs": 12,
        "sm": 12,
        "md": 12,
        "lg": 6,
        "xl": 6,
        "xxl": 4,
    }
    #: 12-column spans for the filters (phone: name, two years, sort, chips;
    #: tablet: one row of four plus chips; desktop: one row of all five).
    FILTER_COLUMNS: dict = {
        "name": {"xs": 12, "sm": 12, "md": 4, "lg": 4, "xl": 3},
        "year": {"xs": 6, "sm": 6, "md": 2, "lg": 2, "xl": 2},
        "sort": {"xs": 12, "sm": 12, "md": 4, "lg": 4, "xl": 2},
        "chips": {"xs": 12, "sm": 12, "md": 12, "lg": 12, "xl": 3},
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
        super().__init__(page=page)

        self._collection_id: int = collection_id
        self._collection_service: Optional[CollectionService] = collection_service
        self._item_service: Optional[CollectionItemService] = item_service
        self._catalogue_service: Optional[CatalogueService] = catalogue_service
        self._valuation_service: Optional[CollectionValuationService] = (
            valuation_service
        )
        self._collection: Optional[dict] = None
        self._valuation_summary: Optional[dict] = None
        self._valuation_bar: ft.Container = ft.Container(visible=False)
        #: The years of the collection, with how many of their series it holds.
        self._years: list[dict] = []
        self._lang: str = get_language()
        self._list_state: CollectionListState = CollectionListState.from_page(page)

        #: Desktop paginates with the house paginator; phones/tablets grow the
        #: list in batches when the scroll nears the end (D10).
        self._incremental: bool = not self.viewport.is_desktop
        self._desktop_page_size: int = self._list_state.size
        self._page_number: int = 1 if self._incremental else self._list_state.page
        self._page_size: int = (
            self.INCREMENTAL_BATCH
            if self._incremental
            else self._desktop_page_size
        )
        self._total: int = 0
        self._sort_key: str = self._list_state.sort
        self._name_filter: str = self._list_state.name
        self._year_filter: str = self._list_state.year
        self._completion: str = self._list_state.completion
        self._name_task: Optional[asyncio.Task] = None
        self._year_task: Optional[asyncio.Task] = None
        self._restore_loaded: int = (
            int(self._list_state.loaded or 0) if self._incremental else 0
        )
        self._restore_scroll: int = (
            int(self._list_state.scroll or 0) if self._incremental else 0
        )
        self._scroll_offset: float = 0.0
        self._rows_data: list[dict] = []
        self._has_more: bool = False
        self._loading_more: bool = False
        self._loaded_once: bool = False
        self._generation: int = 0

        self.header = self.set_app_header(AppHeader())
        self._menu: IconButton = IconButton(
            icon=ft.Icons.MENU,
            bgcolor=DARK_BLUE_GREY,
            on_click=self.menu_clicked,
            viewport=self.viewport,
        )
        #: The path lives in the header (plan D1), so the page saves a row.
        self._crumbs: HeaderCrumbs = HeaderCrumbs(
            [
                (_("collections.title"), self._back),
                (CollectionNames.get(collection_id) or "", None),
            ]
        )
        self._crumbs.apply_viewport(self.viewport)
        self.header.apply_viewport(self.viewport)
        self.header.add_left(self._menu)
        # The path takes the middle, which is the space that stretches, so the
        # long names truncate instead of growing the bar.
        self.header.center_area.alignment = ft.MainAxisAlignment.START
        self.header.add_center(self._crumbs)
        #: The primary action lives in the header, as the overview's new collection.
        self._years_button: IconButton = IconButton(
            icon=ft.Icons.CALENDAR_MONTH,
            bgcolor=DARK_BLUE_GREY,
            viewport=self.viewport,
        )
        self._years_menu: ft.PopupMenuButton = ft.PopupMenuButton(
            content=self._years_button,
            items=[],
            tooltip=_("collections.years_label"),
            menu_position=ft.PopupMenuPosition.UNDER,
            visible=False,
        )
        self.header.add_right(self._years_menu)
        self._add_button: IconButton = IconButton(
            icon=ft.Icons.ADD,
            bgcolor=DARK_BLUE_GREY,
            on_click=self._open_add_dialog,
            tooltip=_("collections.add_stamps_action"),
            viewport=self.viewport,
        )
        self.header.add_right(self._add_button)

        self.drawer = self.build_drawer()

        self._name_field: TextField = TextField(
            label=_("collections.filter_series"),
            hint_text=_("collections.filter_name"),
            on_change=self._on_name_change,
            on_focus=self._has_focus,
            on_blur=self._lost_focus,
            expand=False,
            value=self._name_filter,
            label_style=ft.TextStyle(color=ft.Colors.GREY_500, font_family=FONT_FAMILY_SMALL_CAPS),
        )
        #: The two year boxes of the mockup. Typed, not dragged: a series may be
        #: catalogued under a year that no other series uses, so nothing limits it.
        from_year, to_year = self._list_state.year_parts()
        self._from_year: TextField = self._year_field(
            "collections.filter_from_year", from_year
        )
        self._to_year: TextField = self._year_field(
            "collections.filter_to_year", to_year
        )
        self._sort: ft.Dropdown = self._build_sort()
        self._chips: CompletionChips = CompletionChips(
            on_change=self._on_completion_change, lang=self._lang
        )
        self._chips.apply_viewport(self.viewport)
        self._filters: ft.ResponsiveRow = self._build_filters()
        #: The four text/sort controls live in the band on tablet/desktop and
        #: in the phone filter sheet. Only one container owns them at a time.
        self._sheet_form: ft.ResponsiveRow = self._build_sheet_filters()
        self._filters_host: ft.Container = ft.Container()
        self._filter_button: LinkButton = LinkButton(
            _("collections.filters"),
            on_click=self._open_filters,
            size=FONT_SIZE_DEFAULT,
            underline=False,
            padding=ft.Padding.symmetric(horizontal=4),
        )
        self._valuation_link: LinkButton = LinkButton(
            _("collections.valuation_open") + " ›",
            on_click=self._open_valuation,
            size=FONT_SIZE_XS,
            underline=False,
            padding=ft.Padding.symmetric(horizontal=4),
        )
        self._valuation_link.visible = False
        TouchTarget.apply_button(self._filter_button, self.viewport)
        TouchTarget.apply_button(self._valuation_link, self.viewport)
        self._filter_sheet: CollectionFiltersSheet = CollectionFiltersSheet(
            self.main_page,
            self._sheet_form,
            on_dismiss=self._on_filters_dismissed,
        )
        self._place_filters(self.viewport)
        self._update_filter_button()

        #: `[` and `]` walk the pages, as DataDesk walks its lists. A field with
        #: the cursor keeps its brackets, so the handler is off while one is focused.
        self._field_focused: bool = False
        self.main_page.on_keyboard_event = self._on_key

        self._loading: ft.ProgressBar = ft.ProgressBar(color=SKY_BLUE, visible=False)
        self._empty_text: ft.Text = ft.Text(
            _("collections.empty_series"), size=FONT_SIZE_DEFAULT, color=GREY_700
        )
        self._empty_text.visible = False
        self._empty_action: PrimaryButton = TouchTarget.apply_button(
            PrimaryButton(
                text=_("collections.add_first_stamp"),
                on_click=self._open_add_dialog,
                expand=False,
            ),
            self.viewport,
        )
        self._retry_button: PrimaryButton = TouchTarget.apply_button(
            PrimaryButton(
                text=_("collections.retry"),
                icon=ft.Icons.REFRESH,
                on_click=self._retry,
                expand=False,
            ),
            self.viewport,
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
            controls=[self._error_text, self._retry_button],
            spacing=8,
            tight=True,
            visible=False,
        )

        #: One card per series, wrapped into one, two or three columns by the
        #: responsive grid (see `CARD_COLUMNS`).
        self._rows_column: ft.ResponsiveRow = ft.ResponsiveRow(
            controls=[],
            spacing=14,
            run_spacing=12,
            vertical_alignment=ft.CrossAxisAlignment.START,
        )
        self._rows_box: ft.Container = ft.Container(
            visible=False, content=self._rows_column
        )
        self._pagination: TablePagination = TablePagination(
            page=self._page_number,
            page_size=self._page_size,
            total=0,
            on_page_change=self._on_page_change,
            on_page_size_change=self._on_page_size_change,
            page_size_options=[5, 10, 15, 30, 50],
            label=_("pagination.series_per_page"),
        )
        self._pagination.visible = False
        self._pagination.bgcolor = ft.Colors.WHITE
        self._pagination.border = ft.Border.all(1, ROW_BORDER)
        self._pagination.border_radius = CARD_BORDER_RADIUS
        self._pagination.padding = ft.Padding.symmetric(horizontal=16, vertical=10)

        #: Incremental footer (phones/tablets): count + «Cargar más» / spinner,
        #: appended after the rows inside the scrolling list.
        self._load_more_footer: LoadMoreFooter = LoadMoreFooter(
            on_load_more=self._on_load_more_clicked,
            viewport=self.viewport,
        )

        #: The rows are the only thing that scrolls: the head and the filters stay
        #: above and the paginator is a sibling at the bottom, always in view. The
        #: gutter lives on this list so the floating scrollbar sits beside the rows.
        self._rows_list: ft.ListView = ft.ListView(
            padding=ft.Padding.only(right=self.viewport.scroll_gutter),
            controls=[
                self._loading,
                self._error_box,
                self._empty_box,
                self._rows_box,
                self._load_more_footer,
            ],
            expand=True,
            scroll=ft.ScrollMode.AUTO,
            spacing=10,
            animate_opacity=180,
            on_scroll=self._on_scroll,
            scroll_interval=SCROLL_EVENT_INTERVAL,
            # Only five fixed children wrap the whole grid; building them on
            # demand makes `scroll_to` a no-op when returning from a detail.
            build_controls_on_demand=False,
        )
        self._pagination.margin = 0
        #: The band is filled once the overview row arrives, so the first paint
        #: does not show a 0% ring.
        self._summary_band: ft.Container = ft.Container(visible=False)
        self._column: ft.Column = ft.Column(
            controls=[
                self._summary_band,
                self._valuation_bar,
                self._rows_list,
                self._pagination,
            ],
            expand=True,
            spacing=12 if self.viewport.is_phone else 16,
        )
        self.content_area = ft.Container(
            expand=True,
            content=self._column,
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

        self._apply_edit_mode_controls(EditMode.is_editing)
        page.run_task(self.read_prefs)

    def on_edit_mode_changed(self, editing: bool) -> None:
        """Show or hide the series screen's editing actions in place."""
        self._apply_edit_mode_controls(editing)

    def _is_filtered(self) -> bool:
        """Whether the active filters could hide the empty-collection action."""
        return bool(
            self._name_filter
            or self._year_filter
            or self._completion != "all"
        )

    def _apply_edit_mode_controls(self, editing: bool) -> None:
        """Apply the mode to the header, empty state and every row."""
        self._add_button.visible = editing
        self._empty_action.visible = editing and not self._is_filtered()
        for card in self._rows_column.controls:
            apply = getattr(card, "apply_edit_mode", None)
            if callable(apply):
                apply(editing)

    def on_viewport_changed(self, viewport: Viewport) -> None:
        """Reflow the shell when the layout class changes.

        Args:
            viewport: the new classified viewport.
        """
        self.header.apply_viewport(viewport)
        self._crumbs.apply_viewport(viewport)
        self.drawer.apply_viewport(viewport)
        self._menu.apply_viewport(viewport)
        self._years_button.apply_viewport(viewport)
        self._add_button.apply_viewport(viewport)
        self._load_more_footer.apply_viewport(viewport)
        self._rows_list.padding = ft.Padding.only(right=viewport.scroll_gutter)
        TouchTarget.apply_button(self._empty_action, viewport)
        TouchTarget.apply_button(self._retry_button, viewport)
        TouchTarget.apply_button(self._filter_button, viewport)
        TouchTarget.apply_button(self._valuation_link, viewport)
        if not viewport.is_phone and self._filter_sheet.is_open:
            self._filter_sheet.close()
        self._place_filters(viewport)
        self._chips.apply_viewport(viewport)
        self._update_valuation_visibility()
        self._column.spacing = 12 if viewport.is_phone else 16
        apply_band = getattr(self._summary_band, "apply_viewport", None)
        if callable(apply_band):
            apply_band(viewport)
        apply_bar = getattr(self._valuation_bar, "apply_viewport", None)
        if callable(apply_bar):
            apply_bar(viewport)
        for card in self._rows_column.controls:
            apply_card = getattr(card, "apply_viewport", None)
            if callable(apply_card):
                apply_card(viewport)
        incremental = not viewport.is_desktop
        if incremental != self._incremental:
            self._change_loading_mode(incremental)

    def _change_loading_mode(self, incremental: bool) -> None:
        """Switch between paginator and incremental list, reloading the rows."""
        self._incremental = incremental
        self._page_number = 1
        self._page_size = (
            self.INCREMENTAL_BATCH if incremental else self._desktop_page_size
        )
        self._restore_loaded = 0
        self._restore_scroll = 0
        self._scroll_offset = 0.0
        self._loading_more = False
        self._has_more = False
        self._generation += 1
        self._rows_data = []
        self._rows_column.controls = []
        self._rows_box.visible = False
        self._empty_box.visible = False
        self._empty_text.visible = False
        self._pagination.visible = False
        self._load_more_footer.hide()
        if self._loaded_once and self._item_service is not None:
            self.main_page.run_task(self.load_series)

    # ------------------------------------------------------------------
    # Layout
    # ------------------------------------------------------------------

    def _build_filters(self) -> ft.ResponsiveRow:
        """The filter grid, hosted by the summary band (plan L3b + M4).

        The controls are the house text field and dropdown, so this screen does not
        invent a second way of drawing a filter. ``ResponsiveRow`` handles the
        phone/tablet/desktop reflow; no ``Row(wrap=True)`` with expanding children.
        """
        self._name_field.col = self.FILTER_COLUMNS["name"]
        self._from_year.col = self.FILTER_COLUMNS["year"]
        self._to_year.col = self.FILTER_COLUMNS["year"]
        self._sort.col = self.FILTER_COLUMNS["sort"]
        self._chips.col = self.FILTER_COLUMNS["chips"]
        return ft.ResponsiveRow(
            controls=[
                self._name_field,
                self._from_year,
                self._to_year,
                self._sort,
                self._chips,
            ],
            spacing={"xs": 8, "sm": 8, "md": 12, "lg": 12, "xl": 12},
            run_spacing=8,
            vertical_alignment=ft.CrossAxisAlignment.END,
        )

    @staticmethod
    def _build_sheet_filters() -> ft.ResponsiveRow:
        """The empty grid the four phone-sheet controls move into.

        The controls keep their responsive ``col`` spans; inside the bottom
        sheet they are on a phone width, so they stack as the xs layout does.
        """
        return ft.ResponsiveRow(
            controls=[],
            spacing=8,
            run_spacing=8,
            vertical_alignment=ft.CrossAxisAlignment.END,
        )

    def _place_filters(self, viewport: Viewport) -> None:
        """Mount the shared filter controls in the band or in the phone sheet.

        Flet controls cannot belong to two parents, so the old container is
        emptied before the controls are put in the new one. The four fields,
        the sort selector and the completion pills are all filters: on phones
        they live together in the sheet, and the band leaves the filter host
        empty so the stats and actions get the space.
        """
        self._filters.controls = []
        self._sheet_form.controls = []
        self._sort.expand = viewport.is_phone
        if viewport.is_phone:
            self._sheet_form.controls = [
                self._name_field,
                self._from_year,
                self._to_year,
                self._sort,
                self._chips,
            ]
            self._filters_host.content = None
            return
        self._filters.controls = [
            self._name_field,
            self._from_year,
            self._to_year,
            self._sort,
            self._chips,
        ]
        self._filters_host.content = self._filters

    def _update_filter_button(self) -> None:
        """Say how many hidden phone filters are active on the Filters link."""
        active = (
            int(bool(self._name_filter))
            + int(bool(self._year_filter))
            + int(self._sort_key != self.DEFAULT_SORT)
            + int(self._completion != "all")
        )
        label = (
            _("collections.filters_active", count=active)
            if active
            else _("collections.filters")
        )
        self._filter_button.content.value = label

    def _open_filters(self, event: Optional[ft.ControlEvent] = None) -> None:
        """Open the phone filter sheet."""
        self._filter_sheet.show()

    def _on_filters_dismissed(self) -> None:
        """Release the field focus flag once the filter sheet goes away."""
        self._field_focused = False

    def _year_field(self, label_key: str, value: str = "") -> TextField:
        """One year box: a number, as wide as four digits and its label."""
        return TextField(
            label=_(label_key),
            value=value,
            on_change=self._on_year_change,
            on_focus=self._has_focus,
            on_blur=self._lost_focus,
            expand=False,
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
            value=self._sort_key,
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
        """Load the collection, its years and its series."""
        await self._load_collection()
        if self._collection is None:
            return
        await self._load_years()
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
        self._valuation_summary = await self._load_valuation()
        self._summary_band = CollectionSummaryBand(
            collection,
            self._lang,
            valuation=self._valuation_summary,
            filters=self._filters_host,
            actions=[
                self._filter_button,
                ft.Container(expand=True),
                self._valuation_link,
            ],
            viewport=self.viewport,
        )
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

    async def _load_years(self) -> None:
        """Read the years of the collection and paint the strip.

        The indicator is not the screen's purpose, so a failure hides it instead
        of painting an error over the list.
        """
        if self._collection_service is None:
            return

        response = await self._collection_service.get_years(self._collection_id)
        if response is None or response.status_code not in (200, 403):
            self._years_menu.visible = False
            return
        if response.status_code == 403:
            await self._expire_session()
            return

        self._years = (response.json().get("data") or {}).get("years") or []
        self._build_years_menu()

    def _build_years_menu(self) -> None:
        """Fill the header's years menu, or hide it when there are none."""
        selected = self._single_year()
        incomplete = sum(
            1 for row in self._years if not self.__year_complete(row)
        )
        self._years_menu.items = [
            ft.PopupMenuItem(
                content=self.__year_item(row),
                checked=int(row.get("year") or 0) == selected,
                on_click=lambda event, value=int(
                    row.get("year") or 0
                ): self._on_year_select(value),
            )
            for row in self._years
        ]
        self._years_menu.tooltip = _(
            "collections.years_summary",
            complete=len(self._years) - incomplete,
            total=len(self._years),
        )
        self._years_menu.visible = bool(self._years)
        self.main_page.update()

    def __year_item(self, row: dict) -> ft.Control:
        """One year in the menu: its number, a dot and how complete it is."""
        missing = max(
            0, int(row.get("series") or 0) - int(row.get("owned") or 0)
        )
        complete = missing == 0
        return ft.Row(
            controls=[
                ft.Text(
                    str(int(row.get("year") or 0)),
                    size=FONT_SIZE_DEFAULT,
                    weight=ft.FontWeight.BOLD,
                ),
                ft.Container(
                    width=7,
                    height=7,
                    border_radius=999,
                    bgcolor=MINT_INK if complete else AMBER_INK,
                ),
                ft.Text(
                    (
                        _("collections.year_complete")
                        if complete
                        else _("collections.missing_count", count=missing)
                    ),
                    size=FONT_SIZE_XS,
                    color=MINT_INK if complete else AMBER_INK,
                ),
            ],
            spacing=6,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
        )

    @staticmethod
    def __year_complete(row: dict) -> bool:
        """Whether the collection holds every series of the year."""
        return int(row.get("owned") or 0) >= int(row.get("series") or 0)

    def _on_year_select(self, year: Optional[int]) -> None:
        """Filter the list by one year; choosing the active year clears it."""
        if year is not None and year == self._single_year():
            year = None
        value = str(year) if year is not None else ""
        self._from_year.value = value
        self._to_year.value = value
        self._year_filter = self.year_filter(value, value)
        self._update_filter_button()
        self._page_number = 1
        self._build_years_menu()
        self.main_page.run_task(self.load_series)

    def _single_year(self) -> Optional[int]:
        """The year both boxes name, or None when they name none or a range."""
        start = self.__year(self._from_year.value)
        end = self.__year(self._to_year.value)
        if start is not None and start == end:
            return start
        return None

    def _build_valuation(self) -> None:
        """Paint the collapsed bar; it is the door to the series screen."""
        self._valuation_bar = CollectionValuationBar(
            self._valuation_summary or {},
            self._lang,
            on_open=self._open_valuation,
            viewport=self.viewport,
        )
        self._column.controls[1] = self._valuation_bar
        self._update_valuation_visibility()

    def _update_valuation_visibility(self) -> None:
        """Hide the standalone valuation bar on phones, where its link is in the band."""
        has_copies = bool(
            self._valuation_summary
            and int(self._valuation_summary.get("physical_copies") or 0)
        )
        if isinstance(self._valuation_bar, CollectionValuationBar):
            self._valuation_bar.visible = has_copies and not self.viewport.is_phone
        self._valuation_link.visible = has_copies

    def _list_size(self) -> int:
        """The page size the list state carries (not the mobile batch size)."""
        return self._desktop_page_size if self._incremental else self._page_size

    def _open_valuation(
        self, event: Optional[ft.ControlEvent] = None
    ) -> None:
        """Open the series valuation with the collection's state carried over."""
        if not self._valuation_summary or not int(
            self._valuation_summary.get("physical_copies") or 0
        ):
            return
        state = CollectionListState(
            name=self._name_filter,
            year=self._year_filter,
            sort=self._sort_key,
            completion=self._completion,
            page=self._page_number,
            size=self._list_size(),
            scroll=int(self._scroll_offset) if self._incremental else 0,
        )
        self.main_page.run_task(
            self.main_page.push_route,
            state.valuation_route(self._collection_id, "series"),
        )

    async def load_series(self) -> None:
        """Fetch and paint the first page/batch of series (resets the list)."""
        await self._load_batch(reset=True)

    async def _load_more(self) -> None:
        """Fetch the next batch and append it (phones/tablets)."""
        await self._load_batch(reset=False)

    def _on_load_more_clicked(
        self, event: Optional[ft.ControlEvent] = None
    ) -> None:
        """The «Cargar más» fallback schedules the next batch."""
        self.main_page.run_task(self._load_more)

    def _on_scroll(self, event: ft.ScrollEvent) -> None:
        """Track the scroll position and load the next batch near the end."""
        # Flet auto-updates the page after an event when the handler does not
        # call `update()`. A scroll event only records state or schedules a
        # batch, so auto-updating would serialise the whole list on every tick.
        ft.context.disable_auto_update()
        pixels = float(getattr(event, "pixels", 0) or 0)
        if self._incremental:
            self._scroll_offset = pixels
        if not self._incremental or self._loading_more or not self._has_more:
            return
        maximum = float(getattr(event, "max_scroll_extent", 0) or 0)
        if maximum <= 0:
            return
        if maximum - pixels <= self.SCROLL_THRESHOLD:
            self.main_page.run_task(self._load_more)

    async def _load_batch(self, reset: bool) -> bool:
        """Read one page or batch and paint/replace or append its rows."""
        if self._item_service is None:
            self._show_error()
            return False
        if not reset and (
            not self._incremental or self._loading_more or not self._has_more
        ):
            return False

        if reset:
            self._generation += 1
            self._loading_more = False
            self._has_more = False
            self._scroll_offset = 0.0
            if self._incremental:
                restore = self._restore_loaded
                self._restore_loaded = 0
                self._page_size = (
                    max(self.INCREMENTAL_BATCH, restore)
                    if restore
                    else self.INCREMENTAL_BATCH
                )
            self._error_box.visible = False
            self._set_loading(True)
            self._update_controls()
            self.main_page.update()
        else:
            self._loading_more = True
            self._update_controls()
            self.main_page.update()

        generation = self._generation
        requested_page = (
            1
            if (reset and self._incremental)
            else (self._page_number if reset else self._page_number + 1)
        )
        sort_by, order = self.SORT_OPTIONS[self._sort_key]
        response = await self._item_service.get_series(
            self._collection_id,
            page=requested_page,
            page_size=self._page_size,
            name=self._name_filter,
            year=self._year_filter,
            sort_by=sort_by,
            order=order,
            completion=self._completion,
        )
        if generation != self._generation:
            return False
        if reset:
            self._set_loading(False)
        else:
            self._loading_more = False

        if response is None or response.status_code not in (200, 403):
            if reset:
                self._show_error()
            else:
                self._update_controls()
                self.main_page.update()
            return False
        if response.status_code == 403:
            await self._expire_session()
            return False

        payload = response.json().get("data") or {}
        pagination = payload.get("pagination") or {}
        total = int(pagination.get("total") or 0)
        returned_page = int(pagination.get("page") or requested_page)
        returned_size = int(pagination.get("page_size") or self._page_size)
        issues = payload.get("issues") or []
        self._total = total
        self._page_number = returned_page
        self._page_size = returned_size
        self._loaded_once = True
        if self._incremental:
            expected = (0 if reset else len(self._rows_data)) + len(issues)
            self._has_more = bool(issues) and expected < total
            self._render(issues, append=not reset)
            if reset and self._restore_scroll > 0:
                await self._restore_scroll_position()
        else:
            self._has_more = False
            self._render(issues)
        return True

    async def _restore_scroll_position(self) -> None:
        """Scroll the incremental list back to where the user left it."""
        offset = self._restore_scroll
        self._restore_scroll = 0
        if offset <= 0 or not self._incremental:
            return
        self._scroll_offset = float(offset)
        # Let Flutter paint the freshly loaded rows before asking it to scroll:
        # an immediate `scroll_to` arrives before the list has an extent.
        await asyncio.sleep(self.RESTORE_SCROLL_DELAY)
        try:
            await self._rows_list.scroll_to(offset=offset)
        except RuntimeError:
            return

    def _series_card(self, row: dict) -> IssueProgressCard:
        """One series row sized for the viewport.

        Not keyed: Flet 0.84 freezes a rebuilt control that matches an old key,
        and a frozen row cannot paint its hover. Appending already reuses the
        existing card objects, so the list still patches incrementally.
        """
        card = IssueProgressCard(
            row,
            self._lang,
            on_open=self._open_issue,
            on_remove=self._ask_remove,
            viewport=self.viewport,
        )
        card.col = self.CARD_COLUMNS
        card.apply_edit_mode(EditMode.is_editing)
        return card

    def _render(self, rows: list, append: bool = False) -> None:
        """Paint the rows, the empty state and the pager/load-more footer."""
        self._lang = get_language()
        if append:
            new_cards = [self._series_card(row) for row in rows]
            self._rows_column.controls = [
                *self._rows_column.controls,
                *new_cards,
            ]
            self._rows_data.extend(rows)
        else:
            self._rows_data = list(rows)
            self._rows_column.controls = [
                self._series_card(row) for row in rows
            ]
        self._rows_box.visible = bool(self._rows_data)
        filtered = self._is_filtered()
        self._empty_text.value = (
            _("collections.empty_series")
            if filtered
            else _("collections.no_series_yet")
        )
        #: "Add your first stamp" only makes sense when the collection is empty,
        #: not when the filters matched nothing.
        self._empty_action.visible = EditMode.is_editing and not filtered
        self._empty_text.visible = not self._rows_data
        self._empty_box.visible = not self._rows_data
        self._update_controls()
        self.main_page.update()

    def _update_controls(self) -> None:
        """Paint the paginator (desktop) or the incremental footer (touch)."""
        if self._incremental:
            self._pagination.visible = False
            self._load_more_footer.update_state(
                shown=len(self._rows_data),
                total=self._total,
                loading=self._loading_more,
                has_more=self._has_more,
                has_rows=bool(self._rows_data),
                lang=self._lang,
            )
            return
        self._load_more_footer.hide()
        self._pagination.visible = self._total > 0
        self._pagination.update_state(
            page=self._page_number,
            page_size=self._page_size,
            total=self._total,
        )

    def _set_loading(self, loading: bool) -> None:
        """Say a request is running without moving the rows.

        The rule is the shared one (`StandardPage.show_loading`): the desktop
        bar only on a blank screen, the rows faded when there is something to
        read; mobile adds the pinned overlay spinner and bar.
        """
        has_content = bool(self._rows_column.controls) or self._empty_box.visible
        self.show_loading(self._loading, self._rows_list, loading, has_content)

    def _show_error(self) -> None:
        """Show the message and the retry button."""
        self._error_box.visible = True
        self._rows_box.visible = False
        self._empty_text.visible = False
        self._load_more_footer.hide()
        self._pagination.visible = False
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
        self._update_filter_button()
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
        self._update_filter_button()
        self._page_number = 1
        self._build_years_menu()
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
        self._update_filter_button()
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
            self.main_page.run_task(
                self.main_page.push_route, URLs.Frontend.collections
            )
            return

        if self._field_focused or Dialogs.is_open(self.main_page):
            return
        if self._incremental or event.key not in self.PAGE_KEYS:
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
        self._desktop_page_size = self._page_size
        self._page_number = 1
        await self.load_series()

    def _open_add_dialog(self, event: Optional[ft.ControlEvent] = None) -> None:
        """Open the catalogue and add stamps from there."""
        if not EditMode.is_editing or self._catalogue_service is None:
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
        self.main_page.run_task(self._load_years)
        self.main_page.run_task(self.load_series)

    def _ask_remove(self, row: dict) -> None:
        """Ask once before the series leaves the collection."""
        if not EditMode.is_editing or self._item_service is None:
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
        await self._load_years()
        await self.load_series()

    def _open_issue(self, issue_id: int) -> None:
        """Open one series of this collection."""
        self.main_page.run_task(self._push_issue, issue_id)

    async def _push_issue(self, issue_id: int) -> None:
        """Navigate to the series' detail, carrying filters and loaded rows."""
        state = CollectionListState(
            name=self._name_filter,
            year=self._year_filter,
            sort=self._sort_key,
            completion=self._completion,
            page=self._page_number,
            size=self._list_size(),
            loaded=len(self._rows_data) if self._incremental else 0,
            scroll=int(self._scroll_offset) if self._incremental else 0,
        )
        back = CollectionListState.encode_route(
            state.collection_route(self._collection_id)
        )
        route = (
            f"{URLs.Frontend.collections}/{self._collection_id}"
            f"/issues/{issue_id}?{urlencode({'back': back})}"
        )
        await self.main_page.push_route(route)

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
        """Open or close the drawer, with its scrim on narrow screens."""
        self.drawer.toggle()
        self.main_page.update()
