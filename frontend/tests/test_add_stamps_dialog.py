"""Tests for the dialog that adds stamps from the catalogue (plan step C4).

The page and the service are mocked: what is checked is what the dialog asks for,
what it writes and what it says afterwards. The lists it paints are walked as
controls, because Flet cannot render in the suite.
"""

import asyncio
from decimal import Decimal
from unittest.mock import AsyncMock, MagicMock

import flet as ft
import pytest

from components.buttons.default_button import DefaultButton
from components.form.dialogs.add_stamps_dialog import (
    PREVIEW_LIMIT,
    AddStampsDialog,
)


class Texts:
    """Every visible string of a control tree."""

    @classmethod
    def of(cls, control) -> list[str]:
        """Walk the controls and collect the `Text` values."""
        found: list[str] = []
        if isinstance(control, ft.Text):
            found.append(control.value or "")
            found.extend(span.text for span in (control.spans or []))
        for child in (getattr(control, "controls", None) or []):
            found.extend(cls.of(child))
        content = getattr(control, "content", None)
        if content is not None and not isinstance(content, (str, int, float)):
            found.extend(cls.of(content))
        return found

    @classmethod
    def walk(cls, control) -> list:
        """Every control of the tree, the containers included."""
        found: list = [control]
        for child in (getattr(control, "controls", None) or []):
            found.extend(cls.walk(child))
        content = getattr(control, "content", None)
        if content is not None and not isinstance(content, (str, int, float)):
            found.extend(cls.walk(content))
        return found


class Answer:
    """The payloads the endpoints return."""

    @staticmethod
    def page(issues: list, has_more: bool = False, total: int = None) -> MagicMock:
        """One page of the catalogue."""
        response = MagicMock()
        response.status_code = 200
        response.json.return_value = {
            "data": {
                "issues": issues,
                "pagination": {
                    "total": total if total is not None else len(issues),
                    "has_more": has_more,
                },
            }
        }
        return response

    @staticmethod
    def detail(stamps: list, year: int = 1852) -> MagicMock:
        """One series with its stamps and the year of the issue."""
        response = MagicMock()
        response.status_code = 200
        response.json.return_value = {
            "data": {"issue": {"id": 3, "year": year}, "stamps": stamps}
        }
        return response

    @staticmethod
    def year(stamps: list, year: int = 1852, total: int = None) -> MagicMock:
        """Every stamp of a year, with the caller's copies."""
        response = MagicMock()
        response.status_code = 200
        response.json.return_value = {
            "data": {
                "year": year,
                "stamps": stamps,
                "summary": {
                    "owned": sum(1 for stamp in stamps if stamp.get("item")),
                    "total": total if total is not None else len(stamps),
                },
            }
        }
        return response

    @staticmethod
    def added(created: int, skipped: int = 0, priced: int = 0) -> MagicMock:
        """The answer of a bulk add."""
        response = MagicMock()
        response.status_code = 201
        response.json.return_value = {
            "data": {
                "created": created,
                "skipped": skipped,
                "total": created + skipped,
                "priced": priced,
            }
        }
        return response

    @staticmethod
    def references(rows: list) -> MagicMock:
        """The conditions or the locations the step reads."""
        response = MagicMock()
        response.status_code = 200
        response.json.return_value = {"data": rows}
        return response

    @staticmethod
    def refused(status_code: int = 400, message: str = "Too many.") -> MagicMock:
        """A refusal of the API."""
        response = MagicMock()
        response.status_code = status_code
        response.json.return_value = {
            "errors": [{"field": None, "message": message, "code": "other"}]
        }
        return response


class Catalogue:
    """The series and stamps these tests read."""

    @staticmethod
    def issue(
        issue_id: int = 3,
        total: int = 5,
        owned: int = 2,
        year: int = 1852,
    ) -> dict:
        """One row of the catalogue page."""
        return {
            "id": issue_id,
            "year": year,
            "date": f"{year}-02-01",
            "name": "Isabel II",
            "country": "España",
            "stamp_type": "Sello",
            "cover": {"year": year, "code": "0012"},
            "total_stamps": total,
            "owned_stamps": owned,
        }

    @staticmethod
    def stamp(
        stamp_id: int,
        owned: bool = False,
        face_value: str = "6 cuartos",
    ) -> dict:
        """One stamp of a series."""
        return {
            "id": stamp_id,
            "name": "Isabel II",
            "face_value": face_value,
            "color": ["Rosa"],
            "fesofi_code": f"00{stamp_id}",
            "issue_year": 1852,
            "item": {"id": 9} if owned else None,
        }


