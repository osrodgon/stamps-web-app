"""One stamp of a series with the user's copy (plan steps B4 and B5).

The card follows the mockup: a plate and the catalogue data on top, and the user's
copy underneath, separated by a hairline. The catalogue half is read-only —
codes, face value, colours and values — and the copy is the only part a normal
user can write.

The card never calls a service: it receives callbacks that return the item the API
saved (or None), and paints what came back. That keeps a refused write from leaving a
card that lies.
"""

from __future__ import annotations

import datetime
import os
from decimal import Decimal, InvalidOperation
from typing import Awaitable, Callable, Optional

import flet as ft

from components.buttons.action_icon import ActionIcon
from components.buttons.alert_button import AlertButton
from components.buttons.default_button import DefaultButton
from components.buttons.touch_target import TouchTarget
from components.colors import (
    DARK_IMG_BG,
    GREY_700,
    MINT_BG,
    MINT_INK,
    RED,
    ROW_BORDER,
    USED_BG,
    USED_INK,
)
from components.constants import (
    CARD_BORDER_RADIUS,
    ISSUE_ACTION_ICON_SIZE,
    SOFT_SHADOW_BLUR,
    SOFT_SHADOW_OPACITY,
    FONT_SIZE_DEFAULT,
    FONT_SIZE_SMALL_HEADING,
    FONT_SIZE_XS,
    TOUCH_TARGET,
)
from components.form.date_picker import DatePickerField
from components.form.dropdown import Dropdown
from components.form.text_field import TextField
from components.table.column_def import fmt_currency, fmt_date, fmt_price
from components.text.expandable_text import ExpandableText
from components.text.label_text import LabelText
from core.money import Money
from core.names import LocalizedName
from core.translations import _
from core.viewport import Viewport
from settings import ASSETS_DIR, IMAGE_DIR, NO_STAMP


SaveCallback = Callable[[dict, int, dict], Awaitable[Optional[dict]]]
AddCallback = Callable[[dict], Awaitable[Optional[dict]]]
RemoveCallback = Callable[[int], Awaitable[bool]]


