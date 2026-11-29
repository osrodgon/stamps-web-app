"""Unit tests for components/collection/collection_card.py.

Flet lets the component be built without a page, so the tests read what it built:
the pictures it chose, the summary it composed and the percentage it painted. The
files are mocked: whether a picture exists is the frontend's business, not the
test's.
"""

from unittest.mock import patch

import flet as ft
import pytest

from components.collection.collection_card import CollectionCard
from components.colors import DARK_IMG_BG
from core.translations import _
from settings import NO_STAMP


class Cards:
    """Building the data and the component these tests need."""

    @staticmethod
    def data(
        covers: int = 6, series: int = 3, stamps: int = 9, total: int = 14
    ) -> dict:
        """An overview row with as many covers as asked."""
        return {
            "id": 1,
            "name": "Isabel II",
            "series": series,
            "stamps": stamps,
            "total": total,
            "covers": [
                {"year": 1850, "code": f"C{index}"} for index in range(covers)
            ],
        }

    @staticmethod
    def slots(card: CollectionCard) -> list:
        """The collage's slot containers, in paint order."""
        return card.content.controls[0].content.content.controls

    @staticmethod
    def build(
        data: dict,
        lang: str = "en",
        exists: bool = True,
        on_open=None,
        on_rename=None,
        on_delete=None,
    ) -> CollectionCard:
        """A card whose picture files are assumed to exist (or not)."""
        with patch(
            "components.collection.collection_card.os.path.exists", return_value=exists
        ):
            return CollectionCard(
                data,
                lang,
                on_open=on_open,
                on_rename=on_rename,
                on_delete=on_delete,
            )


class TestCover:
    """The collage paints up to six existing files, or the placeholder."""

    def test_no_covers_shows_the_placeholder(self):
        card = Cards.build(Cards.data(covers=0))

        assert len(card._images) == 1
        assert card._images[0].src == NO_STAMP
        assert card._images[0].opacity == 0.55

    def test_one_cover_fills_the_tile(self):
        """A collection with a single stamp shows it big, not as a thumbnail."""
        card = Cards.build(Cards.data(covers=1))

        assert len(card._images) == 1
        assert (card._images[0].width, card._images[0].height) == (252, 232)
        assert card._images[0].src.endswith("C0.webp")

    def test_every_picture_is_contained_in_its_slot(self) -> None:
        """The slots are placed at pixel offsets; the piece stays undistorted."""
        card = Cards.build(Cards.data(covers=5))

        assert all(image.fit == ft.BoxFit.CONTAIN for image in card._images)
        assert all(image.width and image.height for image in card._images)

    def test_four_covers_pile_one_big_and_three_small(self) -> None:
        """The big one top-left, one small under it and two on the right."""
        card = Cards.build(Cards.data(covers=4))

        assert [
            (slot.left, slot.top, slot.width, slot.height)
            for slot in Cards.slots(card)
        ] == [
            (104, 6, 154, 116),
            (104, 120, 154, 116),
            (6, 132, 154, 106),
            (6, 6, 154, 148),
        ]

    def test_the_big_stamp_is_painted_last_and_covers_the_seam(self) -> None:
        """Later children paint on top; the big covers the right column and the small."""
        card = Cards.build(Cards.data(covers=4))
        slots = Cards.slots(card)
        big = slots[-1]

        assert big.left + big.width > slots[0].left
        assert big.top + big.height > slots[2].top

    def test_five_covers_add_a_third_slot_on_the_right(self) -> None:
        card = Cards.build(Cards.data(covers=5))

        assert [
            (slot.left, slot.top, slot.width, slot.height)
            for slot in Cards.slots(card)
        ] == [
            (104, 6, 154, 78),
            (104, 82, 154, 78),
            (104, 158, 154, 78),
            (6, 132, 154, 106),
            (6, 6, 154, 148),
        ]

    def test_three_covers_use_the_full_left_column(self) -> None:
        card = Cards.build(Cards.data(covers=3))

        assert [
            (slot.left, slot.top, slot.width, slot.height)
            for slot in Cards.slots(card)
        ] == [
            (104, 6, 154, 116),
            (104, 120, 154, 116),
            (6, 6, 154, 232),
        ]

    def test_two_covers_are_the_big_one_and_one_more(self) -> None:
        card = Cards.build(Cards.data(covers=2))

        assert [
            (slot.left, slot.top, slot.width, slot.height)
            for slot in Cards.slots(card)
        ] == [
            (104, 6, 154, 232),
            (6, 6, 154, 232),
        ]

    def test_the_tile_is_a_fixed_plate(self) -> None:
        card = Cards.build(Cards.data(covers=4))
        cover = card.content.controls[0]
        tile = cover.content

        assert CollectionCard.COVER_HEIGHT == 260
        assert (
            CollectionCard.COVER_TILE_WIDTH,
            CollectionCard.COVER_TILE_HEIGHT,
        ) == (264, 244)
        assert cover.padding == 0
        assert (tile.width, tile.height) == (264, 244)
        assert tile.bgcolor == DARK_IMG_BG

    def test_the_source_is_relative_to_the_assets_folder(self):
        card = Cards.build(Cards.data(covers=1))

        assert card._images[0].src.startswith("stamps")
        assert "1850" in card._images[0].src

    def test_four_covers_are_painted(self):
        card = Cards.build(Cards.data(covers=4))

        assert len(card._images) == 4

    def test_more_than_five_covers_are_capped(self):
        card = Cards.build(Cards.data(covers=12))

        assert len(card._images) == CollectionCard.MAX_COVERS

    def test_missing_files_are_skipped(self):
        def only_one_file(path: str) -> bool:
            return path.endswith("C2.webp")

        with patch(
            "components.collection.collection_card.os.path.exists",
            side_effect=only_one_file,
        ):
            card = CollectionCard(Cards.data(covers=6), "en")

        assert len(card._images) == 1
        assert card._images[0].src.endswith("C2.webp")

    def test_no_existing_file_falls_back_to_the_placeholder(self):
        card = Cards.build(Cards.data(covers=6), exists=False)

        assert len(card._images) == 1
        assert card._images[0].src == NO_STAMP


