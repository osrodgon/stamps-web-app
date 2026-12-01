"""Tests for `LocalizedName`, the label of a reference row (2026-11-30)."""

from core.names import LocalizedName


class TestLocalizedName:
    """Spanish is the stored label; English is optional."""

    def test_english_uses_the_translated_label(self) -> None:
        record = {"name": "Nuevo", "name_en": "New"}

        assert LocalizedName.of(record, "en") == "New"

    def test_english_falls_back_to_the_stored_one(self) -> None:
        """A row nobody translated is still readable."""
        record = {"name": "Usado", "name_en": ""}

        assert LocalizedName.of(record, "en") == "Usado"

    def test_spanish_ignores_the_translation(self) -> None:
        record = {"name": "Álbum", "name_en": "Album"}

        assert LocalizedName.of(record, "es") == "Álbum"

    def test_an_empty_record_gives_nothing(self) -> None:
        assert LocalizedName.of({}, "en") == ""

    def test_a_label_with_spaces_only_is_not_english(self) -> None:
        record = {"name": "Otros", "name_en": "   "}

        assert LocalizedName.of(record, "en") == "Otros"

    def test_the_key_ignores_the_accent_and_the_case(self) -> None:
        """`Álbum` has to sort as `album`, not at the end of the list."""
        assert LocalizedName.key({"name": "Álbum"}, "es") == "album"

    def test_the_key_is_the_label_on_screen(self) -> None:
        record = {"name": "Nuevo", "name_en": "New"}

        assert LocalizedName.key(record, "en") == "new"
        assert LocalizedName.key(record, "es") == "nuevo"
