"""Unit tests for the stamp card with the user's copy (plan step B4).

The card is built on a mocked `ft.Page` (the date picker needs its overlay). The
callbacks are mocked: what is checked is what the card paints, the six fields it
sends and what it does with the answer.
"""

from unittest.mock import AsyncMock, MagicMock, patch

import flet as ft
import pytest

from components.collection.collection_stamp_card import CollectionStampCard
from components.constants import TOUCH_TARGET
from components.form.dropdown import Dropdown as HouseDropdown
from components.form.text_field import TextField as HouseTextField
from core.translations import _
from core.viewport import Viewport
from settings import NO_STAMP


class Texts:
    """Every visible string of a control tree."""

    @classmethod
    def walk(cls, control) -> list:
        """Every control of the tree, containers included."""
        found: list = [control]
        for child in (getattr(control, "controls", None) or []):
            found.extend(cls.walk(child))
        content = getattr(control, "content", None)
        if content is not None and not isinstance(content, (str, int, float)):
            found.extend(cls.walk(content))
        return found

    @classmethod
    def of(cls, control) -> list[str]:
        """Walk the controls and collect the `Text` values."""
        found: list[str] = []
        if isinstance(control, ft.Text):
            found.append(control.value or "")
            found.extend(span.text for span in (control.spans or []))
        for child in (getattr(control, "controls", None) or []):
            found.extend(cls.of(child))
        content = getattr(control, "content", None)
        if content is not None and not isinstance(content, (str, int, float)):
            found.extend(cls.of(content))
        return found


class Cards:
    """Building the data and the card these tests need."""

    ITEM = {
        "id": 4,
        "condition_type": {"id": 1, "name": "Mint"},
        "location": {"id": 2, "name": "Album 1"},
        "quantity": 2,
        "price_paid": "120.00",
        "acquisition_date": "2024-03-12",
        "note": "Small thin on the back",
    }

    @staticmethod
    def stamp(item: dict = None) -> dict:
        """One detail row."""
        return {
            "id": 10,
            "name": "6 cuartos",
            "edifil_code": "1",
            "fesofi_code": "0001",
            "face_value": "6 cuartos",
            "colors": ["Negro"],
            "market_value_mnh": "300.00",
            "market_value_used": "30.00",
            "issue_year": "1850",
            "description": "Un sello de prueba. " * 12,
            "item": item,
        }

    @staticmethod
    def page() -> MagicMock:
        """A page with an overlay and no rendering."""
        page = MagicMock(spec=ft.Page)
        page.overlay = []
        page.update = MagicMock()
        return page

    @classmethod
    def build(
        cls,
        item: dict = None,
        stamp: dict = None,
        viewport: Viewport = None,
        **callbacks,
    ) -> CollectionStampCard:
        """A card with the callbacks the test needs."""
        return CollectionStampCard(
            cls.page(),
            stamp if stamp is not None else cls.stamp(item),
            "en",
            condition_types=[{"id": 1, "name": "Mint"}, {"id": 2, "name": "Used"}],
            locations=[{"id": 2, "name": "Album 1"}],
            viewport=viewport,
            **callbacks,
        )


class TestDisplay:
    """The copy, or the button to create it."""

    def test_an_owned_stamp_shows_its_copy(self):
        card = Cards.build(Cards.ITEM)

        texts = Texts.of(card._copy_box)

        assert "Mint" in texts
        assert "Album 1" in texts
        assert "Small thin on the back" in texts
        assert "Condition" in texts
        assert "Quantity" in texts
        assert "Location" in texts

    def test_editing_swaps_the_pencil_and_the_bin_for_accept_and_cancel(self) -> None:
        card = Cards.build(Cards.ITEM)

        card._start_edit(None)

        actions = [
            control
            for control in Texts.walk(card._copy_box)
            if isinstance(control, ft.IconButton)
        ]

        assert [action.icon for action in actions] == [
            ft.Icons.CHECK,
            ft.Icons.CLOSE,
        ]
        assert actions[0].tooltip == _("collections.save")
        assert actions[1].tooltip == _("collections.cancel")

    def test_a_stamp_without_a_copy_offers_to_add_it(self):
        card = Cards.build()

        texts = Texts.of(card._copy_box)
        actions = [
            control
            for control in Texts.walk(card._copy_box)
            if isinstance(control, ft.IconButton)
        ]

        assert _("collections.your_copy") in texts
        assert _("collections.no_copy") in texts
        assert [action.icon for action in actions] == [ft.Icons.ADD]
        assert actions[0].tooltip == _("collections.add_my_copy")

    def test_set_item_repaints_and_reports(self):
        changed = MagicMock()
        card = Cards.build(on_changed=changed)

        card.set_item(Cards.ITEM)

        assert card.item == Cards.ITEM
        assert "Mint" in Texts.of(card._copy_box)
        changed.assert_called_once_with()

    def test_set_item_can_go_back_to_no_copy(self):
        card = Cards.build(Cards.ITEM)

        card.set_item(None)

        assert card.item is None
        assert _("collections.no_copy") in Texts.of(card._copy_box)


