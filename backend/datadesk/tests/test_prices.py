"""The catalogue-price entry screen: the queue, the page and the write.

The screen exists because the catalogue is a book. What these tests pin is the
three things that make it usable: which series are pending (and that the ones
already done are out), that the page opens on the first one and walks to the next,
and that what is typed goes through the same `/apply` every other screen uses —
including a cleared box, which has to write `NULL` and not zero.
"""

import json
from decimal import Decimal

import pytest
from django.test import Client, override_settings

from datadesk.prices import PriceQueue, PriceTotals
from issues_api.models import Issue
from stamps_api.models import Stamp
from years_api.models import Year

PRICES_URL = "/datadesk/prices/"
SERIES_URL = "/datadesk/prices/{pk}/"
APPLY_URL = "/datadesk/apply"


@pytest.fixture
def staff_client(mounted, django_user_model) -> Client:
    """A logged-in staff client."""
    django_user_model.objects.create_user(
        username="curator", password="s3cret-pass", is_staff=True
    )
    client = Client()
    client.login(username="curator", password="s3cret-pass")
    return client


@pytest.fixture
def catalogue(db) -> dict:
    """Three series: one priced, one missing the series' own, one missing a stamp's.

    The two pending ones are out of alphabetical order on purpose, so the tests
    can tell the chronological order apart from the name order.
    """
    year = Year.objects.create(year=1987)

    priced = Issue.objects.create(
        year=year,
        date="1987-01-10",
        name="Aaa priced",
        market_value_mnh=Decimal("4.20"),
        market_value_used=Decimal("1.50"),
    )
    series_gap = Issue.objects.create(
        year=year, date="1987-05-12", name="Zzz series gap"
    )
    stamp_gap = Issue.objects.create(
        year=year,
        date="1987-06-01",
        name="Mmm stamp gap",
        market_value_mnh=Decimal("12.00"),
        market_value_used=Decimal("4.00"),
    )

    Stamp.objects.create(
        issue=priced,
        name="Priced",
        face_value="1",
        edifil_code="3000",
        market_value_mnh=Decimal("4.20"),
        market_value_used=Decimal("1.50"),
    )
    Stamp.objects.create(issue=series_gap, name="A", face_value="1", edifil_code="3001")
    Stamp.objects.create(issue=stamp_gap, name="B", face_value="1", edifil_code="3002")
    Stamp.objects.create(
        issue=stamp_gap,
        name="C",
        face_value="1",
        edifil_code="3003",
        market_value_mnh=Decimal("2.00"),
    )

    return {"priced": priced, "series_gap": series_gap, "stamp_gap": stamp_gap}


