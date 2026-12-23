"""Tests for the reusable drawer/settings menu components (ED1)."""

from unittest.mock import MagicMock

import flet as ft

from components.layout.menu_item import MenuItem
from components.layout.menu_section import MenuSection
from components.layout.menu_toggle import MenuToggle
from components.settings.settings_card import SettingsCard
from components.settings.settings_row import SettingsRow
from components.settings.settings_section import SettingsSection
from components.constants import FONT_FAMILY_SMALL_CAPS, TOUCH_TARGET
from core.viewport import Viewport


class TestMenuSection:
    """A section groups entries under a small-caps label."""

    def test_it_renders_label_entries_and_divider(self) -> None:
        entry = MenuItem("Profile")
        section = MenuSection("Account", entries=[entry])

        assert section.section_title == "Account"
        assert section.entries == [entry]
        assert section._label.content.value == "Account"
        assert section._label.content.font_family == FONT_FAMILY_SMALL_CAPS
        assert section._label in section._column.controls
        assert entry in section._column.controls
        assert section._divider.visible is True

    def test_entries_can_be_added_and_replaced(self) -> None:
        first = MenuItem("Profile")
        second = MenuItem("Settings")
        section = MenuSection("Account", entries=[first])

        section.add_entry(second)
        assert section.entries == [first, second]
        assert section._column.controls[-1] is second

        section.set_entries([first])
        assert section.entries == [first]
        assert second not in section._column.controls

    def test_the_divider_can_be_hidden(self) -> None:
        section = MenuSection("Mode", divider=False)

        assert section._divider.visible is False

    def test_it_forwards_the_viewport_to_entries(self) -> None:
        entry = MagicMock()
        section = MenuSection("Account", entries=[entry])

        section.apply_viewport(Viewport.from_width(390))

        entry.apply_viewport.assert_called_once()


class TestMenuItem:
    """A menu entry keeps the house ListTile and a 44 px minimum height."""

    def test_it_carries_label_icon_and_callback(self) -> None:
        handler = MagicMock()
        item = MenuItem("Settings", icon=ft.Icons.SETTINGS, on_click=handler)

        assert item.label == "Settings"
        assert item.min_height == TOUCH_TARGET
        assert item.leading.icon == ft.Icons.SETTINGS
        assert item.on_click is handler

    def test_bind_closing_wraps_the_raw_handler_once(self) -> None:
        called: list[object] = []
        item = MenuItem("Settings", on_click=lambda event: called.append(event))
        wrapper = MagicMock(side_effect=lambda handler: lambda event: handler(event))
        event = MagicMock()

        item.bind_closing(wrapper)
        item.bind_closing(wrapper)
        item.on_click(event)

        wrapper.assert_called_once()
        assert called == [event]

    def test_an_item_without_handler_has_no_click(self) -> None:
        item = MenuItem("Settings")

        item.bind_closing(MagicMock())

        assert item.on_click is None

    def test_close_on_click_false_is_not_wrapped(self) -> None:
        handler = MagicMock()
        item = MenuItem("Mode", on_click=handler, close_on_click=False)

        item.bind_closing(MagicMock())

        assert item.on_click is handler