class TestCatalogue:
    """The read-only half, as the mockup: codes, face value, colour and pills."""

    def test_it_shows_the_codes_face_value_and_colour(self):
        card = Cards.build(Cards.ITEM)

        texts = " · ".join(Texts.of(card.content))

        assert "FESOFI " in texts
        assert "0001 · " in texts
        assert "6 cuartos" in texts
        assert "Negro" in texts

    def test_the_picture_is_big_enough_to_read(self):
        """The mockup's 96 read small in a two-column card; it is 176 now."""
        assert CollectionStampCard.PLATE_SIZE == 176

    def test_it_paints_the_description(self) -> None:
        card = Cards.build(Cards.ITEM)

        assert any(
            "Un sello de prueba." in text for text in Texts.of(card.content)
        )

    def test_a_stamp_without_description_paints_none(self) -> None:
        data = Cards.stamp()
        data.pop("description")

        card = Cards.build(stamp=data)

        assert not any(
            "Un sello de prueba." in text for text in Texts.of(card.content)
        )

    def test_it_shows_both_values_as_pills(self):
        card = Cards.build(Cards.ITEM)

        texts = Texts.of(card.content)

        assert any("Mint" in text and "300" in text for text in texts)
        assert any("Used" in text and "30" in text for text in texts)


class TestFormLook:
    """The form uses the house controls, like the rest of the collection screens."""

    def test_the_text_fields_are_the_house_ones(self):
        card = Cards.build(Cards.ITEM)
        card._start_edit(None)

        assert isinstance(card._quantity, HouseTextField)
        assert isinstance(card._paid, HouseTextField)
        assert isinstance(card._note, HouseTextField)

    def test_the_form_labels_are_written_as_the_catalogue_does(self) -> None:
        """No `.upper()`: the field paints them in small capitals (2026-12-02)."""
        card = Cards.build(Cards.ITEM)
        card._start_edit(None)

        assert card._quantity.label == _("collections.quantity")
        assert card._paid.label == _("collections.paid")
        assert card._date.label == _("collections.acquired")
        assert card._condition.label == _("collections.condition")
        assert card._location.label == _("collections.location")
        assert card._note.label == _("collections.note")

    def test_the_selects_are_the_house_dropdowns(self):
        card = Cards.build(Cards.ITEM)
        card._start_edit(None)

        assert isinstance(card._condition, HouseDropdown)
        assert isinstance(card._location, HouseDropdown)

    def test_a_select_without_reference_rows_is_disabled(self):
        card = CollectionStampCard(
            Cards.page(), Cards.stamp(Cards.ITEM), "en", condition_types=[], locations=[]
        )
        card._start_edit(None)

        assert card._condition.disabled is True
        assert card._location.disabled is True