@pytest.mark.django_db
class TestTheQueue:
    """Which series still owe a price, in which order, and where one sits."""

    def test_a_series_without_its_own_prices_is_pending(self, catalogue) -> None:
        from datadesk.prices import PriceQueue

        assert set(PriceQueue().queryset().values_list("pk", flat=True)) == {
            catalogue["series_gap"].pk,
            catalogue["stamp_gap"].pk,
        }

    def test_a_stamp_with_a_price_missing_makes_the_series_pending(
        self, catalogue
    ) -> None:
        """`stamp_gap` has its own two prices; one of its stamps does not."""
        from datadesk.prices import PriceQueue

        assert catalogue["stamp_gap"].pk in PriceQueue().queryset().values_list(
            "pk", flat=True
        )

    def test_a_priced_series_is_out(self, catalogue) -> None:
        from datadesk.prices import PriceQueue

        assert catalogue["priced"].pk not in PriceQueue().queryset().values_list(
            "pk", flat=True
        )

    def test_the_order_is_the_workbench_one(self, catalogue) -> None:
        """Chronological, not alphabetical: May before June, whatever the name."""
        from datadesk.prices import PriceQueue

        assert list(PriceQueue().queryset().values_list("pk", flat=True)) == [
            catalogue["series_gap"].pk,
            catalogue["stamp_gap"].pk,
        ]

    def test_everything_includes_the_series_already_done(self, catalogue) -> None:
        from datadesk.prices import PriceQueue

        assert PriceQueue(everything=True).series_count() == 3

    def test_the_counts_are_series_and_stamps(self, catalogue) -> None:
        """Two series pending, and only the stamps with a box empty are counted."""
        from datadesk.prices import PriceQueue

        queue = PriceQueue()

        assert queue.series_count() == 2
        assert queue.stamp_count() == 3

    def test_the_first_one_is_the_oldest_pending(self, catalogue) -> None:
        from datadesk.prices import PriceQueue

        assert PriceQueue().first().pk == catalogue["series_gap"].pk

    def test_the_position_walks_the_queue(self, catalogue) -> None:
        from datadesk.prices import PriceQueue

        place = PriceQueue().position(catalogue["stamp_gap"])

        assert place["position"] == 2
        assert place["total"] == 2
        assert place["previous"] == catalogue["series_gap"].pk
        assert place["next"] is None

    def test_a_series_outside_the_queue_has_no_place(self, catalogue) -> None:
        """A finished series opened on purpose says so instead of inventing one."""
        from datadesk.prices import PriceQueue

        place = PriceQueue().position(catalogue["priced"])

        assert place["position"] == 0
        assert place["previous"] is None


@pytest.mark.django_db
class TestTheScreen:
    """The page: it opens on the first pending series and shows four boxes a stamp."""

    def test_the_gate(self, mounted) -> None:
        answer = Client().get(PRICES_URL)

        assert answer.status_code == 302
        assert "login" in answer["Location"]

    def test_it_sends_the_browser_to_the_first_pending(
        self, staff_client, catalogue
    ) -> None:
        answer = staff_client.get(PRICES_URL)

        assert answer.status_code == 302
        assert answer["Location"] == SERIES_URL.format(
            pk=catalogue["series_gap"].pk
        )

    def test_the_series_shows_its_own_two_prices(self, staff_client, catalogue) -> None:
        answer = staff_client.get(
            SERIES_URL.format(pk=catalogue["stamp_gap"].pk)
        )

        content = answer.content.decode()
        assert answer.status_code == 200
        assert 'id="series-mnh"' in content
        assert 'id="series-used"' in content

    def test_an_empty_box_shows_a_dash(self, staff_client, catalogue) -> None:
        """A price nobody has looked at is not zero."""
        answer = staff_client.get(
            SERIES_URL.format(pk=catalogue["series_gap"].pk)
        )

        assert 'placeholder="—"' in answer.content.decode()

    def test_a_row_per_stamp(self, staff_client, catalogue) -> None:
        answer = staff_client.get(
            SERIES_URL.format(pk=catalogue["stamp_gap"].pk)
        )

        content = answer.content.decode()
        assert content.count('class="dd-prices-row"') == 2
        assert "3002" in content and "3003" in content

    def test_the_total_comes_after_the_stamps(self, staff_client, catalogue) -> None:
        """The set closes the series: stamps first, the series' prices last."""
        content = staff_client.get(
            SERIES_URL.format(pk=catalogue["stamp_gap"].pk)
        ).content.decode()

        assert content.index("dd-prices-table") < content.index('id="prices-total"')

    def test_the_boxes_carry_their_state_and_their_sum(
        self, staff_client, catalogue
    ) -> None:
        answer = staff_client.get(SERIES_URL.format(pk=catalogue["priced"].pk))

        content = answer.content.decode()
        assert 'data-state="computed"' in content
        assert 'data-sum="4.20"' in content

    def test_the_queue_counter_is_on_screen(self, staff_client, catalogue) -> None:
        answer = staff_client.get(
            SERIES_URL.format(pk=catalogue["stamp_gap"].pk)
        )

        assert answer.context["queue"]["series"] == 2
        assert answer.context["queue"]["total_series"] == 3

    def test_everything_opens_a_finished_series(self, staff_client, catalogue) -> None:
        answer = staff_client.get(
            SERIES_URL.format(pk=catalogue["priced"].pk) + "?all=1"
        )

        assert answer.status_code == 200
        assert answer.context["issue"].pk == catalogue["priced"].pk

    def test_a_queue_with_nothing_left_says_so(self, staff_client, catalogue) -> None:
        Issue.objects.update(
            market_value_mnh=Decimal("1.00"), market_value_used=Decimal("1.00")
        )
        Stamp.objects.update(
            market_value_mnh=Decimal("1.00"), market_value_used=Decimal("1.00")
        )

        answer = staff_client.get(PRICES_URL)

        assert answer.status_code == 200
        assert answer.context["issue"] is None

    def test_the_dashboard_has_its_card(self, staff_client, catalogue) -> None:
        answer = staff_client.get("/datadesk/")

        assert answer.context["prices"].rows[0].missing == 2
        assert "/datadesk/prices/" in answer.content.decode()

    @override_settings(DATADESK_CATALOGUE_EDITION="Edifil 2027")
    def test_the_edition_is_shown_when_configured(
        self, staff_client, catalogue
    ) -> None:
        answer = staff_client.get(
            SERIES_URL.format(pk=catalogue["series_gap"].pk)
        )

        assert "Edifil 2027" in answer.content.decode()


