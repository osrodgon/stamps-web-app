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
from components.constants import FONT_FAMILY_SMALL_CAPS, FONT_SIZE_DEFAULT
from core.translations import _
from core.viewport import Viewport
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
        return card.content.controls[0].content.controls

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
    """Up to three stamps on the band, one per cell, none of them hidden."""

    def test_no_covers_shows_the_placeholder(self):
        card = Cards.build(Cards.data(covers=0))

        assert len(card._images) == 1
        assert card._images[0].src == NO_STAMP
        assert card._images[0].opacity == 0.55

    def test_one_cover_takes_the_middle(self):
        """A collection with a single stamp shows it centred, turned a little."""
        card = Cards.build(Cards.data(covers=1))
        cell = Cards.slots(card)[0]

        assert len(card._images) == 1
        assert cell.expand == 1
        assert cell.rotate.angle == -0.06
        assert card._images[0].src.endswith("C0.webp")

    def test_three_covers_divide_the_band(self):
        """Equal cells, a turn each, and the middle one bigger."""
        card = Cards.build(Cards.data(covers=3))

        assert [
            (cell.expand, cell.rotate.angle, cell.margin.top, cell.alignment)
            for cell in Cards.slots(card)
        ] == [
            (1, -0.17, 10, ft.Alignment.CENTER_LEFT),
            (1, 0.0, 0, ft.Alignment.CENTER),
            (1, 0.17, 16, ft.Alignment.CENTER_RIGHT),
        ]

    def test_two_covers_sit_side_by_side(self):
        card = Cards.build(Cards.data(covers=2))

        assert [
            (cell.expand, cell.rotate.angle, cell.margin.top)
            for cell in Cards.slots(card)
        ] == [
            (1, -0.07, 0),
            (1, 0.07, 14),
        ]

    def test_the_angles_are_fixed_per_position(self) -> None:
        """Four cards in a row must not move: the same cells every load."""
        first = Cards.build(Cards.data(covers=3))
        second = Cards.build(Cards.data(covers=3))

        assert [cell.rotate.angle for cell in Cards.slots(first)] == [
            cell.rotate.angle for cell in Cards.slots(second)
        ]

    def test_every_picture_is_sized_by_area(self) -> None:
        """The piece grows over its cell by the root of its aspect ratio.

        The files cannot be read here (the paths are mocked), so the average stamp
        is assumed and the zoom is exactly `ZOOM`.
        """
        card = Cards.build(Cards.data(covers=3))

        assert all(image.fit == ft.BoxFit.CONTAIN for image in card._images)
        for cell in Cards.slots(card):
            assert cell.content.scale.scale == pytest.approx(CollectionCard.ZOOM)
            assert cell.content.scale.alignment == cell.alignment

    def test_a_wide_stamp_grows_and_a_tall_one_shrinks(self) -> None:
        """Area, not width: the flat one is scaled up and the tall one down."""
        wide = CollectionCard._zoom(1.15)
        tall = CollectionCard._zoom(0.72)

        assert wide > CollectionCard.ZOOM > tall

    def test_the_extreme_ratios_are_clamped(self) -> None:
        """A 1.4 landscape would swallow its neighbours at its true ratio."""
        assert CollectionCard.MIN_ASPECT <= CollectionCard.DEFAULT_ASPECT
        assert CollectionCard.MAX_ASPECT >= CollectionCard.DEFAULT_ASPECT
        width = round(150 * CollectionCard.MAX_ASPECT ** 0.5)
        assert width < 150 * 1.4 ** 0.5

    def test_the_aspect_ratio_is_read_once_per_file(self, tmp_path, mocker) -> None:
        """A portrait and a landscape get different widths at the same height."""
        CollectionCard._ASPECTS.clear()
        picture = mocker.patch(
            "components.collection.collection_card.Picture.open"
        )
        picture.return_value.__enter__.return_value.size = (100, 200)

        aspect = CollectionCard._aspect("1850", "C0")

        assert aspect == 0.5
        CollectionCard._aspect("1850", "C0")
        assert picture.call_count == 1

    def test_an_unreadable_file_falls_back_to_the_average(self, mocker) -> None:
        CollectionCard._ASPECTS.clear()
        mocker.patch(
            "components.collection.collection_card.Picture.open",
            side_effect=OSError,
        )

        assert CollectionCard._aspect("1850", "nope") == CollectionCard.DEFAULT_ASPECT

    def test_the_shadow_is_the_stamp_itself_tinted(self) -> None:
        """A box shadow paints the container's rectangle; the silhouette does not.

        Each cell stacks a tinted black copy of the picture two pixels lower. The
        blur was removed after seeing it (it read as a band, not a shadow) and the
        tint came down to a quarter, so it is a hard edge and not a smudge.
        """
        card = Cards.build(Cards.data(covers=3))

        for cell in Cards.slots(card):
            stacked = cell.content.content.controls
            shadow, stamp = stacked[0], stacked[-1]
            assert shadow.blur is None
            assert shadow.margin.top == 2
            assert shadow.content.color == ft.Colors.with_opacity(0.25, ft.Colors.BLACK)
            assert shadow.content.color_blend_mode is ft.BlendMode.SRC_IN
            assert shadow.content.src == stamp.src
            assert cell.shadow is None

    def test_the_band_has_no_plate_and_fills_the_card(self) -> None:
        card = Cards.build(Cards.data(covers=3))
        cover = card.content.controls[0]

        assert CollectionCard.COVER_HEIGHT == 260
        assert cover.padding.left == CollectionCard.COVER_PADDING
        assert cover.bgcolor == ft.Colors.WHITE
        assert card.content.horizontal_alignment == ft.CrossAxisAlignment.STRETCH

    def test_the_source_is_relative_to_the_assets_folder(self):
        card = Cards.build(Cards.data(covers=1))

        assert card._images[0].src.startswith("stamps")
        assert "1850" in card._images[0].src

    def test_only_three_are_painted(self):
        """The API sends at most three; the band does not take a fourth."""
        card = Cards.build(Cards.data(covers=5))

        assert len(card._images) == CollectionCard.MAX_COVERS == 3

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

    def test_the_summary_wears_small_caps(self) -> None:
        """The counts line is a label, not a sentence (2026-12-02)."""
        card = Cards.build(Cards.data())

        assert card._summary.font_family == FONT_FAMILY_SMALL_CAPS
        assert card._summary.size == FONT_SIZE_DEFAULT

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

    def test_edit_mode_shows_and_hides_the_actions(self):
        card = Cards.build(
            Cards.data(),
            on_rename=lambda collection: None,
            on_delete=lambda collection: None,
        )

        card.apply_edit_mode(False)
        assert all(action.visible is False for action in card._actions)

        card.apply_edit_mode(True)
        assert all(action.visible is True for action in card._actions)

    def test_edit_mode_does_not_change_the_open_handler(self):
        opened = []
        card = Cards.build(Cards.data(), on_open=opened.append)

        card.apply_edit_mode(False)
        card.on_click(None)

        assert opened == [1]


