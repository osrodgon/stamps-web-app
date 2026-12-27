"""One series of a collection, read-only, with the user's copies (plan step B4).

The third screen: the catalogue series as the admin shows it — no edit, no delete —
and under each stamp the block the user can write, "Your copy". The catalogue fields
are text; the API refuses anything but the six fields of the copy, so the screen and
the server agree on what is editable.

The summary is recomputed from the cards after each write: no request and no flicker,
and a refused save leaves the card showing what the server answered.
"""

from __future__ import annotations

from typing import Callable, Optional
from urllib.parse import parse_qs, urlencode, urlsplit

import flet as ft

from components.buttons.action_icon import ActionIcon
from components.buttons.alert_button import AlertButton
from components.buttons.default_button import DefaultButton
from components.buttons.icon_button import IconButton
from components.buttons.primary_button import PrimaryButton
from components.buttons.touch_target import TouchTarget
from components.collection.collection_stamp_card import CollectionStampCard
from components.collection.issue_info_card import IssueInfoCard
from components.colors import (
    AMBER_BG,
    AMBER_INK,
    DARK_BLUE_GREY,
    GREY_700,
    SKY_BLUE,
)
from components.constants import (
    CARD_BORDER_RADIUS,
    FONT_SIZE_DEFAULT,
    FONT_SIZE_SMALL_HEADING,
    FONT_SIZE_XS,
    TOUCH_TARGET,
)
from components.collection.remove_series_dialog import RemoveSeriesDialog
from components.layout.app_header import AppHeader
from components.layout.form_sheet import FormSheet
from components.layout.header_crumbs import HeaderCrumbs
from core.collection_names import CollectionNames
from core.collection_state import CollectionListState
from core.dialogs import Dialogs
from core.edit_mode import EditMode
from core.routing import RouteResolver
from components.table.column_def import fmt_currency, fmt_number
from components.table.issue_detail.issue_header_section import IssueHeaderSection
from components.table.issue_detail.issue_specs_grid import IssueSpecsGrid
from components.templates.standard_page import StandardPage
from core.severity import Severity
from core.translations import _, get_language
from core.urls import URLs
from core.viewport import Viewport
from services.collection_item_service import CollectionItemService
from services.collection_service import CollectionService
from settings import (
    USER_EMAIL,
    USER_FIRST_NAME,
    USER_JWT_TOKEN,
    USER_LAST_NAME,
)