@pytest.mark.django_db
class TestWhereTheSessionStarts:
    """A year or one series chooses the start; the queue is not narrowed."""

    @staticmethod
    def years(everything: bool = False) -> list[tuple[int, int]]:
        return [(year.year, year.series) for year in PriceQueue(everything).years()]

    def test_the_years_are_the_queue_s_and_their_counts(self, catalogue) -> None:
        assert self.years() == [(1987, 2)]
        assert self.years(everything=True) == [(1987, 3)]

    def test_a_year_opens_its_first_pending_series(
        self, staff_client, catalogue
    ) -> None:
        answer = staff_client.get(PRICES_URL + "?year=1987")

        assert answer.status_code == 302
        assert answer["Location"] == SERIES_URL.format(pk=catalogue["series_gap"].pk)

    def test_a_year_keeps_the_every_series_mode(self, staff_client, catalogue) -> None:
        answer = staff_client.get(PRICES_URL + "?year=1987&all=1")

        assert answer.status_code == 302
        assert answer["Location"] == (
            SERIES_URL.format(pk=catalogue["priced"].pk) + "?all=1"
        )

    def test_a_year_with_nothing_after_it_says_so(
        self, staff_client, catalogue
    ) -> None:
        answer = staff_client.get(PRICES_URL + "?year=1999")

        assert answer.status_code == 200
        assert "No series from 1999 on." in answer.content.decode()

    def test_the_selector_lists_the_years_of_the_queue(
        self, staff_client, catalogue
    ) -> None:
        answer = staff_client.get(
            SERIES_URL.format(pk=catalogue["series_gap"].pk)
        )
        content = answer.content.decode()

        assert 'name="year"' in content
        assert "1987" in content
        assert "2 series" in content

    def test_a_search_by_name_opens_the_only_match(
        self, staff_client, catalogue
    ) -> None:
        answer = staff_client.get(PRICES_URL + "?q=Mmm")

        assert answer.status_code == 302
        assert answer["Location"] == SERIES_URL.format(pk=catalogue["stamp_gap"].pk)

    def test_a_search_by_stamp_name_finds_its_series(
        self, staff_client, catalogue
    ) -> None:
        Stamp.objects.create(
            issue=catalogue["priced"],
            name="Castillo",
            face_value="1",
            market_value_mnh=Decimal("1.00"),
            market_value_used=Decimal("0.50"),
        )

        answer = staff_client.get(PRICES_URL + "?q=Castillo")

        assert answer.status_code == 302
        assert answer["Location"] == SERIES_URL.format(pk=catalogue["priced"].pk)

    def test_a_search_by_code_finds_the_series(self, staff_client, catalogue) -> None:
        answer = staff_client.get(PRICES_URL + "?q=3003")

        assert answer.status_code == 302
        assert answer["Location"] == SERIES_URL.format(pk=catalogue["stamp_gap"].pk)

    def test_a_search_by_fesofi_code_finds_the_series(
        self, staff_client, catalogue
    ) -> None:
        Stamp.objects.filter(issue=catalogue["priced"]).update(fesofi_code="F-77")

        answer = staff_client.get(PRICES_URL + "?q=F-77")

        assert answer.status_code == 302
        assert answer["Location"] == SERIES_URL.format(pk=catalogue["priced"].pk)

    def test_the_search_looks_past_the_pending_queue(
        self, staff_client, catalogue
    ) -> None:
        """A priced series is exactly the one somebody corrects."""
        answer = staff_client.get(PRICES_URL + "?q=Aaa")

        assert answer.status_code == 302
        assert answer["Location"] == SERIES_URL.format(pk=catalogue["priced"].pk)

    def test_a_search_with_several_matches_lists_them(
        self, staff_client, catalogue
    ) -> None:
        answer = staff_client.get(PRICES_URL + "?q=gap")
        content = answer.content.decode()

        assert answer.status_code == 200
        assert "Series found" in content
        assert "Zzz series gap" in content
        assert "Mmm stamp gap" in content
        assert SERIES_URL.format(pk=catalogue["stamp_gap"].pk) in content

    def test_a_search_with_no_match_says_so(self, staff_client, catalogue) -> None:
        content = staff_client.get(PRICES_URL + "?q=Nada").content.decode()

        assert "No series matches" in content

    def test_the_start_forms_keep_every_series(self, staff_client, catalogue) -> None:
        content = staff_client.get(
            SERIES_URL.format(pk=catalogue["series_gap"].pk) + "?all=1"
        ).content.decode()

        assert content.count('name="all" value="1"') == 2

    def test_the_arrows_keep_every_series(self, staff_client, catalogue) -> None:
        answer = staff_client.get(
            SERIES_URL.format(pk=catalogue["series_gap"].pk) + "?all=1"
        )

        assert answer.context["navigation"]["next_url"].endswith("?all=1")


