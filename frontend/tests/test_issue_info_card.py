"""Unit tests for the compact series info card and the reusable form sheet."""

from unittest.mock import MagicMock

import flet as ft

from components.collection.issue_info_card import IssueInfoCard
from components.layout.form_sheet import FormSheet
from core.translations import _


class TestIssueInfoCard:
    """Only country and stamp type are visible; the link opens the full record."""

    @staticmethod
    def build(on_open=None) -> IssueInfoCard:
        return IssueInfoCard(
            {
                "country": "España",
                "stamp_type": "Sello",
                "printer": "Fábrica Nacional",
            },
            on_open=on_open,
        )

    def test_it_shows_country_and_stamp_type(self) -> None:
        card = self.build()
        values = [
            cell.content.controls[1].value for cell in card._cells
        ]
        labels = [
            cell.content.controls[0].value for cell in card._cells
        ]

        assert labels == [
            _("common.country"),
            _("common.stamp_type"),
        ]
        assert values == ["España", "Sello"]
        assert all(cell.col == {"xs": 6} for cell in card._cells)

    def test_missing_facts_read_as_dashes(self) -> None:
        card = IssueInfoCard({})

        assert card._country == "-"
        assert card._stamp_type == "-"

    def test_the_link_says_full_record_and_is_touch_high(self) -> None:
        card = self.build()

        assert card._link.content.value == _("collections.full_record") + " ›"
        assert card._link.height == 44

    def test_clicking_the_link_opens_the_record(self) -> None:
        opened = []
        card = self.build(on_open=lambda: opened.append(True))

        card._link.on_click(MagicMock())

        assert opened == [True]


class TestFormSheet:
    """The bottom sheet is reusable with a custom title."""

    @staticmethod
    def page() -> MagicMock:
        page = MagicMock(spec=ft.Page)
        page.width = 390
        page.height = 844
        page.show_dialog = MagicMock()
        page.update = MagicMock()
        return page

    def test_custom_title_form_and_done(self) -> None:
        page = self.page()
        form = ft.Column(controls=[ft.Text("details")])
        sheet = FormSheet(page, form, title="Ficha completa")

        sheet.show()

        page.show_dialog.assert_called_once()
        dialog = page.show_dialog.call_args[0][0]
        assert isinstance(dialog, ft.BottomSheet)
        assert sheet._title.value == "Ficha completa"
        assert form in sheet._content.controls
        assert sheet._done.content.value == _("ui.done")
        assert sheet._done.height == 44
        assert sheet.is_open is True

    def test_closing_notifies_once(self) -> None:
        page = self.page()
        dismissed = []
        sheet = FormSheet(
            page,
            ft.Text("details"),
            title="Ficha completa",
            on_dismiss=lambda: dismissed.append(True),
        )
        sheet.show()

        sheet._close()
        sheet._close()

        assert sheet.is_open is False
        assert dismissed == [True]
