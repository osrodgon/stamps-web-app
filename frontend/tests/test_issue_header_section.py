"""Unit tests for the series header's two layouts (plan step D2)."""

import flet as ft

from components.table.issue_detail.issue_header_section import IssueHeaderSection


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