@pytest.mark.django_db
class TestTheTotals:
    """The series prices are the sum of its stamps, offered instead of asked."""

    def test_the_sum_of_every_stamp(self, catalogue) -> None:
        """Two stamps at 2,00 and 1,25 add up to 3,25."""
        issue = catalogue["stamp_gap"]
        first, second = issue.stamps.order_by("id")
        first.market_value_mnh = Decimal("2.00")
        first.market_value_used = Decimal("1.00")
        second.market_value_mnh = Decimal("1.25")
        second.market_value_used = Decimal("0.50")

        totals = PriceTotals(
            [first, second], issue
        ).as_dict()

        assert totals["mnh"]["sum"] == "3.25"
        assert totals["used"]["sum"] == "1.50"

    def test_one_stamp_without_a_price_leaves_no_sum(self, catalogue) -> None:
        issue = catalogue["stamp_gap"]
        stamps = list(issue.stamps.order_by("id"))

        totals = PriceTotals(stamps, issue).as_dict()

        assert totals["mnh"]["sum"] is None
        assert totals["mnh"]["missing"] == 1

    def test_a_series_without_a_stored_value_follows_the_sum(self, catalogue) -> None:
        issue = catalogue["series_gap"]
        issue.stamps.update(
            market_value_mnh=Decimal("2.10"), market_value_used=Decimal("1.05")
        )

        totals = PriceTotals(list(issue.stamps.all()), issue).as_dict()

        assert totals["mnh"]["state"] == PriceTotals.COMPUTED
        assert totals["mnh"]["value"] == "2.10"

    def test_a_stored_value_equal_to_the_sum_is_computed(self, catalogue) -> None:
        issue = catalogue["priced"]

        totals = PriceTotals(list(issue.stamps.all()), issue).as_dict()

        assert totals["mnh"]["state"] == PriceTotals.COMPUTED
        assert totals["used"]["state"] == PriceTotals.COMPUTED

    def test_a_stored_value_that_differs_is_overridden(self, catalogue) -> None:
        issue = catalogue["series_gap"]
        issue.stamps.update(
            market_value_mnh=Decimal("2.10"), market_value_used=Decimal("1.05")
        )
        issue.market_value_mnh = Decimal("9.99")
        issue.market_value_used = Decimal("1.05")

        totals = PriceTotals(list(issue.stamps.all()), issue).as_dict()

        assert totals["mnh"]["state"] == PriceTotals.OVERRIDDEN
        assert totals["mnh"]["value"] == "9.99"
        assert totals["used"]["state"] == PriceTotals.COMPUTED

    def test_a_stored_value_is_kept_when_a_stamp_is_missing(self, catalogue) -> None:
        """An incomplete sum never throws away what the series already had."""
        issue = catalogue["stamp_gap"]

        totals = PriceTotals(list(issue.stamps.order_by("id")), issue).as_dict()

        assert totals["mnh"]["sum"] is None
        assert totals["mnh"]["state"] == PriceTotals.OVERRIDDEN
        assert totals["mnh"]["value"] == "12.00"