class TestTranslatedReferences:
    """Condition and location read in the language on screen (2026-11-30)."""

    @staticmethod
    def card(lang: str) -> CollectionStampCard:
        return CollectionStampCard(
            Cards.page(),
            Cards.stamp(Cards.ITEM),
            lang,
            condition_types=[{"id": 1, "name": "Nuevo", "name_en": "New"}],
            locations=[{"id": 2, "name": "Álbum", "name_en": "Album"}],
        )

    def test_the_options_are_written_in_english(self) -> None:
        card = self.card("en")
        card._start_edit(None)

        assert card._condition.options[0].text == "New"
        assert card._location.options[0].text == "Album"

    def test_the_options_are_written_in_spanish(self) -> None:
        card = self.card("es")
        card._start_edit(None)

        assert card._condition.options[0].text == "Nuevo"
        assert card._location.options[0].text == "Álbum"

    def test_the_copy_shows_the_label_of_the_language(self) -> None:
        item = dict(Cards.ITEM)
        item["condition_type"] = {"id": 1, "name": "Nuevo", "name_en": "New"}
        item["location"] = {"id": 2, "name": "Álbum", "name_en": "Album"}

        card = CollectionStampCard(
            Cards.page(), Cards.stamp(item), "en", condition_types=[], locations=[]
        )

        texts = Texts.of(card._copy_box)

        assert "New" in texts
        assert "Album" in texts
        assert "Nuevo" not in texts


class TestTheSelectsAreSorted:
    """The dropdowns read in alphabetical order, accents in their place."""

    @staticmethod
    def card(lang: str) -> CollectionStampCard:
        return CollectionStampCard(
            Cards.page(),
            Cards.stamp(Cards.ITEM),
            lang,
            condition_types=[
                {"id": 2, "name": "Usado", "name_en": "Used"},
                {"id": 1, "name": "Nuevo", "name_en": "New"},
            ],
            locations=[
                {"id": 3, "name": "Otros", "name_en": "Other"},
                {"id": 1, "name": "Álbum", "name_en": "Album"},
                {"id": 2, "name": "Archivador", "name_en": "Binder"},
            ],
        )

    def test_the_conditions_read_in_order(self) -> None:
        card = self.card("es")
        card._start_edit(None)

        assert [option.text for option in card._condition.options] == [
            "Nuevo",
            "Usado",
        ]

    def test_an_accented_name_goes_where_it_belongs(self) -> None:
        """`Álbum` first: sorted by code point it would come after `Otros`."""
        card = self.card("es")
        card._start_edit(None)

        assert [option.text for option in card._location.options] == [
            "Álbum",
            "Archivador",
            "Otros",
        ]

    def test_the_order_follows_the_language(self) -> None:
        card = self.card("en")
        card._start_edit(None)

        assert [option.text for option in card._condition.options] == [
            "New",
            "Used",
        ]


class TestCopyGrid:
    """Five fields in one row, with the note on its own line."""

    def test_the_copy_block_keeps_its_height_with_or_without_a_copy(self) -> None:
        owned = Cards.build(Cards.ITEM)
        unowned = Cards.build()

        assert owned._copy_box.height == CollectionStampCard.COPY_HEIGHT
        assert unowned._copy_box.height == CollectionStampCard.COPY_HEIGHT

    def test_the_note_is_clamped_with_an_ellipsis(self) -> None:
        card = Cards.build(Cards.ITEM)

        note = next(
            control
            for control in Texts.walk(card._copy_box)
            if isinstance(control, ft.Text)
            and control.value == "Small thin on the back"
        )

        assert note.max_lines == 1
        assert note.overflow == ft.TextOverflow.ELLIPSIS
        assert note.expand is True

    def test_the_form_keeps_its_own_height(self) -> None:
        card = Cards.build(Cards.ITEM)

        card._start_edit(None)

        assert card._copy_box.height is None

    def test_it_is_a_grid_of_five_cells(self):
        card = Cards.build(Cards.ITEM)

        rows = [
            control
            for control in card._copy_box.content.controls
            if isinstance(control, ft.Row)
            and control.controls
            and all(isinstance(cell, ft.Column) for cell in control.controls)
        ]

        assert len(rows) == 1
        assert len(rows[0].controls) == 5

    def test_it_offers_the_pencil_then_the_bin(self):
        """Both icons, the app's look, edit before delete."""
        card = Cards.build(Cards.ITEM)

        actions = [
            control
            for control in Texts.walk(card._copy_box)
            if isinstance(control, ft.IconButton)
        ]

        assert [action.icon for action in actions] == [
            ft.Icons.EDIT,
            ft.Icons.DELETE,
        ]
        assert actions[0].tooltip == _("collections.edit")
        assert actions[1].tooltip == _("collections.remove")

    def test_the_form_does_not_carry_the_remove_button(self):
        """Removing is the bin beside the pencil, not a button under the fields."""
        card = Cards.build(Cards.ITEM)
        card._start_edit(None)

        texts = " · ".join(Texts.of(card._copy_box))

        assert _("collections.remove") not in texts


