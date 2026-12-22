"""Tests for the shared dialog sizing helper (M8)."""

from types import SimpleNamespace

from components.form.dialogs.dialog_size import DialogSize
from core.viewport import Viewport


class Sizes:
    """Building the helper for explicit viewports."""

    @staticmethod
    def at(width: float, height: float, margin: int = 8) -> DialogSize:
        return DialogSize(
            viewport=Viewport.from_width(width, height),
            margin=margin,
        )


class TestTheDialogSize:
    def test_desktop_keeps_the_preferred_width_and_height(self) -> None:
        size = Sizes.at(1440, 1000)

        assert size.width(900) == 900
        assert size.height(360, reserved=300) == 360

    def test_phone_shrinks_to_the_viewport_with_margins(self) -> None:
        size = Sizes.at(390, 844)

        assert size.width(900) == 374
        assert size.width(420) == 374
        assert size.inset_padding().left == 8
        assert size.inset_padding().top == 8

    def test_narrow_phone_uses_its_own_available_width(self) -> None:
        size = Sizes.at(360, 800)

        assert size.width(900) == 344

    def test_height_cap_subtracts_the_reserved_space(self) -> None:
        size = Sizes.at(360, 640)

        assert size.height(360, reserved=400) == 224
        assert size.height(360, reserved=700) == 120

    def test_page_without_a_numeric_width_defaults_to_desktop(self) -> None:
        page = SimpleNamespace(width=None, height=None)

        assert DialogSize(page=page).width(420) == 420
        assert DialogSize(page=page).inset_padding().left == 8
