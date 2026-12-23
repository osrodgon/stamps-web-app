"""Unit tests for components/collection/issue_progress_card.py.

Flet builds the row without a page, so the tests read what it painted: the cover it
chose, the progress it shows and the two figures.
"""

from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import flet as ft

from components.collection.issue_progress_card import IssueProgressCard
from components.colors import AMBER_BG, AMBER_INK, BG_ALT, MINT_BG, MINT_INK
from components.constants import TOUCH_TARGET
from core.translations import _
from core.viewport import Viewport
from components.table.column_def import fmt_currency
from settings import NO_STAMP


class Rows:
    """Building the data and the component these tests need."""

    @staticmethod
    def data(**overrides) -> dict:
        """One row of the series endpoint."""
        row = {
            "id": 1,
            "year": 1850,
            "date": "1850-01-01",
            "name": "Isabel II",
            "country": "España",
            "stamp_type": "Sello de correo ordinario",
            "cover": {"year": 1850, "code": "1"},
            "total_stamps": 5,
            "owned_stamps": 3,
            "paid": "315.00",
            "catalogue_mnh": "24850.00",
        }
        row.update(overrides)
        return row

    @staticmethod
    def build(
        data: dict,
        lang: str = "en",
        exists: bool = True,
        on_open=None,
    ) -> IssueProgressCard:
        """A row whose cover file is assumed to exist (or not)."""
        with patch(
            "components.collection.issue_progress_card.os.path.exists",
            return_value=exists,
        ):
            return IssueProgressCard(data, lang, on_open=on_open)


class TestCover:
    """The thumbnail is the cover file, or the placeholder."""

    def test_it_paints_the_cover(self):
        row = Rows.build(Rows.data())

        assert row._image.src.endswith("1.webp")
        assert "1850" in row._image.src
        assert row._image.opacity == 1

    def test_without_a_cover_it_uses_the_placeholder(self):
        row = Rows.build(Rows.data(cover=None))

        assert row._image.src == NO_STAMP
        assert row._image.opacity == 0.55

    def test_a_missing_file_uses_the_placeholder(self):
        row = Rows.build(Rows.data(), exists=False)

        assert row._image.src == NO_STAMP


class TestProgress:
    """The progress text, the bar and the percentage."""

    def test_the_percentage(self):
        row = Rows.build(Rows.data(owned_stamps=3, total_stamps=5))

        assert row._percentage.value == "60%"

    def test_the_bar_value(self):
        row = Rows.build(Rows.data(owned_stamps=3, total_stamps=5))

        assert row._progress_bar.value == 0.6

    def test_a_series_without_stamps_has_no_percentage(self):
        row = Rows.build(Rows.data(owned_stamps=0, total_stamps=0))

        assert row._percentage.value == "—"
        assert row._progress_bar.value == 0

    def test_the_progress_text_comes_from_the_key(self, mocker):
        mocker.patch(
            "components.collection.issue_progress_card._",
            side_effect=lambda key, **values: (
                f"{key}:{values.get('owned')}/{values.get('total')}"
            ),
        )

        row = Rows.build(Rows.data(owned_stamps=3, total_stamps=5))

        assert row._progress_text.value == "collections.progress:3/5"


class TestFigures:
    """What the user paid and what the catalogue says."""

    def test_the_paid_figure(self):
        row = Rows.build(Rows.data(paid="315.00"))

        assert fmt_currency(315.00, "en") in self.__texts(row)

    def test_the_catalogue_figure(self):
        row = Rows.build(Rows.data(catalogue_mnh="24850.00"))

        assert fmt_currency(24850.00, "en") in self.__texts(row)

    def test_a_missing_price_reads_as_a_dash(self):
        row = Rows.build(Rows.data(paid=None))

        assert "-" in self.__texts(row)

    @staticmethod
    def __texts(row: IssueProgressCard) -> list[str]:
        """Every text the row painted."""
        body = row.content
        if isinstance(body, ft.Stack):
            body = body.controls[1]
        open_area = body.content.controls[0]
        figures = open_area.content.controls[3]
        return [
            control.value
            for figure in figures.controls
            for control in figure.controls
        ]