class TestCardViewport:
    """Cover band, pieces and action targets follow the viewport class."""

    def test_phone_shrinks_the_band_cells_and_zoom(self) -> None:
        card = Cards.build(Cards.data(covers=3))

        card.apply_viewport(Viewport.from_width(360))

        assert card._cover_box.height == CollectionCard.PHONE_COVER_HEIGHT == 190
        assert card.content.controls[0].height == 190
        for cell in Cards.slots(card):
            assert cell.height == CollectionCard.PHONE_COVER_CELL_HEIGHT == 150
            assert cell.content.scale.scale == pytest.approx(
                CollectionCard.PHONE_ZOOM
            )

    def test_tablet_uses_the_middle_sizes(self) -> None:
        card = Cards.build(Cards.data(covers=3))

        card.apply_viewport(Viewport.from_width(768))

        assert card._cover_box.height == CollectionCard.TABLET_COVER_HEIGHT == 220
        for cell in Cards.slots(card):
            assert cell.height == CollectionCard.TABLET_COVER_CELL_HEIGHT == 180
            assert cell.content.scale.scale == pytest.approx(
                CollectionCard.TABLET_ZOOM
            )

    def test_desktop_keeps_the_original_sizes(self) -> None:
        card = Cards.build(Cards.data(covers=3))

        card.apply_viewport(Viewport.from_width(390))
        card.apply_viewport(Viewport.from_width(1440))

        assert card._cover_box.height == CollectionCard.COVER_HEIGHT == 260
        for cell in Cards.slots(card):
            assert cell.height == CollectionCard.COVER_CELL_HEIGHT == 216
            assert cell.content.scale.scale == pytest.approx(CollectionCard.ZOOM)

    def test_initial_viewport_applies_at_construction(self) -> None:
        with patch(
            "components.collection.collection_card.os.path.exists", return_value=True
        ):
            card = CollectionCard(
                Cards.data(covers=3),
                "en",
                viewport=Viewport.from_width(390),
            )

        assert card._cover_box.height == 190

    def test_placeholder_thumbnail_also_shrinks_and_returns(self) -> None:
        card = Cards.build(Cards.data(covers=0), exists=False)

        card.apply_viewport(Viewport.from_width(360))
        assert card._single_image.width == CollectionCard.PHONE_SINGLE_THUMBNAIL_HEIGHT
        assert card._single_image.height == CollectionCard.PHONE_SINGLE_THUMBNAIL_HEIGHT

        card.apply_viewport(Viewport.from_width(768))
        assert card._single_image.width == CollectionCard.TABLET_SINGLE_THUMBNAIL_HEIGHT

        card.apply_viewport(Viewport.from_width(1440))
        assert card._single_image.width == CollectionCard.SINGLE_THUMBNAIL_HEIGHT
        assert card._single_image.height == CollectionCard.SINGLE_THUMBNAIL_HEIGHT

    def test_action_targets_are_touch_sized_on_phone_and_tablet(self) -> None:
        card = Cards.build(
            Cards.data(),
            on_rename=lambda collection: None,
            on_delete=lambda collection: None,
        )

        assert all(action.width == 24 for action in card._actions)
        card.apply_viewport(Viewport.from_width(390))
        assert all(action.width == 44 for action in card._actions)
        assert all(action.height == 44 for action in card._actions)
        assert all(action.icon_size == 24 for action in card._actions)

        card.apply_viewport(Viewport.from_width(768))
        assert all(action.width == 44 for action in card._actions)

        card.apply_viewport(Viewport.from_width(1440))
        assert all(action.width == 24 for action in card._actions)

    def test_aspect_scaling_is_relative_to_the_base_zoom(self) -> None:
        wide = CollectionCard._zoom(1.15, CollectionCard.PHONE_ZOOM)
        tall = CollectionCard._zoom(0.72, CollectionCard.PHONE_ZOOM)

        assert wide > CollectionCard.PHONE_ZOOM > tall
        assert CollectionCard._zoom(
            CollectionCard.DEFAULT_ASPECT, CollectionCard.PHONE_ZOOM
        ) == pytest.approx(CollectionCard.PHONE_ZOOM)
