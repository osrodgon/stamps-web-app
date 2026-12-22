"""Header section — issue name, valuation badges, action icons."""

import datetime
from typing import Callable, Optional

import flet as ft

from components.buttons.action_icon import ActionIcon
from components.colors import GREY_700
from components.form.date_picker import DatePickerField
from core.translations import _
from components.constants import (
    FONT_SIZE_DEFAULT,
    FONT_SIZE_SMALL_HEADING,
    FONT_SIZE_XLARGE,
    ISSUE_ACTION_ICON_SIZE,
)
from components.table.column_def import fmt_currency, fmt_date, fmt_number
from core.viewport import Viewport


class IssueHeaderSection(ft.Container):
    """Issue identity header with name, valuation badges, and action icons.

    Displays the series name (editable via ``ft.TextField`` in edit mode),
    emission date, mint/used/total-printed badges, and four action icons
    (edit, save, cancel, delete). Icon toggling and name editing are
    managed through ``enter_edit_mode`` / ``exit_edit_mode``.

    Args:
        issue: Issue data dict.
        lang: Language code (``"en"`` or ``"es"``).
        on_edit_click: Fired when the edit icon is clicked.
        on_delete_click: Fired when the delete icon is clicked.
        on_save_click: Fired when the save icon is clicked.
        on_cancel_click: Fired when the cancel icon is clicked.
        hide_action_icons: Leaves the admin's four icons out.
        trailing: Controls that take the place of those icons, at the height of
            the name and to the right. The collection detail puts its arrows and
            its bin here (plan D2).
        subtitle_trailing: Controls that go at the end of the date line. The
            collection detail puts its read-only chip here.
        subtitle_actions: The series actions that share the date line on
            desktop and go on their own line on phones. Empty for the admin.
        badges_in_subtitle: puts the Mint / Used / Printed badges on the date
            line and leaves the title row to the name and its actions. The
            collection detail turns it on; the admin keeps `False`.
        hide_name: drops the title row entirely; the name is already in the
            breadcrumb. The collection detail turns it on.
        viewport: optional viewport classification for the responsive detail.
    """

    def __init__(
        self,
        issue: dict,
        lang: str,
        on_edit_click: Optional[Callable] = None,
        on_delete_click: Optional[Callable] = None,
        on_save_click: Optional[Callable] = None,
        on_cancel_click: Optional[Callable] = None,
        hide_action_icons: bool = False,
        trailing: Optional[list[ft.Control]] = None,
        subtitle_trailing: Optional[list[ft.Control]] = None,
        subtitle_actions: Optional[list[ft.Control]] = None,
        badges_in_subtitle: bool = False,
        hide_name: bool = False,
        viewport: Optional[Viewport] = None,
    ) -> None:
        super().__init__()
        self._issue: dict = issue
        self._lang: str = lang
        self._on_edit_click: Optional[Callable] = on_edit_click
        self._on_delete_click: Optional[Callable] = on_delete_click
        self._on_save_click: Optional[Callable] = on_save_click
        self._on_cancel_click: Optional[Callable] = on_cancel_click
        self._hide_action_icons: bool = hide_action_icons
        self._trailing: list[ft.Control] = trailing or []
        self._subtitle_trailing: list[ft.Control] = subtitle_trailing or []
        self._subtitle_actions: list[ft.Control] = subtitle_actions or []
        self._badges_in_subtitle: bool = badges_in_subtitle
        self._hide_name: bool = hide_name
        self._viewport: Optional[Viewport] = viewport

        self._original_name: str = self._issue.get("name") or _("ui.no_text_value")
        raw_mint = self._issue.get("market_value_mnh")
        self._original_mint: str = str(raw_mint) if raw_mint is not None else "0"
        raw_used = self._issue.get("market_value_used")
        self._original_used: str = str(raw_used) if raw_used is not None else "0"
        raw_total = self._issue.get("total_printed")
        self._original_total_printed: str = str(raw_total) if raw_total is not None else "0"
        self._name_container: ft.Container = self._build_name_control()
        if badges_in_subtitle:
            #: The name can take the whole row now: the badges are below.
            self._name_container.expand_loose = False
        self._name_textfield: Optional[ft.TextField] = None
        self._mint_value_container: Optional[ft.Container] = None
        self._mint_textfield: Optional[ft.TextField] = None
        self._used_value_container: Optional[ft.Container] = None
        self._used_textfield: Optional[ft.TextField] = None
        self._total_printed_container: Optional[ft.Container] = None
        self._total_printed_textfield: Optional[ft.TextField] = None
        raw_date = self._issue.get("date", "")
        self._original_date: str = raw_date if raw_date else ""
        self._date_container: Optional[ft.Container] = None
        self._date_picker_field: Optional[DatePickerField] = None
        show_actions: bool = not hide_action_icons
        self._badges_row: Optional[ft.Row] = None
        self._mint_badge: Optional[ft.Row] = None
        self._used_badge: Optional[ft.Row] = None
        self._total_printed_badge: Optional[ft.Row] = None
        self._badge_dividers: list[ft.Control] = []
        self._edit_icon: ft.IconButton = self._new_icon(
            ft.Icons.EDIT, _("issues.edit_tooltip"), ft.Colors.ORANGE_700, show_actions, self._on_edit_click
        )
        self._save_icon: ft.IconButton = self._new_icon(
            ft.Icons.CHECK, _("issues.save_tooltip"), ft.Colors.GREEN_700, False, self._on_save_click
        )
        self._cancel_icon: ft.IconButton = self._new_icon(
            ft.Icons.CLOSE, _("ui.cancel"), ft.Colors.RED_700, False, self._on_cancel_click
        )
        self._delete_icon: ft.IconButton = self._new_icon(
            ft.Icons.DELETE, _("issues.delete_tooltip"), ft.Colors.RED_700, show_actions, self._on_delete_click
        )

        self.content = self._build_content()
        if viewport is not None:
            self.apply_viewport(viewport)

    def apply_viewport(self, viewport: Viewport) -> None:
        """Reflow the date, badges and actions for phones and tablets.

        The admin layout is left alone; only the collection detail (name hidden,
        badges in the subtitle) gets the stacked phone/tablet arrangement.

        Args:
            viewport: the current viewport classification.
        """
        self._viewport = viewport
        if not (self._badges_in_subtitle and self._hide_name):
            return
        compact = not viewport.is_desktop
        self.__apply_badge_layout(compact, viewport.is_phone)
        if not compact:
            self.content = ft.Column(
                controls=[self.__subtitle()],
                spacing=4,
                horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
            )
            return
        if viewport.is_phone:
            date_controls: list[ft.Control] = [self._date_container]
            if self._subtitle_trailing:
                date_controls += [ft.Container(expand=True), *self._subtitle_trailing]
            controls: list[ft.Control] = [
                ft.Row(
                    controls=date_controls,
                    spacing=8,
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                ),
                self._badges_row,
            ]
            if self._subtitle_actions:
                controls.append(
                    ft.Row(
                        controls=self._subtitle_actions,
                        alignment=ft.MainAxisAlignment.END,
                        spacing=2,
                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    )
                )
        else:
            first_line: list[ft.Control] = [
                self._date_container,
                *self._subtitle_trailing,
            ]
            if self._subtitle_actions:
                first_line += [
                    ft.Container(expand=True),
                    *self._subtitle_actions,
                ]
            controls = [
                ft.Row(
                    controls=first_line,
                    spacing=8,
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                ),
                self._badges_row,
            ]
        self.content = ft.Column(
            controls=controls,
            spacing=6,
            horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
        )

    def __apply_badge_layout(self, compact: bool, phone: bool) -> None:
        """Let the badges wrap on touch; phone drops the vertical separators.

        A fresh row is built for the mode: Flet keeps the old expanding layout
        when a row created with ``expand=True`` is reused directly in a column.
        """
        if self._badges_row is None:
            return
        for badge in (
            self._mint_badge,
            self._used_badge,
            self._total_printed_badge,
        ):
            if badge is not None:
                badge.tight = compact
        if not compact:
            self._badges_row = ft.Row(
                controls=[
                    self._mint_badge,
                    self._badge_dividers[0],
                    self._used_badge,
                    self._badge_dividers[1],
                    self._total_printed_badge,
                ],
                spacing=16,
                expand=True,
            )
            return
        if phone:
            self._badges_row = ft.Row(
                controls=[
                    self._mint_badge,
                    self._used_badge,
                    self._total_printed_badge,
                ],
                spacing=12,
                run_spacing=8,
                wrap=True,
            )
            return
        self._badges_row = ft.Row(
            controls=[
                self._mint_badge,
                self._badge_dividers[0],
                self._used_badge,
                self._badge_dividers[1],
                self._total_printed_badge,
            ],
            spacing=16,
            run_spacing=8,
            wrap=True,
        )

    def _new_icon(self, icon: str, tooltip: str, hover_color: str, visible: bool, on_click) -> ft.IconButton:
        """One action icon, with the shared look the collection cards use too."""
        return ActionIcon(
            icon=icon,
            tooltip=tooltip,
            hover_color=hover_color,
            on_click=on_click,
            size=ISSUE_ACTION_ICON_SIZE,
            visible=visible,
        )

    def __subtitle(self) -> ft.Control:
        """The date, with its badges and/or the read-only chip when asked.

        The admin keeps the plain date it always had. The collection detail adds
        its chip, and with `badges_in_subtitle` the three pills travel here too,
        so the title row is only the name and its actions.
        """
        if self._badges_in_subtitle and self._badges_row is not None:
            controls: list[ft.Control] = [
                self._date_container,
                self._badges_row,
            ]
            if self._subtitle_actions:
                controls.append(ft.Container(expand=True))
                controls += self._subtitle_trailing
                controls += self._subtitle_actions
            else:
                controls += self._subtitle_trailing
            return ft.Row(
                controls=controls,
                spacing=8,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
            )
        if not self._subtitle_trailing:
            return self._date_container
        return ft.Row(
            controls=[
                self._date_container,
                ft.Container(expand=True),
                *self._subtitle_trailing,
            ],
            spacing=8,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
        )

    def _build_name_control(self) -> ft.Container:
        """The series' name, on one line and cut with an ellipsis when it is long.

        It is a *loose* flex child: it takes what it needs up to its share and the
        name truncates instead of pushing the badges and the actions out of the
        row. With a short name it keeps its size, so the pills stay where they
        were (plan D7).
        """
        return ft.Container(
            expand=True,
            expand_loose=True,
            alignment=ft.Alignment.CENTER_LEFT,
            content=ft.Text(
                self._original_name,
                size=FONT_SIZE_XLARGE,
                font_family="Roboto-Black",
                max_lines=1,
                overflow=ft.TextOverflow.ELLIPSIS,
                tooltip=self._original_name,
            ),
        )

    def _build_content(self) -> ft.Column:
        issue = self._issue
        mint_value: float = float(issue.get("market_value_mnh") or 0)
        used_value: float = float(issue.get("market_value_used") or 0)
        total_printed: int = int(issue.get("total_printed") or 0)

        mint_badge = self._badge(
            _("stamps.mint"),
            fmt_currency(mint_value, self._lang),
            ft.Colors.GREEN_100,
            ft.Colors.GREEN_700,
        )
        self._mint_badge = mint_badge
        self._mint_value_container = mint_badge.controls[1]

        used_badge = self._badge(
            _("stamps.used"),
            fmt_currency(used_value, self._lang),
            ft.Colors.BLUE_100,
            ft.Colors.BLUE_700,
        )
        self._used_badge = used_badge
        self._used_value_container = used_badge.controls[1]

        total_printed_badge = self._badge(
            _("stamps.total_printed"),
            fmt_number(total_printed, self._lang),
            ft.Colors.GREY_300,
            None,
        )
        self._total_printed_badge = total_printed_badge
        self._total_printed_container = total_printed_badge.controls[1]

        self._date_container = ft.Container(
            content=ft.Text(
                fmt_date(issue.get("date", ""), self._lang),
                size=FONT_SIZE_SMALL_HEADING,
                color=GREY_700,
            ),
        )

        self._badge_dividers = [
            ft.VerticalDivider(width=1, thickness=1, color=ft.Colors.GREY_300),
            ft.VerticalDivider(width=1, thickness=1, color=ft.Colors.GREY_300),
        ]
        self._badges_row = ft.Row(
            controls=[
                mint_badge,
                self._badge_dividers[0],
                used_badge,
                self._badge_dividers[1],
                total_printed_badge,
            ],
            spacing=16,
            expand=True,
        )

        if self._hide_name:
            return ft.Column(controls=[self.__subtitle()], spacing=0)

        return ft.Column(
            controls=[
                ft.Row(
                    controls=[
                        self._name_container,
                        *([] if self._badges_in_subtitle else [self._badges_row]),
                        ft.Row(
                            controls=(
                                self._trailing
                                if self._trailing
                                else [
                                    self._edit_icon,
                                    self._save_icon,
                                    self._cancel_icon,
                                    self._delete_icon,
                                ]
                            ),
                            alignment=ft.MainAxisAlignment.END,
                            spacing=4,
                        ),
                    ],
                    spacing=16,
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                ),
                self.__subtitle(),
            ],
            spacing=4,
        )

    def _badge(self, label: str, value: str, bgcolor: str, text_color: Optional[str]) -> ft.Row:
        return ft.Row(
            controls=[
                ft.Text(label, size=FONT_SIZE_DEFAULT, font_family="Roboto-Black", color=GREY_700),
                ft.Container(
                    content=ft.Text(value, size=FONT_SIZE_DEFAULT, font_family="Roboto-Black",
                                    color=text_color or ft.Colors.BLACK_87),
                    bgcolor=bgcolor,
                    border_radius=8,
                    padding=ft.Padding.symmetric(horizontal=6, vertical=4),
                ),
            ],
            spacing=6,
        )

    # --- Edit mode helpers ---

    def enter_edit_mode(self, hint_text: str, page: Optional[ft.Page] = None) -> None:
        self._name_textfield = ft.TextField(
            value=self._issue.get("name") or self._original_name,
            hint_text=hint_text,
            border=ft.InputBorder.UNDERLINE,
            border_color=ft.Colors.GREY_400,
            dense=True,
            width=320,
            text_style=ft.TextStyle(size=FONT_SIZE_XLARGE, font_family="Roboto-Black"),
            content_padding=ft.Padding(0, 0, 0, 0),
        )
        self._name_container.content = self._name_textfield

        current_mint_raw = self._issue.get("market_value_mnh") or self._original_mint
        self._mint_textfield = ft.TextField(
            value=str(current_mint_raw) if current_mint_raw != "0" else "",
            hint_text="0.00",
            prefix="€ ",
            border=ft.InputBorder.UNDERLINE,
            border_color=ft.Colors.GREEN_400,
            dense=True,
            text_style=ft.TextStyle(size=FONT_SIZE_DEFAULT, font_family="Roboto-Black",
                                     color=ft.Colors.GREEN_700),
            content_padding=ft.Padding(0, 0, 0, 0),
            width=110,
            keyboard_type="number",
        )
        self._mint_value_container.content = self._mint_textfield

        current_used_raw = self._issue.get("market_value_used") or self._original_used
        self._used_textfield = ft.TextField(
            value=str(current_used_raw) if current_used_raw != "0" else "",
            hint_text="0.00",
            prefix="€ ",
            border=ft.InputBorder.UNDERLINE,
            border_color=ft.Colors.BLUE_400,
            dense=True,
            text_style=ft.TextStyle(size=FONT_SIZE_DEFAULT, font_family="Roboto-Black",
                                     color=ft.Colors.BLUE_700),
            content_padding=ft.Padding(0, 0, 0, 0),
            width=110,
            keyboard_type="number",
        )
        self._used_value_container.content = self._used_textfield

        current_total_raw = self._issue.get("total_printed") or self._original_total_printed
        self._total_printed_textfield = ft.TextField(
            value=str(current_total_raw) if current_total_raw != "0" else "",
            hint_text="0",
            border=ft.InputBorder.UNDERLINE,
            border_color=ft.Colors.GREY_400,
            dense=True,
            text_style=ft.TextStyle(size=FONT_SIZE_DEFAULT, font_family="Roboto-Black"),
            content_padding=ft.Padding(0, 0, 0, 0),
            width=100,
            keyboard_type="number",
        )
        self._total_printed_container.content = self._total_printed_textfield

        if page is not None:
            date_str: str = self._issue.get("date") or self._original_date
            initial_date: Optional[datetime.date] = None
            if date_str:
                try:
                    initial_date = datetime.date.fromisoformat(date_str)
                except ValueError:
                    initial_date = None
            self._date_picker_field = DatePickerField(
                page=page,
                label="",
                value=initial_date,
                width=220,
                dense=True,
            )
            self._date_container.content = self._date_picker_field

        if not self._hide_action_icons:
            self._edit_icon.visible = False
            self._delete_icon.visible = False
            self._save_icon.visible = True
            self._cancel_icon.visible = True
        self._safe_update()

    def exit_edit_mode(self, saved: bool, new_name: str = "") -> None:
        name_display = new_name if saved else self._original_name
        self._name_container.content = ft.Text(
            name_display,
            size=FONT_SIZE_XLARGE,
            font_family="Roboto-Black",
        )
        self._name_container.expand = False
        if self._badges_row:
            self._badges_row.expand = True
        self._name_textfield = None

        if saved:
            mint_raw = self._issue.get("market_value_mnh", self._original_mint)
        else:
            mint_raw = self._original_mint
        mint_display = fmt_currency(float(mint_raw), self._lang)
        self._mint_value_container.content = ft.Text(
            mint_display,
            size=FONT_SIZE_DEFAULT,
            font_family="Roboto-Black",
            color=ft.Colors.GREEN_700,
        )
        self._mint_textfield = None

        if saved:
            used_raw = self._issue.get("market_value_used", self._original_used)
        else:
            used_raw = self._original_used
        used_display = fmt_currency(float(used_raw), self._lang)
        self._used_value_container.content = ft.Text(
            used_display,
            size=FONT_SIZE_DEFAULT,
            font_family="Roboto-Black",
            color=ft.Colors.BLUE_700,
        )
        self._used_textfield = None

        if saved:
            total_raw = self._issue.get("total_printed", self._original_total_printed)
        else:
            total_raw = self._original_total_printed
        total_display = fmt_number(int(float(total_raw)), self._lang)
        self._total_printed_container.content = ft.Text(
            total_display,
            size=FONT_SIZE_DEFAULT,
            font_family="Roboto-Black",
        )
        self._total_printed_textfield = None

        if saved:
            date_raw = self._issue.get("date", self._original_date)
        else:
            date_raw = self._original_date
        date_display = fmt_date(date_raw, self._lang) if date_raw else ""
        self._date_container.content = ft.Text(
            date_display,
            size=FONT_SIZE_SMALL_HEADING,
            color=GREY_700,
        )
        self._date_picker_field = None

        if not self._hide_action_icons:
            self._edit_icon.visible = True
            self._delete_icon.visible = True
            self._save_icon.visible = False
            self._cancel_icon.visible = False
        self._safe_update()

    def _safe_update(self) -> None:
        try:
            self.update()
        except RuntimeError:
            pass

    @property
    def name_text(self) -> str:
        if self._name_textfield is not None:
            return self._name_textfield.value.strip()
        return self._original_name

    @property
    def mint_value(self) -> float:
        if self._mint_textfield is not None:
            try:
                return float(self._mint_textfield.value.strip() or "0")
            except ValueError:
                return 0.0
        return float(self._issue.get("market_value_mnh") or 0)

    @property
    def used_value(self) -> float:
        if self._used_textfield is not None:
            try:
                return float(self._used_textfield.value.strip() or "0")
            except ValueError:
                return 0.0
        return float(self._issue.get("market_value_used") or 0)

    @property
    def total_printed_value(self) -> int:
        if self._total_printed_textfield is not None:
            try:
                return int(float(self._total_printed_textfield.value.strip() or "0"))
            except ValueError:
                return 0
        return int(self._issue.get("total_printed") or 0)

    @property
    def date_value(self) -> str:
        if self._date_picker_field is not None:
            d = self._date_picker_field.value
            return d.isoformat() if d else ""
        return self._original_date