class DialogTest:
    """The fixtures every class below shares."""

    @pytest.fixture
    def page(self) -> MagicMock:
        """A page with an overlay and no rendering."""
        page = MagicMock(spec=ft.Page)
        page.overlay = []
        page.update = MagicMock()
        page.run_task = MagicMock()
        return page

    @pytest.fixture
    def service(self) -> MagicMock:
        """A catalogue service whose calls the tests decide."""
        service = MagicMock()
        service.search_issues = AsyncMock(
            return_value=Answer.page([Catalogue.issue()])
        )
        service.get_issue = AsyncMock(
            return_value=Answer.detail([Catalogue.stamp(12, owned=True)])
        )
        service.get_year = AsyncMock(
            return_value=Answer.year(
                [Catalogue.stamp(12, owned=True), Catalogue.stamp(13)]
            )
        )
        service.add_stamps = AsyncMock(return_value=Answer.added(1))
        service.add_issue = AsyncMock(return_value=Answer.added(3))
        service.add_year = AsyncMock(return_value=Answer.added(7, 30))
        return service

    @pytest.fixture
    def on_added(self) -> MagicMock:
        """The callback the page passes to reload."""
        return MagicMock()

    @pytest.fixture
    def on_forbidden(self) -> MagicMock:
        """The callback for an expired token."""
        return MagicMock()

    @pytest.fixture
    def item_service(self) -> MagicMock:
        """The reads of the conditions and the locations of the step."""
        service = MagicMock()
        service.get_condition_types = AsyncMock(
            return_value=Answer.references(
                [{"id": 1, "name": "Mint"}, {"id": 2, "name": "Usado"}]
            )
        )
        service.get_locations = AsyncMock(
            return_value=Answer.references([{"id": 3, "name": "Álbum 1"}])
        )
        return service

    @pytest.fixture
    def dialog(self, page, service, on_added, on_forbidden) -> AddStampsDialog:
        """The dialog, closed and with nothing loaded yet."""
        return AddStampsDialog(
            page,
            service,
            7,
            collection_name="Test",
            on_added=on_added,
            on_forbidden=on_forbidden,
        )


class TestSearch(DialogTest):
    """The two filters of the screen behind, with the same meaning."""

    async def test_it_asks_for_the_first_page_of_twenty(self, dialog, service):
        await dialog.load()

        service.search_issues.assert_awaited_once_with(
            7,
            page=1,
            page_size=20,
            name="",
            year="",
            sort_by="date",
            order="asc",
        )

    async def test_a_name_and_a_range_travel(self, dialog, service):
        dialog._name_field.value = "Isabel"
        dialog._from_field.value = "1850"
        dialog._to_field.value = "1860"

        await dialog.load()

        call = service.search_issues.call_args
        assert call.kwargs["name"] == "Isabel"
        assert call.kwargs["year"] == "1850-1860"

    async def test_one_year_offers_the_whole_year(self, dialog, service):
        dialog._from_field.value = "1852"
        dialog._to_field.value = "1852"

        await dialog.load()

        assert dialog._year == 1852
        assert dialog._year_button.visible is True
        assert "1852" in dialog._year_button.content.value

    async def test_the_list_keeps_its_page_and_the_year_is_counted_apart(
        self, dialog, service
    ):
        """The page of twenty cannot answer how many stamps a year has."""
        dialog._from_field.value = "1852"
        dialog._to_field.value = "1852"

        await dialog.load()

        calls = service.search_issues.await_args_list

        assert calls[0].kwargs["page_size"] == 20
        assert calls[1].kwargs["page_size"] == 0
        assert calls[1].kwargs["year"] == "1852-1852"
        assert calls[1].kwargs["name"] == ""

    async def test_one_box_is_enough_to_name_the_year(self, dialog, service):
        """`From 1852` filters from 1852 on and still offers 1852 whole."""
        dialog._from_field.value = "1852"

        await dialog.load()

        assert dialog._year == 1852
        assert dialog._year_button.visible is True
        assert service.search_issues.await_args_list[0].kwargs["year"] == "1852-"

    async def test_the_rows_say_what_is_held(self, dialog):
        await dialog.load()

        texts = " · ".join(Texts.of(dialog._results))

        assert "Isabel II" in texts
        assert "2 of 5 in this collection" in texts
        assert "Add the missing 3" in texts

    async def test_a_complete_series_is_not_offered_again(self, dialog, service):
        service.search_issues.return_value = Answer.page(
            [Catalogue.issue(total=5, owned=5)]
        )

        await dialog.load()

        assert "Already complete" in " · ".join(Texts.of(dialog._results))

    async def test_an_empty_search_says_so(self, dialog, service):
        service.search_issues.return_value = Answer.page([])

        await dialog.load()

        assert dialog._empty.visible is True