@pytest.mark.django_db
class TestSaving:
    """The screen writes through `/apply`, like every other screen in DataDesk."""

    @staticmethod
    def apply(client: Client, changes: list) -> dict:
        return client.post(
            APPLY_URL,
            data=json.dumps({"changes": changes}),
            content_type="application/json",
        ).json()

    def test_the_series_prices_are_written(self, staff_client, catalogue) -> None:
        issue = catalogue["series_gap"]

        answer = self.apply(
            staff_client,
            [
                {
                    "model": "issue",
                    "op": "update",
                    "object_id": issue.pk,
                    "patch": {
                        "market_value_mnh": "9.00",
                        "market_value_used": "3.20",
                    },
                }
            ],
        )

        issue.refresh_from_db()
        assert answer["success"] is True
        assert issue.market_value_mnh == Decimal("9.00")
        assert issue.market_value_used == Decimal("3.20")

    def test_a_stamp_price_is_written(self, staff_client, catalogue) -> None:
        stamp = Stamp.objects.get(edifil_code="3002")

        self.apply(
            staff_client,
            [
                {
                    "model": "stamp",
                    "op": "update",
                    "object_id": stamp.pk,
                    "patch": {"market_value_used": "1.10"},
                }
            ],
        )

        stamp.refresh_from_db()
        assert stamp.market_value_used == Decimal("1.10")

    def test_clearing_a_box_writes_null(self, staff_client, catalogue) -> None:
        """An empty box is a price nobody has looked at, not a zero."""
        stamp = Stamp.objects.get(edifil_code="3003")

        self.apply(
            staff_client,
            [
                {
                    "model": "stamp",
                    "op": "update",
                    "object_id": stamp.pk,
                    "patch": {"market_value_mnh": None},
                }
            ],
        )

        stamp.refresh_from_db()
        assert stamp.market_value_mnh is None

    def test_the_write_leaves_an_audit_row(self, staff_client, catalogue) -> None:
        from datadesk.models import DataDeskChange

        issue = catalogue["series_gap"]
        self.apply(
            staff_client,
            [
                {
                    "model": "issue",
                    "op": "update",
                    "object_id": issue.pk,
                    "patch": {"market_value_mnh": "9.00"},
                }
            ],
        )

        assert DataDeskChange.objects.filter(object_id=str(issue.pk)).exists()
