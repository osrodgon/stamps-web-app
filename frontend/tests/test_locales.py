"""The two locale files say the same thing.

A key that only exists in one language falls back to the other one at runtime, and a
value that lost a placeholder breaks the screen that formats it — both silently until
the screen is opened. This test compares the two files leaf by leaf.
"""

import json
import re
from pathlib import Path
from typing import Dict, List

LOCALES_DIR: Path = Path(__file__).resolve().parents[1] / "assets" / "locales"
#: `{count}`, `{complete}`, `{value}`… — the names a formatted string needs.
PLACEHOLDER = re.compile(r"\{([A-Za-z_][A-Za-z0-9_]*)\}")


class TestLocales:
    """Both languages carry the same keys, none empty, with the same placeholders."""

    @staticmethod
    def _flatten(data: dict, prefix: str = "") -> Dict[str, str]:
        """Turn the nested JSON into `section.key: value`."""
        flat: Dict[str, str] = {}
        for key, value in data.items():
            path = f"{prefix}.{key}" if prefix else key
            if isinstance(value, dict):
                flat.update(TestLocales._flatten(value, path))
            else:
                flat[path] = value
        return flat

    @staticmethod
    def _load(language: str) -> Dict[str, str]:
        """Every leaf of one language, keyed by its dotted path."""
        path = LOCALES_DIR / f"{language}.json"
        return TestLocales._flatten(
            json.loads(path.read_text(encoding="utf-8"))
        )

    def test_the_same_keys(self) -> None:
        """A key added to one language is added to the other."""
        english = self._load("en")
        spanish = self._load("es")

        assert set(english) == set(spanish), (
            f"Only in en: {sorted(set(english) - set(spanish))}; "
            f"only in es: {sorted(set(spanish) - set(english))}"
        )

    def test_no_empty_values(self) -> None:
        """An empty string is a missing translation that does not fall back."""
        for language in ("en", "es"):
            empty: List[str] = [
                key
                for key, value in self._load(language).items()
                if not str(value).strip()
            ]
            assert not empty, f"{language} has empty values: {empty}"

    def test_the_same_placeholders(self) -> None:
        """`{count}` in English is `{count}` in Spanish, with the same names."""
        english = self._load("en")
        spanish = self._load("es")
        mismatched: List[str] = [
            key
            for key in sorted(set(english) & set(spanish))
            if set(PLACEHOLDER.findall(str(english[key])))
            != set(PLACEHOLDER.findall(str(spanish[key])))
        ]

        assert not mismatched, f"Placeholders differ in: {mismatched}"