class TestYearFilter(DialogTest):
    """The two boxes become the endpoint's `year`, as the screen behind does."""

    def test_a_range_needs_both_ends(self):
        assert AddStampsDialog.year_filter("1850", "1860") == "1850-1860"
        assert AddStampsDialog.year_filter("1850", "") == "1850-"
        assert AddStampsDialog.year_filter("", "1860") == "-1860"
        assert AddStampsDialog.year_filter("", "") == ""

    def test_one_year_is_named_by_one_box(self):
        assert AddStampsDialog.year_of("1852", "1852") == 1852
        assert AddStampsDialog.year_of("1852", "") == 1852
        assert AddStampsDialog.year_of("", "1853") == 1853
        assert AddStampsDialog.year_of("1852", "1853") is None
        assert AddStampsDialog.year_of("", "") is None


class TestUnfold(DialogTest):
    """Unfolding reads the series once and marks the copies already there."""

    async def test_it_reads_the_series_and_paints_its_stamps(
        self, dialog, service
    ):
        await dialog.load()

        await dialog._toggle(dialog._issues[0])

        service.get_issue.assert_awaited_once_with(7, 3)
        texts = " · ".join(Texts.of(dialog._results))
        assert "In this collection" in texts

    async def test_the_year_of_the_issue_reaches_every_stamp(self, dialog):
        """The picture is `<year>/<code>`, and the stamp payload has no year."""
        await dialog.load()

        await dialog._toggle(dialog._issues[0])

        stamps = dialog._details[3]["stamps"]
        assert [stamp["issue_year"] for stamp in stamps] == [1852]

    async def test_unfolding_twice_closes_without_another_call(
        self, dialog, service
    ):
        await dialog.load()
        await dialog._toggle(dialog._issues[0])

        await dialog._toggle(dialog._issues[0])

        assert service.get_issue.await_count == 1
        assert dialog._open_ids == set()

    async def test_unfolding_again_reads_the_cached_stamps(
        self, dialog, service
    ):
        """Closing keeps the stamps: opening again costs no request."""
        await dialog.load()
        await dialog._toggle(dialog._issues[0])
        await dialog._toggle(dialog._issues[0])

        await dialog._toggle(dialog._issues[0])

        assert service.get_issue.await_count == 1
        assert dialog._open_ids == {3}
        assert "In this collection" in " · ".join(Texts.of(dialog._results))

    async def test_a_reload_keeps_the_stamps_shown(self, dialog):
        """The list is read again after every write; the row stays unfolded."""
        await dialog.load()
        await dialog._toggle(dialog._issues[0])

        await dialog.load()

        assert dialog._open_ids == {3}
        assert "In this collection" in " · ".join(Texts.of(dialog._results))

    async def test_a_read_that_lands_after_a_reload_still_opens(self, dialog):
        """The row it was asked from is gone but its id is the same."""
        await dialog.load()
        toggling = asyncio.create_task(dialog._toggle(dialog._issues[0]))

        await dialog.load()
        await toggling

        assert dialog._open_ids == {3}
        assert "In this collection" in " · ".join(Texts.of(dialog._results))

    async def test_a_double_click_reads_the_series_once(self, dialog, service):
        async def slow_read(*args, **kwargs):
            await asyncio.sleep(0)
            return Answer.detail([Catalogue.stamp(12)])

        service.get_issue.side_effect = slow_read
        await dialog.load()

        reading = asyncio.create_task(dialog._toggle(dialog._issues[0]))
        await asyncio.sleep(0)
        await dialog._toggle(dialog._issues[0])
        await reading

        assert service.get_issue.await_count == 1
        assert dialog._open_ids == {3}

    def test_no_wrapping_row_carries_an_expand_child(self, dialog):
        """The B5 trap: a wrapping Row with an expand child collapses the page."""
        def offending(control) -> bool:
            if isinstance(control, ft.Row) and control.wrap is True:
                if any(child.expand for child in control.controls):
                    return True
            for child in (getattr(control, "controls", None) or []):
                if offending(child):
                    return True
            content = getattr(control, "content", None)
            if content is not None and not isinstance(content, (str, int)):
                return offending(content)
            return False

        assert not any(offending(row) for row in dialog._results.controls)

    async def test_the_unfolded_stamps_are_a_wrapping_row(self, dialog):
        """No `GridView` inside the list: it clipped a one-stamp card away."""
        await dialog.load()
        await dialog._toggle(dialog._issues[0])

        stamps = dialog._results.controls[0].controls[1]

        assert isinstance(stamps, ft.Row)
        assert stamps.wrap is True
        assert [card.key for card in stamps.controls] == ["stamp-12"]


