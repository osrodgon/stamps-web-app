"""Builds the small-caps faces the frontend paints its labels with.

Flet has no way to turn an OpenType feature on (``ft.TextStyle`` exposes no
``font_features``), so the substitution is baked into the font itself: every
lowercase letter is pointed at its small-cap glyph (``smcp``). The result is
what a browser does with ``font-variant-caps: small-caps`` — the capital keeps
its size and the rest of the word rises to the small capitals — but written in
the ``cmap``, so a plain ``font_family`` is enough on the Flet side.

Only ``smcp`` is applied, not ``c2sc``: with both, every letter would end at the
small-cap height and the label would read as one uniform line of tiny capitals
(``all-small-caps``), which is not the look. Text that arrives in capitals stays
in capitals, which is why the labels are written in sentence case.

The faces are a family of their own (``Roboto SmallCaps``) used only for labels;
the body keeps the plain Roboto, so this script never touches the source files.

Run it from ``frontend/`` after replacing a Roboto file, and commit the result:

    python -m tools.make_small_caps
"""

from pathlib import Path

from fontTools import subset
from fontTools.ttLib import TTFont


class SmallCapsFont:
    """Bakes the small-caps features of one typeface into a subset family.

    Attributes:
        fonts_dir: Folder holding the source fonts and receiving the faces.
        source: Family the faces are built from (the files it finds there).
        weights: One output face per weight, named as the source files are.
        features: GSUB features applied to the ``cmap``. Lowercase to small caps
            only: a real capital stays a capital, which is what makes the first
            letter of a label stand out.
        unicodes: What survives the subset. Latin-1 and the punctuation the app
            uses is enough for ``en`` and ``es``; anything else would fall back
            to another font, which the coverage check refuses.
    """

    FAMILY: str = "Roboto SmallCaps"
    SOURCE_FAMILY: str = "Roboto"
    WEIGHTS: tuple[str, ...] = ("Regular", "Bold")
    FEATURES: tuple[str, ...] = ("smcp",)
    UNICODES: tuple[tuple[int, int], ...] = (
        (0x0020, 0x007E),  # Basic Latin
        (0x00A0, 0x00FF),  # Latin-1 Supplement: accents, ¿ ¡ « » · ª º
        (0x2013, 0x2014),  # en dash, em dash
        (0x2018, 0x201D),  # quotes
        (0x2022, 0x2022),  # bullet
        (0x2026, 0x2026),  # ellipsis
        (0x20AC, 0x20AC),  # euro
        (0x2039, 0x203A),  # single guillemets
        (0x2212, 0x2212),  # minus sign: `value − paid`
    )

    # The ranges above, spelled out: what the subset is asked to carry.
    CODEPOINTS: tuple[int, ...] = tuple(
        code
        for start, end in UNICODES
        for code in range(start, end + 1)
    )

    # Every character the labels are known to need. Anything missing here would
    # be painted in another font without anybody noticing.
    REQUIRED: str = (
        "AaBbCcDdEeFfGgHhIiJjKkLlMmNnOoPpQqRrSsTtUuVvWwXxYyZz"
        "áéíóúüñÁÉÍÓÚÜÑçÇ¿¡«»·…€ªº−"
    )

    def __init__(self, fonts_dir: Path) -> None:
        self.fonts_dir = fonts_dir

    def _source(self, weight: str) -> Path:
        return self.fonts_dir / f"{self.SOURCE_FAMILY}-{weight}.ttf"

    def _target(self, weight: str) -> Path:
        return self.fonts_dir / f"{self.SOURCE_FAMILY}-SmallCaps-{weight}.ttf"

    @classmethod
    def _substitutions(cls, font: TTFont) -> dict[str, str]:
        """Collects glyph to glyph substitutions of the small-caps features."""
        table = font["GSUB"].table
        records = table.FeatureList.FeatureRecord
        wanted = [
            index for index, record in enumerate(records)
            if record.FeatureTag in cls.FEATURES
        ]
        lookups = {
            index
            for wanted_index in wanted
            for index in records[wanted_index].Feature.LookupListIndex
        }
        mapping: dict[str, str] = {}
        for index in sorted(lookups):
            lookup = table.LookupList.Lookup[index]
            subtables = lookup.SubTable
            if lookup.LookupType == 7:
                subtables = [sub.ExtSubTable for sub in subtables]
            if lookup.LookupType not in (1, 7):
                continue
            for subtable in subtables:
                if hasattr(subtable, "mapping"):
                    mapping.update(subtable.mapping)
        return mapping

    @classmethod
    def _freeze(cls, font: TTFont, mapping: dict[str, str]) -> int:
        """Points the character map at the small-cap glyphs. Returns how many."""
        frozen = 0
        for table in font["cmap"].tables:
            if not table.isUnicode():
                continue
            for code, glyph in list(table.cmap.items()):
                small_caps = mapping.get(glyph)
                if small_caps is not None and small_caps != glyph:
                    table.cmap[code] = small_caps
                    frozen += 1
        return frozen

    def _rename(self, font: TTFont, weight: str) -> None:
        """Gives the face its own family, so nothing mistakes it for Roboto."""
        names = font["name"]
        family = self.FAMILY
        full = f"{family} {weight}".strip()
        postscript = f"{family.replace(' ', '')}-{weight}"
        for name_id, value in ((1, family), (2, weight), (4, full), (6, postscript)):
            names.setName(value, name_id, 3, 1, 0x409)
            names.setName(value, name_id, 1, 0, 0)

    @classmethod
    def _codepoints(cls) -> list[int]:
        return list(cls.CODEPOINTS)

    def _subset(self, font: TTFont) -> None:
        """Keeps Latin and the punctuation, and drops the features just applied."""
        options = subset.Options()
        options.layout_features = ["kern", "mark", "mkmk"]
        options.drop_tables.append("GSUB")
        options.name_IDs = ["*"]
        options.name_languages = ["*"]
        options.name_legacy = False
        options.hinting = True
        subsetter = subset.Subsetter(options=options)
        subsetter.populate(unicodes=self._codepoints())
        subsetter.subset(font)

    def _verify(self, font: TTFont, label: str) -> None:
        """Refuses a face whose letters did not end up as small caps."""
        cmap = font.getBestCmap()
        missing = [char for char in self.REQUIRED if ord(char) not in cmap]
        if missing:
            raise RuntimeError(f"{label}: no small-cap glyph for {''.join(missing)}")

    def build(self, weight: str) -> Path:
        """Writes one face and returns its path.

        Raises:
            FileNotFoundError: If the source font is not there.
            RuntimeError: If a required character has no small-cap glyph.
        """
        source = self._source(weight)
        if not source.exists():
            raise FileNotFoundError(source)
        target = self._target(weight)

        font = TTFont(source)
        # The build has to give the same bytes twice, or every rebuild shows up
        # in the diff as a changed file nothing changed in.
        font.recalcTimestamp = False
        modified = font["head"].modified

        mapping = self._substitutions(font)
        self._freeze(font, mapping)
        self._rename(font, weight)
        self._verify(font, target.name)
        self._subset(font)
        self._verify(font, target.name)
        font["head"].modified = modified
        font.save(target)
        return target

    def build_all(self) -> list[Path]:
        """Builds every weight, reporting the size of each face."""
        built: list[Path] = []
        for weight in self.WEIGHTS:
            target = self.build(weight)
            built.append(target)
            size = target.stat().st_size
            glyphs = len(TTFont(target).getGlyphOrder())
            print(f"{target.name:34} {size / 1024:6.1f} KB  {glyphs:4d} glyphs")
        return built


def main() -> None:
    """Builds the faces next to the fonts they come from."""
    fonts_dir = Path(__file__).resolve().parent.parent / "assets" / "fonts"
    SmallCapsFont(fonts_dir).build_all()


if __name__ == "__main__":
    main()