class CollectionIssuePage(StandardPage):
    """The series of a collection with the user's copies.

    Args:
        page: the Flet page.
        collection_id: the collection the series belongs to.
        issue_id: the series to show.
        collection_service: injected for tests; built from the stored JWT otherwise.
        item_service: injected for tests; built from the stored JWT otherwise.
    """

    SWIPE_THRESHOLD: float = 64.0

    def __init__(
        self,
        page: ft.Page,
        collection_id: int,
        issue_id: int,
        collection_service: Optional[CollectionService] = None,
        item_service: Optional[CollectionItemService] = None,
    ) -> None:
        super().__init__(page=page)

        self._collection_id: int = collection_id
        self._issue_id: int = issue_id
        self._collection_service: Optional[CollectionService] = collection_service
        self._item_service: Optional[CollectionItemService] = item_service
        self._collection_name: Optional[str] = None
        self._back_route: Optional[str] = self._read_back_route(
            page, collection_id
        )
        self._valuation_back: bool = bool(
            self._back_route
            and self._back_route.startswith(
                f"{URLs.Frontend.collections}/{collection_id}/valuation/"
            )
        )
        self._series_crumb: int = 3 if self._valuation_back else 2
        self._condition_types: list = []
        self._locations: list = []
        self._cards: list[CollectionStampCard] = []
        self._compact: bool = not self.viewport.is_desktop
        self._header_section: Optional[IssueHeaderSection] = None
        self._specs_grid: Optional[IssueSpecsGrid] = None
        self._info_card: Optional[IssueInfoCard] = None
        self._info_sheet: Optional[FormSheet] = None
        self._stamps_head_box: Optional[ft.Container] = None
        self._lang: str = get_language()
        #: How many copies of the series the collection holds, for the question.
        self._owned_copies: int = 0
        #: Horizontal swipe tracking on touch screens.
        self._swipe_start_x: Optional[float] = None
        self._swipe_delta: float = 0.0
        self.header = self.set_app_header(AppHeader())
        self._menu: IconButton = IconButton(
            icon=ft.Icons.MENU,
            bgcolor=DARK_BLUE_GREY,
            on_click=self.menu_clicked,
            viewport=self.viewport,
        )
        #: The path lives in the header (plan D1); the last step is the series.
        crumb_parts: list[tuple[str, Optional[Callable]]] = [
            (_("collections.title"), self._go_collections),
            (
                CollectionNames.get(collection_id) or "",
                self._go_collections_parent,
            ),
        ]
        if self._valuation_back:
            crumb_parts.append((_("collections.valuation"), self._go_back_to_valuation))
        crumb_parts.append(("", None))
        self._crumbs: HeaderCrumbs = HeaderCrumbs(crumb_parts)
        self._crumbs.apply_viewport(self.viewport)
        self.header.apply_viewport(self.viewport)
        self.header.add_left(self._menu)
        # The path takes the middle, which is the space that stretches, so the
        # long names truncate instead of growing the bar.
        self.header.center_area.alignment = ft.MainAxisAlignment.START
        self.header.add_center(self._crumbs)

        self.drawer = self.build_drawer()

        #: Where the series sits in the collection's list, and the two arrows.
        self._neighbours: dict = {}
        #: `[` and `]` walk the collection's list, as in DataDesk. A copy's form
        #: and an open dialog keep their keys.
        self.main_page.on_keyboard_event = self._on_key
        self._position_text: ft.Text = ft.Text(
            "", size=FONT_SIZE_XS, color=GREY_700
        )
        self._previous_button: ft.IconButton = ft.IconButton(
            icon=ft.Icons.CHEVRON_LEFT,
            tooltip=_("collections.previous_series"),
            on_click=self._go_previous,
        )
        self._next_button: ft.IconButton = ft.IconButton(
            icon=ft.Icons.CHEVRON_RIGHT,
            tooltip=_("collections.next_series"),
            on_click=self._go_next,
        )
        self._remove_button: ActionIcon = ActionIcon(
            icon=ft.Icons.DELETE,
            tooltip=_("collections.remove_series"),
            hover_color=ft.Colors.RED_700,
            on_click=self._ask_remove_series,
        )
        self._readonly_badge: ft.Container = self._badge()
        self._loading: ft.ProgressBar = ft.ProgressBar(color=SKY_BLUE, visible=False)
        self._error_text: ft.Text = ft.Text(
            _("collections.load_failed"), size=FONT_SIZE_DEFAULT, color=GREY_700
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
        self._error_box: ft.Column = ft.Column(
            controls=[self._error_text, self._retry_button],
            spacing=8,
            tight=True,
            visible=False,
        )
        self._empty_text: ft.Text = ft.Text(
            _("collections.empty_stamps"), size=FONT_SIZE_DEFAULT, color=GREY_700
        )
        self._empty_text.visible = False
        self._summary_text: ft.Text = ft.Text(
            "", size=FONT_SIZE_DEFAULT, color=GREY_700
        )
        self._cards_row: ft.ResponsiveRow = ft.ResponsiveRow(
            controls=[], spacing=16, run_spacing=16
        )
        #: The cards are the only thing that scrolls: the header, the compact card
        #: and the `Stamps` head stay fixed, and the gutter lives on this list.
        self._stamps_list: ft.ListView = ft.ListView(
            padding=ft.Padding.only(right=self.viewport.scroll_gutter),
            controls=[self._empty_text, self._cards_row],
            expand=True,
            scroll=ft.ScrollMode.AUTO,
            spacing=16,
        )
        self._detail_box: ft.Column = ft.Column(
            controls=[],
            spacing=12,
            visible=False,
            expand=True,
            opacity=0.0,
            animate_opacity=180,
            scroll=ft.ScrollMode.AUTO if self._compact else None,
            horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
        )

        # Flet rejects a GestureDetector with no handler, so the three handlers
        # are always wired; `_can_swipe` turns them off on desktop and while a
        # copy is being edited or a dialog is open.
        self._swipe_detector: ft.GestureDetector = ft.GestureDetector(
            content=self._detail_box,
            expand=True,
            visible=False,
            on_horizontal_drag_start=self._on_swipe_start,
            on_horizontal_drag_update=self._on_swipe_update,
            on_horizontal_drag_end=self._on_swipe_end,
        )
        self.content_area = ft.Container(
            expand=True,
            content=ft.Column(
                controls=[
                    self._loading,
                    self._error_box,
                    self._swipe_detector,
                ],
                expand=True,
                spacing=16,
            ),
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
        self._apply_action_sizes(self.viewport)
        self._apply_edit_mode_controls(EditMode.is_editing)
        page.run_task(self.read_prefs)

    def on_edit_mode_changed(self, editing: bool) -> None:
        """Show or hide the detail's editing actions in place."""
        self._apply_edit_mode_controls(editing)

    def _apply_edit_mode_controls(self, editing: bool) -> None:
        """Apply the mode to the remove-series bin and every stamp card."""
        self._remove_button.visible = editing
        for card in self._cards:
            card.apply_edit_mode(editing)

    def on_viewport_changed(self, viewport: Viewport) -> None:
        """Reflow the shell and the detail when the layout class changes.

        Args:
            viewport: the new classified viewport.
        """
        self.header.apply_viewport(viewport)
        self._crumbs.apply_viewport(viewport)
        self.drawer.apply_viewport(viewport)
        self._menu.apply_viewport(viewport)
        TouchTarget.apply_button(self._retry_button, viewport)
        self._apply_action_sizes(viewport)
        if viewport.is_desktop and self._info_sheet is not None:
            if self._info_sheet.is_open:
                self._info_sheet.close()
        if self._header_section is not None:
            self._header_section.apply_viewport(viewport)
        for card in self._cards:
            card.apply_viewport(viewport)
        self._apply_detail_layout(viewport)

    def _apply_action_sizes(self, viewport: Viewport) -> None:
        """Give the series actions touch targets on phones/tablets."""
        compact = not viewport.is_desktop
        for button in (self._previous_button, self._next_button):
            button.width = TOUCH_TARGET if compact else None
            button.height = TOUCH_TARGET if compact else None
        TouchTarget.apply_icon(self._remove_button, viewport)

    def _apply_detail_layout(self, viewport: Optional[Viewport] = None) -> None:
        """Use one detail scroll on touch and only the stamps list on desktop."""
        current = viewport or self.viewport
        self._compact = not current.is_desktop
        self._detail_box.scroll = (
            ft.ScrollMode.AUTO if self._compact else None
        )
        if (
            self._header_section is None
            or self._specs_grid is None
            or self._info_card is None
            or self._stamps_head_box is None
        ):
            return
        if self._compact:
            self._stamps_list.controls = []
            self._detail_box.controls = [
                self._header_section,
                self._info_card,
                self._stamps_head_box,
                self._empty_text,
                self._cards_row,
            ]
            return
        self._stamps_list.padding = ft.Padding.only(
            right=current.scroll_gutter
        )
        self._stamps_list.controls = [self._empty_text, self._cards_row]
        self._detail_box.controls = [
            self._header_section,
            self._specs_grid,
            self._stamps_head_box,
            self._stamps_list,
        ]

    # ------------------------------------------------------------------
    # Layout
    # ------------------------------------------------------------------

    def _action_controls(self) -> list:
        """The arrows, the counter and the bin, in their reading order."""
        return [
            self._previous_button,
            self._position_text,
            self._next_button,
            self._remove_button,
        ]

    def _badge(self) -> ft.Container:
        """Says the catalogue half is read-only.

        The label is the short one because it shares the date line with the series'
        actions (plan D2b, C); the full sentence travels in the tooltip.
        """
        return ft.Container(
            content=ft.Text(
                _("collections.catalogue_readonly_short"),
                size=FONT_SIZE_XS,
                color=AMBER_INK,
            ),
            tooltip=_("collections.catalogue_readonly"),
            padding=ft.Padding.symmetric(horizontal=10, vertical=4),
            bgcolor=AMBER_BG,
            border_radius=CARD_BORDER_RADIUS,
        )

    def _stamps_head(self) -> ft.Container:
        """`Stamps` and the summary, as the mockup's section head.

        The alignment is `CENTER` on purpose: `BASELINE` needs a `textBaseline`
        that Flet does not send, and Flutter reacts by collapsing the page and
        painting the content offset upwards, with nothing in the log.
        """
        return ft.Container(
            margin=ft.Margin.only(top=14),
            content=ft.Row(
                controls=[
                    ft.Text(
                        _("collections.stamps_section"),
                        size=FONT_SIZE_SMALL_HEADING,
                        weight=ft.FontWeight.BOLD,
                    ),
                    self._summary_text,
                ],
                spacing=12,
                run_spacing=4,
                wrap=True,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
            ),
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

        await self.load()

    async def load(self) -> None:
        """Load the collection's name, the references and the series."""
        await self._load_collection_name()
        if self._collection_name is None:
            return
        await self._load_references()
        await self._load_detail()

    async def _load_collection_name(self) -> None:
        """The collection's name, from the cache or from the overview list.

        Moving between series rebuilds this screen, and the name never changes: when
        it is known, asking for it again is a request that only repaints the same
        text a moment later.
        """
        remembered = CollectionNames.get(self._collection_id)
        if remembered:
            self._collection_name = remembered
            self._crumbs.set_text(1, remembered)
            return

        self._set_loading(True)
        self._error_box.visible = False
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
        row = next(
            (item for item in rows if int(item.get("id", 0)) == self._collection_id),
            None,
        )
        if row is None:
            await self.show_notification(
                _("collections.load_failed"), Severity.ERROR
            )
            await self.main_page.push_route(URLs.Frontend.collections)
            return

        self._collection_name = row.get("name") or ""
        CollectionNames.remember(self._collection_id, self._collection_name)
        self._crumbs.set_text(1, self._collection_name)
        self.main_page.update()

    async def _load_references(self) -> None:
        """The conditions and locations the two selects offer."""
        if self._item_service is None:
            return

        conditions = await self._item_service.get_condition_types()
        if conditions is not None and conditions.status_code == 200:
            self._condition_types = conditions.json().get("data") or []

        locations = await self._item_service.get_locations()
        if locations is not None and locations.status_code == 200:
            self._locations = locations.json().get("data") or []

    async def _load_detail(self) -> None:
        """Fetch and paint the series with its stamps."""
        if self._item_service is None:
            self._show_error()
            return

        self._set_loading(True)
        self._error_box.visible = False
        self.main_page.update()

        response = await self._item_service.get_issue(
            self._collection_id, self._issue_id
        )

        if response is None or response.status_code not in (200, 403, 404):
            self._set_loading(False)
            self._show_error()
            return
        if response.status_code == 403:
            self._set_loading(False)
            await self._expire_session()
            return
        if response.status_code == 404:
            self._set_loading(False)
            await self.main_page.push_route(
                f"{URLs.Frontend.collections}/{self._collection_id}"
            )
            return

        self._render(response.json().get("data") or {})

    def _set_loading(self, loading: bool) -> None:
        """Say a request is running without moving what is on screen.

        The rule is the shared one (`StandardPage.show_loading`): the thin bar
        only while the body is blank, and the body faded when there is already a
        series on screen — which is every move between series.
        """
        self.show_loading(
            self._loading, self._detail_box, loading, self._detail_box.visible
        )

    def _render(self, detail: dict) -> None:
        """Paint the read-only series and its stamp cards."""
        issue = detail.get("issue") or {}
        stamps = detail.get("stamps") or []
        summary = detail.get("summary") or {}
        self._lang = get_language()

        self._crumbs.set_text(self._series_crumb, issue.get("name") or "")
        self._owned_copies = int(summary.get("owned") or 0)
        self._neighbours = detail.get("neighbours") or {}
        self.__paint_neighbours()
        self._summary_text.value = self.summary_label(
            int(summary.get("owned") or 0),
            int(summary.get("total") or 0),
            summary.get("paid"),
            self._lang,
        )

        self._cards = [
            self._card(stamp, issue) for stamp in stamps
        ]
        self._cards_row.controls = self._cards
        self._empty_text.visible = not stamps
        self._header_section = IssueHeaderSection(
            issue,
            self._lang,
            hide_action_icons=True,
            subtitle_trailing=[self._readonly_badge],
            subtitle_actions=self._action_controls(),
            badges_in_subtitle=True,
            hide_name=True,
            viewport=self.viewport,
        )
        self._specs_grid = IssueSpecsGrid(issue, compact=True)
        self._info_card = IssueInfoCard(issue, on_open=self._open_info_sheet)
        self._info_sheet = FormSheet(
            self.main_page,
            IssueSpecsGrid(issue, compact=True),
            title=_("collections.full_record"),
        )
        self._stamps_head_box = self._stamps_head()
        self._apply_detail_layout()
        # A cold load arrives from a blank body, so the series is painted once at
        # zero and then fades in; a move between series arrives faded to 0.5 and
        # only comes back up (the rule the series list follows, see
        # `StandardPage.show_loading`).
        first_paint = not self._detail_box.visible
        self._detail_box.visible = True
        self._swipe_detector.visible = True
        if first_paint:
            self._detail_box.opacity = 0.0
            self.main_page.update()
        self._set_loading(False)
        self.main_page.update()

    def _card(self, stamp: dict, issue: dict) -> CollectionStampCard:
        """One stamp card, with the issue's year for the picture's path.

        The cards sit two per row from `lg` (the mockup's 980px breakpoint) and
        one per row below it. `col` is the only thing the grid needs; the card
        itself carries no width.
        """
        prepared = dict(stamp, issue_year=issue.get("year"))
        card = CollectionStampCard(
            self.main_page,
            prepared,
            self._lang,
            condition_types=self._condition_types,
            locations=self._locations,
            on_save=self._save_item,
            on_add=self._add_item,
            on_remove=self._remove_item,
            on_changed=self._refresh_summary,
            viewport=self.viewport,
        )
        card.apply_edit_mode(EditMode.is_editing)
        card.col = {
            ft.ResponsiveRowBreakpoint.XS: 12,
            ft.ResponsiveRowBreakpoint.LG: 6,
        }
        return card

    @staticmethod
    def summary_label(owned: int, total: int, paid, lang: str) -> str:
        """`3 of 5 stamps · Paid €315.00`, from the locale keys."""
        progress = _(
            "collections.progress",
            owned=fmt_number(owned, lang, zero="0"),
            total=fmt_number(total, lang, zero="0"),
        )
        return f"{progress} · {_('collections.paid')}: {fmt_currency(paid, lang)}"

    def __paint_neighbours(self) -> None:
        """Enable the arrows the list allows and write `3 / 14` between them."""
        if not self._neighbours:
            self._position_text.value = ""
            self._previous_button.visible = False
            self._next_button.visible = False
            return

        self._position_text.value = _(
            "collections.position_of",
            position=fmt_number(
                int(self._neighbours.get("position") or 0), self._lang, zero="0"
            ),
            total=fmt_number(
                int(self._neighbours.get("total") or 0), self._lang, zero="0"
            ),
        )
        self._previous_button.visible = True
        self._next_button.visible = True
        self._previous_button.disabled = self._neighbours.get("previous") is None
        self._next_button.disabled = self._neighbours.get("next") is None

    def _go_previous(self, event: Optional[ft.ControlEvent] = None) -> None:
        """Open the series before this one in the collection's list."""
        previous = self._neighbours.get("previous")
        if previous is not None:
            self.main_page.run_task(self.__push_series, int(previous))

    def _go_next(self, event: Optional[ft.ControlEvent] = None) -> None:
        """Open the series after this one in the collection's list."""
        following = self._neighbours.get("next")
        if following is not None:
            self.main_page.run_task(self.__push_series, int(following))

    def _can_swipe(self) -> bool:
        """Whether the detail may respond to a horizontal swipe."""
        if not self._compact or not self._detail_box.visible:
            return False
        if any(card.editing for card in self._cards):
            return False
        return not Dialogs.is_open(self.main_page)

    def _on_swipe_start(self, event: ft.DragStartEvent) -> None:
        """Begin tracking a horizontal swipe over the detail."""
        self._swipe_start_x = None
        self._swipe_delta = 0.0
        if not self._can_swipe():
            return
        position = getattr(event, "local_position", None)
        x = getattr(position, "x", None)
        if isinstance(x, (int, float)):
            self._swipe_start_x = float(x)

    def _on_swipe_update(self, event: ft.DragUpdateEvent) -> None:
        """Track how far the finger has travelled horizontally."""
        if self._swipe_start_x is None:
            return
        position = getattr(event, "local_position", None)
        x = getattr(position, "x", None)
        if isinstance(x, (int, float)):
            self._swipe_delta = float(x) - self._swipe_start_x

    def _on_swipe_end(self, event: Optional[ft.DragEndEvent] = None) -> None:
        """Open the next or previous series after a long enough swipe."""
        delta = self._swipe_delta
        started = self._swipe_start_x is not None
        self._swipe_start_x = None
        self._swipe_delta = 0.0
        if not started or not self._can_swipe():
            return
        if delta <= -self.SWIPE_THRESHOLD:
            self._go_next()
        elif delta >= self.SWIPE_THRESHOLD:
            self._go_previous()

    def _on_key(self, event: ft.KeyboardEvent) -> None:
        """`[` and `]` walk the series and `Esc` goes back, as in DataDesk.

        The brackets are taken with modifiers because a Spanish keyboard types
        them with AltGr (Ctrl+Alt). What keeps its keys is the cursor: an open
        copy's form, or any dialog on screen. `Esc` closes the dialog first and
        only then leaves the screen.
        """
        if event.key == "Escape":
            if any(card.editing for card in self._cards):
                return
            if Dialogs.close(self.main_page):
                return
            self._back_to_series()
            return

        if any(card.editing for card in self._cards):
            return
        if Dialogs.is_open(self.main_page):
            return
        if event.key == "]":
            self._go_next()
        elif event.key == "[":
            self._go_previous()

    def _back_to_series(self) -> None:
        """Leave for the valuation screen that opened this series, if it did."""
        target = (
            self._back_route
            or f"{URLs.Frontend.collections}/{self._collection_id}"
        )
        self.main_page.run_task(self.main_page.push_route, target)

    async def __push_series(self, issue_id: int) -> None:
        """Navigate to another series of the same collection."""
        await self.main_page.push_route(self.series_route(issue_id))

    def series_route(self, issue_id: int) -> str:
        """The path of one series of this collection, keeping the way back."""
        route = (
            f"{URLs.Frontend.collections}/{self._collection_id}/issues/{issue_id}"
        )
        if self._back_route:
            route += "?" + urlencode({"back": self._back_route})
        return route

    async def _go_back_to_valuation(self, event: ft.ControlEvent) -> None:
        """Return to the valuation screen that opened this series."""
        if self._back_route:
            await self.main_page.push_route(self._back_route)

    def takes_route(self, route: str) -> bool:
        """Whether this screen can show `route` without being rebuilt.

        Moving between the series of one collection changes a parameter, not the
        screen: the header, the breadcrumb and the drawer stay where they are and
        only the body is fetched again. Any other route — another collection, a
        list — belongs to somebody else and gets its own view.
        """
        ids = RouteResolver.detail_ids(route)
        if ids is None:
            return False
        collection_id, issue_id = ids
        return (
            collection_id == self._collection_id
            and issue_id != self._issue_id
        )

    async def open_route(self, route: str) -> None:
        """Show the series `route` names in the same frame.

        The route has already moved (`push_route` is what brought us here, so the
        history, the back button and a reload all agree with the screen). What
        changes is the body: it fades, the new series arrives and it comes back up,
        which is what the series list does when a filter runs.
        """
        ids = RouteResolver.detail_ids(route)
        if ids is None:
            return
        self._issue_id = ids[1]
        self.route = route
        await self._load_detail()
        if self._detail_box.visible:
            await self._scroll_stamps_to_top()

    async def _scroll_stamps_to_top(self) -> None:
        """Start the new series at the top of its scroll area.

        Desktop scrolls only the stamps list; phones/tablets scroll the whole
        detail back to the series header. The scroll goes to the control, and a
        view that is not the page's own has nothing to scroll: Flet raises and
        there is no position to reset.
        """
        target = self._detail_box if self._compact else self._stamps_list
        try:
            await target.scroll_to(offset=0)
        except RuntimeError:
            return

    def _refresh_summary(self) -> None:
        """Recompute the summary from the cards, after a write."""
        owned = sum(1 for card in self._cards if card.item is not None)
        prices = [
            float(card.item.get("price_paid"))
            for card in self._cards
            if card.item is not None and card.item.get("price_paid") is not None
        ]
        paid = sum(prices) if prices else None
        self._summary_text.value = self.summary_label(
            owned, len(self._cards), paid, self._lang
        )
        self.main_page.update()

    def _open_info_sheet(self) -> None:
        """Open the full catalogue record in the phone/tablet bottom sheet."""
        if self._compact and self._info_sheet is not None:
            self._info_sheet.show()

    def _ask_remove_series(self, event: ft.ControlEvent = None) -> None:
        """Ask once before the series leaves the collection."""
        if not EditMode.is_editing or self._item_service is None:
            return
        RemoveSeriesDialog(
            self.main_page,
            self._item_service,
            self._collection_id,
            self._issue_id,
            name=self._crumbs.text(self._series_crumb),
            count=self._owned_copies,
            on_removed=self._after_remove,
            on_forbidden=self._session_expired,
        ).show()

    def _after_remove(self, deleted: int) -> None:
        """Say what left and go back to the collection's list."""
        self.main_page.run_task(self._say_removed, deleted)

    async def _say_removed(self, deleted: int) -> None:
        await self.show_notification(
            _("collections.series_removed", count=deleted), Severity.SUCCESS
        )
        await self.main_page.push_route(
            f"{URLs.Frontend.collections}/{self._collection_id}"
        )

    def _show_error(self) -> None:
        """Show the message and the retry button."""
        self._error_box.visible = True
        self._detail_box.visible = False
        self._swipe_detector.visible = False
        self._empty_text.visible = False
        self.main_page.update()

    # ------------------------------------------------------------------
    # Writes
    # ------------------------------------------------------------------

    async def _save_item(
        self, stamp: dict, item_id: int, payload: dict
    ) -> Optional[dict]:
        """Save the six fields and return what the API wrote."""
        if not EditMode.is_editing or self._item_service is None:
            return None
        self._set_loading(True)
        self.main_page.update()
        try:
            response = await self._item_service.update_item(item_id, payload)
        finally:
            self._set_loading(False)
            self.main_page.update()

        if response is None or response.status_code not in (200, 403):
            await self.show_notification(
                _("collections.save_failed"), Severity.ERROR
            )
            return None
        if response.status_code == 403:
            await self._expire_session()
            return None
        return response.json().get("data")

    async def _add_item(self, stamp: dict) -> Optional[dict]:
        """Add the user's copy of one stamp."""
        if not EditMode.is_editing or self._item_service is None:
            return None
        self._set_loading(True)
        self.main_page.update()
        try:
            response = await self._item_service.add_item(
                self._collection_id, int(stamp.get("id") or 0)
            )
        finally:
            self._set_loading(False)
            self.main_page.update()

        if response is None:
            await self.show_notification(
                _("collections.save_failed"), Severity.ERROR
            )
            return None
        if response.status_code == 403:
            await self._expire_session()
            return None
        if response.status_code == 409:
            # The page was stale: load the series again and show the copy.
            await self._load_detail()
            return None
        if response.status_code != 201:
            await self.show_notification(
                _("collections.save_failed"), Severity.ERROR
            )
            return None
        return response.json().get("data")

    async def _remove_item(self, item_id: int) -> bool:
        """Remove the copy; True when the API deleted it."""
        if not EditMode.is_editing or self._item_service is None:
            return False
        self._set_loading(True)
        self.main_page.update()
        try:
            response = await self._item_service.delete_item(item_id)
        finally:
            self._set_loading(False)
            self.main_page.update()

        if response is None or response.status_code not in (200, 403):
            await self.show_notification(
                _("collections.delete_failed"), Severity.ERROR
            )
            return False
        if response.status_code == 403:
            await self._expire_session()
            return False
        return True

    # ------------------------------------------------------------------
    # Navigation
    # ------------------------------------------------------------------

    @staticmethod
    def _read_back_route(page: ft.Page, collection_id: int) -> Optional[str]:
        """The list/valuation route that opened this detail, when it is ours."""
        query = parse_qs(urlsplit(getattr(page, "route", "") or "").query)
        token = (query.get("back") or [""])[0]
        route = CollectionListState.decode_route(token) if token else ""
        base = f"{URLs.Frontend.collections}/{collection_id}"
        if (
            route == base
            or route.startswith(base + "?")
            or route.startswith(base + "/valuation/")
        ):
            return route
        return None

    async def _go_collections(self, event: ft.ControlEvent) -> None:
        """Back to the overview."""
        await self.main_page.push_route(URLs.Frontend.collections)

    async def _go_collections_parent(self, event: ft.ControlEvent) -> None:
        """Back to this collection's series with its filters/loaded state."""
        route = (
            self._back_route
            if self._back_route and not self._valuation_back
            else f"{URLs.Frontend.collections}/{self._collection_id}"
        )
        await self.main_page.push_route(route)

    def _retry(self, event: ft.ControlEvent) -> None:
        """Load the screen again after an error."""
        self.main_page.run_task(self.load)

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