class TestLayout:
    """A wrapping Row with an expand child breaks Flutter; these rows do not wrap."""

    def test_the_card_row_does_not_wrap(self):
        card = Cards.build(Cards.ITEM)

        assert card.content.wrap is not True

    def test_the_form_rows_do_not_wrap(self):
        card = Cards.build(Cards.ITEM)
        card._start_edit(None)

        rows = [
            control
            for control in card._copy_box.content.controls
            if isinstance(control, ft.Row)
        ]

        assert rows
        assert all(row.wrap is not True for row in rows)


class TestPicture:
    """The picture is the file, or the placeholder."""

    def test_it_paints_the_picture_when_the_file_exists(self):
        with patch(
            "components.collection.collection_stamp_card.os.path.exists",
            return_value=True,
        ):
            card = Cards.build()

        assert card._image.src.endswith("0001.webp")

    def test_a_missing_file_uses_the_placeholder(self):
        with patch(
            "components.collection.collection_stamp_card.os.path.exists",
            return_value=False,
        ):
            card = Cards.build()

        assert card._image.src == NO_STAMP


class TestForm:
    """The six fields, and their two validations."""

    def test_the_form_starts_with_the_current_values(self):
        card = Cards.build(Cards.ITEM)

        card._start_edit(None)

        assert card._quantity.value == "2"
        assert card._paid.value == "120.00"
        assert card._condition.value == "1"
        assert card._location.value == "2"

    def test_the_payload_has_the_six_fields(self):
        card = Cards.build(Cards.ITEM)
        card._start_edit(None)
        card._quantity.value = "3"
        card._note.value = "  a note  "

        payload = card._payload()

        assert payload == {
            "condition_type": 1,
            "quantity": 3,
            "price_paid": "120.00",
            "acquisition_date": "2024-03-12",
            "location": 2,
            "note": "a note",
        }

    def test_a_quantity_below_one_is_refused(self):
        card = Cards.build(Cards.ITEM)
        card._start_edit(None)
        card._quantity.value = "0"

        assert card._payload() is None
        assert card._error.visible is True

    def test_a_non_numeric_price_is_refused(self):
        card = Cards.build(Cards.ITEM)
        card._start_edit(None)
        card._paid.value = "doce"

        assert card._payload() is None
        assert card._error.visible is True

    def test_a_peseta_price_is_sent_in_euros(self):
        card = Cards.build(Cards.ITEM)
        card._start_edit(None)
        card._paid.value = "3p"

        payload = card._payload()

        assert payload["price_paid"] == "0.018"

    def test_a_broken_peseta_amount_is_refused(self):
        card = Cards.build(Cards.ITEM)
        card._start_edit(None)
        card._paid.value = "3p5"

        assert card._payload() is None
        assert card._error.visible is True

    def test_leaving_the_paid_field_rewrites_pesetas(self):
        card = Cards.build(Cards.ITEM)
        card._start_edit(None)
        card._paid.value = "3,5p"
        card._page.update.reset_mock()

        card._convert_paid(None)

        assert card._paid.value == "0.021"
        assert card._page.update.called

    def test_a_price_in_euros_is_left_as_typed(self):
        card = Cards.build(Cards.ITEM)
        card._start_edit(None)
        card._paid.value = "12.50"
        card._page.update.reset_mock()

        card._convert_paid(None)

        assert card._paid.value == "12.50"
        assert not card._page.update.called


class TestWrites:
    """The card sends and adopts what the API answered."""

    async def test_save_adopts_the_answer(self):
        saved = dict(Cards.ITEM, quantity=3)
        on_save = AsyncMock(return_value=saved)
        card = Cards.build(Cards.ITEM, on_save=on_save)
        card._start_edit(None)
        card._quantity.value = "3"

        await card._save(None)

        assert card.item == saved
        assert on_save.await_count == 1

    async def test_a_refused_save_keeps_the_form(self):
        on_save = AsyncMock(return_value=None)
        card = Cards.build(Cards.ITEM, on_save=on_save)
        card._start_edit(None)

        await card._save(None)

        assert card._editing is True
        assert card._error.visible is True

    async def test_add_adopts_the_new_item(self):
        on_add = AsyncMock(return_value=Cards.ITEM)
        card = Cards.build(on_add=on_add)

        await card._add(None)

        assert card.item == Cards.ITEM

    async def test_remove_asks_once(self):
        card = Cards.build(Cards.ITEM)

        card._confirm_remove(None)

        assert len(card._page.overlay) == 1
        assert card._confirm_dialog.open is True


