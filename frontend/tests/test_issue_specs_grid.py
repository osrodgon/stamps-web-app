"""Unit tests for the specs card (plan step D1)."""

import flet as ft

from components.table.issue_detail.issue_specs_grid import IssueSpecsGrid
from components.text.expandable_text import ExpandableText
from core.translations import _


class Specs:
    """The issue these tests paint."""

    @staticmethod
    def data(**overrides) -> dict:
        issue = {
            "country": "España",
            "stamp_type": "Conjunto filatélico",
            "printer": "Fábrica Nacional",
            "year": 1850,
            "perforation": "Imperforado",
            "print_type": "Litografía",
            "artist": "Antonio Manso",
            "paper_type": "Estucado",
            "description": "Primera emisión de sellos de España. " * 6,
            "note": "",
        }
        issue.update(overrides)
        return issue

    @staticmethod
    def build(compact: bool = False, **overrides) -> IssueSpecsGrid:
        return IssueSpecsGrid(Specs.data(**overrides), compact=compact)


class TestCompact:
    """The collection detail: three columns, no icons, prose only when present."""

    def test_the_eight_specs_are_there_without_icons(self) -> None:
        grid = Specs.build(compact=True)
        row = grid.content.content.controls[0]

        assert isinstance(row, ft.ResponsiveRow)
        assert len(row.controls) == 8
        assert all(
            isinstance(cell.content.controls[0], ft.Text) for cell in row.controls
        )
        assert row.controls[0].content.controls[0].value == "COUNTRY"
        assert row.controls[1].content.controls[0].value == "STAMP TYPE"
        assert all(cell.col == {"sm": 12, "md": 4} for cell in row.controls)

    def test_the_description_is_clamped(self) -> None:
        grid = Specs.build(compact=True)
        blocks = grid.content.content.controls

        description = next(
            block
            for block in blocks
            if isinstance(block, ft.Column)
            and any(isinstance(c, ExpandableText) for c in block.controls)
        )
        block = next(c for c in description.controls if isinstance(c, ExpandableText))

        assert block._text.max_lines == 2

    def test_empty_notes_are_not_painted(self) -> None:
        grid = Specs.build(compact=True)
        blocks = grid.content.content.controls

        notes = [
            block
            for block in blocks
            if isinstance(block, ft.Column)
            and any(
                isinstance(c, ft.Text) and c.value == _("common.notes").upper()
                for c in block.controls
            )
        ]

        assert notes == []

    def test_notes_appear_when_there_are_any(self) -> None:
        grid = Specs.build(compact=True, note="Una nota.")

        blocks = grid.content.content.controls
        notes = [
            block
            for block in blocks
            if isinstance(block, ft.Column)
            and any(
                isinstance(c, ft.Text) and c.value == _("common.notes").upper()
                for c in block.controls
            )
        ]

        assert len(notes) == 1


class TestDefault:
    """The admin keeps its icons, its notes block and its edit mode."""

    def test_it_still_paints_icons(self) -> None:
        grid = Specs.build()

        cell = grid._detail_cells["country"]
        assert isinstance(cell.content.controls[0].content, ft.Icon)

    def test_it_keeps_the_description_and_notes_containers(self) -> None:
        grid = Specs.build()

        assert grid._description_container is not None
        assert grid._notes_container is not None
        assert grid._compact is False
