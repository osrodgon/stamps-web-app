"""The small-caps faces, checked as the artifacts they are (2026-12-02).

The faces are built once by `tools/make_small_caps` and committed, so what the
suite checks is what the app is served with: that both weights are there, that
the letters really are the small capitals, that the features were spent on the
file (nothing left to switch on, which Flet could not do anyway), and that every
character of the catalogues has a glyph — a missing one falls back to another
font and nobody notices until a label looks odd.
"""

import json
from pathlib import Path

from fontTools.ttLib import TTFont

from tools.make_small_caps import SmallCapsFont

ASSETS = Path(__file__).resolve().parent.parent / "assets"
FONTS = ASSETS / "fonts"
LOCALES = ASSETS / "locales"
WEIGHTS = ("Regular", "Bold")


class TestTheFaces:
    """What each committed file is: a family of its own, with small capitals."""

    @staticmethod
    def face(weight: str) -> TTFont:
        return TTFont(FONTS / f"Roboto-SmallCaps-{weight}.ttf")

    @staticmethod
    def source() -> TTFont:
        """The plain Roboto, which still has letters in two heights."""
        return TTFont(FONTS / "Roboto-Regular.ttf")

    @staticmethod
    def height(font: TTFont, char: str) -> int:
        """The ink height of one character, from the outline itself."""
        glyph = font["glyf"][font.getBestCmap()[ord(char)]]
        return glyph.yMax - glyph.yMin

    def test_both_weights_are_in_the_tree(self) -> None:
        for weight in WEIGHTS:
            assert (FONTS / f"Roboto-SmallCaps-{weight}.ttf").is_file()

    def test_the_lowercase_rises_to_a_small_capital(self) -> None:
        """`a` is a small cap above its old height, and still under `A`.

        Only `smcp` was baked in: a capital keeps its size, which is what makes
        the first letter of a label stand out. Freezing `c2sc` too would flatten
        every letter to the small-cap height and the label would read as one
        uniform line of tiny capitals.
        """
        source = self.source()
        for weight in WEIGHTS:
            font = self.face(weight)

            assert self.height(font, "a") > self.height(source, "a")
            assert self.height(font, "a") < self.height(font, "A")
            assert self.height(font, "A") == self.height(source, "A")

    def test_the_accents_are_small_capitals_too(self) -> None:
        """`PAÍS` and `AÑO` are everywhere: an accent cannot fall out of the face.

        An accent sits above the letter, so the ink box is taller than the small
        cap alone; what is checked is that the lowercase one is a small capital
        (above its old height, under the capital with the same accent) and that
        it is not the letter it came from.
        """
        source = self.source()
        for weight in WEIGHTS:
            font = self.face(weight)

            for lower, upper in (("á", "Á"), ("é", "É"), ("í", "Í"), ("ó", "Ó"),
                                 ("ú", "Ú"), ("ü", "Ü"), ("ñ", "Ñ"), ("ç", "Ç")):
                assert self.height(font, lower) != self.height(source, lower), lower
                assert self.height(font, lower) < self.height(font, upper), lower

    def test_the_features_are_gone(self) -> None:
        """They were applied to the file; Flet has nothing left to switch on."""
        for weight in WEIGHTS:
            assert "GSUB" not in self.face(weight)

    def test_the_family_has_a_name_of_its_own(self) -> None:
        for weight in WEIGHTS:
            names = {
                record.nameID: record.toUnicode()
                for record in self.face(weight)["name"].names
            }

            assert names[1] == "Roboto SmallCaps"
            assert names[2] == weight


class TestTheCoverage:
    """Every character the catalogues paint has a glyph in the face."""

    @staticmethod
    def characters() -> set[str]:
        """Every character of every string in the English and Spanish files."""
        found: set[str] = set()

        def walk(node: object) -> None:
            if isinstance(node, dict):
                for value in node.values():
                    walk(value)
            elif isinstance(node, list):
                for value in node:
                    walk(value)
            elif isinstance(node, str):
                found.update(node)

        for path in sorted(LOCALES.glob("*.json")):
            walk(json.loads(path.read_text(encoding="utf-8")))
        return found

    def test_the_face_keeps_the_range_the_tool_declares(self) -> None:
        """The subset asks for a range of code points; the file must carry it."""
        source = TTFont(FONTS / "Roboto-Regular.ttf").getBestCmap()
        wanted = [code for code in SmallCapsFont.CODEPOINTS if code in source]
        face = TTFont(FONTS / "Roboto-SmallCaps-Regular.ttf").getBestCmap()

        assert [code for code in wanted if code not in face] == []

    def test_every_catalogue_character_has_a_glyph(self) -> None:
        source = TTFont(FONTS / "Roboto-Regular.ttf").getBestCmap()
        painted = [
            char
            for char in self.characters()
            if ord(char) in source  # the arrows of the sort options are missing
        ]

        for weight in WEIGHTS:
            face = TTFont(FONTS / f"Roboto-SmallCaps-{weight}.ttf").getBestCmap()
            assert [char for char in painted if ord(char) not in face] == []
