"""The house label: small capitals, straight from the font (2026-12-02).

Flet cannot switch an OpenType feature on, so what is checked here is that the
label asks for the family whose letters are already small capitals — never for
`.upper()`, which the catalogue does not need.
"""

from pathlib import Path

import flet as ft

from components.colors import GREY_700
from components.constants import (
    FONT_FAMILY_SMALL_CAPS,
    FONT_FAMILY_SMALL_CAPS_BOLD,
    FONT_SIZE_DEFAULT,
    LABEL_LETTER_SPACING,
)
from components.text.label_text import LabelText


class TestTheLabel:
    """One `LabelText`: the text as it comes and the face that shapes it."""

    def test_the_text_is_kept_as_the_catalogue_writes_it(self) -> None:
        assert LabelText("País de emisión").value == "País de emisión"

    def test_it_wears_the_small_caps_face(self) -> None:
        assert LabelText("Pagado").font_family == FONT_FAMILY_SMALL_CAPS

    def test_bold_is_the_other_face(self) -> None:
        """Two files, not a weight: each face is a single instance."""
        assert LabelText("Año", bold=True).font_family == FONT_FAMILY_SMALL_CAPS_BOLD

    def test_the_size_is_the_body_size(self) -> None:
        """Small capitals run small, so the label takes the body step (14)."""
        assert LabelText("Año").size == FONT_SIZE_DEFAULT

    def test_the_colour_is_the_house_one(self) -> None:
        assert LabelText("Año").color == GREY_700

    def test_it_tracks_tighter_than_capitals(self) -> None:
        assert LabelText("Año").style.letter_spacing == LABEL_LETTER_SPACING

    def test_it_takes_the_overrides_of_the_place_it_sits(self) -> None:
        label = LabelText("Año", bold=True, size=14, color=ft.Colors.WHITE)

        assert label.size == 14
        assert label.color == ft.Colors.WHITE
        assert label.font_family == FONT_FAMILY_SMALL_CAPS_BOLD


class TestTheFieldStyle:
    """The same look as a `TextStyle`, for a field that paints its own label."""

    def test_it_wears_the_same_face_and_size(self) -> None:
        """A field's label is the same label as the rest, not a step below."""
        style = LabelText.style()

        assert style.font_family == FONT_FAMILY_SMALL_CAPS
        assert style.size == FONT_SIZE_DEFAULT
        assert style.letter_spacing == LABEL_LETTER_SPACING

    def test_bold_and_size_can_be_asked_for(self) -> None:
        style = LabelText.style(bold=True, size=14)

        assert style.font_family == FONT_FAMILY_SMALL_CAPS_BOLD
        assert style.size == 14

    def test_each_call_gives_its_own_style(self) -> None:
        """The field preset must not hand one style to every field."""
        assert LabelText.style() is not LabelText.style()


class TestNoCapsLeft:
    """The caps are the font's job now: the code must not shout at all.

    A label written with `.upper()` is a label the face cannot shape — small
    capitals need the text in the case it was written in. Only the buttons and
    the language toggle keep their capitals.
    """

    ALLOWED: frozenset[str] = frozenset(
        {
            "components/templates/standard_page.py",
            "components/auth/login_card.py",
            "components/auth/signup_card.py",
            "components/table/issue_detail/stamp_card.py",
            "components/table/issue_detail/issue_detail_card.py",
            "components/form/dialogs/issue_form.py",
            "components/form/dialogs/stamp_form.py",
            "pages/auth/login_page.py",
        }
    )
    #: Its docstring says there is no `.upper()` anywhere, which is a match.
    PROSE: str = "components/text/label_text.py"

    def test_only_the_buttons_and_the_language_toggle_keep_the_caps(self) -> None:
        root = Path(__file__).resolve().parent.parent
        shouting = {
            str(path.relative_to(root))
            for folder in ("components", "pages")
            for path in (root / folder).rglob("*.py")
            if str(path.relative_to(root)) != self.PROSE
            and ".upper()" in path.read_text(encoding="utf-8")
        }

        assert shouting == self.ALLOWED
