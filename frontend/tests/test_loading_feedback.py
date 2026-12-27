"""Tests for the shared mobile loading feedback overlay."""

from core.viewport import Viewport
from components.feedback.loading_feedback import LoadingFeedback


class TestLoadingFeedback:
    """The overlay is only painted on phones and tablets while loading."""

    def test_mobile_shows_bar_and_spinner_while_loading(self) -> None:
        feedback = LoadingFeedback(Viewport.from_width(390, 844))

        feedback.set_state(True, False)

        assert feedback._bar.visible is True
        assert feedback._chip.visible is True
        assert feedback._spinner.visible is True
        assert feedback._text.visible is True
        assert feedback._chip.border is None

    def test_mobile_with_content_paints_the_chip_card(self) -> None:
        feedback = LoadingFeedback(Viewport.from_width(768, 1024))

        feedback.set_state(True, True)

        assert feedback._chip.visible is True
        assert feedback._chip.border is not None
        assert feedback._chip.shadow is not None

    def test_desktop_keeps_the_overlay_hidden(self) -> None:
        feedback = LoadingFeedback(Viewport.from_width(1440, 900))

        feedback.set_state(True, True)

        assert feedback._bar.visible is False
        assert feedback._chip.visible is False
        assert feedback._spinner.visible is False
        assert feedback._text.visible is False

    def test_stopping_hides_all_feedback(self) -> None:
        feedback = LoadingFeedback(Viewport.from_width(390, 844))
        feedback.set_state(True, True)

        feedback.set_state(False, True)

        assert feedback._bar.visible is False
        assert feedback._chip.visible is False
        assert feedback._spinner.visible is False
        assert feedback._text.visible is False

    def test_crossing_the_desktop_boundary_updates_visibility(self) -> None:
        feedback = LoadingFeedback(Viewport.from_width(390, 844))
        feedback.set_state(True, True)

        feedback.apply_viewport(Viewport.from_width(1440, 900))

        assert feedback._chip.visible is False
        assert feedback._bar.visible is False