class TestReloads(DialogTest):
    """A reload replaces the list; the unfolded series and the year survive it."""

    async def test_more_pages_are_asked_for_in_one_request(self, dialog, service):
        service.search_issues.side_effect = [
            Answer.page([Catalogue.issue()], has_more=True),
            Answer.page(
                [Catalogue.issue(), Catalogue.issue(issue_id=4, total=3)],
                has_more=False,
            ),
        ]

        await dialog.load()
        await dialog._load_next(None)

        sizes = [
            call.kwargs["page_size"]
            for call in service.search_issues.await_args_list
        ]
        assert sizes == [20, 40]
        assert [issue["id"] for issue in dialog._issues] == [3, 4]
        assert dialog._load_more.visible is False

    async def test_a_write_reloads_the_pages_loaded_and_refreshes_them(
        self, dialog, service
    ):
        service.search_issues.side_effect = [
            Answer.page([Catalogue.issue(owned=2)], has_more=True),
            Answer.page(
                [
                    Catalogue.issue(owned=2),
                    Catalogue.issue(issue_id=4, total=3, owned=0),
                ],
                has_more=False,
            ),
            Answer.page(
                [
                    Catalogue.issue(owned=5),
                    Catalogue.issue(issue_id=4, total=3, owned=1),
                ],
                has_more=False,
            ),
        ]

        await dialog.load()
        await dialog._load_next(None)
        await dialog._add_stamp(Catalogue.stamp(12))

        call = service.search_issues.await_args
        assert call.kwargs["page"] == 1
        assert call.kwargs["page_size"] == 40
        assert [issue["id"] for issue in dialog._issues] == [3, 4]
        assert dialog._issues[0]["owned_stamps"] == 5

    async def test_a_failed_load_of_more_keeps_the_pages_in_hand(
        self, dialog, service
    ):
        service.search_issues.side_effect = [
            Answer.page([Catalogue.issue()], has_more=True),
            Answer.refused(500),
        ]

        await dialog.load()
        await dialog._load_next(None)

        assert dialog._pages == 1
        assert dialog._issues[0]["id"] == 3

    async def test_the_year_is_counted_once(self, dialog, service):
        dialog._from_field.value = "1852"
        dialog._to_field.value = "1852"

        await dialog.load()
        await dialog.load()

        counters = [
            call
            for call in service.search_issues.await_args_list
            if call.kwargs["page_size"] == 0
        ]
        assert len(counters) == 1

    async def test_adding_a_year_forgets_the_cached_series(
        self, dialog
    ):
        dialog._from_field.value = "1852"
        dialog._to_field.value = "1852"
        await dialog.load()
        await dialog._toggle(dialog._issues[0])

        await dialog._add_year(None)
        await dialog._write_values(None)

        assert dialog._details == {}
        assert dialog._open_ids == set()

    async def test_a_series_shows_its_own_stamps_after_adding_another(
        self, dialog, service
    ):
        """Adding a series reloads the list; the next one unfolded is its own."""
        service.search_issues.side_effect = [
            Answer.page(
                [
                    Catalogue.issue(issue_id=3, total=5),
                    Catalogue.issue(issue_id=4, total=3),
                ]
            ),
            Answer.page(
                [
                    Catalogue.issue(issue_id=3, total=5, owned=5),
                    Catalogue.issue(issue_id=4, total=3),
                ]
            ),
        ]

        def detail_by_issue(collection_id, issue_id):
            base = 100 if issue_id == 3 else 200
            count = 5 if issue_id == 3 else 3
            stamps = [Catalogue.stamp(base + n) for n in range(count)]
            return Answer.detail(stamps)

        service.get_issue.side_effect = detail_by_issue

        await dialog.load()
        await dialog._open_values(dialog._issues[0])
        await dialog._write_values(None)

        target = next(issue for issue in dialog._issues if issue["id"] == 4)
        await dialog._toggle(target)

        index = [issue["id"] for issue in dialog._issues].index(4)
        cards = dialog._results.controls[index].controls[1].controls
        assert len(cards) == 3
        assert [card.key for card in cards] == [
            "stamp-200",
            "stamp-201",
            "stamp-202",
        ]

    async def test_a_reload_rebuilds_the_rows_list(self, dialog):
        """The rows are a new list, so the client cannot keep the old ones."""
        await dialog.load()
        first = dialog._results

        await dialog.load()

        assert dialog._results is not first
        assert dialog._results_box.content is dialog._results

    async def test_adding_one_stamp_marks_it_in_the_open_series(
        self, dialog, service
    ):
        service.get_issue.return_value = Answer.detail([Catalogue.stamp(12)])
        await dialog.load()
        await dialog._toggle(dialog._issues[0])

        await dialog._add_stamp(Catalogue.stamp(12))

        assert dialog._details[3]["stamps"][0]["item"] == {}
        assert dialog._open_ids == {3}