class TestLink:
    """The columns are the link; the bin is outside it, so it cannot open."""

    def test_it_is_not_clickable_without_a_handler(self):
        row = Rows.build(Rows.data())

        assert row._open_area.on_click is None

    def test_it_opens_the_series(self):
        opened = []

        row = IssueProgressCard(Rows.data(), "en", on_open=opened.append)
        row._open_area.on_click(None)

        assert opened == [1]

    def test_the_bin_is_only_there_when_the_page_asks(self):
        plain = Rows.build(Rows.data())
        with_bin = IssueProgressCard(
            Rows.data(), "en", on_open=lambda _id: None, on_remove=lambda _row: None
        )

        assert plain._remove_icon is None
        assert with_bin._remove_icon is not None
        assert with_bin._remove_icon.tooltip == _("collections.remove_series")

    def test_the_bin_reports_the_row_and_does_not_open_it(self):
        removed = []
        opened = []

        row = IssueProgressCard(
            Rows.data(),
            "en",
            on_open=opened.append,
            on_remove=removed.append,
        )
        row._remove_icon.on_click(None)

        assert removed == [Rows.data()]
        assert opened == []

    def test_edit_mode_shows_and_hides_the_bin(self):
        row = IssueProgressCard(
            Rows.data(),
            "en",
            on_open=lambda _id: None,
            on_remove=lambda _row: None,
        )

        row.apply_edit_mode(False)
        assert row._remove_icon.visible is False

        row.apply_edit_mode(True)
        assert row._remove_icon.visible is True

    def test_edit_mode_is_safe_without_a_bin(self):
        row = Rows.build(Rows.data())

        row.apply_edit_mode(False)

        assert row._remove_icon is None


class TestCompletion:
    """The pill and the amber edge say whether the series is complete."""

    def test_the_cover_reads_at_ninety_six(self) -> None:
        row = Rows.build(Rows.data())

        assert IssueProgressCard.THUMBNAIL_SIZE == 104
        assert row._image.width == 96
        assert row._image.height == 96

    def test_the_progress_block_grows_to_240(self) -> None:
        row = Rows.build(Rows.data())

        assert row._open_area.content.controls[2].width == 240

    def test_a_complete_series_says_complete(self) -> None:
        row = Rows.build(Rows.data(owned_stamps=5, total_stamps=5))

        assert row._completion is not None
        assert row._completion.bgcolor == MINT_BG
        assert row._completion.content.value == _("collections.complete")
        assert row._completion.content.color == MINT_INK

    def test_an_open_series_says_how_many_are_missing(self) -> None:
        row = Rows.build(Rows.data(owned_stamps=3, total_stamps=5))

        assert row._completion is not None
        assert row._completion.bgcolor == AMBER_BG
        assert row._completion.content.value == _(
            "collections.missing_count", count="2"
        )
        assert row._completion.content.color == AMBER_INK

    def test_a_series_without_stamps_has_no_pill(self) -> None:
        row = Rows.build(Rows.data(owned_stamps=0, total_stamps=0))

        assert row._completion is None

    def test_an_open_series_has_a_rounded_amber_strip(self) -> None:
        row = Rows.build(Rows.data(owned_stamps=3, total_stamps=5))

        assert row._bar is not None
        assert row._bar.width == 3
        assert row._bar.bgcolor == AMBER_INK
        assert row._bar.border_radius.top_left == 8
        assert row.border.left.width == 1
        assert row.clip_behavior == ft.ClipBehavior.ANTI_ALIAS

    def test_a_complete_series_has_no_strip(self) -> None:
        row = Rows.build(Rows.data(owned_stamps=5, total_stamps=5))

        assert row._bar is None
        assert row.border.left.width == 1