class TestMenuToggle:
    """A reusable switch row shared by the drawer and Settings."""

    def test_it_starts_with_the_value_and_caption(self) -> None:
        toggle = MenuToggle("Edit mode", value=True, caption="Editing controls are visible")

        assert toggle.is_on is True
        assert toggle.switch.value is True
        assert toggle.caption_text.value == "Editing controls are visible"
        assert toggle.caption_text.visible is True

    def test_it_has_a_touch_height_without_caption(self) -> None:
        toggle = MenuToggle("Edit mode")

        assert toggle.height == TOUCH_TARGET
        assert toggle.caption_text.visible is False

    def test_a_user_toggle_reports_the_new_value(self) -> None:
        seen: list[bool] = []
        toggle = MenuToggle("Edit mode", on_change=seen.append)
        event = MagicMock()
        event.control.value = True

        toggle.switch.on_change(event)

        assert toggle.is_on is True
        assert seen == [True]

    def test_set_value_can_notify_or_stay_quiet(self) -> None:
        seen: list[bool] = []
        toggle = MenuToggle("Edit mode", on_change=seen.append)

        toggle.set_value(True)
        assert toggle.is_on is True
        assert toggle.switch.value is True
        assert seen == []

        toggle.set_value(False, notify=True)
        assert toggle.is_on is False
        assert seen == [False]

    def test_it_accepts_an_icon_and_background(self) -> None:
        toggle = MenuToggle("Edit mode", icon=ft.Icons.EDIT, bgcolor=ft.Colors.WHITE)

        assert toggle.bgcolor == ft.Colors.WHITE
        assert toggle._row.controls[0].content.icon == ft.Icons.EDIT

    def test_state_colours_switch_with_the_value(self) -> None:
        toggle = MenuToggle(
            "Edit mode",
            bgcolor=ft.Colors.WHITE,
            active_bgcolor="#f4f9fe",
            active_label_color="#24558a",
        )

        assert toggle.bgcolor == ft.Colors.WHITE
        assert toggle.label_text.color != "#24558a"

        toggle.set_value(True)
        assert toggle.bgcolor == "#f4f9fe"
        assert toggle.label_text.color == "#24558a"

        event = MagicMock()
        event.control.value = False
        toggle.switch.on_change(event)
        assert toggle.bgcolor == ft.Colors.WHITE
        assert toggle.label_text.color != "#24558a"

    def test_the_caption_sits_below_the_row_with_the_icon_indent(self) -> None:
        toggle = MenuToggle(
            "Edit mode",
            caption="View only",
            icon=ft.Icons.EDIT,
        )

        assert toggle.content.controls == [toggle._row, toggle._caption_box]
        assert toggle._caption_box.padding.left == MenuToggle.CAPTION_INDENT
        assert toggle.label_text in toggle._row.controls
        assert toggle.caption_text not in toggle._row.controls

    def test_set_caption_updates_text_visibility_and_height(self) -> None:
        toggle = MenuToggle("Edit mode", caption="View only")

        toggle.set_caption("Editing is on")
        assert toggle.caption_text.value == "Editing is on"
        assert toggle.caption_text.visible is True
        assert toggle.height is None

        toggle.set_caption(None)
        assert toggle.caption_text.value == ""
        assert toggle.caption_text.visible is False
        assert toggle.height == TOUCH_TARGET


class TestSettingsComponents:
    """The Settings hub builds from sections, cards and rows."""

    def test_section_heading_and_cards(self) -> None:
        card = SettingsCard(controls=[ft.Text("row")], title="Mode")
        section = SettingsSection("Mode", cards=[card])

        assert section.section_title == "Mode"
        assert section.cards == [card]
        assert section._heading.value == "Mode"
        assert card in section._column.controls

        section.add_card(card)
        assert len(section.cards) == 2
        assert section._column.controls.count(card) == 2

    def test_card_has_title_controls_and_panel_style(self) -> None:
        control = ft.Text("row")
        card = SettingsCard(controls=[control], title="Account")

        assert card.controls_list == [control]
        assert card._heading.value == "Account"
        assert card.bgcolor == ft.Colors.WHITE
        assert card.border is not None
        assert card.shadow is not None

        extra = ft.Text("another")
        card.add_control(extra)
        assert card.controls_list == [control, extra]
        assert extra in card._body.controls

    def test_row_can_be_a_divided_link(self) -> None:
        handler = MagicMock()
        row = SettingsRow(
            "Language",
            value="English",
            icon=ft.Icons.LANGUAGE,
            on_click=handler,
            divided=True,
        )

        assert row.label_text == "Language"
        assert row.value_text == "English"
        assert row.icon_name == ft.Icons.LANGUAGE
        assert row.on_click is handler
        assert row.min_height == TOUCH_TARGET
        assert row.border is not None
        assert any(
            isinstance(control, ft.Text) and control.value == "English"
            for control in row.content.controls
        )

    def test_a_section_forwards_the_viewport_to_cards(self) -> None:
        card = MagicMock()
        section = SettingsSection("Mode", cards=[card])

        section.apply_viewport(Viewport.from_width(390))

        card.apply_viewport.assert_called_once()
