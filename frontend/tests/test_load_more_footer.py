"""Tests for the shared incremental-loading footer (M5/M7)."""

from unittest.mock import MagicMock

from components.collection.load_more_footer import LoadMoreFooter


class Footers:
    """Building the shared footer for the tests."""

    @staticmethod
    def build(status_key: str = "collections.series_loaded") -> LoadMoreFooter:
        return LoadMoreFooter(
            on_load_more=MagicMock(),
            status_key=status_key,
        )


class TestTheFooter:
    def test_it_starts_hidden(self) -> None:
        footer = Footers.build()

        assert footer.visible is False
        assert footer._button.visible is True
        assert footer._spinner.visible is False

    def test_it_shows_the_count_and_fallback_button(self) -> None:
        footer = Footers.build()

        footer.update_state(
            shown=20,
            total=65,
            loading=False,
            has_more=True,
            has_rows=True,
            lang="en",
        )

        assert footer.visible is True
        assert "20" in footer._status.value
        assert "65" in footer._status.value
        assert footer._button.visible is True
        assert footer._spinner.visible is False
        assert footer._text.visible is False

    def test_loading_hides_the_button_and_shows_the_spinner(self) -> None:
        footer = Footers.build()

        footer.update_state(
            shown=20,
            total=65,
            loading=True,
            has_more=True,
            has_rows=True,
            lang="en",
        )

        assert footer.visible is True
        assert footer._button.visible is False
        assert footer._spinner.visible is True
        assert footer._text.visible is True
        assert footer._text.value == "Loading more…"

    def test_it_hides_when_everything_is_loaded(self) -> None:
        footer = Footers.build()

        footer.update_state(
            shown=5,
            total=5,
            loading=False,
            has_more=False,
            has_rows=True,
            lang="en",
        )

        assert footer.visible is False
        assert footer._button.visible is False

    def test_the_click_asks_for_the_next_batch(self) -> None:
        callback = MagicMock()
        footer = LoadMoreFooter(on_load_more=callback)

        footer._button.on_click(None)

        callback.assert_called_once_with()

    def test_the_status_key_can_switch_to_stamps(self) -> None:
        footer = Footers.build()
        footer.set_status_key("collections.stamps_loaded")

        footer.update_state(
            shown=20,
            total=93,
            loading=False,
            has_more=True,
            has_rows=True,
            lang="en",
        )

        assert "20 of 93 stamps" in footer._status.value

    def test_hide_resets_the_transient_controls(self) -> None:
        footer = Footers.build()
        footer.update_state(
            shown=20,
            total=65,
            loading=True,
            has_more=True,
            has_rows=True,
            lang="en",
        )

        footer.hide()

        assert footer.visible is False
        assert footer._button.visible is False
        assert footer._spinner.visible is False
        assert footer._text.visible is False