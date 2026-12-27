"""Adding stamps to a collection from the catalogue (plan step C4).

The dialog that opens the door of a collection: it searches the catalogue, shows one
row per series with how much of it the collection already holds, unfolds a series to
add one stamp, and adds a whole year from the footer when a single year is filtered.
Every write goes through the bulk endpoint of C1 — one request per action, never a
loop of adds — and the dialog stays open afterwards, saying what happened, so a
collection can be filled without opening it again.

A series is added in a second step: the condition, the location and the quantity are
chosen once, and the paid price of each stamp is its face value in euros (pesetas
converted); the step previews the copies and writes them complete in one request.

It follows the shapes of the C4 dialog: the house `TextField` for the filters, the
chevron to unfold a row, and `PrimaryButton`/`DefaultButton` for the actions.
"""

from __future__ import annotations

import asyncio
import os
from decimal import Decimal
from typing import Callable, Optional

import flet as ft

from components.buttons.busy_button import BusyButton
from components.buttons.default_button import DefaultButton
from components.buttons.link_button import LinkButton
from components.buttons.primary_button import PrimaryButton
from components.buttons.touch_target import TouchTarget
from components.colors import DARK_IMG_BG, GREY_700, RED, ROW_BORDER
from components.constants import (
    CARD_BORDER_RADIUS,
    FONT_SIZE_DEFAULT,
    FONT_SIZE_SMALL_HEADING,
    FONT_SIZE_XS,
)
from components.form.dialogs.dialog_size import DialogSize
from components.form.dropdown import Dropdown
from components.form.text_field import TextField
from components.table.column_def import fmt_date, fmt_number, fmt_price
from components.text.label_text import LabelText
from core.base_ui import BaseUI
from core.money import Money
from core.names import LocalizedName
from core.translations import _, get_language
from services.catalogue_service import CatalogueService
from services.collection_item_service import CollectionItemService
from settings import ASSETS_DIR, IMAGE_DIR, NO_STAMP

#: The status codes that mean the write happened.
SUCCESS = (200, 201)
FORBIDDEN = 403
#: How long the dialog waits after a keystroke before asking the catalogue.
DEBOUNCE_DELAY = 0.3
#: Series per request. A year can hold more than a dialog should list at once.
PAGE_SIZE = 20
#: The most stamps one write may carry, the endpoint's cap: over it, nothing is
#: written. A year can reach it, so the step says so before the write.
MAX_STAMPS = 500
#: How many stamps the values step lists. The write still covers the whole scope:
#: a series of 400 is reviewed from its count and a sample, not from 400 rows.
PREVIEW_LIMIT = 100