class TestResponsiveCard:
    """M6: compact plate, copy grid and reflowing form."""

    @staticmethod
    def viewport(width: int) -> Viewport:
        return Viewport.from_width(width, 900)

    def test_phone_uses_the_small_plate_and_auto_copy_height(self) -> None:
        card = Cards.build(Cards.ITEM, viewport=self.viewport(390))

        assert card._compact is True
        assert card._plate.width == CollectionStampCard.PHONE_PLATE_SIZE == 108
        assert card._image.width == 100
        assert card._copy_box.height is None
        assert card.padding.left == 12
        assert card.padding.top == 12

    def test_tablet_uses_the_middle_plate_and_auto_copy_height(self) -> None:
        card = Cards.build(Cards.ITEM, viewport=self.viewport(768))

        assert card._plate.width == CollectionStampCard.TABLET_PLATE_SIZE == 128
        assert card._image.width == 120
        assert card._copy_box.height is None

    def test_phone_copy_grid_is_two_columns_with_full_location(self) -> None:
        card = Cards.build(Cards.ITEM, viewport=self.viewport(390))

        grid = next(
            control
            for control in card._copy_box.content.controls
            if isinstance(control, ft.ResponsiveRow)
        )

        assert len(grid.controls) == 5
        assert [cell.col for cell in grid.controls] == [
            {"xs": 6},
            {"xs": 6},
            {"xs": 6},
            {"xs": 6},
            {"xs": 12},
        ]
        assert all(cell.expand is False for cell in grid.controls)

    def test_tablet_keeps_the_five_copy_values_in_one_row(self) -> None:
        card = Cards.build(Cards.ITEM, viewport=self.viewport(768))

        row = next(
            control
            for control in card._copy_box.content.controls
            if isinstance(control, ft.Row)
            and control.controls
            and all(isinstance(cell, ft.Column) for cell in control.controls)
        )

        assert len(row.controls) == 5
        assert all(cell.expand is True for cell in row.controls)

    def test_compact_action_icons_get_touch_targets(self) -> None:
        card = Cards.build(Cards.ITEM, viewport=self.viewport(390))

        icons = [
            control
            for control in Texts.walk(card._copy_box)
            if isinstance(control, ft.IconButton)
        ]

        assert icons
        assert all(icon.width == TOUCH_TARGET for icon in icons)
        assert all(icon.height == TOUCH_TARGET for icon in icons)

    def test_remove_confirmation_actions_are_touch_high(self) -> None:
        card = Cards.build(Cards.ITEM, viewport=self.viewport(390))

        card._confirm_remove(None)

        assert all(action.height == TOUCH_TARGET for action in card._confirm_dialog.actions)

    def test_resizing_display_reflows_in_place(self) -> None:
        card = Cards.build(Cards.ITEM)

        card.apply_viewport(self.viewport(390))
        phone_grid = card._copy_box.content.controls[1]
        assert card._plate.width == 108
        assert isinstance(phone_grid, ft.ResponsiveRow)
        assert card._copy_box.height is None

        card.apply_viewport(self.viewport(1440))
        desktop_grid = card._copy_box.content.controls[1]
        assert card._plate.width == CollectionStampCard.PLATE_SIZE
        assert card._image.width == CollectionStampCard.PLATE_SIZE - 8
        assert isinstance(desktop_grid, ft.Row)
        assert card._copy_box.height == CollectionStampCard.COPY_HEIGHT
        assert all(
            icon.width == 24 for icon in Texts.walk(card._copy_box)
            if isinstance(icon, ft.IconButton)
        )

    def test_form_is_a_responsive_grid_with_field_columns(self) -> None:
        card = Cards.build(Cards.ITEM, viewport=self.viewport(390))
        card._start_edit(None)

        grid = card._form_grid

        assert isinstance(grid, ft.ResponsiveRow)
        assert grid.controls == [
            card._condition,
            card._quantity,
            card._paid,
            card._date,
            card._location,
            card._note,
        ]
        assert card._condition.col == CollectionStampCard.FORM_COLUMNS["condition"]
        assert card._quantity.col == CollectionStampCard.FORM_COLUMNS["quantity"]
        assert card._paid.col == CollectionStampCard.FORM_COLUMNS["paid"]
        assert card._date.col == CollectionStampCard.FORM_COLUMNS["date"]
        assert card._location.col == CollectionStampCard.FORM_COLUMNS["location"]
        assert card._note.col == CollectionStampCard.FORM_COLUMNS["note"]

    def test_resize_while_editing_keeps_the_fields_and_values(self) -> None:
        card = Cards.build(Cards.ITEM, viewport=self.viewport(390))
        card._start_edit(None)
        card._quantity.value = "7"
        card._note.value = "Kept while resizing"
        fields = (
            card._condition,
            card._quantity,
            card._paid,
            card._date,
            card._location,
            card._note,
        )
        grid = card._form_grid

        card.apply_viewport(self.viewport(768))

        assert card._editing is True
        assert card._form_grid is grid
        assert (
            card._condition,
            card._quantity,
            card._paid,
            card._date,
            card._location,
            card._note,
        ) == fields
        assert card._quantity.value == "7"
        assert card._note.value == "Kept while resizing"
        assert card._copy_box.content is not None
        assert card._copy_box.height is None
        assert card._plate.width == 128
        assert all(
            icon.width == TOUCH_TARGET
            for icon in Texts.walk(card._copy_box)
            if isinstance(icon, ft.IconButton)
        )

        card.apply_viewport(self.viewport(1440))

        assert card._editing is True
        assert card._form_grid is grid
        assert card._quantity.value == "7"
        assert card._copy_box.height is None
        assert card._plate.width == 176


