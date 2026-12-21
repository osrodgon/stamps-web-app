"""Unit tests for the series header's two layouts (plan step D2)."""

import flet as ft

from components.table.issue_detail.issue_header_section import IssueHeaderSection
from core.viewport import Viewport


class Headers:
    """The issue and the two layouts."""

    @staticmethod
    def data(**overrides) -> dict:
        issue = {
            "name": "Isabel II",
            "date": "1850-01-01",
            "market_value_mnh": "37500.00",
            "market_value_used": "2250.00",
            "total_printed": None,
        }
        issue.update(overrides)
        return issue

    @staticmethod
    def build(badges_in_subtitle: bool, subtitle_trailing: bool = True) -> IssueHeaderSection:
        return IssueHeaderSection(
            Headers.data(),
            "en",
            hide_action_icons=True,
            trailing=[ft.Text("trail")],
            subtitle_trailing=[ft.Text("chip")] if subtitle_trailing else None,
            badges_in_subtitle=badges_in_subtitle,
        )


class TestBadgesInSubtitle:
    """The collection detail: the title row is the name and its actions."""

    def test_the_title_row_has_no_badges(self) -> None:
        header = Headers.build(badges_in_subtitle=True)
        title = header.content.controls[0]

        assert title.controls[0] is header._name_container
        assert len(title.controls) == 2
        assert title.controls[1].controls[0].value == "trail"
        assert header._name_container.expand_loose is False

    def test_the_date_line_has_the_badges_and_the_chip(self) -> None:
        header = Headers.build(badges_in_subtitle=True)
        subtitle = header.content.controls[1]

        assert isinstance(subtitle, ft.Row)
        assert subtitle.controls[0] is header._date_container
        assert subtitle.controls[1] is header._badges_row
        assert subtitle.controls[2].value == "chip"


class TestHiddenName:
    """The detail's breadcrumb already carries the name."""

    def test_hide_name_drops_the_title_row(self) -> None:
        header = IssueHeaderSection(
            Headers.data(),
            "en",
            hide_action_icons=True,
            subtitle_trailing=[ft.Text("chip")],
            badges_in_subtitle=True,
            hide_name=True,
        )

        assert header._hide_name is True
        assert len(header.content.controls) == 1
        assert header._name_container not in header.content.controls


class TestDefault:
    """The admin keeps the layout it has: name, badges and actions on top."""

    def test_the_title_row_keeps_the_badges(self) -> None:
        header = Headers.build(badges_in_subtitle=False)
        title = header.content.controls[0]

        assert len(title.controls) == 3
        assert title.controls[1] is header._badges_row
        assert header._name_container.expand_loose is True

    def test_the_date_line_keeps_the_chip_at_the_right(self) -> None:
        header = Headers.build(badges_in_subtitle=False)
        subtitle = header.content.controls[1]

        assert subtitle.controls[0] is header._date_container
        assert subtitle.controls[-1].value == "chip"
        assert header._badges_row not in subtitle.controls

    def test_without_a_chip_the_admin_has_the_plain_date(self) -> None:
        header = Headers.build(badges_in_subtitle=False, subtitle_trailing=False)

        assert header.content.controls[1] is header._date_container


class TestResponsiveDetailHeader:
    """M6: the detail header stacks date, badges and actions on touch."""

    @staticmethod
    def build(
        viewport: Viewport,
        actions: bool = True,
    ) -> IssueHeaderSection:
        return IssueHeaderSection(
            Headers.data(),
            "en",
            hide_action_icons=True,
            subtitle_trailing=[ft.Text("chip")],
            subtitle_actions=(
                [ft.Text("prev"), ft.Text("pos"), ft.Text("next"), ft.Text("bin")]
                if actions
                else None
            ),
            badges_in_subtitle=True,
            hide_name=True,
            viewport=viewport,
        )

    def test_phone_shows_date_chip_badges_and_actions_in_three_rows(self) -> None:
        header = self.build(Viewport.from_width(390, 844))
        date_row, badges, actions_row = header.content.controls

        assert date_row.controls[0] is header._date_container
        assert date_row.controls[1].expand is True
        assert date_row.controls[2].value == "chip"
        assert badges is header._badges_row
        assert badges.wrap is True
        assert badges.expand is None
        assert len(badges.controls) == 3
        assert all(control.tight is True for control in badges.controls)
        assert actions_row.alignment == ft.MainAxisAlignment.END
        assert [control.value for control in actions_row.controls] == [
            "prev",
            "pos",
            "next",
            "bin",
        ]

    def test_tablet_keeps_actions_on_the_date_line_and_badges_below(self) -> None:
        header = self.build(Viewport.from_width(768, 1024))
        first_line, badges = header.content.controls

        assert first_line.controls[0] is header._date_container
        assert first_line.controls[1].value == "chip"
        assert first_line.controls[2].expand is True
        assert [control.value for control in first_line.controls[3:]] == [
            "prev",
            "pos",
            "next",
            "bin",
        ]
        assert badges is header._badges_row
        assert badges.wrap is True
        assert badges.expand is None
        assert len(badges.controls) == 5
        assert all(
            control.tight is True
            for control in (header._mint_badge, header._used_badge, header._total_printed_badge)
        )

    def test_desktop_keeps_the_single_date_line(self) -> None:
        header = self.build(Viewport.from_width(1440, 900))
        row = header.content.controls[0]

        assert isinstance(row, ft.Row)
        assert row.controls[0] is header._date_container
        assert row.controls[1] is header._badges_row
        assert row.controls[2].expand is True
        assert row.controls[3].value == "chip"
        assert [control.value for control in row.controls[4:]] == [
            "prev",
            "pos",
            "next",
            "bin",
        ]
        assert header._badges_row.expand is True
        assert header._badges_row.wrap is False
        assert len(header._badges_row.controls) == 5

    def test_phone_without_actions_has_no_empty_action_row(self) -> None:
        header = self.build(Viewport.from_width(390, 844), actions=False)

        assert len(header.content.controls) == 2

    def test_reflowing_reuses_the_date_badges_and_actions(self) -> None:
        header = self.build(Viewport.from_width(390, 844))
        date = header._date_container
        mint = header._mint_badge
        chip = header._subtitle_trailing[0]
        actions = list(header._subtitle_actions)

        header.apply_viewport(Viewport.from_width(1440, 900))
        row = header.content.controls[0]
        assert row.controls[0] is date
        assert row.controls[1] is header._badges_row
        assert row.controls[1].controls[0] is mint
        assert row.controls[3] is chip
        assert row.controls[4:] == actions

        header.apply_viewport(Viewport.from_width(768, 1024))
        assert header.content.controls[0].controls[0] is date
        assert header.content.controls[1] is header._badges_row
        assert header.content.controls[1].controls[0] is mint
        assert header._subtitle_actions == actions