class TestHandlersAreScheduled(DialogTest):
    """Flet drops a coroutine returned by a sync handler: these schedule it.

    The first build wired the row's buttons to `lambda event: self._add_issue(...)`,
    which returned a coroutine nobody awaited — the buttons did nothing at all.
    """

    async def test_the_row_action_schedules_the_write(self, dialog, page):
        await dialog.load()

        button = [
            control
            for control in Texts.walk(dialog._results)
            if isinstance(control, DefaultButton)
            and control.content.value == "Add the missing 3"
        ][0]

        button.on_click(None)

        assert page.run_task.called
        assert page.run_task.call_args.args[0] == dialog._add_issue

    async def test_the_chevron_schedules_the_read(self, dialog, page):
        await dialog.load()

        chevron = [
            control
            for control in Texts.walk(dialog._results)
            if isinstance(control, ft.IconButton)
        ][0]

        chevron.on_click(None)

        assert page.run_task.call_args.args[0] == dialog._toggle


class TestWrites(DialogTest):
    """One stamp, one series or one year: one request each."""

    async def test_adding_a_stamp(self, dialog, service, on_added):
        await dialog._add_stamp(Catalogue.stamp(12))

        service.add_stamps.assert_awaited_once_with(7, [12])
        on_added.assert_called_once_with(1, 0)

    async def test_adding_a_year_opens_the_values_step(
        self, dialog, service
    ):
        dialog._from_field.value = "1852"
        dialog._to_field.value = "1852"
        await dialog.load()

        await dialog._add_year(None)

        service.get_year.assert_awaited_once_with(7, 1852)
        assert dialog._values_scope == "year"
        assert dialog._values_year == 1852

    async def test_the_counts_are_said_in_the_footer(self, dialog):
        dialog._from_field.value = "1852"
        dialog._to_field.value = "1852"
        await dialog.load()
        await dialog._add_year(None)

        await dialog._write_values(None)

        assert dialog._status.value == "7 added · 30 already there"