class AddStampsDialog(BaseUI):
    """Search the catalogue and add stamps, a series or a whole year.

    Args:
        page: the Flet page, where the dialog is opened.
        service: the catalogue service, already carrying the token.
        collection_id: the collection the copies go into.
        collection_name: its name, for the title.
        on_added: called with `(created, skipped)` after each write, so the screen
            behind can reload.
        on_forbidden: called when the token is no longer valid.
    """

    WIDTH: int = 900
    FILTER_COLUMNS: dict[str, dict] = {
        "name": {"xs": 12, "sm": 6, "md": 8},
        "from": {"xs": 6, "sm": 3, "md": 2},
        "to": {"xs": 6, "sm": 3, "md": 2},
    }
    VALUE_COLUMNS: dict[str, dict] = {
        "condition": {"xs": 12, "sm": 6, "md": 5},
        "location": {"xs": 12, "sm": 6, "md": 5},
        "quantity": {"xs": 12, "sm": 12, "md": 2},
    }

    def __init__(
        self,
        page: ft.Page,
        service: CatalogueService,
        collection_id: int,
        collection_name: str = "",
        on_added: Optional[Callable[[int, int], None]] = None,
        on_forbidden: Optional[Callable[[], None]] = None,
        item_service: Optional[CollectionItemService] = None,
    ) -> None:
        super().__init__()
        self.page = page
        self._service = service
        self._item_service = item_service
        self._collection_id = collection_id
        self._collection_name = collection_name
        self._on_added = on_added
        self._on_forbidden = on_forbidden
        self._lang: str = get_language()
        self._size: DialogSize = DialogSize(page=page)
        self._viewport = self._size.viewport
        self._phone: bool = self._viewport.is_phone

        self._dialog: Optional[ft.AlertDialog] = None

        #: What the search found, in the order it came.
        self._issues: list[dict] = []
        #: How many pages of twenty the list shows, asked for together on a reload.
        self._pages: int = 1
        self._has_more: bool = False
        #: Stamps of the year the footer offers, or None when no single year is set.
        self._year: Optional[int] = None
        self._year_stamps: Optional[int] = None
        #: The stamps each year has, counted once per year.
        self._year_counts: dict[int, int] = {}

        self._name_task: Optional[asyncio.Task] = None
        self._year_task: Optional[asyncio.Task] = None
        #: The stamps of each series by id, apart from the rows: a reload must not
        #: lose an unfolded series, nor paint it twice from two stale rows.
        self._details: dict[int, dict] = {}
        #: The series whose stamps are shown, by id.
        self._open_ids: set[int] = set()
        #: The series whose stamps are being read, so a double click asks once.
        self._pending_ids: set[int] = set()
        #: The rows on screen by series id, to repaint one without the others.
        self._rows: dict[int, ft.Column] = {}

        #: The values step: a series or a year, and the copies it will create.
        self._values_scope: str = "issue"
        self._values_issue: Optional[dict] = None
        self._values_year: Optional[int] = None
        #: The stamps of the year being added, owned or not, for the cap.
        self._year_total: int = 0
        self._year_owned: int = 0
        self._values_stamps: list[dict] = []
        self._values_prices: dict[int, Optional[Decimal]] = {}
        self._values_use_face: bool = True
        self._condition_types: list[dict] = []
        self._locations: list[dict] = []

        self._name_field: TextField = TextField(
            label=_("collections.filter_series"),
            hint_text=_("collections.filter_name"),
            on_change=self._on_name_change,
            expand=False,
        )
        self._from_field: TextField = self._year_field(
            "collections.filter_from_year", self.FILTER_COLUMNS["from"]
        )
        self._to_field: TextField = self._year_field(
            "collections.filter_to_year", self.FILTER_COLUMNS["to"]
        )
        self._name_field.col = self.FILTER_COLUMNS["name"]

        self._status: ft.Text = ft.Text(
            "", size=FONT_SIZE_XS, color=GREY_700, visible=False
        )
        self._error: ft.Text = ft.Text(
            "", size=FONT_SIZE_XS, color=RED, visible=False
        )
        self._results: ft.ListView = ft.ListView(
            controls=[],
            spacing=8,
            padding=ft.Padding.only(right=10),
            expand=True,
            #: The rows are replaced in place when a series unfolds; building them
            #: on demand made the client keep an old row (or paint it twice).
            build_controls_on_demand=False,
        )
        #: The list is bounded so a page of twenty does not push the actions away,
        #: and padded so the floating scrollbar does not paint over the rows.
        self._results_box: ft.Container = ft.Container(
            height=self.__results_height(), content=self._results
        )
        self._empty: ft.Text = ft.Text(
            _("collections.empty_series"), size=FONT_SIZE_DEFAULT, color=GREY_700
        )
        self._empty.visible = False
        self._load_more: DefaultButton = self.__touch_button(
            DefaultButton(
                text=_("collections.load_more"),
                on_click=self._load_next,
                expand=False,
            )
        )
        self._load_more.visible = False
        self._year_button: PrimaryButton = self.__touch_button(
            PrimaryButton(
                text=_("collections.add_every_stamp", year=0, count=0),
                on_click=self._add_year,
                expand=False,
            )
        )
        self._year_button.visible = False
        self._year_hint: ft.Text = ft.Text("", size=FONT_SIZE_XS, color=GREY_700)
        self._footer_hint: ft.Text = ft.Text(
            _("collections.add_stamps_hint"),
            size=FONT_SIZE_XS,
            color=GREY_700,
        )

        #: The values step: the four choices every copy of the series shares.
        self._values_back: LinkButton = LinkButton(
            "‹ " + _("collections.back_to_series"),
            on_click=self._back_to_list,
            size=FONT_SIZE_XS,
            underline=False,
        )
        self._values_title: ft.Text = ft.Text(
            "",
            size=FONT_SIZE_SMALL_HEADING,
            weight=ft.FontWeight.BOLD,
            max_lines=1,
            overflow=ft.TextOverflow.ELLIPSIS,
        )
        self._values_meta: ft.Text = ft.Text(
            "", size=FONT_SIZE_XS, color=GREY_700
        )
        self._values_condition: Dropdown = Dropdown(
            label=_("collections.condition"), options=[], expand=True, disabled=True
        )
        self._values_location: Dropdown = Dropdown(
            label=_("collections.location"), options=[], expand=True, disabled=True
        )
        self._values_quantity: TextField = TextField(
            label=_("collections.quantity"),
            value="1",
            expand=False,
            keyboard_type=ft.KeyboardType.NUMBER,
            on_change=self._on_quantity_change,
        )
        self._values_condition.col = self.VALUE_COLUMNS["condition"]
        self._values_location.col = self.VALUE_COLUMNS["location"]
        self._values_quantity.col = self.VALUE_COLUMNS["quantity"]
        self._values_fields: ft.ResponsiveRow = ft.ResponsiveRow(
            controls=[
                self._values_condition,
                self._values_location,
                self._values_quantity,
            ],
            spacing=12,
            run_spacing=8,
            vertical_alignment=ft.CrossAxisAlignment.END,
        )
        self._values_face: ft.Switch = ft.Switch(
            value=True,
            label=_("collections.price_from_face"),
            on_change=self._on_face_change,
        )
        self._values_note: ft.Text = ft.Text(
            _("collections.face_value_note"), size=FONT_SIZE_XS, color=GREY_700
        )
        self._values_header: ft.Row = ft.Row(
            controls=[],
            spacing=8,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
        )
        self.__configure_values_header()
        self._values_list: ft.ListView = ft.ListView(
            controls=[],
            spacing=2,
            height=self.__values_height(),
            padding=ft.Padding.only(right=8),
            build_controls_on_demand=False,
        )
        #: The preview list is swapped for a new control on every render: refilling
        #: the same `ListView` left stale rows on the client (a three-stamp series
        #: came back with five).
        self._values_list_box: ft.Container = ft.Container(
            height=self.__values_height(), content=self._values_list
        )
        self._values_more: ft.Text = ft.Text(
            "", size=FONT_SIZE_XS, color=GREY_700, visible=False
        )
        self._values_error: ft.Text = ft.Text(
            "", size=FONT_SIZE_XS, color=RED, visible=False
        )
        self._values_summary: ft.Text = ft.Text(
            "", size=FONT_SIZE_XS, color=GREY_700
        )
        self._values_add: PrimaryButton = self.__touch_button(
            PrimaryButton(
                text=_("collections.add_copies"),
                on_click=self._schedule_write_values,
                expand=False,
            )
        )
        self._values_footer: ft.Control = self.__values_footer()
        self._values_box: ft.Column = ft.Column(
            controls=[
                ft.Row(
                    controls=[self._values_back, ft.Container(expand=True)],
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                ),
                ft.Column(
                    controls=[self._values_title, self._values_meta],
                    spacing=0,
                    tight=True,
                ),
                self._values_fields,
                self._values_face,
                self._values_note,
                self._values_header,
                self._values_list_box,
                self._values_more,
                self._values_error,
                self._values_footer,
            ],
            spacing=12,
            tight=True,
        )
        self._values_content: ft.Container = ft.Container(
            width=self.__dialog_width(), content=self._values_box
        )
        #: The browse column, kept to come back to it from the values step.
        self._browse_content: Optional[ft.Container] = None

    # ------------------------------------------------------------------
    # Opening
    # ------------------------------------------------------------------

    def show(self) -> None:
        """Open the dialog and run the first search."""
        width = self.__dialog_width()
        self._results_box.height = self.__results_height()
        self._values_content.width = width
        self._browse_content = ft.Container(
            width=width,
            content=ft.Column(
                controls=[
                    self.__subtitle(),
                    self.__filters(),
                    self._error,
                    self._results_box,
                    self._empty,
                    self._load_more,
                    self.__footer(),
                ],
                spacing=12,
                tight=True,
            ),
        )
        self._dialog = ft.AlertDialog(
            modal=True,
            title=ft.Text(
                _("collections.add_stamps_title"),
                size=20,
                font_family="Roboto-Bold",
            ),
            bgcolor=ft.Colors.WHITE,
            content=self._browse_content,
            shape=ft.RoundedRectangleBorder(radius=CARD_BORDER_RADIUS),
            inset_padding=self._size.inset_padding(),
        )
        self.page.overlay.append(self._dialog)
        self._dialog.open = True
        self.page.update()
        self.page.run_task(self._search)

    def __footer(self) -> ft.Control:
        """The hint or the counts, and the actions: stacked on phones."""
        cancel = self.__touch_button(
            DefaultButton(
                text=_("collections.cancel"),
                on_click=self._close,
                expand=False,
            )
        )
        if self._phone:
            hints = ft.Column(
                controls=[
                    self._footer_hint,
                    self._year_hint,
                    self._status,
                ],
                spacing=2,
                tight=True,
            )
            actions = ft.Column(
                controls=[cancel, self._year_button],
                spacing=8,
                tight=True,
                horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
            )
            return ft.Column(
                controls=[hints, actions],
                spacing=10,
                tight=True,
                horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
            )
        return ft.Row(
            controls=[
                self._footer_hint,
                self._year_hint,
                self._status,
                ft.Container(expand=True),
                cancel,
                self._year_button,
            ],
            spacing=10,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
        )

    def __subtitle(self) -> ft.Text:
        """`The catalogue, into Test.` — where the copies go."""
        name = (self._collection_name or "").strip()
        text = (
            _("collections.add_stamps_into", name=name)
            if name
            else _("collections.add_stamps_hint")
        )
        return ft.Text(text, size=FONT_SIZE_XS, color=GREY_700)

    def __dialog_width(self) -> int:
        """The dialog content width on this viewport."""
        return self._size.width(self.WIDTH)

    def __touch_button(self, button: ft.Control) -> ft.Control:
        """Give dialog actions a 44 px height on touch viewports."""
        return TouchTarget.apply_button(button, self._viewport)

    def __touch_icon(self, button: ft.Control) -> ft.Control:
        """Give dialog icon actions a 44 px hit area on touch viewports."""
        if not self._viewport.is_desktop:
            TouchTarget.apply_icon(button, self._viewport, desktop=40)
        return button

    def __results_height(self) -> int:
        """The results list height, capped so the whole dialog fits on screen."""
        reserved = 460 if self._phone else 320
        return self._size.height(360, reserved=reserved, minimum=140)

    def __values_height(self) -> int:
        """The preview list height, capped so the values step fits on screen."""
        reserved = 600 if self._phone else 300
        return self._size.height(250, reserved=reserved, minimum=100)

    def __filters(self) -> ft.ResponsiveRow:
        """The two filters of the screen behind, in a responsive row."""
        return ft.ResponsiveRow(
            controls=[self._name_field, self._from_field, self._to_field],
            spacing={"xs": 8, "sm": 8, "md": 12},
            run_spacing=8,
            vertical_alignment=ft.CrossAxisAlignment.END,
        )

    def __configure_values_header(self) -> None:
        """The preview header: three columns on phone, four on wider screens."""
        if self._phone:
            self._values_header.controls = [
                ft.Container(width=36),
                LabelText(
                    _("collections.stamp_column"), bold=True, expand=True
                ),
                ft.Container(
                    width=80,
                    alignment=ft.Alignment.CENTER_RIGHT,
                    content=LabelText(_("collections.paid"), bold=True),
                ),
            ]
            return
        self._values_header.controls = [
            ft.Container(width=36),
            LabelText(
                _("collections.stamp_column"), bold=True, expand=True
            ),
            ft.Container(
                width=110,
                content=LabelText(
                    _("collections.face_value_column"), bold=True
                ),
            ),
            ft.Container(
                width=110,
                alignment=ft.Alignment.CENTER_RIGHT,
                content=LabelText(_("collections.paid"), bold=True),
            ),
        ]

    def __values_footer(self) -> ft.Control:
        """The preview summary and actions: summary above actions on phone."""
        cancel = self.__touch_button(
            DefaultButton(
                text=_("collections.cancel"),
                on_click=self._close,
                expand=False,
            )
        )
        if self._phone:
            return ft.Column(
                controls=[
                    self._values_summary,
                    ft.Row(
                        controls=[cancel, self._values_add],
                        spacing=10,
                        alignment=ft.MainAxisAlignment.END,
                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    ),
                ],
                spacing=8,
                tight=True,
                horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
            )
        return ft.Row(
            controls=[
                self._values_summary,
                ft.Container(expand=True),
                cancel,
                self._values_add,
            ],
            spacing=10,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
        )

    def _year_field(self, label_key: str, col: Optional[dict] = None) -> TextField:
        """One year box: a number, sized by the responsive grid."""
        field = TextField(
            label=_(label_key),
            on_change=self._on_year_change,
            expand=False,
            keyboard_type=ft.KeyboardType.NUMBER,
        )
        if col is not None:
            field.col = col
        return field

    # ------------------------------------------------------------------
    # Searching
    # ------------------------------------------------------------------

    async def _on_name_change(self, event: ft.ControlEvent) -> None:
        """Debounce the name filter."""
        if self._name_task is not None:
            self._name_task.cancel()
        self._name_task = asyncio.create_task(self._search_after_debounce())

    async def _on_year_change(self, event: ft.ControlEvent) -> None:
        """Debounce the two year boxes."""
        if self._year_task is not None:
            self._year_task.cancel()
        self._year_task = asyncio.create_task(self._search_after_debounce())

    async def _search_after_debounce(self) -> None:
        """Ask the catalogue once the typing stops."""
        await asyncio.sleep(DEBOUNCE_DELAY)
        await self._search()

    async def _search(self) -> None:
        """Read the first page of what the filters name."""
        self._pages = 1
        self._error.visible = False
        await self.load()

    async def load(self) -> bool:
        """Fetch what the filters name and replace the list with it.

        The list asks for `20 × pages` series in one request instead of appending
        a page to what it already paints: a reload after a write cannot then keep
        stale rows — or the same series twice — from the list it had before.

        Returns:
            True when the list was painted, False on a refusal or a network error.
        """
        self._year = self.year_of(self._from_field.value, self._to_field.value)

        response = await self._service.search_issues(
            self._collection_id,
            page=1,
            page_size=PAGE_SIZE * self._pages,
            name=(self._name_field.value or "").strip(),
            year=self.year_filter(self._from_field.value, self._to_field.value),
            sort_by="date",
            order="asc",
        )

        if response is None or response.status_code not in (200, FORBIDDEN):
            self.__show_error(_("collections.load_failed"))
            return False
        if response.status_code == FORBIDDEN:
            self._forbidden()
            return False

        data = response.json().get("data") or {}
        self._issues = data.get("issues") or []
        self._has_more = bool((data.get("pagination") or {}).get("has_more"))

        await self.__count_year()
        self._render()
        self.__update_year_action()
        return True

    async def __count_year(self) -> None:
        """How many stamps the year the boxes name has, if they name one.

        The page in hand is filtered (and a page of twenty), so it cannot answer
        that: the year is asked on its own, with `pageSize=0` and no name filter,
        and its `total_stamps` are added up. One request per year: the answer does
        not change while the dialog is open.
        """
        if self._year is None:
            self._year_stamps = None
            return
        if self._year not in self._year_counts:
            if not await self.__read_year(self._year):
                self._year_stamps = None
                return
        self._year_stamps = self._year_counts[self._year]

    async def __read_year(self, year: int) -> bool:
        """Ask how many stamps a year has and keep the answer."""
        response = await self._service.search_issues(
            self._collection_id,
            page=1,
            page_size=0,
            name="",
            year=f"{year}-{year}",
            sort_by="date",
            order="asc",
        )
        if response is None or response.status_code != 200:
            return False

        rows = (response.json().get("data") or {}).get("issues") or []
        self._year_counts[year] = sum(
            int(issue.get("total_stamps") or 0) for issue in rows
        )
        return True

    def _render(self) -> None:
        """Paint the rows and the empty state.

        A new `ListView` each time, as with the preview: refilling the one on
        screen left the client's old rows behind after a search or a write.
        """
        self._rows = {}
        for issue in self._issues:
            self._rows[int(issue.get("id") or 0)] = self.__row(issue)
        self._results = ft.ListView(
            controls=[
                self._rows[int(issue.get("id") or 0)]
                for issue in self._issues
            ],
            spacing=8,
            padding=ft.Padding.only(right=10),
            expand=True,
            build_controls_on_demand=False,
        )
        self._results_box.content = self._results
        self._empty.visible = not self._issues
        self._load_more.visible = self._has_more
        self.page.update()

    def _paint_row(self, issue_id: int) -> None:
        """Repaint one row where it sits, leaving the rest of the list alone."""
        for index, issue in enumerate(self._issues):
            if int(issue.get("id") or 0) != issue_id:
                continue
            row = self.__row(issue)
            self._rows[issue_id] = row
            self._results.controls[index] = row
            self.page.update()
            return

    @staticmethod
    def year_filter(from_value: Optional[str], to_value: Optional[str]) -> str:
        """The `year` parameter from the two boxes, as the screen behind builds it."""
        start = AddStampsDialog.__year(from_value)
        end = AddStampsDialog.__year(to_value)

        if start is not None and end is not None:
            return f"{start}-{end}"
        if start is not None:
            return f"{start}-"
        if end is not None:
            return f"-{end}"
        return ""

    @staticmethod
    def year_of(from_value: Optional[str], to_value: Optional[str]) -> Optional[int]:
        """The one year the boxes name, or None when they name none or two.

        One box is enough: `From 1852` lists everything from 1852 on, and the
        footer's action still says which year it adds, so typing the same year
        twice just to reach it is not required.
        """
        start = AddStampsDialog.__year(from_value)
        end = AddStampsDialog.__year(to_value)
        if start is not None and end is not None and start != end:
            return None
        return start if start is not None else end

    @staticmethod
    def __year(value: Optional[str]) -> Optional[int]:
        """One box as a year, or None when it is empty or not a number."""
        text = (value or "").strip()
        if not text.isdigit():
            return None
        return int(text)

    async def _load_next(self, event: ft.ControlEvent) -> None:
        """Show one more page of twenty, replacing the list with all of them."""
        if not self._has_more:
            return
        self._pages += 1
        if not await self.load():
            self._pages -= 1

    # ------------------------------------------------------------------
    # One row of the catalogue
    # ------------------------------------------------------------------

    def __row(self, issue: dict) -> ft.Control:
        """One series: cover, identity, what is held and what can be done."""
        total = int(issue.get("total_stamps") or 0)
        owned = int(issue.get("owned_stamps") or 0)
        missing = max(0, total - owned)
        issue_id = int(issue.get("id") or 0)
        expanded = issue_id in self._open_ids

        chevron = self.__touch_icon(
            ft.IconButton(
                icon=(
                    ft.Icons.KEYBOARD_ARROW_UP
                    if expanded
                    else ft.Icons.KEYBOARD_ARROW_DOWN
                ),
                tooltip=_(
                    "collections.hide_stamps"
                    if expanded
                    else "collections.show_stamps"
                ),
                on_click=lambda event, row=issue: self.page.run_task(
                    self._toggle, row
                ),
            )
        )
        button = self.__add_series_button(issue, missing)
        if self._phone:
            row_content: ft.Control = ft.Column(
                controls=[
                    ft.Row(
                        controls=[
                            self.__cover(issue),
                            self.__identity(issue),
                            chevron,
                        ],
                        spacing=10,
                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    ),
                    ft.Row(
                        controls=[
                            ft.Container(
                                content=self.__held(owned, total),
                                expand=True,
                            ),
                            button,
                        ],
                        spacing=8,
                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    ),
                ],
                spacing=6,
                tight=True,
            )
        else:
            row_content = ft.Row(
                controls=[
                    self.__cover(issue),
                    self.__identity(issue),
                    self.__held(owned, total),
                    chevron,
                    button,
                ],
                spacing=12,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
            )
        controls: list[ft.Control] = [
            ft.Container(
                bgcolor=ft.Colors.WHITE,
                border=ft.Border.all(1, ROW_BORDER),
                border_radius=CARD_BORDER_RADIUS,
                padding=ft.Padding.symmetric(horizontal=12, vertical=8),
                content=row_content,
            )
        ]
        if expanded:
            controls.append(self.__stamps(issue_id))
        return ft.Column(
            controls=controls,
            spacing=6,
            tight=True,
            key=f"issue-{issue_id}",
        )

    def __cover(self, issue: dict) -> ft.Container:
        """The series' picture, or the plate."""
        cover = issue.get("cover") or {}
        source = self.__picture(cover.get("year"), cover.get("code"))
        return ft.Container(
            width=48,
            height=44,
            bgcolor=DARK_IMG_BG,
            border=ft.Border.all(1, ROW_BORDER),
            border_radius=4,
            alignment=ft.Alignment.CENTER,
            content=ft.Image(
                src=source, width=42, height=38, fit=ft.BoxFit.CONTAIN
            ),
        )

    @staticmethod
    def __picture(year, code) -> str:
        """The picture of a cover, or the placeholder."""
        if year is not None and code:
            path = os.path.join(IMAGE_DIR, str(year), f"{code}.webp")
            if os.path.exists(path):
                return os.path.join(
                    os.path.relpath(IMAGE_DIR, ASSETS_DIR),
                    str(year),
                    f"{code}.webp",
                )
        return NO_STAMP

    def __identity(self, issue: dict) -> ft.Column:
        """The date, the name and what kind of series it is."""
        where = " · ".join(
            part
            for part in (issue.get("country"), issue.get("stamp_type"))
            if part
        )
        return ft.Column(
            controls=[
                ft.Text(
                    f"{issue.get('year') or ''} · "
                    f"{fmt_date(issue.get('date') or '', self._lang)}",
                    size=FONT_SIZE_XS,
                    color=GREY_700,
                ),
                ft.Text(
                    issue.get("name") or "",
                    size=FONT_SIZE_SMALL_HEADING,
                    weight=ft.FontWeight.BOLD,
                    max_lines=1,
                    overflow=ft.TextOverflow.ELLIPSIS,
                ),
                ft.Text(
                    where,
                    size=FONT_SIZE_XS,
                    color=GREY_700,
                    max_lines=1,
                    overflow=ft.TextOverflow.ELLIPSIS,
                ),
            ],
            spacing=0,
            tight=True,
            expand=True,
        )

    @staticmethod
    def __held(owned: int, total: int) -> ft.Text:
        """`2 of 5 in this collection`."""
        lang = get_language()
        return ft.Text(
            _(
                "collections.held_of",
                owned=fmt_number(owned, lang, zero="0"),
                total=fmt_number(total, lang, zero="0"),
            ),
            size=FONT_SIZE_XS,
            color=GREY_700,
        )

    def __add_series_button(self, issue: dict, missing: int) -> ft.Control:
        """`Add the series`, `Add the missing 2` or `Already complete`."""
        if missing == 0:
            button = DefaultButton(
                text=_("collections.already_complete"), expand=False
            )
            button.disabled = True
            return self.__touch_button(button)

        text = (
            _("collections.add_the_series")
            if missing == int(issue.get("total_stamps") or 0)
            else _("collections.add_the_missing", count=missing)
        )
        button = DefaultButton(
            text=text,
            on_click=None,
            expand=False,
        )
        button.on_click = (
            lambda event, row=issue, count=missing:
            self.page.run_task(
                self._add_issue, row, count, getattr(event, "control", None)
            )
        )
        return self.__touch_button(button)

    def __stamps(self, issue_id: int) -> ft.Control:
        """The stamps of an unfolded series, one card each.

        A wrapping row, not a `GridView`: that grid is a scrollable of its own
        inside the list that already scrolls, and its fixed height clipped the
        cards — a card of one stamp could paint nothing of itself. The row lays
        every card out and the list takes the scroll.
        """
        detail = self._details.get(issue_id) or {}
        stamps = detail.get("stamps") or []
        return ft.Row(
            controls=[self.__stamp(stamp) for stamp in stamps],
            wrap=True,
            spacing=10,
            run_spacing=10,
        )

    def __stamp(self, stamp: dict) -> ft.Control:
        """One stamp: plate, name, face value and colour, and its action."""
        owned = stamp.get("item") is not None
        return ft.Container(
            key=f"stamp-{int(stamp.get('id') or 0)}",
            width=156,
            bgcolor=ft.Colors.WHITE,
            border=ft.Border.all(1, ROW_BORDER),
            border_radius=CARD_BORDER_RADIUS,
            padding=8,
            content=ft.Column(
                controls=[
                    ft.Container(
                        height=64,
                        bgcolor=DARK_IMG_BG,
                        border_radius=4,
                        alignment=ft.Alignment.CENTER,
                        content=ft.Image(
                            src=self.__picture(
                                stamp.get("issue_year"), stamp.get("fesofi_code")
                            ),
                            height=60,
                            fit=ft.BoxFit.CONTAIN,
                        ),
                    ),
                    ft.Text(
                        stamp.get("name") or "",
                        size=FONT_SIZE_XS,
                        weight=ft.FontWeight.W_600,
                        max_lines=1,
                        overflow=ft.TextOverflow.ELLIPSIS,
                        text_align=ft.TextAlign.CENTER,
                    ),
                    ft.Text(
                        " · ".join(
                            part
                            for part in (
                                stamp.get("face_value"),
                                ", ".join(stamp.get("colors") or []),
                            )
                            if part
                        ),
                        size=FONT_SIZE_XS,
                        color=GREY_700,
                        max_lines=1,
                        overflow=ft.TextOverflow.ELLIPSIS,
                        text_align=ft.TextAlign.CENTER,
                    ),
                    (
                        ft.Text(
                            _("collections.in_this_collection"),
                            size=FONT_SIZE_XS,
                            color=ft.Colors.GREEN_700,
                            weight=ft.FontWeight.W_600,
                            text_align=ft.TextAlign.CENTER,
                        )
                        if owned
                        else self.__touch_button(
                            DefaultButton(
                                text=_("collections.add_one"),
                                on_click=lambda event, row=stamp: self.page.run_task(
                                    self._add_stamp,
                                    row,
                                    getattr(event, "control", None),
                                ),
                                expand=False,
                            )
                        )
                    ),
                ],
                spacing=6,
                tight=True,
                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            ),
        )

    async def _toggle(self, issue: dict) -> None:
        """Open or close the stamps of one series, reading them the first time."""
        issue_id = int(issue.get("id") or 0)
        if issue_id in self._open_ids:
            self._open_ids.discard(issue_id)
            self._paint_row(issue_id)
            return
        if issue_id in self._details:
            self._open_ids.add(issue_id)
            self._paint_row(issue_id)
            return
        if issue_id in self._pending_ids:
            return

        self._pending_ids.add(issue_id)
        try:
            response = await self._service.get_issue(
                self._collection_id, issue_id
            )
        finally:
            self._pending_ids.discard(issue_id)
        if response is None or response.status_code not in (200, FORBIDDEN):
            self.__show_error(_("collections.load_failed"))
            return
        if response.status_code == FORBIDDEN:
            self._forbidden()
            return

        self._details[issue_id] = self.__detail(response)
        self._open_ids.add(issue_id)
        self._paint_row(issue_id)

    @staticmethod
    def __detail(response) -> dict:
        """The series payload, with the issue's year on every stamp.

        The stamp payload carries no year, and the picture is `<year>/<code>`:
        the detail's issue is where it comes from, as the series screen does.
        """
        detail = response.json().get("data") or {}
        year = (detail.get("issue") or {}).get("year")
        for stamp in detail.get("stamps") or []:
            stamp["issue_year"] = year
        return detail

    # ------------------------------------------------------------------
    # Writing
    # ------------------------------------------------------------------

    async def _add_issue(
        self,
        issue: dict,
        count: int,
        button: Optional[ft.Control] = None,
    ) -> None:
        """Open the values step for the missing stamps of a series.

        The row's `count` is what the search said was missing; the step reads the
        series and counts again, because the catalogue may have moved since.
        """
        if button is not None:
            BusyButton.start(button, self.page)
        try:
            await self._open_values(issue)
        finally:
            if button is not None:
                BusyButton.stop(button, self.page)

    async def _open_values(self, issue: dict) -> None:
        """Read the series and show the values its copies will share."""
        issue_id = int(issue.get("id") or 0)
        self._values_scope = "issue"
        self._values_issue = issue
        self._values_year = None
        self._values_error.visible = False
        await self._ensure_references()

        detail = self._details.get(issue_id)
        if detail is None:
            response = await self._service.get_issue(
                self._collection_id, issue_id
            )
            if response is None or response.status_code not in (200, FORBIDDEN):
                self.__show_error(_("collections.load_failed"))
                return
            if response.status_code == FORBIDDEN:
                self._forbidden()
                return
            detail = self.__detail(response)
            self._details[issue_id] = detail

        self.__prepare_values(detail.get("stamps") or [])

    async def _open_year_values(self, year: int) -> None:
        """Read the year and show the values its copies will share."""
        self._values_scope = "year"
        self._values_issue = None
        self._values_year = year
        self._year_total = 0
        self._year_owned = 0
        self._values_error.visible = False
        await self._ensure_references()

        response = await self._service.get_year(self._collection_id, year)
        if response is None or response.status_code not in (200, FORBIDDEN):
            self.__show_error(_("collections.load_failed"))
            return
        if response.status_code == FORBIDDEN:
            self._forbidden()
            return

        data = response.json().get("data") or {}
        stamps = data.get("stamps") or []
        for stamp in stamps:
            stamp["issue_year"] = year
        summary = data.get("summary") or {}
        self._year_total = int(summary.get("total") or len(stamps))
        self._year_owned = int(summary.get("owned") or 0)
        self.__prepare_values(stamps)

    def __prepare_values(self, stamps: list[dict]) -> None:
        """Keep the missing stamps and their prices, and show the step."""
        self._values_stamps = [
            stamp for stamp in stamps if stamp.get("item") is None
        ]
        self._values_prices = {
            int(stamp.get("id") or 0): Money.from_face_value(
                stamp.get("face_value") or ""
            )
            for stamp in self._values_stamps
        }
        self._render_values()
        if self._dialog is not None:
            self._dialog.content = self._values_content
            self._dialog.update()

    async def _ensure_references(self) -> None:
        """Read the conditions and locations once, for the two selects."""
        if self._item_service is None:
            return

        if not self._condition_types:
            response = await self._item_service.get_condition_types()
            if response is not None and response.status_code == 200:
                self._condition_types = response.json().get("data") or []
                self._values_condition.options = [
                    ft.dropdown.Option(
                        key=str(row["id"]),
                        text=LocalizedName.of(row, self._lang),
                    )
                    for row in sorted(
                        self._condition_types,
                        key=lambda row: LocalizedName.key(row, self._lang),
                    )
                ]
                self._values_condition.disabled = not self._condition_types

        if not self._locations:
            response = await self._item_service.get_locations()
            if response is not None and response.status_code == 200:
                self._locations = response.json().get("data") or []
                self._values_location.options = [
                    ft.dropdown.Option(
                        key=str(row["id"]),
                        text=LocalizedName.of(row, self._lang),
                    )
                    for row in sorted(
                        self._locations,
                        key=lambda row: LocalizedName.key(row, self._lang),
                    )
                ]
                self._values_location.disabled = not self._locations

    def _back_to_list(self, event: Optional[ft.ControlEvent] = None) -> None:
        """Leave the values step without writing anything."""
        if self._dialog is not None and self._browse_content is not None:
            self._values_error.visible = False
            self._dialog.content = self._browse_content
            self._dialog.update()

    def _schedule_write_values(self, event: ft.ControlEvent) -> None:
        """Schedule the write: a sync handler must not return a coroutine."""
        self.page.run_task(self._write_values, event)

    async def _write_values(self, event: Optional[ft.ControlEvent] = None) -> None:
        """Write the series or the year with the values the step collected."""
        if self._values_scope == "year" and self._values_year is None:
            return
        if self._values_scope == "issue" and self._values_issue is None:
            return
        if self.__over_cap():
            return

        valid, quantity = self.__values_quantity()
        if not valid:
            return

        prices = {}
        if self._values_use_face:
            factor = quantity or 1
            prices = {
                stamp_id: f"{price * factor:.3f}"
                for stamp_id, price in self._values_prices.items()
                if price is not None
            }

        condition = self.__selected(self._values_condition)
        location = self.__selected(self._values_location)
        BusyButton.start(self._values_add, self.page)
        try:
            if self._values_scope == "year":
                year = int(self._values_year or 0)
                written = await self.__write(
                    lambda: self._service.add_year(
                        self._collection_id,
                        year,
                        condition_type=condition,
                        location=location,
                        quantity=quantity,
                        prices=prices,
                    ),
                    after=self.__forget_all,
                )
            else:
                issue_id = int((self._values_issue or {}).get("id") or 0)
                written = await self.__write(
                    lambda: self._service.add_issue(
                        self._collection_id,
                        issue_id,
                        condition_type=condition,
                        location=location,
                        quantity=quantity,
                        prices=prices,
                    ),
                    after=lambda: self.__mark_series(issue_id),
                )
        finally:
            BusyButton.stop(self._values_add, self.page)
        if written:
            self._back_to_list()

    def __value_row(self, stamp: dict) -> ft.Control:
        """One stamp of the preview: name, face value and the price it will get."""
        stamp_id = int(stamp.get("id") or 0)
        price = self._values_prices.get(stamp_id)
        paid = (
            price * self.__quantity()
            if self._values_use_face and price is not None
            else None
        )
        thumb = ft.Container(
            width=36,
            height=32,
            bgcolor=DARK_IMG_BG,
            border_radius=4,
            alignment=ft.Alignment.CENTER,
            content=ft.Image(
                src=self.__picture(
                    stamp.get("issue_year"), stamp.get("fesofi_code")
                ),
                height=28,
                fit=ft.BoxFit.CONTAIN,
            ),
        )
        name = ft.Text(
            stamp.get("name") or "",
            size=13,
            weight=ft.FontWeight.W_600,
            max_lines=1,
            overflow=ft.TextOverflow.ELLIPSIS,
        )
        face_value = stamp.get("face_value") or "—"
        paid_text = ft.Text(
            fmt_price(paid, self._lang) if paid is not None else "—",
            size=FONT_SIZE_XS,
            color=GREY_700 if paid is None else None,
            weight=ft.FontWeight.W_600 if paid is not None else None,
        )
        if self._phone:
            paid_box = ft.Container(
                width=80,
                alignment=ft.Alignment.CENTER_RIGHT,
                content=paid_text,
            )
            name_column = ft.Column(
                controls=[
                    name,
                    ft.Text(
                        f"{_('stamps.face_value')} {face_value}",
                        size=FONT_SIZE_XS,
                        color=GREY_700,
                        max_lines=1,
                        overflow=ft.TextOverflow.ELLIPSIS,
                    ),
                ],
                spacing=0,
                tight=True,
                expand=True,
            )
            row_controls: list[ft.Control] = [thumb, name_column, paid_box]
        else:
            name.expand = True
            row_controls = [
                thumb,
                name,
                ft.Container(
                    width=110,
                    content=ft.Text(
                        face_value,
                        size=FONT_SIZE_XS,
                        color=GREY_700,
                        max_lines=1,
                        overflow=ft.TextOverflow.ELLIPSIS,
                    ),
                ),
                ft.Container(
                    width=110,
                    alignment=ft.Alignment.CENTER_RIGHT,
                    content=paid_text,
                ),
            ]
        return ft.Container(
            key=f"preview-{stamp_id}",
            padding=ft.Padding.symmetric(horizontal=4, vertical=5),
            content=ft.Row(
                controls=row_controls,
                spacing=8,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
            ),
        )

    def __values_quantity(self) -> tuple[bool, Optional[int]]:
        """The quantity, or the error the step shows when it is not a count."""
        text = (self._values_quantity.value or "").strip()
        if not text:
            return True, None
        try:
            quantity = int(text)
        except ValueError:
            self.__values_error(_("collections.invalid_quantity"))
            return False, None
        if quantity < 1:
            self.__values_error(_("collections.invalid_quantity"))
            return False, None
        return True, quantity

    def __quantity(self) -> int:
        """The factor the preview multiplies by; an invalid box reads as one."""
        text = (self._values_quantity.value or "").strip()
        try:
            value = int(text)
        except ValueError:
            return 1
        return value if value >= 1 else 1

    def _on_quantity_change(self, event: ft.ControlEvent) -> None:
        """Repaint the prices when the quantity changes: the paid one is a total."""
        self._render_values()

    def _render_values(self) -> None:
        """Paint the series or the year, the prices and the counts of the step."""
        if self._values_scope == "year":
            self.__render_year_head()
        else:
            self.__render_issue_head()

        height = self.__values_height()
        self._values_list = ft.ListView(
            controls=[
                self.__value_row(stamp)
                for stamp in self._values_stamps[:PREVIEW_LIMIT]
            ],
            spacing=2,
            height=height,
            padding=ft.Padding.only(right=8),
            build_controls_on_demand=False,
        )
        self._values_list_box.height = height
        self._values_list_box.content = self._values_list
        extra = max(0, len(self._values_stamps) - PREVIEW_LIMIT)
        self._values_more.visible = extra > 0
        self._values_more.value = (
            _("collections.more_copies", count=extra) if extra else ""
        )

        priced = (
            sum(
                1
                for price in self._values_prices.values()
                if price is not None
            )
            if self._values_use_face
            else 0
        )
        self._values_summary.value = _(
            "collections.copies_summary",
            priced=priced,
            unpriced=len(self._values_stamps) - priced,
        )
        over_cap = self.__over_cap()
        self._values_add.disabled = not self._values_stamps or over_cap
        self._values_error.visible = not self._values_stamps or over_cap
        if over_cap:
            self._values_error.value = _(
                "collections.too_many_stamps",
                total=fmt_number(self.__cap_total(), self._lang, zero="0"),
                limit=fmt_number(MAX_STAMPS, self._lang, zero="0"),
            )
        elif not self._values_stamps:
            self._values_error.value = _("collections.already_complete")
        if self._dialog is not None:
            self._dialog.update()

    def __cap_total(self) -> int:
        """How many stamps the scope names, owned ones included."""
        if self._values_scope == "year":
            return self._year_total
        return int((self._values_issue or {}).get("total_stamps") or 0)

    def __over_cap(self) -> bool:
        """Whether the scope names more stamps than one write may carry."""
        return self.__cap_total() > MAX_STAMPS

    def __render_issue_head(self) -> None:
        """The series' name, where it is and how many copies the step creates."""
        issue = self._values_issue or {}
        parts = [
            str(part)
            for part in (issue.get("year"), issue.get("country"))
            if part
        ]
        parts.append(
            _("collections.stamps_to_add", count=len(self._values_stamps))
        )
        self._values_title.value = issue.get("name") or ""
        self._values_meta.value = " · ".join(parts)
        self._values_back.content.value = "‹ " + _("collections.back_to_series")

    def __render_year_head(self) -> None:
        """The year, how much of it is held and how many copies the step creates."""
        self._values_title.value = str(self._values_year or "")
        self._values_meta.value = " · ".join(
            [
                _(
                    "collections.held_of",
                    owned=fmt_number(self._year_owned, self._lang, zero="0"),
                    total=fmt_number(self._year_total, self._lang, zero="0"),
                ),
                _(
                    "collections.stamps_to_add",
                    count=len(self._values_stamps),
                ),
            ]
        )
        self._values_back.content.value = "‹ " + _(
            "collections.back_to_catalogue"
        )

    @staticmethod
    def __selected(dropdown: Dropdown) -> Optional[int]:
        """The id a select holds, or None when nothing was chosen."""
        return int(dropdown.value) if dropdown.value else None

    def _on_face_change(self, event: ft.ControlEvent) -> None:
        """Paint or clear the converted prices when the switch moves."""
        self._values_use_face = bool(self._values_face.value)
        self._render_values()

    async def _add_stamp(
        self, stamp: dict, button: Optional[ft.Control] = None
    ) -> None:
        """Add one stamp."""
        stamp_id = int(stamp.get("id") or 0)
        if button is not None:
            BusyButton.start(button, self.page)
        try:
            await self.__write(
                lambda: self._service.add_stamps(self._collection_id, [stamp_id]),
                after=lambda: self.__mark_stamp(stamp_id),
            )
        finally:
            if button is not None:
                BusyButton.stop(button, self.page)

    async def _add_year(self, event: ft.ControlEvent) -> None:
        """Open the values step for the year both boxes hold."""
        if self._year is None:
            return
        BusyButton.start(self._year_button, self.page)
        try:
            await self._open_year_values(self._year)
        finally:
            BusyButton.stop(self._year_button, self.page)

    async def __write(
        self,
        call: Callable,
        after: Optional[Callable[[], None]] = None,
    ) -> bool:
        """Run one write, paint what it answered and report it.

        Args:
            call: the write to await.
            after: what to do to the cached series once it is written, before the
                list is read again — a write changes what the catalogue holds, so
                a detail read before it is stale.

        Returns:
            True when the write happened, so the values step knows whether it can
            go back to the list; False on any refusal, which leaves the step open
            with its reason.
        """
        response = await call()

        if response is None:
            self.__show_error(_("collections.save_failed"))
            return False
        if response.status_code == FORBIDDEN:
            self._forbidden()
            return False
        if response.status_code not in SUCCESS:
            self.__show_error(self.__refusal(response))
            return False

        data = response.json().get("data") or {}
        created = int(data.get("created") or 0)
        skipped = int(data.get("skipped") or 0)
        priced = int(data.get("priced") or 0)
        message = (
            f"{_('collections.added_count', count=created)} · "
            f"{_('collections.skipped_count', count=skipped)}"
        )
        if priced:
            message += " · " + _("collections.priced_count", count=priced)
        self._status.value = message
        self._status.visible = True
        self._error.visible = False
        self._values_error.visible = False
        if after is not None:
            after()
        if self._on_added is not None:
            self._on_added(created, skipped)
        await self.load()
        return True

    def __mark_stamp(self, stamp_id: int) -> None:
        """Say the copy is in the collection in the series its grid shows."""
        for detail in self._details.values():
            for stamp in detail.get("stamps") or []:
                if (
                    int(stamp.get("id") or 0) == stamp_id
                    and stamp.get("item") is None
                ):
                    stamp["item"] = {}

    def __mark_series(self, issue_id: int) -> None:
        """Say every stamp of the series is in the collection."""
        detail = self._details.get(issue_id) or {}
        for stamp in detail.get("stamps") or []:
            if stamp.get("item") is None:
                stamp["item"] = {}

    def __forget_all(self) -> None:
        """Drop the cached series and every open row: a year touches many."""
        self._details.clear()
        self._open_ids.clear()

    @staticmethod
    def __refusal(response) -> str:
        """The first message the API sent, or a generic one."""
        try:
            errors = response.json().get("errors") or []
            if errors and isinstance(errors, list):
                message = errors[0].get("message")
                if message:
                    return str(message)
        except (ValueError, AttributeError, TypeError):
            pass
        return _("collections.save_failed")

    # ------------------------------------------------------------------
    # Footer, errors and closing
    # ------------------------------------------------------------------

    def __update_year_action(self) -> None:
        """Offer the year action only when both boxes hold the same year."""
        if self._year is None:
            self._year_button.visible = False
            self._year_hint.value = ""
            self._footer_hint.visible = True
        else:
            count = self._year_stamps or 0
            self._year_button.content.value = _(
                "collections.add_every_stamp",
                year=self._year,
                count=fmt_number(count, self._lang, zero="0"),
            )
            self._year_button.visible = True
            self._year_hint.value = _(
                "collections.stamps_found",
                series=fmt_number(len(self._issues), self._lang, zero="0"),
                stamps=fmt_number(count, self._lang, zero="0"),
            )
            self._footer_hint.visible = False
        self.page.update()

    def __show_error(self, message: str) -> None:
        """Say what went wrong without closing the dialog."""
        self._error.value = message
        self._error.visible = True
        self._values_error.value = message
        self._values_error.visible = True
        self.page.update()

    def __values_error(self, message: str) -> None:
        """Say what is wrong in the values step, keeping the step open."""
        self._values_error.value = message
        self._values_error.visible = True
        if self._dialog is not None:
            self._dialog.update()

    def _forbidden(self) -> None:
        """Close and let the page take the user to the login."""
        self._close()
        if self._on_forbidden is not None:
            self._on_forbidden()

    def _close(self, event: Optional[ft.ControlEvent] = None) -> None:
        """Close the dialog."""
        if self._dialog is not None:
            self._dialog.open = False
        self.page.update()