class TestEditMode:
    """The card hides its copy actions in view mode and guards its handlers."""

    @staticmethod
    def copy_icons(card: CollectionStampCard) -> list:
        return [
            control
            for control in Texts.walk(card._copy_box)
            if isinstance(control, ft.IconButton)
        ]

    def test_view_mode_hides_edit_and_delete_but_keeps_the_values(self) -> None:
        card = Cards.build(Cards.ITEM)

        card.apply_edit_mode(False)

        assert self.copy_icons(card) == []
        assert "Mint" in Texts.of(card._copy_box)
        assert "Album 1" in Texts.of(card._copy_box)

        card.apply_edit_mode(True)
        assert [icon.icon for icon in self.copy_icons(card)] == [
            ft.Icons.EDIT,
            ft.Icons.DELETE,
        ]

    def test_view_mode_hides_add_my_copy_for_an_unowned_stamp(self) -> None:
        card = Cards.build()

        card.apply_edit_mode(False)
        assert self.copy_icons(card) == []
        assert _("collections.no_copy") in Texts.of(card._copy_box)

        card.apply_edit_mode(True)
        assert [icon.icon for icon in self.copy_icons(card)] == [ft.Icons.ADD]

    def test_entering_view_closes_an_open_form(self) -> None:
        card = Cards.build(Cards.ITEM)
        card._start_edit(None)
        assert card.editing is True

        card.apply_edit_mode(False)

        assert card.editing is False
        assert self.copy_icons(card) == []
        assert "Mint" in Texts.of(card._copy_box)

    async def test_view_mode_guards_the_handlers(self) -> None:
        on_save = AsyncMock(return_value=Cards.ITEM)
        on_add = AsyncMock(return_value=Cards.ITEM)
        on_remove = AsyncMock(return_value=True)
        card = Cards.build(
            Cards.ITEM,
            on_save=on_save,
            on_add=on_add,
            on_remove=on_remove,
        )
        card.apply_edit_mode(False)

        card._start_edit(None)
        assert card.editing is False
        card._confirm_remove(None)
        assert card._page.overlay == []
        await card._save(None)
        await card._add(None)

        on_save.assert_not_awaited()
        on_add.assert_not_awaited()
        on_remove.assert_not_awaited()