class TestTheValuesStep(DialogTest):
    """A series is added with the values all its copies share.

    The step is where the old one-by-one editing disappears: the condition, the
    location and the quantity are chosen once, and the paid price is the stamp's
    face value, converted (or left empty when it is not money).
    """

    @staticmethod
    async def open_step(dialog, service, stamps: list) -> None:
        """Load the catalogue and open the step for the first series."""
        service.get_issue.return_value = Answer.detail(stamps)
        await dialog.load()
        await dialog._add_issue(dialog._issues[0], 2)

    async def test_the_step_reads_the_series_and_its_missing_stamps(
        self, dialog, service
    ) -> None:
        stamps = [
            Catalogue.stamp(12, owned=True),
            Catalogue.stamp(13, face_value="1 pta"),
            Catalogue.stamp(14, face_value="5 ptas"),
        ]

        await self.open_step(dialog, service, stamps)

        assert dialog._values_issue["id"] == 3
        assert [stamp["id"] for stamp in dialog._values_stamps] == [13, 14]
        assert "2 to add" in dialog._values_meta.value

    async def test_the_face_value_becomes_the_paid_price(
        self, dialog, service
    ) -> None:
        stamps = [
            Catalogue.stamp(12, face_value="1 pta"),
            Catalogue.stamp(13, face_value="6 cuartos"),
            Catalogue.stamp(14, face_value="0,26 €"),
        ]

        await self.open_step(dialog, service, stamps)

        assert dialog._values_prices[12] == Decimal("0.006")
        assert dialog._values_prices[13] is None
        assert dialog._values_prices[14] == Decimal("0.260")
        assert dialog._values_summary.value == "2 with a face price · 1 without a price"

    async def test_the_step_reads_the_conditions_and_locations(
        self, dialog, item_service
    ) -> None:
        dialog._item_service = item_service

        await dialog._ensure_references()

        assert [option.key for option in dialog._values_condition.options] == [
            "1",
            "2",
        ]
        assert [option.key for option in dialog._values_location.options] == ["3"]
        assert dialog._values_condition.disabled is False

    async def test_the_write_carries_the_values_and_the_prices(
        self, dialog, service, on_added
    ) -> None:
        await self.open_step(
            dialog,
            service,
            [
                Catalogue.stamp(12, face_value="1 pta"),
                Catalogue.stamp(13, face_value="5 ptas"),
            ],
        )
        dialog._values_condition.value = "1"
        dialog._values_location.value = "3"
        dialog._values_quantity.value = "2"

        await dialog._write_values(None)

        service.add_issue.assert_awaited_once_with(
            7,
            3,
            condition_type=1,
            location=3,
            quantity=2,
            prices={12: "0.012", 13: "0.060"},
        )
        on_added.assert_called_once_with(3, 0)

    async def test_the_quantity_multiplies_the_paid_price(
        self, dialog, service
    ) -> None:
        await self.open_step(
            dialog, service, [Catalogue.stamp(12, face_value="1 pta")]
        )
        dialog._values_quantity.value = "2"

        dialog._on_quantity_change(None)

        assert "€0.012" in " · ".join(Texts.of(dialog._values_list))

        await dialog._write_values(None)

        assert service.add_issue.await_args.kwargs["prices"] == {12: "0.012"}

    async def test_the_switch_off_sends_no_prices(self, dialog, service) -> None:
        await self.open_step(
            dialog, service, [Catalogue.stamp(12, face_value="1 pta")]
        )
        dialog._values_face.value = False
        dialog._on_face_change(None)

        await dialog._write_values(None)

        assert service.add_issue.await_args.kwargs["prices"] == {}

    async def test_a_bad_quantity_does_not_write(self, dialog, service) -> None:
        await self.open_step(
            dialog, service, [Catalogue.stamp(12, face_value="1 pta")]
        )
        dialog._values_quantity.value = "0"

        await dialog._write_values(None)

        service.add_issue.assert_not_awaited()
        assert dialog._values_error.visible is True

    async def test_a_long_series_is_previewed_and_written_once(
        self, dialog, service
    ) -> None:
        stamps = [
            Catalogue.stamp(100 + index, face_value="1 pta")
            for index in range(150)
        ]

        await self.open_step(dialog, service, stamps)

        assert len(dialog._values_list.controls) == PREVIEW_LIMIT
        assert dialog._values_more.visible is True
        assert "50" in dialog._values_more.value

        await dialog._write_values(None)

        call = service.add_issue.await_args
        assert len(call.kwargs["prices"]) == 150

    async def test_the_next_series_gets_its_own_preview(self, dialog, service):
        """The preview is a new list, not the previous series' rows refilled."""
        service.search_issues.return_value = Answer.page(
            [
                Catalogue.issue(issue_id=3, total=5),
                Catalogue.issue(issue_id=4, total=3),
            ]
        )
        service.get_issue.side_effect = [
            Answer.detail([Catalogue.stamp(100 + n) for n in range(5)]),
            Answer.detail([Catalogue.stamp(200 + n) for n in range(3)]),
        ]

        await dialog.load()
        await dialog._open_values(dialog._issues[0])
        first = dialog._values_list

        await dialog._open_values(dialog._issues[1])

        assert dialog._values_list is not first
        assert dialog._values_list_box.content is dialog._values_list
        assert [row.key for row in dialog._values_list.controls] == [
            "preview-200",
            "preview-201",
            "preview-202",
        ]

    async def test_the_add_button_schedules_the_write(
        self, dialog, page
    ) -> None:
        dialog._values_add.on_click(None)

        assert page.run_task.called
        assert page.run_task.call_args.args[0] == dialog._write_values

    async def test_a_refusal_keeps_the_step_with_its_reason(
        self, dialog, service, on_added
    ) -> None:
        await self.open_step(
            dialog, service, [Catalogue.stamp(12, face_value="1 pta")]
        )
        service.add_issue.return_value = Answer.refused(
            400, "501 stamps asked for."
        )

        await dialog._write_values(None)

        assert dialog._values_error.visible is True
        assert "501" in dialog._values_error.value
        on_added.assert_not_called()

    async def test_a_forbidden_token_closes_and_reports(
        self, dialog, service, on_forbidden
    ) -> None:
        await self.open_step(
            dialog, service, [Catalogue.stamp(12, face_value="1 pta")]
        )
        service.add_issue.return_value = Answer.refused(403)

        await dialog._write_values(None)

        on_forbidden.assert_called_once_with()


