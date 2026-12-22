"""Unit tests for the valuation table (plan V5)."""

import flet as ft

from components.collection.valuation_table import ValuationColumn, ValuationTable
from components.constants import (
    FONT_FAMILY_SMALL_CAPS,
    FONT_FAMILY_SMALL_CAPS_BOLD,
)


class Tables:
    """A two-column table and its controls."""

    @staticmethod
    def columns() -> list[ValuationColumn]:
        return [
            ValuationColumn("Series"),
            ValuationColumn("Value", width=100, align=ft.TextAlign.RIGHT),
        ]

    @staticmethod
    def build() -> ValuationTable:
        return ValuationTable(
            Tables.columns(),
            [
                [ft.Text("Isabel II"), ft.Text("€340.00")],
                [ft.Text("Corona"), ft.Text("€96.00")],
            ],
        )


class TestTheTable:
    def test_the_headers_are_small_caps_labels(self) -> None:
        table = Tables.build()
        header = table.content.controls[0]

        labels = [cell.content for cell in header.content.controls]

        assert [label.value for label in labels] == ["Series", "Value"]
        assert all(
            label.font_family
            in (FONT_FAMILY_SMALL_CAPS, FONT_FAMILY_SMALL_CAPS_BOLD)
            for label in labels
        )

    def test_a_number_column_is_right_aligned_and_fixed(self) -> None:
        table = Tables.build()
        header = table.content.controls[0]
        number = header.content.controls[1]

        assert number.width == 100
        assert number.alignment == ft.Alignment.CENTER_RIGHT

    def test_the_widest_column_takes_the_rest(self) -> None:
        header = Tables.build().content.controls[0]
        name = header.content.controls[0]

        assert name.expand is True
        assert name.width is None

    def test_every_row_but_the_last_closes_with_a_rule(self) -> None:
        table = Tables.build()
        rows = table.content.controls[1:]

        assert rows[0].border is not None
        assert rows[-1].border is None

    def test_minimum_width_uses_fixed_and_growing_columns(self) -> None:
        table = ValuationTable(
            [
                ValuationColumn("Series", min_width=170),
                ValuationColumn("Value", width=100),
                ValuationColumn("Loose", width=70),
            ],
            [],
        )

        assert table.minimum_width() == 340

    def test_appended_rows_close_the_previous_last_row(self) -> None:
        table = Tables.build()
        previous_last = table.content.controls[-1]

        table.append_rows([[ft.Text("Exfilna"), ft.Text("€12.00")]])

        assert previous_last.border is not None
        assert len(table.content.controls) == 4
        assert table.content.controls[-1].border is None

    def test_a_headerless_table_exposes_the_header_separately(self) -> None:
        table = ValuationTable(
            Tables.columns(),
            [[ft.Text("Isabel II"), ft.Text("€340.00")]],
            with_header=False,
        )

        assert table.header.content.controls[0].content.value == "Series"
        assert table.header not in table.content.controls
        assert len(table.content.controls) == 1

        table.append_rows([[ft.Text("Corona"), ft.Text("€96.00")]])

        assert len(table.content.controls) == 2
        assert table.header not in table.content.controls