class TestBody:
    """The name, the counts and the progress line."""

    def test_the_percentage_is_rounded(self):
        card = Cards.build(Cards.data(stamps=9, total=14))

        assert card._percentage.value == "64%"

    def test_the_progress_value_is_the_ratio(self):
        card = Cards.build(Cards.data(stamps=9, total=14))

        assert card._progress.value == pytest.approx(9 / 14)

    def test_an_empty_collection_has_no_percentage(self):
        card = Cards.build(Cards.data(stamps=0, total=0))

        assert card._percentage.value == "—"
        assert card._progress.value == 0

    def test_the_body_is_compact(self) -> None:
        """The body uses its own 12/14 padding and 4 px spacing, not the shared 20."""
        card = Cards.build(Cards.data())
        body = card.content.controls[1]
        column = body.content

        assert (body.padding.left, body.padding.right) == (12, 12)
        assert (body.padding.top, body.padding.bottom) == (14, 14)
        assert column.spacing == 4

    def test_the_summary_carries_both_counts(self, mocker):
        mocker.patch(
            "components.collection.collection_card._",
            side_effect=lambda key, **values: (
                f"{key}:{values['series']}/{values['stamps']}"
            ),
        )

        card = Cards.build(Cards.data(series=3, stamps=9))

        assert card._summary.value == "collections.summary:3/9"

    def test_zero_counts_read_as_zero(self, mocker):
        mocker.patch(
            "components.collection.collection_card._",
            side_effect=lambda key, **values: f"{values['series']}/{values['stamps']}",
        )

        card = Cards.build(Cards.data(series=0, stamps=0, total=0))

        assert card._summary.value == "0/0"


class TestClick:
    """The card does not pretend to be a link until the route exists."""

    def test_it_is_not_clickable_yet(self):
        card = Cards.build(Cards.data())

        assert card.on_click is None

    def test_it_is_clickable_when_given_a_handler(self):
        opened = []

        card = Cards.build(Cards.data(), on_open=opened.append)
        card.on_click(None)

        assert opened == [1]

    def test_it_keeps_the_callback_for_later(self):
        def open_collection(collection_id: int) -> None:
            """Stand-in for the navigation B3 will add."""

        card = Cards.build(Cards.data(), on_open=open_collection)

        assert card._on_open is open_collection


class TestActions:
    """The card acts with the same pencil and bin as the rest of the app."""

    def test_no_handlers_means_no_icons(self):
        card = Cards.build(Cards.data())

        assert card._actions == []

    def test_it_offers_edit_then_delete(self):
        card = Cards.build(
            Cards.data(),
            on_rename=lambda collection: None,
            on_delete=lambda collection: None,
        )

        assert [action.icon for action in card._actions] == [
            ft.Icons.EDIT,
            ft.Icons.DELETE,
        ]
        assert card._actions[0].tooltip == _("collections.rename")
        assert card._actions[1].tooltip == _("collections.delete_title")
        assert (
            card._actions[0].style.color[ft.ControlState.HOVERED]
            == ft.Colors.ORANGE_700
        )
        assert (
            card._actions[1].style.color[ft.ControlState.HOVERED]
            == ft.Colors.RED_700
        )

    def test_only_the_handler_it_has(self):
        """Rename without delete is a card with a pencil and no bin."""
        card = Cards.build(Cards.data(), on_rename=lambda collection: None)

        assert [action.icon for action in card._actions] == [ft.Icons.EDIT]

    def test_each_icon_calls_its_handler_with_the_row(self):
        renamed = []
        deleted = []
        data = Cards.data()

        card = Cards.build(data, on_rename=renamed.append, on_delete=deleted.append)
        edit, delete = card._actions

        edit.on_click(None)
        delete.on_click(None)

        assert renamed == [data]
        assert deleted == [data]
