"""The icon actions speak the same language on every screen.

An action icon is a *filled* Material icon behind `ActionIcon`, grey until hovered, with
a tooltip instead of a label. The collection screens are being redrawn and the mockups
draw exactly that; this test is what keeps an `*_OUTLINED` variant, or a text glyph
borrowed from a mockup, from reaching the interface trees.
"""

from pathlib import Path
from typing import Iterator, List

import flet as ft

from components.buttons.action_icon import ActionIcon
from components.colors import GREY_700
from components.constants import ISSUE_ACTION_ICON_SIZE

#: The trees that paint the interface. `tests/` is left out on purpose: this file names
#: the forbidden variants to look for them, and so does the issue that asks for them.
SCANNED_DIRS: tuple = ("components", "pages")
#: Flet's outlined variants of the four actions the app uses.
OUTLINED_NAMES: tuple = (
    "EDIT_OUTLINED",
    "DELETE_OUTLINED",
    "CHECK_OUTLINED",
    "CLOSE_OUTLINED",
)
#: The glyphs a mockup may draw and the code must not: a pencil and a wastebasket.
GLYPHS: tuple = (chr(0x270E), chr(0x1F5D1))

FRONTEND_DIR: Path = Path(__file__).resolve().parents[1]


class TestIconsAreFilled:
    """No outlined variant and no glyph anywhere in components or pages."""

    @staticmethod
    def _sources() -> Iterator[Path]:
        """Every Python file of the interface trees."""
        for folder in SCANNED_DIRS:
            yield from sorted((FRONTEND_DIR / folder).rglob("*.py"))

    @staticmethod
    def _offenders(needles: tuple) -> List[str]:
        """`path:line` of every line that contains one of `needles`."""
        found: List[str] = []
        for path in TestIconsAreFilled._sources():
            for number, line in enumerate(
                path.read_text(encoding="utf-8").splitlines(), start=1
            ):
                if any(needle in line for needle in needles):
                    found.append(f"{path.relative_to(FRONTEND_DIR)}:{number}")
        return found

    def test_no_outlined_variant(self) -> None:
        """The four actions keep their filled icons."""
        offenders = self._offenders(OUTLINED_NAMES)
        assert not offenders, (
            "Outlined icon variants are forbidden; use the filled Material icon "
            f"through ActionIcon. Found in: {', '.join(offenders)}"
        )

    def test_no_glyph(self) -> None:
        """A pencil or a bin is an icon, not a character."""
        offenders = self._offenders(GLYPHS)
        assert not offenders, (
            "Text glyphs are forbidden in the interface; use ft.Icons through "
            f"ActionIcon. Found in: {', '.join(offenders)}"
        )


class TestActionIconLook:
    """`ActionIcon` keeps one look: grey, coloured on hover, transparent, tooltipped."""

    def test_the_default_look(self) -> None:
        icon = ActionIcon(
            icon=ft.Icons.EDIT,
            tooltip="Edit",
            hover_color=ft.Colors.ORANGE_700,
        )

        assert icon.icon == ft.Icons.EDIT
        assert icon.icon_size == ISSUE_ACTION_ICON_SIZE
        assert icon.width == ISSUE_ACTION_ICON_SIZE
        assert icon.height == ISSUE_ACTION_ICON_SIZE
        assert icon.style.color[ft.ControlState.DEFAULT] == GREY_700
        assert icon.style.color[ft.ControlState.HOVERED] == ft.Colors.ORANGE_700
        assert icon.hover_color == ft.Colors.TRANSPARENT
        assert icon.splash_color == ft.Colors.TRANSPARENT
        assert icon.splash_radius == 1
        assert icon.tooltip == "Edit"

    def test_the_hover_colour_is_the_callers(self) -> None:
        """Edit is orange and delete is red; the component does not decide."""
        icon = ActionIcon(
            icon=ft.Icons.DELETE,
            tooltip="Delete",
            hover_color=ft.Colors.RED_700,
        )

        assert icon.style.color[ft.ControlState.HOVERED] == ft.Colors.RED_700
        assert icon.style.color[ft.ControlState.DEFAULT] == GREY_700

    def test_the_size_may_shrink_and_nothing_else_moves(self) -> None:
        """A denser row may ask for 20 px; the colour and the hover stay put."""
        icon = ActionIcon(
            icon=ft.Icons.EDIT,
            tooltip="Edit",
            hover_color=ft.Colors.ORANGE_700,
            size=20,
        )

        assert icon.icon_size == 20
        assert icon.width == 20
        assert icon.height == 20
        assert icon.style.color[ft.ControlState.DEFAULT] == GREY_700
        assert icon.style.color[ft.ControlState.HOVERED] == ft.Colors.ORANGE_700
        assert icon.splash_color == ft.Colors.TRANSPARENT