class TestTheYearStep(DialogTest):
    """A whole year is added with the same values a series gets."""

    @staticmethod
    async def open_year(dialog, service, stamps: list, total: int = None) -> None:
        """One year's stamps, with the boxes naming that year."""
        service.get_year.return_value = Answer.year(stamps, total=total)
        dialog._from_field.value = "1852"
        dialog._to_field.value = "1852"
        await dialog.load()
        await dialog._add_year(None)

    async def test_the_step_names_the_year_and_what_is_held(
        self, dialog, service
    ) -> None:
        await self.open_year(
            dialog,
            service,
            [
                Catalogue.stamp(12, owned=True, face_value="1 pta"),
                Catalogue.stamp(13, face_value="3 ptas"),
            ],
        )

        assert dialog._values_title.value == "1852"
        assert "1 of 2" in dialog._values_meta.value
        assert "1 to add" in dialog._values_meta.value
        assert dialog._values_back.content.value == "‹ Back to the catalogue"

    async def test_the_face_value_becomes_the_price_of_each_stamp(
        self, dialog, service
    ) -> None:
        await self.open_year(
            dialog,
            service,
            [
                Catalogue.stamp(12, owned=True, face_value="1 pta"),
                Catalogue.stamp(13, face_value="3 ptas"),
                Catalogue.stamp(14, face_value="6 cuartos"),
            ],
        )

        assert [row.key for row in dialog._values_list.controls] == [
            "preview-13",
            "preview-14",
        ]
        assert dialog._values_prices[13] == Decimal("0.018")
        assert dialog._values_prices[14] is None
        assert dialog._values_summary.value == (
            "1 with a face price · 1 without a price"
        )

    async def test_the_write_sends_the_year_the_values_and_the_prices(
        self, dialog, service, on_added
    ) -> None:
        await self.open_year(
            dialog, service, [Catalogue.stamp(13, face_value="1 pta")]
        )
        dialog._values_condition.value = "1"
        dialog._values_location.value = "3"
        dialog._values_quantity.value = "2"

        await dialog._write_values(None)

        service.add_year.assert_awaited_once_with(
            7,
            1852,
            condition_type=1,
            location=3,
            quantity=2,
            prices={13: "0.012"},
        )
        on_added.assert_called_once_with(7, 30)

    async def test_a_year_over_the_cap_does_not_write(
        self, dialog, service
    ) -> None:
        await self.open_year(
            dialog,
            service,
            [Catalogue.stamp(13, face_value="1 pta")],
            total=501,
        )

        assert dialog._values_add.disabled is True
        assert "501" in dialog._values_error.value

        await dialog._write_values(None)

        service.add_year.assert_not_awaited()

    async def test_a_year_with_every_stamp_says_already_complete(
        self, dialog, service
    ) -> None:
        await self.open_year(
            dialog, service, [Catalogue.stamp(12, owned=True)]
        )

        assert dialog._values_add.disabled is True
        assert dialog._values_error.value == "Already complete"


class MobileDialogTest(DialogTest):
    """A dialog opened at phone width so the mobile layout is active."""

    WIDTH: float = 390
    HEIGHT: float = 844

    @pytest.fixture
    def page(self) -> MagicMock:
        page = MagicMock(spec=ft.Page)
        page.width = self.WIDTH
        page.height = self.HEIGHT
        page.overlay = []
        page.update = MagicMock()
        page.run_task = MagicMock()
        return page