class CollectionStampCard(ft.Container):
    """A stamp of the series and the user's copy of it.

    Args:
        page: the Flet page, for the date picker and the dialogs.
        stamp: the detail row (stamp fields plus `item` or None).
        lang: the active language.
        condition_types: the conditions the copy can have, from the API.
        locations: the places it can be stored in.
        on_save: called with (stamp, item id, fields); returns the saved item.
        on_add: called with the stamp; returns the new item, or None.
        on_remove: called with the item id; returns True when it was deleted.
        on_changed: called after the item changes, so the page updates the summary.
    """

    PLATE_SIZE: int = 176
    PHONE_PLATE_SIZE: int = 108
    TABLET_PLATE_SIZE: int = 128
    CELLS_PER_ROW: int = 5
    #: The copy block keeps the same height with and without a copy, so two
    #: cards side by side end at the same line.
    COPY_HEIGHT: int = 100
    #: The six form fields on the 12-column grid (phone, large phone, tablet+).
    FORM_COLUMNS: dict[str, dict] = {
        "condition": {"xs": 12, "sm": 6, "md": 4},
        "quantity": {"xs": 6, "sm": 6, "md": 4},
        "paid": {"xs": 6, "sm": 6, "md": 4},
        "date": {"xs": 12, "sm": 6, "md": 4},
        "location": {"xs": 12, "sm": 6, "md": 4},
        "note": {"xs": 12, "sm": 6, "md": 4},
    }

    def __init__(
        self,
        page: ft.Page,
        stamp: dict,
        lang: str,
        condition_types: Optional[list] = None,
        locations: Optional[list] = None,
        on_save: Optional[SaveCallback] = None,
        on_add: Optional[AddCallback] = None,
        on_remove: Optional[RemoveCallback] = None,
        on_changed: Optional[Callable[[], None]] = None,
        viewport: Optional[Viewport] = None,
    ) -> None:
        super().__init__()
        self._page: ft.Page = page
        self._stamp: dict = stamp
        self._lang: str = lang
        self._condition_types: list = condition_types or []
        self._locations: list = locations or []
        self._on_save: Optional[SaveCallback] = on_save
        self._on_add: Optional[AddCallback] = on_add
        self._on_remove: Optional[RemoveCallback] = on_remove
        self._on_changed: Optional[Callable[[], None]] = on_changed
        self._viewport: Viewport = viewport or Viewport.from_width(None)
        self._compact: bool = not self._viewport.is_desktop
        self._action_icons: list[ActionIcon] = []
        self._edit_mode: bool = True

        self._editing: bool = False
        self._busy: bool = False
        self._confirm_dialog: Optional[ft.AlertDialog] = None
        self._item: Optional[dict] = stamp.get("item")
        self._image: ft.Image = self.__picture_control()
        self._plate: ft.Container = self.__plate()
        self._data_column: ft.Column = self.__data_column()
        self._top_row: ft.Row = ft.Row(
            controls=[self._plate, self._data_column],
            spacing=12 if self._compact else 14,
            vertical_alignment=ft.CrossAxisAlignment.START,
        )
        self._copy_box: ft.Container = ft.Container(
            content=self.__copy_display(),
            height=None if self._compact else self.COPY_HEIGHT,
            border=ft.Border(top=ft.BorderSide(1, ROW_BORDER)),
            margin=ft.Margin.only(top=12),
            padding=ft.Padding.only(top=12),
        )
        self._form_grid: Optional[ft.ResponsiveRow] = None

        self.content = ft.Column(
            controls=[self._top_row, self._copy_box],
            spacing=0,
            tight=True,
        )
        self.padding = (
            ft.Padding.symmetric(horizontal=12, vertical=12)
            if self._compact
            else ft.Padding.symmetric(horizontal=16, vertical=14)
        )
        self.bgcolor = ft.Colors.WHITE
        self.border = ft.Border.all(1, ROW_BORDER)
        self.border_radius = CARD_BORDER_RADIUS
        self.shadow = ft.BoxShadow(
            blur_radius=SOFT_SHADOW_BLUR,
            color=ft.Colors.with_opacity(SOFT_SHADOW_OPACITY, ft.Colors.BLACK),
            offset=ft.Offset(0, 2),
        )
        self.__dim_copy()

    def apply_viewport(self, viewport: Viewport) -> None:
        """Reflow the plate, copy grid and touch targets for a new viewport.

        A copy being edited keeps its fields (the same widget objects and their
        values); only the layout around them changes.

        Args:
            viewport: the current viewport classification.
        """
        self._viewport = viewport
        self._compact = not viewport.is_desktop
        plate = self.__plate_size()
        self._plate.width = plate
        self._plate.height = plate
        self._image.width = plate - 8
        self._image.height = plate - 8
        self._top_row.spacing = 12 if self._compact else 14
        self.padding = (
            ft.Padding.symmetric(horizontal=12, vertical=12)
            if self._compact
            else ft.Padding.symmetric(horizontal=16, vertical=14)
        )
        self._copy_box.height = (
            None if self._editing or self._compact else self.COPY_HEIGHT
        )
        for icon in self._action_icons:
            self.__size_action(icon)
        if not self._editing:
            self._copy_box.content = self.__copy_display()
            self.__dim_copy()

    def apply_edit_mode(self, editing: bool) -> None:
        """Show or hide the copy actions without rebuilding the card.

        Entering view mode closes an open copy form so the stamp stays
        readable and the page can keep swiping and paging.

        Args:
            editing: whether edit mode is on.
        """
        self._edit_mode = bool(editing)
        if not self._edit_mode:
            self._editing = False
        self._render_copy()

    def __plate_size(self) -> int:
        """The plate size for the current viewport."""
        if self._viewport.is_phone:
            return self.PHONE_PLATE_SIZE
        if self._viewport.is_tablet:
            return self.TABLET_PLATE_SIZE
        return self.PLATE_SIZE

    # ------------------------------------------------------------------
    # Catalogue (read-only)
    # ------------------------------------------------------------------

    def __plate(self) -> ft.Container:
        """The dark plate behind the stamp picture."""
        size = self.__plate_size()
        return ft.Container(
            width=size,
            height=size,
            padding=4,
            bgcolor=DARK_IMG_BG,
            border_radius=CARD_BORDER_RADIUS,
            alignment=ft.Alignment.CENTER,
            content=self._image,
        )

    def __data_column(self) -> ft.Column:
        """The stamp's catalogue data beside the plate."""
        return ft.Column(
            controls=[
                ft.Text(
                    self._stamp.get("name") or "",
                    size=FONT_SIZE_SMALL_HEADING,
                    weight=ft.FontWeight.BOLD,
                    max_lines=1,
                    overflow=ft.TextOverflow.ELLIPSIS,
                ),
                self.__codes(),
                self.__data_line(
                    (
                        _("stamps.face_value"),
                        self._stamp.get("face_value") or "-",
                    ),
                    (
                        _("stamps.color"),
                        ", ".join(self._stamp.get("colors") or []) or "-",
                    ),
                ),
                self.__pills(),
                *(
                    [ExpandableText(description, max_lines=2)]
                    if (description := (self._stamp.get("description") or "").strip())
                    else []
                ),
            ],
            spacing=2,
            tight=True,
            expand=True,
        )

    def __picture_control(self) -> ft.Image:
        """The stamp's picture, or the placeholder."""
        year = self._stamp.get("issue_year")
        code = self._stamp.get("fesofi_code")
        source = NO_STAMP
        faded = True

        if year is not None and code:
            path = os.path.join(IMAGE_DIR, str(year), f"{code}.webp")
            if os.path.exists(path):
                source = os.path.join(
                    os.path.relpath(IMAGE_DIR, ASSETS_DIR), str(year), f"{code}.webp"
                )
                faded = False

        size = self.__plate_size() - 8
        return ft.Image(
            src=source,
            width=size,
            height=size,
            fit=ft.BoxFit.CONTAIN,
            opacity=0.55 if faded else 1,
        )

    def __codes(self) -> ft.Text:
        """`FESOFI 0001 · Edifil 1`, with the labels muted."""
        return ft.Text(
            max_lines=1,
            overflow=ft.TextOverflow.ELLIPSIS,
            spans=[
                ft.TextSpan(
                    "FESOFI ",
                    ft.TextStyle(color=GREY_700, size=FONT_SIZE_XS),
                ),
                ft.TextSpan(
                    f"{self._stamp.get('fesofi_code') or '-'} · ",
                    ft.TextStyle(size=FONT_SIZE_XS),
                ),
                ft.TextSpan(
                    "Edifil ",
                    ft.TextStyle(color=GREY_700, size=FONT_SIZE_XS),
                ),
                ft.TextSpan(
                    self._stamp.get("edifil_code") or "-",
                    ft.TextStyle(size=FONT_SIZE_XS),
                ),
            ],
        )

    @staticmethod
    def __data_line(*pairs: tuple[str, str]) -> ft.Text:
        """Muted labels and their values, on one line, as the mockup draws them.

        `Face value 3 pta · Color Multicolor` shares a line: two lines made the
        card taller than the drawing and pushed the description down.
        """
        spans: list[ft.TextSpan] = []
        for index, (key, value) in enumerate(pairs):
            if index:
                spans.append(
                    ft.TextSpan(" · ", ft.TextStyle(size=FONT_SIZE_XS))
                )
            spans.append(
                ft.TextSpan(
                    f"{key} ",
                    ft.TextStyle(color=GREY_700, size=FONT_SIZE_XS),
                )
            )
            spans.append(ft.TextSpan(str(value), ft.TextStyle(size=FONT_SIZE_XS)))
        text = ft.Text(spans=spans, max_lines=1, overflow=ft.TextOverflow.ELLIPSIS)
        text.tooltip = " · ".join(f"{key} {value}" for key, value in pairs)
        return text

    def __pills(self) -> ft.Row:
        """The catalogue values, as the mockup's pills."""
        return ft.Row(
            controls=[
                self.__pill(
                    _("stamps.mint"),
                    fmt_currency(self._stamp.get("market_value_mnh"), self._lang),
                    MINT_BG,
                    MINT_INK,
                ),
                self.__pill(
                    _("stamps.used"),
                    fmt_currency(self._stamp.get("market_value_used"), self._lang),
                    USED_BG,
                    USED_INK,
                ),
            ],
            spacing=8,
            run_spacing=6,
            wrap=True,
        )

    @staticmethod
    def __pill(label: str, value: str, background: str, ink: str) -> ft.Container:
        """One small coloured pill."""
        return ft.Container(
            content=ft.Text(
                f"{label} {value}",
                size=FONT_SIZE_XS,
                weight=ft.FontWeight.W_600,
                color=ink,
            ),
            padding=ft.Padding.symmetric(horizontal=8, vertical=2),
            bgcolor=background,
            border_radius=6,
        )

    # ------------------------------------------------------------------
    # Your copy
    # ------------------------------------------------------------------

    @property
    def item(self) -> Optional[dict]:
        """The copy the card currently shows, or None."""
        return self._item

    def set_item(self, item: Optional[dict]) -> None:
        """Adopt the item the API returned and paint it."""
        self._item = item
        self._stamp["item"] = item
        self._editing = False
        self._render_copy()
        if self._on_changed is not None:
            self._on_changed()

    def _render_copy(self) -> None:
        """Paint the display or the form, depending on the mode."""
        self._copy_box.content = (
            self.__copy_form() if self._editing else self.__copy_display()
        )
        #: The form may be taller than the display; on desktop the display
        #: keeps the same height so the two cards of a row end together, while
        #: on phones/tablets it grows to fit its rows.
        self._copy_box.height = (
            None if self._editing or self._compact else self.COPY_HEIGHT
        )
        self.__dim_copy()
        try:
            self.update()
        except RuntimeError:
            pass

    def __dim_copy(self) -> None:
        """A stamp the user does not own is shown dimmed, as the mockup does."""
        self._copy_box.opacity = 1 if self._item is not None else 0.62

    def __copy_display(self) -> ft.Control:
        """The copy's values, the edit link or the button to create it."""
        if self._item is None:
            self._action_icons = []
            caption = self.__caption(show_actions=False)
            #: The mockup's block: the caption, then the sentence and the plus.
            no_copy_controls: list[ft.Control] = [
                ft.Text(
                    _("collections.no_copy"),
                    size=FONT_SIZE_XS,
                    color=GREY_700,
                )
            ]
            if self._edit_mode:
                no_copy_controls.append(
                    self.__action_icon(
                        ft.Icons.ADD,
                        _("collections.add_my_copy"),
                        ft.Colors.GREEN_700,
                        self._add,
                    )
                )
            return ft.Column(
                controls=[
                    caption,
                    ft.Row(
                        controls=no_copy_controls,
                        spacing=10,
                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    ),
                ],
                spacing=6,
                tight=True,
            )

        item = self._item
        values = [
            (
                _("collections.condition"),
                LocalizedName.of(
                    item.get("condition_type") or {}, self._lang
                )
                or "-",
            ),
            (
                _("collections.quantity"),
                str(item.get("quantity") or "-"),
            ),
            (
                _("collections.paid"),
                fmt_price(item.get("price_paid"), self._lang),
            ),
            (
                _("collections.acquired"),
                fmt_date(item.get("acquisition_date") or "", self._lang),
            ),
            (
                _("collections.location"),
                LocalizedName.of(item.get("location") or {}, self._lang) or "-",
            ),
        ]

        controls = [
            self.__caption(),
            self.__copy_grid(values),
        ]
        note = (item.get("note") or "").strip()
        if note:
            controls.append(
                ft.Row(
                    controls=[
                        LabelText(_("collections.note")),
                        ft.Text(
                            note,
                            size=FONT_SIZE_XS,
                            color=GREY_700,
                            max_lines=1,
                            overflow=ft.TextOverflow.ELLIPSIS,
                            tooltip=note,
                            expand=True,
                        ),
                    ],
                    spacing=6,
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                )
            )
        return ft.Column(controls=controls, spacing=8, tight=True)

    def __copy_grid(self, values: list[tuple[str, str]]) -> ft.Control:
        """The five copy values: one row on tablet/desktop, two columns on phone."""
        if self._viewport.is_phone:
            cells = []
            for index, (key, value) in enumerate(values):
                cell = self.__cell(key, value, expand=False)
                cell.col = {"xs": 12 if index == 4 else 6}
                cells.append(cell)
            return ft.ResponsiveRow(controls=cells, spacing=12, run_spacing=8)
        return ft.Row(
            controls=[
                self.__cell(key, value)
                for key, value in values
            ],
            spacing=12,
        )

    @staticmethod
    def __cell(key: str, value: str, expand: bool = True) -> ft.Column:
        """One label and its value, in the copy grid."""
        return ft.Column(
            controls=[
                LabelText(key),
                ft.Text(
                    value,
                    size=FONT_SIZE_DEFAULT,
                    max_lines=2,
                    overflow=ft.TextOverflow.ELLIPSIS,
                ),
            ],
            spacing=0,
            tight=True,
            expand=expand,
        )

    def __caption(self, show_actions: bool = True) -> ft.Row:
        """`YOUR COPY` and, when there is a copy, the pencil and the bin.

        Icons with a tooltip, grey until hovered, as the admin's header draws its
        own actions; a copy that is not there keeps the label alone (the plus in
        the line below is the action).
        """
        self._action_icons = []
        if not show_actions:
            return ft.Row(
                controls=[
                    LabelText(_("collections.your_copy"), bold=True)
                ]
            )
        if self._editing:
            #: Editing swaps the pencil and the bin for accept and cancel, as the
            #: admin's header does, so the form needs no buttons of its own.
            actions: list[ft.Control] = [
                self.__action_icon(
                    ft.Icons.CHECK,
                    _("collections.save"),
                    ft.Colors.GREEN_700,
                    self._save,
                ),
                self.__action_icon(
                    ft.Icons.CLOSE,
                    _("collections.cancel"),
                    ft.Colors.RED_700,
                    self._cancel,
                ),
            ]
        elif self._edit_mode:
            actions = [
                self.__action_icon(
                    ft.Icons.EDIT,
                    _("collections.edit"),
                    ft.Colors.ORANGE_700,
                    self._start_edit,
                )
            ]
            if self._item is not None:
                actions.append(
                    self.__action_icon(
                        ft.Icons.DELETE,
                        _("collections.remove"),
                        ft.Colors.RED_700,
                        self._confirm_remove,
                    )
                )
        else:
            actions = []

        return ft.Row(
            controls=[
                LabelText(_("collections.your_copy"), bold=True),
                ft.Container(expand=True),
                *actions,
            ],
            spacing=4,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
        )

    def __action_icon(
        self,
        icon: str,
        tooltip: str,
        hover_color: str,
        on_click: Callable,
    ) -> ActionIcon:
        """One copy action, sized for touch on phones/tablets."""
        control = ActionIcon(
            icon=icon,
            tooltip=tooltip,
            hover_color=hover_color,
            on_click=on_click,
        )
        self.__size_action(control)
        self._action_icons.append(control)
        return control

    def __size_action(self, icon: ActionIcon) -> None:
        """Give touch viewports a 44 px target around the icon."""
        side = TOUCH_TARGET if self._compact else ISSUE_ACTION_ICON_SIZE
        icon.width = side
        icon.height = side
        icon.icon_size = ISSUE_ACTION_ICON_SIZE

    def __copy_form(self) -> ft.Control:
        """The six fields, on a grid that reflows without recreating them."""
        self._condition = self.__condition_field()
        # Focusing the first field is also what scrolls the form into view when
        # the card sits at the bottom of the page: the pencil is clicked and the
        # browser brings the field it focused.
        self._quantity = TextField(
            label=_("collections.quantity"),
            autofocus=True,
            value=str(self._item.get("quantity") or "")
            if self._item and self._item.get("quantity") is not None
            else "",
            expand=False,
            keyboard_type=ft.KeyboardType.NUMBER,
        )
        self._paid = TextField(
            label=_("collections.paid"),
            value=self._item.get("price_paid") or "" if self._item else "",
            expand=False,
            on_blur=self._convert_paid,
        )
        self._date = DatePickerField(
            page=self._page,
            label=_("collections.acquired"),
            value=self.__date_value(),
            expand=False,
        )
        self._location = self.__location_field()
        self._note = TextField(
            label=_("collections.note"),
            value=self._item.get("note") or "" if self._item else "",
            expand=False,
        )
        self._quantity.col = self.FORM_COLUMNS["quantity"]
        self._paid.col = self.FORM_COLUMNS["paid"]
        self._date.col = self.FORM_COLUMNS["date"]
        self._note.col = self.FORM_COLUMNS["note"]
        self._error: ft.Text = ft.Text(
            "", color=RED, size=FONT_SIZE_XS, visible=False
        )
        references_warning = (
            ft.Text(
                _("collections.references_failed"),
                size=FONT_SIZE_XS,
                color=RED,
            )
            if not self._condition_types or not self._locations
            else None
        )
        self._form_grid = ft.ResponsiveRow(
            controls=[
                self._condition,
                self._quantity,
                self._paid,
                self._date,
                self._location,
                self._note,
            ],
            spacing=12,
            run_spacing=8,
        )

        return ft.Column(
            controls=[
                self.__caption(),
                self._form_grid,
                *([references_warning] if references_warning is not None else []),
                self._error,
            ],
            spacing=8,
            tight=True,
        )

    def __condition_field(self) -> Dropdown:
        """The condition select, with the values the API returned.

        The house dropdown, so it wears the same underline as the fields beside
        it. It is disabled when the API returned no conditions: a copy cannot be
        given a value that does not exist, and the card says so above the form.
        """
        current = (self._item or {}).get("condition_type") or {}
        field = Dropdown(
            label=_("collections.condition"),
            expand=True,
            value=str(current["id"]) if current.get("id") else None,
            options=[
                ft.dropdown.Option(
                    key=str(condition["id"]),
                    text=LocalizedName.of(condition, self._lang),
                )
                for condition in self.__sorted(self._condition_types)
            ],
            disabled=not self._condition_types,
        )
        field.col = self.FORM_COLUMNS["condition"]
        return field

    def __location_field(self) -> Dropdown:
        """The location select, with the values the API returned."""
        current = (self._item or {}).get("location") or {}
        field = Dropdown(
            label=_("collections.location"),
            expand=True,
            value=str(current["id"]) if current.get("id") else None,
            options=[
                ft.dropdown.Option(
                    key=str(location["id"]),
                    text=LocalizedName.of(location, self._lang),
                )
                for location in self.__sorted(self._locations)
            ],
            disabled=not self._locations,
        )
        field.col = self.FORM_COLUMNS["location"]
        return field

    def __sorted(self, rows: list) -> list:
        """The rows in the order the dropdown shows them, in the active language.

        The API returns them by id, which is the order they were created in and
        nothing a reader can predict; `Nuevo` before `Usado` was luck. Sorted by
        the label on screen, accents in their place (`Álbum` first, not last).
        """
        return sorted(rows, key=lambda row: LocalizedName.key(row, self._lang))

    def __date_value(self) -> Optional[datetime.date]:
        """The copy's date as a `date`, or None."""
        raw = (self._item or {}).get("acquisition_date")
        if not raw:
            return None
        try:
            return datetime.date.fromisoformat(str(raw))
        except ValueError:
            return None

    @property
    def editing(self) -> bool:
        """Whether the copy is open in its form.

        The page asks this before taking the `[` and `]` keys: while a copy is
        being edited the brackets belong to its fields.
        """
        return self._editing

    # ------------------------------------------------------------------
    # Actions
    # ------------------------------------------------------------------

    def _start_edit(self, event: ft.ControlEvent) -> None:
        """Show the form with the current values."""
        if not self._edit_mode:
            return
        self._editing = True
        self._render_copy()

    def _cancel(self, event: ft.ControlEvent) -> None:
        """Go back to the display without saving."""
        self._editing = False
        self._render_copy()

    async def _save(self, event: ft.ControlEvent) -> None:
        """Validate, send the six fields and paint what the API returned."""
        if (
            self._busy
            or not self._edit_mode
            or self._on_save is None
            or self._item is None
        ):
            return

        payload = self._payload()
        if payload is None:
            return

        self._busy = True
        try:
            saved = await self._on_save(
                self._stamp, int(self._item["id"]), payload
            )
        finally:
            self._busy = False
        if saved is None:
            self.__show_error(_("collections.save_failed"))
            return
        self.set_item(saved)

    def _convert_paid(self, event: ft.ControlEvent) -> None:
        """Rewrites a peseta amount as the euros the copy stores.

        Leaving the field is where the collector sees the conversion; the payload
        converts too, so a save that did not blur first writes the same number.
        """
        converted = Money.pesetas(self._paid.value or "")
        if converted is None:
            return
        self._paid.value = f"{converted:.3f}"
        self._page.update()

    def _payload(self) -> Optional[dict]:
        """The six fields, or None when one of them is invalid."""
        quantity = (self._quantity.value or "").strip()
        price = (self._paid.value or "").strip()

        if quantity:
            try:
                value = int(quantity)
            except ValueError:
                self.__show_error(_("collections.invalid_quantity"))
                return None
            if value < 1:
                self.__show_error(_("collections.invalid_quantity"))
                return None

        if price:
            converted = Money.pesetas(price)
            if converted is not None:
                price = f"{converted:.3f}"
            else:
                try:
                    Decimal(price)
                except InvalidOperation:
                    self.__show_error(_("collections.invalid_price"))
                    return None

        selected_date = self._date.value
        return {
            "condition_type": int(self._condition.value)
            if self._condition.value
            else None,
            "quantity": int(quantity) if quantity else None,
            "price_paid": price or None,
            "acquisition_date": selected_date.isoformat()
            if selected_date
            else None,
            "location": int(self._location.value)
            if self._location.value
            else None,
            "note": (self._note.value or "").strip() or None,
        }

    async def _add(self, event: ft.ControlEvent) -> None:
        """Ask for a copy of a stamp the user does not own."""
        if not self._edit_mode or self._on_add is None:
            return
        item = await self._on_add(self._stamp)
        if item is not None:
            self.set_item(item)

    def _confirm_remove(self, event: ft.ControlEvent) -> None:
        """Ask once before removing the copy."""
        if not self._edit_mode:
            return
        dialog = ft.AlertDialog(
            modal=True,
            title=ft.Text(
                _("collections.remove"), size=20, font_family="Roboto-Bold"
            ),
            content=ft.Text(
                _("collections.remove_confirm", name=self._stamp.get("name") or "")
            ),
            actions=[
                TouchTarget.apply_button(
                    DefaultButton(
                        text=_("collections.cancel"),
                        on_click=self.__close,
                        expand=False,
                    ),
                    self._viewport,
                ),
                TouchTarget.apply_button(
                    AlertButton(
                        text=_("collections.remove"),
                        on_click=self.__remove,
                        expand=False,
                    ),
                    self._viewport,
                ),
            ],
            shape=ft.RoundedRectangleBorder(radius=CARD_BORDER_RADIUS),
        )
        self._page.overlay.append(dialog)
        dialog.open = True
        self._page.update()
        self._confirm_dialog = dialog

    def __close(self, event: ft.ControlEvent = None) -> None:
        """Close the confirmation without deleting."""
        if self._confirm_dialog is not None:
            self._confirm_dialog.open = False
        self._page.update()

    async def __remove(self, event: ft.ControlEvent) -> None:
        """Delete the copy and go back to `Add my copy`."""
        if not self._edit_mode:
            return
        self.__close()
        if self._on_remove is None or self._item is None:
            return
        if await self._on_remove(int(self._item["id"])):
            self.set_item(None)
        else:
            self.__show_error(_("collections.delete_failed"))

    def __show_error(self, message: str) -> None:
        """Say what failed without leaving the form."""
        if hasattr(self, "_error"):
            self._error.value = message
            self._error.visible = True
        try:
            self._page.update()
        except RuntimeError:
            pass