class TestHover:
    """The row is the link: no chevron, a hover that lifts it and a pointer."""

    def test_a_row_that_cannot_open_has_no_hover(self) -> None:
        row = Rows.build(Rows.data())

        assert row.on_hover is None

    def test_the_shadow_lifts_and_falls(self) -> None:
        row = Rows.build(Rows.data(), on_open=lambda issue_id: None)
        row.update = MagicMock()
        base = row.shadow.blur_radius

        row._handle_hover(SimpleNamespace(data=True))
        lifted = row.shadow.blur_radius
        hovered_color = row.bgcolor
        row._handle_hover(SimpleNamespace(data=False))

        assert row.mouse_cursor == ft.MouseCursor.CLICK
        assert lifted == base + 4
        assert hovered_color == BG_ALT
        assert row.bgcolor == ft.Colors.WHITE
        assert row.shadow.blur_radius == base


class TestResponsiveLayout:
    """Phones and tablets stack the row; desktop keeps the original columns."""

    @staticmethod
    def compact_row(width: float, with_bin: bool = True) -> IssueProgressCard:
        row = IssueProgressCard(
            Rows.data(),
            "en",
            on_open=lambda _id: None,
            on_remove=(lambda _row: None) if with_bin else None,
        )
        row.apply_viewport(Viewport.from_width(width, 800))
        return row

    def test_phone_uses_the_compact_column(self) -> None:
        row = self.compact_row(390)

        assert isinstance(row._open_area.content, ft.Column)
        assert row._thumbnail_box.width == IssueProgressCard.PHONE_THUMBNAIL_SIZE
        assert row._image.width == IssueProgressCard.PHONE_THUMBNAIL_SIZE - 8
        assert row._progress_box.width is None
        assert row._open_area.content.controls[0].controls == [
            row._thumbnail_box,
            row._identity_box,
        ]
        assert row._figures_row.controls[0].horizontal_alignment == (
            ft.CrossAxisAlignment.START
        )

    def test_tablet_uses_the_middle_thumbnail(self) -> None:
        row = self.compact_row(768)

        assert isinstance(row._open_area.content, ft.Column)
        assert row._thumbnail_box.width == IssueProgressCard.TABLET_THUMBNAIL_SIZE
        assert row._image.width == IssueProgressCard.TABLET_THUMBNAIL_SIZE - 8

    def test_compact_bin_takes_the_touch_target(self) -> None:
        row = self.compact_row(390)

        assert row._remove_icon is not None
        assert row._remove_icon.width == TOUCH_TARGET
        assert row._remove_icon.height == TOUCH_TARGET

    def test_desktop_keeps_the_original_row(self) -> None:
        row = self.compact_row(1440)

        assert isinstance(row._open_area.content, ft.Row)
        assert row._thumbnail_box.width == IssueProgressCard.THUMBNAIL_SIZE
        assert row._image.width == IssueProgressCard.THUMBNAIL_SIZE - 8
        assert row._progress_box.width == IssueProgressCard.PROGRESS_WIDTH
        assert row._figures_row.controls[0].horizontal_alignment == (
            ft.CrossAxisAlignment.END
        )
        assert row._remove_icon is not None
        assert row._remove_icon.width == 24

    def test_it_can_be_built_directly_for_a_viewport(self) -> None:
        row = IssueProgressCard(
            Rows.data(),
            "en",
            viewport=Viewport.from_width(390, 800),
        )

        assert isinstance(row._open_area.content, ft.Column)
        assert row._thumbnail_box.width == IssueProgressCard.PHONE_THUMBNAIL_SIZE

    def test_changing_viewport_reflows_in_place(self) -> None:
        row = self.compact_row(390, with_bin=False)

        row.apply_viewport(Viewport.from_width(1440, 900))
        assert isinstance(row._open_area.content, ft.Row)
        assert row._progress_box.width == IssueProgressCard.PROGRESS_WIDTH

        row.apply_viewport(Viewport.from_width(390, 800))
        assert isinstance(row._open_area.content, ft.Column)
        assert row._progress_box.width is None