class TestResponsiveDialog(MobileDialogTest):
    """M8: the dialog fits on a phone and both steps reflow."""

    def test_phone_dialog_width_and_inset_fit_the_viewport(self, dialog) -> None:
        dialog.show()

        assert dialog._dialog.inset_padding.left == 8
        assert dialog._dialog.inset_padding.top == 8
        assert dialog._browse_content.width == 374
        assert dialog._results_box.height <= 360

    def test_narrow_360_dialog_fits_without_overflow(
        self, page, service, on_added, on_forbidden
    ) -> None:
        page.width = 360
        page.height = 800
        dialog = AddStampsDialog(
            page,
            service,
            7,
            collection_name="Test",
            on_added=on_added,
            on_forbidden=on_forbidden,
        )

        dialog.show()

        assert dialog._browse_content.width == 344
        assert dialog._results_box.height < 360
        assert dialog._results_box.height > 140

    def test_filters_collapse_to_a_responsive_row(self, dialog) -> None:
        dialog.show()
        filters = dialog._browse_content.content.controls[1]

        assert isinstance(filters, ft.ResponsiveRow)
        assert [control.col for control in filters.controls] == [
            AddStampsDialog.FILTER_COLUMNS["name"],
            AddStampsDialog.FILTER_COLUMNS["from"],
            AddStampsDialog.FILTER_COLUMNS["to"],
        ]
        assert dialog._name_field.expand is False
        assert dialog._from_field.width is None
        assert dialog._to_field.width is None

    async def test_phone_actions_and_chevrons_are_touch_sized(
        self, dialog, service
    ) -> None:
        dialog.show()
        await dialog.load()

        buttons = [
            control
            for control in Texts.walk(dialog._browse_content)
            if isinstance(control, ft.Button)
        ]
        icons = [
            control
            for control in Texts.walk(dialog._browse_content)
            if isinstance(control, ft.IconButton)
        ]

        assert buttons
        assert all(button.height == 44 for button in buttons)
        assert icons
        assert all(icon.width == 44 and icon.height == 44 for icon in icons)
        assert dialog._values_add.height == 44
        assert dialog._load_more.height == 44
        assert dialog._year_button.height == 44

    async def test_phone_series_row_stacks_top_and_bottom(
        self, dialog, service
    ) -> None:
        await dialog.load()

        card = dialog._results.controls[0].controls[0]
        assert isinstance(card.content, ft.Column)
        top, bottom = card.content.controls
        assert isinstance(top, ft.Row)
        assert isinstance(bottom, ft.Row)
        assert isinstance(bottom.controls[-1], DefaultButton)
        assert any("2 of 5" in text for text in Texts.of(bottom))

    async def test_tablet_series_row_stays_horizontal(
        self, page, service, on_added, on_forbidden
    ) -> None:
        page.width = 768
        page.height = 1024
        dialog = AddStampsDialog(
            page,
            service,
            7,
            collection_name="Test",
            on_added=on_added,
            on_forbidden=on_forbidden,
        )
        await dialog.load()

        card = dialog._results.controls[0].controls[0]
        assert isinstance(card.content, ft.Row)

    async def test_phone_footer_stacks_hint_and_actions(
        self, dialog, service
    ) -> None:
        dialog.show()
        footer = dialog._browse_content.content.controls[-1]
        assert isinstance(footer, ft.Column)
        dialog._from_field.value = "1852"
        dialog._to_field.value = "1852"

        await dialog.load()

        assert dialog._year_button.visible is True
        hints, actions = footer.controls
        assert isinstance(hints, ft.Column)
        assert isinstance(actions, ft.Column)
        assert actions.controls[-1] is dialog._year_button

    async def test_phone_values_fields_and_preview_reflow(
        self, page, service, on_added, on_forbidden, item_service
    ) -> None:
        service.get_issue.return_value = Answer.detail(
            [Catalogue.stamp(13, face_value="1 pta")]
        )
        dialog = AddStampsDialog(
            page,
            service,
            7,
            collection_name="Test",
            on_added=on_added,
            on_forbidden=on_forbidden,
            item_service=item_service,
        )
        await dialog.load()

        await dialog._add_issue(dialog._issues[0], 3)

        assert isinstance(dialog._values_fields, ft.ResponsiveRow)
        assert [control.col for control in dialog._values_fields.controls] == [
            AddStampsDialog.VALUE_COLUMNS["condition"],
            AddStampsDialog.VALUE_COLUMNS["location"],
            AddStampsDialog.VALUE_COLUMNS["quantity"],
        ]
        assert len(dialog._values_header.controls) == 3
        assert isinstance(dialog._values_footer, ft.Column)
        assert dialog._values_list_box.height <= 250
        preview = " · ".join(Texts.of(dialog._values_list))
        assert "Value" in preview
        assert "1 pta" in preview

    async def test_tablet_values_keep_fields_in_one_row_and_four_columns(
        self, page, service, on_added, on_forbidden, item_service
    ) -> None:
        page.width = 768
        page.height = 1024
        service.get_issue.return_value = Answer.detail(
            [Catalogue.stamp(13, face_value="1 pta")]
        )
        dialog = AddStampsDialog(
            page,
            service,
            7,
            collection_name="Test",
            on_added=on_added,
            on_forbidden=on_forbidden,
            item_service=item_service,
        )
        await dialog.load()

        await dialog._add_issue(dialog._issues[0], 3)

        assert [control.col for control in dialog._values_fields.controls] == [
            AddStampsDialog.VALUE_COLUMNS["condition"],
            AddStampsDialog.VALUE_COLUMNS["location"],
            AddStampsDialog.VALUE_COLUMNS["quantity"],
        ]
        assert len(dialog._values_header.controls) == 4
        assert isinstance(dialog._values_footer, ft.Row)
        assert dialog._values_list_box.height == 250

    async def test_add_series_and_year_work_at_360(
        self, page, service, on_added, on_forbidden, item_service
    ) -> None:
        page.width = 360
        page.height = 800
        service.get_issue.return_value = Answer.detail(
            [Catalogue.stamp(13, face_value="1 pta")]
        )
        service.get_year.return_value = Answer.year(
            [Catalogue.stamp(13, face_value="1 pta")]
        )
        dialog = AddStampsDialog(
            page,
            service,
            7,
            collection_name="Test",
            on_added=on_added,
            on_forbidden=on_forbidden,
            item_service=item_service,
        )
        await dialog.load()
        await dialog._add_issue(dialog._issues[0], 3)
        dialog._values_condition.value = "1"
        dialog._values_location.value = "3"
        dialog._values_quantity.value = "2"

        await dialog._write_values(None)

        service.add_issue.assert_awaited_once_with(
            7,
            3,
            condition_type=1,
            location=3,
            quantity=2,
            prices={13: "0.012"},
        )
        dialog._from_field.value = "1852"
        dialog._to_field.value = "1852"
        await dialog.load()
        await dialog._add_year(None)
        dialog._values_condition.value = "1"
        dialog._values_location.value = "3"
        dialog._values_quantity.value = "1"

        await dialog._write_values(None)

        service.add_year.assert_awaited_once_with(
            7,
            1852,
            condition_type=1,
            location=3,
            quantity=1,
            prices={13: "0.006"},
        )
