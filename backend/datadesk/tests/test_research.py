"""R2: the research screen — which series, what would be written, and the write.

The pipeline itself is R1 and tested there; this file is about the two decisions
that belong to DataDesk: matching the answer to a series of the database, and
turning the ticks of the panel into the change set the writer already accepts.
"""

import json
from datetime import date
from decimal import Decimal
from unittest.mock import patch

import pytest
from django.test import Client

from datadesk.research import (
    CodeRange,
    Creation,
    Proposal,
    SeriesEmissions,
    SeriesMatch,
)
from ai_api.sources.errors import SourceNotFound
from countries_api.models import Country
from issues_api.models import Issue
from stamps_api.models import Stamp
from years_api.models import Year

RESEARCH_URL = "/datadesk/research/"
BATCH_URL = "/datadesk/research/one"


class NamedResolver:
    """Maps lookup names to ids and records every call."""

    def __init__(self, ids: dict[str, int]) -> None:
        self.ids = ids
        self.calls: list[tuple[str, str]] = []

    def __call__(self, key: str, name: str) -> int:
        """Return the configured id for ``name`` and remember the lookup."""
        self.calls.append((key, name))
        return self.ids.get(name, 9)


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
def series(db) -> dict:
    """One series with a stamp that a research answer can point at."""
    year = Year.objects.create(year=2007)
    issue = Issue.objects.create(
        year=year,
        date=date(2007, 9, 10),
        name="Castillos",
        perforation="",
        total_printed=None,
    )
    stamp = Stamp.objects.create(
        issue=issue,
        name="Alcázar",
        face_value="5 PTA",
        edifil_code="4349",
        fesofi_code="7001",
    )
    return {"issue": issue, "stamp": stamp}


@pytest.fixture
def answer() -> dict:
    """A research answer with something to write and something that is already there."""
    return {
        "issue_name": "Castillos",
        "description": "Una serie de castillos.",
        "description_source": "llm",
        "issue_date": "2007-09-10",
        "artist": "n/a",
        "printer": "FNMT",
        "print_type": "Offset",
        "perforation": "13 1/4 x 13",
        "paper_type": None,
        "stamp_type": "n/a",
        "notes": None,
        "total_printed": 100000,
        "market_value_mnh": None,
        "market_value_used": None,
        "sources": [{"source": "fesofi", "status": "ok"}],
        "observations": [],
        "valuation": None,
        "partial": False,
        "gaps": [{"field": "artist", "reason": "No source supports this value."}],
        "covers": [],
        "stamps": [
            {
                "edifil_code": "4349",
                "fesofi_code": "7001",
                "motive": "Alcázar",
                "face_value": "5 PTA",
                "description": "Alcázar de Segovia",
                "description_source": "llm",
                "color": "Multicolor",
                "market_value_mnh": 2.5,
                "market_value_used": 1.25,
            }
        ],
    }


@pytest.mark.django_db
class TestTheMatch:
    """A series is matched by the Fesofi code of its stamps, then by year and name."""

    def test_by_code(self, series) -> None:
        answer = {
            "issue_name": "Otro nombre",
            "issue_date": "2007-01-01",
            "stamps": [{"fesofi_code": "7001"}],
        }

        match = SeriesMatch(answer)

        assert match.issue() == series["issue"]
        assert match.reason() == "code"

    def test_an_edifil_code_also_matches_the_series(self, series) -> None:
        answer = {
            "issue_date": "2007-09-10",
            "stamps": [{"edifil_code": "4349", "fesofi_code": "9999"}],
        }

        assert SeriesMatch(answer).issue() == series["issue"]

    def test_a_fesofi_code_that_repeats_in_another_year_does_not_match(
        self, series
    ) -> None:
        """The 1988 stamp 2975 carries Fesofi code 3000, as does a 2019 stamp."""
        other = Issue.objects.create(
            year=Year.objects.create(year=2019),
            name="JUVENIA 2019. Burgos",
            date=date(2019, 1, 1),
        )
        Stamp.objects.create(
            issue=other,
            name="Catedral",
            face_value="1",
            edifil_code="5400",
            fesofi_code="3000",
        )
        answer = {
            "issue_name": "VI Cª Creación del Titulo de Príncipe de Asturias",
            "issue_date": "1988-10-26",
            "stamps": [{"edifil_code": "2975", "fesofi_code": "3000"}],
        }

        match = SeriesMatch(answer)

        assert match.candidates() == []
        assert match.reason() == ""

    def test_a_requested_code_in_another_year_is_not_the_series(self, series) -> None:
        answer = {
            "issue_date": "2019-01-01",
            "stamps": [{"fesofi_code": "7001"}],
        }

        match = SeriesMatch(answer, allow_name=False, code="7001")

        assert match.candidates() == []

    def test_a_fesofi_code_does_not_match_another_stamps_edifil_code(self) -> None:
        """3020 is the March stamp's Fesofi code and two June series' Edifil."""
        year = Year.objects.create(year=1989)
        march = Issue.objects.create(
            year=year,
            name="Centenario de la Muerte de Mariano Fortuny",
            date=date(1989, 3, 7),
        )
        Stamp.objects.create(
            issue=march,
            name="Balonmano",
            face_value="1",
            edifil_code="2994",
            fesofi_code="3020",
        )
        for name in ("Europa CEPT - Naturaleza", "Artesanía Española Encajes"):
            other = Issue.objects.create(
                year=year, name=name, date=date(1989, 6, 20)
            )
            Stamp.objects.create(
                issue=other,
                name="Castilla",
                face_value="1",
                edifil_code="3020",
                fesofi_code="3046",
            )
        answer = {
            "issue_date": "1989-03-07",
            "stamps": [{"edifil_code": "2994", "fesofi_code": "3020"}],
        }

        match = SeriesMatch(answer, allow_name=False, code="3020")

        assert match.candidates() == [march]
        assert match.reason() == "code"

    def test_a_fesofi_code_does_not_fall_back_to_another_stamps_edifil_code(
        self,
    ) -> None:
        """3222 is the 21 April 1992 stamp's Fesofi code and Exfilna 92's Edifil."""
        year = Year.objects.create(year=1992)
        exfilna = Issue.objects.create(
            year=year, name="Exfilna 92", date=date(1992, 10, 9)
        )
        Stamp.objects.create(
            issue=exfilna,
            name="Iglesia de San Pablo",
            face_value="1",
            edifil_code="3222",
            fesofi_code="3254",
        )
        answer = {
            "issue_name": "Expo 92 Sevilla",
            "issue_date": "1992-04-21",
            "stamps": [
                {
                    "edifil_code": "3191",
                    "fesofi_code": "3222",
                    "motive": "H.B. La Era de los Descubrimientos",
                }
            ],
        }

        match = SeriesMatch(answer, allow_name=False, code="3222")

        assert match.candidates() == []
        assert match.reason() == ""

    def test_an_edifil_requested_code_still_falls_back_when_not_fesofi(
        self, series
    ) -> None:
        """A candidate code from a series with no Fesofi code is Edifil."""
        answer = {
            "issue_name": "Castillos",
            "issue_date": "2007-09-10",
            "stamps": [{"edifil_code": "4349", "fesofi_code": "9999"}],
        }

        match = SeriesMatch(answer, allow_name=False, code="4349")

        assert match.candidates() == [series["issue"]]
        assert match.reason() == "code"

    def test_by_year_and_name_when_no_code_matches(self, series, answer) -> None:
        answer["stamps"] = [{"edifil_code": "9999"}]

        match = SeriesMatch(answer)

        assert match.issue() == series["issue"]
        assert match.reason() == "name"

    def test_two_candidates_are_shown_and_not_chosen(self, series) -> None:
        other = Issue.objects.create(
            year=Year.objects.get(year=2007), name="Otro", date=date(2007, 5, 5)
        )
        Stamp.objects.create(
            issue=other, name="X", face_value="1", fesofi_code="7001"
        )

        match = SeriesMatch({"stamps": [{"fesofi_code": "7001"}]})

        assert match.issue() is None
        assert len(match.candidates()) == 2

    def test_nothing_matches_nothing(self, db) -> None:
        assert SeriesMatch({"issue_name": "Nada", "stamps": []}).candidates() == []

    def test_a_code_that_matches_nothing_does_not_fall_back_to_the_name(
        self, series, answer
    ) -> None:
        """A code no series carries is not "the series of that name" (2026-12-14)."""
        answer["stamps"] = [
            {**answer["stamps"][0], "edifil_code": "9999", "fesofi_code": "9999"}
        ]

        by_code = SeriesMatch(answer, allow_name=False)
        by_name = SeriesMatch(answer)

        assert by_code.candidates() == []
        assert by_code.reason() == ""
        assert by_name.candidates() == [series["issue"]]


@pytest.mark.django_db
class TestTheProposal:
    """What the panel offers: a box per field, ticked only when there is room."""

    def test_an_empty_field_is_offered_ticked(self, series, answer) -> None:
        facts = {fact.key: fact for fact in Proposal(answer, series["issue"]).facts()}

        assert facts["perforation"].ticked is True
        assert facts["perforation"].incoming == "13 1/4 x 13"

    def test_a_field_with_a_value_is_offered_unticked(self, series, answer) -> None:
        facts = {fact.key: fact for fact in Proposal(answer, series["issue"]).facts()}

        assert facts["name"].ticked is False
        assert facts["name"].current == "Castillos"

    def test_what_a_source_does_not_carry_has_no_box(self, series, answer) -> None:
        facts = {fact.key: fact for fact in Proposal(answer, series["issue"]).facts()}

        assert facts["artist"].incoming is None
        assert facts["paper_type"].incoming is None

    def test_the_change_set_holds_only_what_is_ticked(self, series, answer) -> None:
        proposal = Proposal(answer, series["issue"])

        changes = proposal.changes({"perforation", "total_printed"}, {series["stamp"].pk})

        issue_change = changes[0]
        assert issue_change["model"] == "issue"
        assert issue_change["patch"] == {
            "perforation": "13 1/4 x 13",
            "total_printed": 100000,
        }
        stamp_change = changes[1]
        assert stamp_change["object_id"] == series["stamp"].pk
        assert stamp_change["patch"]["market_value_mnh"] == "2.50"
        assert stamp_change["patch"]["description"] == "Alcázar de Segovia"

    def test_the_row_takes_the_name_of_the_stamp_and_its_description_below(
        self, series, answer
    ) -> None:
        """A description from the sources can be a paragraph; the name is the row's."""
        rows = Proposal(answer, series["issue"]).stamps()

        assert rows[0]["name"] == "Alcázar"
        assert rows[0]["description"] == "Alcázar de Segovia"

    def test_a_description_the_series_already_has_is_not_repeated(
        self, series, answer
    ) -> None:
        """The model copies the series' text into every stamp; it is shown once."""
        answer["stamps"][0]["description"] = answer["description"]

        rows = Proposal(answer, series["issue"]).stamps()

        assert rows[0]["description"] is None

    def test_a_stamp_outside_the_series_is_not_offered(self, series, answer) -> None:
        answer["stamps"][0]["edifil_code"] = "0000"
        answer["stamps"][0]["fesofi_code"] = "0000"

        rows = Proposal(answer, series["issue"]).stamps()

        assert rows[0]["row"] is None
        assert rows[0]["ticked"] is False

    def test_the_face_value_is_only_offered_when_it_is_empty(self, series, answer) -> None:
        """The stamp already has one: the answer does not overwrite it."""
        proposal = Proposal(answer, series["issue"])

        changes = proposal.changes(set(), {series["stamp"].pk})

        assert "face_value" not in changes[0]["patch"]

    def test_a_lookup_is_resolved_through_the_callable(self, series, answer) -> None:
        resolved = []
        proposal = Proposal(
            answer, series["issue"], lambda key, name: resolved.append((key, name)) or 9
        )

        changes = proposal.changes({"printer", "print_type", "artist"}, set())

        assert changes[0]["patch"]["printer"] == 9
        assert ("printer", "FNMT") in resolved
        assert ("artist", "n/a") not in resolved

    def test_the_date_comes_from_the_issue_date(self, series, answer) -> None:
        """The answer calls it `issue_date`; the series field is `date`."""
        facts = {fact.key: fact for fact in Proposal(answer, series["issue"]).facts()}

        assert facts["date"].incoming == "2007-09-10"

    def test_the_date_is_written_when_ticked(self, series, answer) -> None:
        series["issue"].date = None
        series["issue"].save()

        changes = Proposal(answer, series["issue"]).changes({"date"}, set())

        assert changes[0]["patch"] == {"date": "2007-09-10"}

    def test_the_country_is_offered_when_the_series_has_none(
        self, series, answer
    ) -> None:
        facts = {fact.key: fact for fact in Proposal(answer, series["issue"]).facts()}

        assert facts["country"].incoming == "España"
        assert facts["country"].ticked is True

    def test_the_stamp_type_comes_from_the_answer(self, series, answer) -> None:
        answer["stamp_type"] = "Sello"

        facts = {fact.key: fact for fact in Proposal(answer, series["issue"]).facts()}

        assert facts["stamp_type"].incoming == "Sello"
        assert facts["stamp_type"].ticked is True

    def test_a_field_with_a_value_is_overwritten_when_ticked(
        self, series, answer
    ) -> None:
        series["issue"].perforation = "13"
        series["issue"].save()

        changes = Proposal(answer, series["issue"]).changes({"perforation"}, set())

        assert changes[0]["patch"] == {"perforation": "13 1/4 x 13"}

    def test_the_name_the_sources_bring_is_offered_and_can_rename(
        self, series, answer
    ) -> None:
        """The answer calls it `issue_name`: the panel offered no name at all."""
        series["issue"].name = "Centenario de la Exposición Universal de Barcelona"
        series["issue"].save()
        answer["issue_name"] = "Día del Sello"

        proposal = Proposal(answer, series["issue"])

        facts = {fact.key: fact for fact in proposal.facts()}
        assert facts["name"].incoming == "Día del Sello"
        assert (
            facts["name"].current
            == "Centenario de la Exposición Universal de Barcelona"
        )
        assert facts["name"].ticked is False
        assert proposal.changes({"name"}, set())[0]["patch"] == {
            "name": "Día del Sello"
        }

    def test_a_missing_stamp_is_created_when_ticked(self, series, answer) -> None:
        answer["stamps"] = [
            {
                "edifil_code": "0005",
                "fesofi_code": "0005",
                "face_value": "1 pta",
                "description": "Sello verde",
                "color": "verde",
                "market_value_mnh": None,
                "market_value_used": None,
            }
        ]

        changes = Proposal(
            answer, series["issue"], lambda key, name: 9
        ).changes(set(), set(), {0})

        assert changes == [
            {
                "model": "stamp",
                "op": "create",
                "patch": {
                    "issue": series["issue"].pk,
                    "name": "Sello verde",
                    "face_value": "1 pta",
                    "edifil_code": "0005",
                    "fesofi_code": "0005",
                    "description": "Sello verde",
                    "colors": [9],
                },
            }
        ]

    def test_a_compound_colour_is_written_as_separate_colours(
        self, series, answer
    ) -> None:
        answer["stamps"][0]["color"] = "Azul cobalto y Oro"
        resolver = NamedResolver({"Azul cobalto": 3, "Oro": 4})
        proposal = Proposal(answer, series["issue"], resolver)

        assert proposal.stamps()[0]["color"] == "Azul cobalto, Oro"
        changes = proposal.changes(set(), {series["stamp"].pk})

        assert changes[0]["patch"]["colors"] == [3, 4]
        assert resolver.calls == [
            ("color", "Azul cobalto"),
            ("color", "Oro"),
        ]

    def test_a_missing_stamp_with_a_compound_colour_gets_separate_colours(
        self, series, answer
    ) -> None:
        answer["stamps"] = [
            {
                "edifil_code": "0005",
                "fesofi_code": "0005",
                "face_value": "1 pta",
                "color": "Azul cobalto y oro",
                "market_value_mnh": None,
                "market_value_used": None,
            }
        ]
        resolver = NamedResolver({"Azul cobalto": 3, "Oro": 4})

        changes = Proposal(
            answer, series["issue"], resolver
        ).changes(set(), set(), {0})

        assert changes[0]["patch"]["colors"] == [3, 4]

    def test_multicolor_stays_one_colour_in_a_proposal(
        self, series, answer
    ) -> None:
        answer["stamps"][0]["color"] = "Multicolor (tonos rojizos y azules)"
        resolver = NamedResolver({"Multicolor (tonos rojizos y azules)": 5})

        changes = Proposal(
            answer, series["issue"], resolver
        ).changes(set(), {series["stamp"].pk})

        assert changes[0]["patch"]["colors"] == [5]
        assert len(resolver.calls) == 1

    def test_a_stamp_research_finds_and_the_series_lacks_is_offered(
        self, series, answer
    ) -> None:
        """The answer is not trimmed to the codes the database carries."""
        answer["stamps"].append(
            {
                "edifil_code": "8888",
                "fesofi_code": "8888",
                "motive": "Nuevo",
                "face_value": "1 pta",
                "description": None,
            }
        )

        rows = Proposal(answer, series["issue"]).stamps()

        assert [row["name"] for row in rows] == ["Alcázar", "Nuevo"]
        assert rows[1]["row"] is None
        assert rows[1]["ticked"] is False

    def test_a_missing_stamp_takes_its_motive_as_its_name(
        self, series, answer
    ) -> None:
        answer["stamps"] = [
            {
                "edifil_code": "0005",
                "fesofi_code": "0005",
                "face_value": "1 pta",
                "motive": "Castillo de Loarre",
                "description": "Sello verde",
                "color": "verde",
                "market_value_mnh": None,
                "market_value_used": None,
            }
        ]

        proposal = Proposal(answer, series["issue"], lambda key, name: 9)

        assert proposal.stamps()[0]["name"] == "Castillo de Loarre"
        changes = proposal.changes(set(), set(), {0})
        assert changes[0]["patch"]["name"] == "Castillo de Loarre"

    def test_a_missing_stamp_without_face_value_gets_falta_valor_facial(
        self, series, answer
    ) -> None:
        answer["stamps"] = [
            {
                "edifil_code": "0005",
                "fesofi_code": "0005",
                "face_value": None,
                "motive": "Castillo de Loarre",
                "description": "Sello verde",
            }
        ]

        changes = Proposal(
            answer, series["issue"], lambda key, name: 9
        ).changes(set(), set(), {0})

        assert changes[0]["patch"]["face_value"] == "Falta valor facial"


@pytest.mark.django_db
class TestTheBatch:
    """R4: one line at a time, and only the defaults are written."""

    def test_the_defaults_are_only_empty_fields_and_existing_stamps(
        self, series, answer
    ) -> None:
        """`ticks()` is the rule the batch and the panel share."""
        proposal = Proposal(answer, series["issue"])

        facts, stamps = proposal.ticks()

        assert "perforation" in facts
        assert "name" not in facts
        assert stamps == {series["stamp"].pk}

    def test_a_stamp_name_researches_its_series(
        self, staff_client, series, answer
    ) -> None:
        """The typed text is asked first; the stamp's series only as a fallback."""
        with patch("datadesk.views.research.SeriesResearch") as research:
            research.return_value.research.side_effect = [
                SourceNotFound("not in the store"),
                answer,
            ]
            staff_client.post(
                RESEARCH_URL,
                {"action": "research", "name": "Alcázar", "date": "", "code": ""},
            )

        assert [call.args for call in research.return_value.research.call_args_list] == [
            ("Alcázar", "", ""),
            ("Castillos", "", ""),
        ]

    def test_a_series_name_is_not_rewritten(
        self, staff_client, series, answer
    ) -> None:
        with patch("datadesk.views.research.SeriesResearch") as research:
            research.return_value.research.return_value = answer
            staff_client.post(
                RESEARCH_URL,
                {"action": "research", "name": "Castillos", "date": "", "code": ""},
            )

        research.return_value.research.assert_called_once_with(
            "Castillos", "", ""
        )

    def test_a_stamp_name_in_the_batch_researches_its_series(
        self, staff_client, series, answer
    ) -> None:
        with patch("datadesk.views.research_api.SeriesResearch") as research:
            research.return_value.research.side_effect = [
                SourceNotFound("not in the store"),
                answer,
            ]
            staff_client.post(
                BATCH_URL,
                data=json.dumps({"query": "Alcázar"}),
                content_type="application/json",
            )

        assert [
            call.args for call in research.return_value.research.call_args_list
        ] == [
            ("Alcázar", "", ""),
            ("Castillos", "", ""),
        ]

    def test_an_unmatched_name_is_skipped_not_created(
        self, staff_client, answer
    ) -> None:
        answer["issue_name"] = "No existe"
        answer["stamps"] = []
        with patch("datadesk.views.research_api.SeriesResearch") as research:
            research.return_value.research.return_value = answer
            page = staff_client.post(
                BATCH_URL, data=json.dumps({"query": "no existe"}),
                content_type="application/json",
            )

        assert page.json()["status"] == "skipped"
        assert not Issue.objects.filter(name="No existe").exists()

    def test_a_skipped_series_still_reports_its_codes(
        self, staff_client, answer
    ) -> None:
        """The catalogue named the series, so a range walk can skip its codes."""
        answer["issue_name"] = "No existe"
        with patch("datadesk.views.research_api.SeriesResearch") as research:
            research.return_value.research.return_value = answer
            page = staff_client.post(
                BATCH_URL, data=json.dumps({"query": "4604"}),
                content_type="application/json",
            )

        assert page.json()["status"] == "skipped"
        assert page.json()["codes"] == ["7001"]

    def test_two_candidates_are_skipped(self, staff_client, series, answer) -> None:
        other = Issue.objects.create(
            year=Year.objects.get(year=2007), name="Otro", date=date(2007, 5, 5)
        )
        Stamp.objects.create(issue=other, name="X", face_value="1", fesofi_code="7001")
        with patch("datadesk.views.research_api.SeriesResearch") as research:
            research.return_value.research.return_value = answer
            page = staff_client.post(
                BATCH_URL, data=json.dumps({"query": "castillos"}),
                content_type="application/json",
            )

        assert page.json()["status"] == "skipped"
        assert page.json()["label"] == "Two candidates"

    def test_a_line_that_names_two_series_says_so_before_spending(self, staff_client, series, answer):
        """One line is one series: two of a name and year are named, not picked."""
        other = Issue.objects.create(
            year=Year.objects.get(year=2007), name="Castillos", date=date(2007, 5, 5)
        )
        Stamp.objects.create(
            issue=other, name="X", face_value="1", fesofi_code="7100"
        )
        with patch("datadesk.views.research_api.SeriesResearch") as research:
            page = staff_client.post(
                BATCH_URL, data=json.dumps({"query": "castillos 2007"}),
                content_type="application/json",
            )

        body = page.json()
        assert body["status"] == "skipped"
        assert body["label"] == "Two candidates"
        assert "7001" in body["reason"]
        assert "7100" in body["reason"]
        research.return_value.research.assert_not_called()

    def test_a_code_line_that_matches_no_series_is_not_updated_by_name(
        self, staff_client, series, answer
    ) -> None:
        answer["stamps"] = [
            {**answer["stamps"][0], "edifil_code": "8888", "fesofi_code": "8888"}
        ]
        with patch("datadesk.views.research_api.SeriesResearch") as research:
            research.return_value.research.return_value = answer
            research.return_value.emissions.return_value = []
            page = staff_client.post(
                BATCH_URL,
                data=json.dumps({"query": "8888"}),
                content_type="application/json",
            )

        body = page.json()
        assert body["status"] == "skipped"
        assert body["label"] == "Not in the database"

    def test_a_title_with_two_emissions_expands_into_its_codes(
        self, staff_client, series, answer
    ) -> None:
        """The store's title holds two series: the browser researches each code."""
        emissions = [
            {"date": "07-ene-75", "code": "2236", "stamps": 5},
            {"date": "17-jul-75", "code": "2277", "stamps": 5},
        ]
        with patch("datadesk.views.research_api.SeriesResearch") as research:
            research.return_value.emissions.return_value = emissions
            page = staff_client.post(
                BATCH_URL,
                data=json.dumps({"query": "uniformes militares 1975"}),
                content_type="application/json",
            )

        body = page.json()
        assert body["status"] == "expand"
        assert body["codes"] == ["2236", "2277"]
        research.return_value.research.assert_not_called()

    def test_two_dates_of_one_series_do_not_expand(
        self, staff_client, series, answer
    ) -> None:
        """Navidad 1986 went out on two days and is one series, not two."""
        Stamp.objects.create(
            issue=series["issue"],
            name="Otra",
            face_value="1",
            edifil_code="4350",
            fesofi_code="7002",
        )
        emissions = [
            {
                "date": "19 noviembre 1986",
                "code": "4349",
                "codes": ["4349"],
                "stamps": 1,
            },
            {
                "date": "16 noviembre 1986",
                "code": "4350",
                "codes": ["4350"],
                "stamps": 1,
            },
        ]
        with patch("datadesk.views.research_api.SeriesResearch") as research:
            research.return_value.emissions.return_value = emissions
            research.return_value.research.return_value = answer
            page = staff_client.post(
                BATCH_URL,
                data=json.dumps({"query": "navidad 1986"}),
                content_type="application/json",
            )

        assert page.json()["status"] != "expand"
        research.return_value.research.assert_called_once()

    def test_a_series_with_nothing_to_write_writes_nothing(
        self, staff_client, series, answer
    ) -> None:
        series["issue"].perforation = "13 1/4 x 13"
        series["issue"].total_printed = 100000
        series["issue"].note = "x"
        series["issue"].description = "y"
        series["issue"].printer = None
        series["issue"].country = Country.objects.create(name="España")
        series["issue"].save()
        answer["printer"] = "n/a"
        answer["print_type"] = "n/a"
        answer["perforation"] = "13 1/4 x 13"
        answer["total_printed"] = 100000
        answer["notes"] = "x"
        answer["description"] = "y"
        answer["stamps"] = []
        series["stamp"].market_value_mnh = Decimal("2.50")
        series["stamp"].market_value_used = Decimal("1.25")
        series["stamp"].description = "z"
        series["stamp"].save()

        with patch("datadesk.views.research_api.SeriesResearch") as research:
            research.return_value.research.return_value = answer
            page = staff_client.post(
                BATCH_URL, data=json.dumps({"query": "castillos"}),
                content_type="application/json",
            )

        assert page.json()["status"] == "skipped"
        assert page.json()["label"] == "Nothing to write"

    def test_a_series_gets_the_defaults_and_one_commit(
        self, staff_client, series, answer
    ) -> None:
        from datadesk.models import DataDeskChange

        with patch("datadesk.views.research_api.SeriesResearch") as research:
            research.return_value.research.return_value = answer
            page = staff_client.post(
                BATCH_URL, data=json.dumps({"query": "castillos"}),
                content_type="application/json",
            )

        body = page.json()
        series["issue"].refresh_from_db()
        series["stamp"].refresh_from_db()
        assert body["status"] == "updated"
        assert body["applied"] == 2
        assert series["issue"].perforation == "13 1/4 x 13"
        assert series["issue"].name == "Castillos"  # no se pisa
        assert series["stamp"].market_value_mnh == Decimal("2.50")
        assert DataDeskChange.objects.filter(object_id=str(series["issue"].pk)).exists()

    def test_a_preview_shows_the_changes_without_writing(
        self, staff_client, series, answer
    ) -> None:
        with patch("datadesk.views.research_api.SeriesResearch") as research:
            research.return_value.research.return_value = answer
            page = staff_client.post(
                BATCH_URL,
                data=json.dumps({"query": "castillos", "preview": True}),
                content_type="application/json",
            )

        body = page.json()
        series["issue"].refresh_from_db()
        series["stamp"].refresh_from_db()
        assert body["status"] == "preview"
        assert body["token"]
        assert body["series"] == "Castillos"
        facts = {fact["key"]: fact for fact in body["preview"]["facts"]}
        assert facts["perforation"]["incoming"] == "13 1/4 x 13"
        assert facts["perforation"]["current"] == ""
        assert facts["perforation"]["ticked"] is True
        assert facts["name"]["incoming"] == "Castillos"
        assert facts["name"]["current"] == "Castillos"
        assert facts["name"]["ticked"] is False
        assert body["preview"]["stamps"][0]["id"] == series["stamp"].pk
        labels = [
            field["label"]
            for field in body["preview"]["stamps"][0]["fields"]
        ]
        assert labels == ["New", "Used", "Description", "Colour"]
        assert series["issue"].perforation == ""
        assert series["stamp"].market_value_mnh is None

    def test_applying_a_preview_writes_only_the_ticked_rows(
        self, staff_client, series, answer
    ) -> None:
        with patch("datadesk.views.research_api.SeriesResearch") as research:
            research.return_value.research.return_value = answer
            preview = staff_client.post(
                BATCH_URL,
                data=json.dumps({"query": "castillos", "preview": True}),
                content_type="application/json",
            ).json()
            page = staff_client.post(
                BATCH_URL,
                data=json.dumps(
                    {
                        "token": preview["token"],
                        "facts": ["perforation"],
                        "stamps": [preview["preview"]["stamps"][0]["id"]],
                    }
                ),
                content_type="application/json",
            )

        body = page.json()
        series["issue"].refresh_from_db()
        series["stamp"].refresh_from_db()
        assert body["status"] == "updated"
        assert body["applied"] == 2
        assert series["issue"].perforation == "13 1/4 x 13"
        assert series["issue"].total_printed is None
        assert series["stamp"].market_value_mnh == Decimal("2.50")
        assert series["stamp"].description == "Alcázar de Segovia"

    def test_a_preview_offers_covers_and_proofs_unticked(
        self, staff_client, series, answer
    ) -> None:
        answer["covers"] = [
            {
                "code": "SPD4349",
                "codes": ["4349"],
                "format": "170 x 100 mm",
                "sku": "1950005",
            }
        ]
        answer["proofs"] = [
            {
                "code": "PO21",
                "number": "21",
                "title": "EXFILNA 90 Zaragoza",
                "type": "Prueba de artista",
                "date": "1990-05-25",
                "sku": "PRUEBA OFICIAL 21",
            }
        ]
        with patch("datadesk.views.research_api.SeriesResearch") as research:
            research.return_value.research.return_value = answer
            page = staff_client.post(
                BATCH_URL,
                data=json.dumps({"query": "castillos", "preview": True}),
                content_type="application/json",
            )

        body = page.json()
        assert body["status"] == "preview"
        assert body["preview"]["covers"][0]["code"] == "SPD4349"
        assert body["preview"]["covers"][0]["format"] == "170 x 100 mm"
        assert body["preview"]["proofs"][0]["code"] == "PO21"
        assert body["preview"]["proofs"][0]["type"] == "Prueba de artista"
        assert not Issue.objects.filter(
            stamps__fesofi_code="SPD4349"
        ).exists()
        assert not Issue.objects.filter(stamps__fesofi_code="PO21").exists()

    def test_applying_a_preview_creates_the_ticked_cover_and_proof(
        self, staff_client, series, answer
    ) -> None:
        answer["covers"] = [
            {
                "code": "SPD4349",
                "codes": ["4349"],
                "format": "170 x 100 mm",
                "sku": "1950005",
            }
        ]
        answer["proofs"] = [
            {
                "code": "PO21",
                "number": "21",
                "title": "EXFILNA 90 Zaragoza",
                "type": "Prueba de artista",
                "date": "1990-05-25",
                "sku": "PRUEBA OFICIAL 21",
            }
        ]
        with patch("datadesk.views.research_api.SeriesResearch") as research:
            research.return_value.research.return_value = answer
            preview = staff_client.post(
                BATCH_URL,
                data=json.dumps({"query": "castillos", "preview": True}),
                content_type="application/json",
            ).json()
            page = staff_client.post(
                BATCH_URL,
                data=json.dumps(
                    {
                        "token": preview["token"],
                        "facts": [],
                        "stamps": [],
                        "covers": ["SPD4349"],
                        "proofs": ["PO21"],
                    }
                ),
                content_type="application/json",
            )

        body = page.json()
        cover = Issue.objects.get(stamps__fesofi_code="SPD4349")
        proof = Issue.objects.get(stamps__fesofi_code="PO21")
        assert body["status"] == "updated"
        assert body["applied"] == 2
        assert cover.stamp_type.name == "Sobre primer día de circulación"
        assert proof.stamp_type.name == "Prueba de artista"

    def test_a_preview_can_overwrite_an_existing_series_field(
        self, staff_client, series, answer
    ) -> None:
        answer["issue_name"] = "Castillos Nuevos"
        with patch("datadesk.views.research_api.SeriesResearch") as research:
            research.return_value.research.return_value = answer
            preview = staff_client.post(
                BATCH_URL,
                data=json.dumps({"query": "castillos", "preview": True}),
                content_type="application/json",
            ).json()
            facts = {fact["key"]: fact for fact in preview["preview"]["facts"]}
            assert facts["name"]["incoming"] == "Castillos Nuevos"
            assert facts["name"]["ticked"] is False
            page = staff_client.post(
                BATCH_URL,
                data=json.dumps(
                    {
                        "token": preview["token"],
                        "facts": ["name"],
                        "stamps": [],
                    }
                ),
                content_type="application/json",
            )

        series["issue"].refresh_from_db()
        assert page.json()["status"] == "updated"
        assert series["issue"].name == "Castillos Nuevos"

    def test_the_gate(self, mounted) -> None:
        answer = Client().post(
            BATCH_URL, data=json.dumps({"query": "x"}),
            content_type="application/json",
        )

        assert answer.status_code == 302

    def test_an_empty_query_is_refused(self, staff_client) -> None:
        answer = staff_client.post(
            BATCH_URL, data=json.dumps({"query": ""}), content_type="application/json"
        )

        assert answer.status_code == 400


@pytest.mark.django_db
class TestTheRange:
    """R6: a range of codes, walked only where no series has covered the code."""

    def test_the_codes_keep_the_width_of_the_first_end(self) -> None:
        assert CodeRange("0001", "0003").values() == ["0001", "0002", "0003"]

    def test_a_range_of_one_code_is_one_code(self) -> None:
        assert CodeRange("4604", "4604").values() == ["4604"]

    def test_the_cap_refuses_a_typo(self) -> None:
        """`1` to `99999999` would spend an hour of model calls."""
        assert CodeRange("1", "99999999").error()

    def test_mixed_widths_are_refused_instead_of_renumbered(self) -> None:
        assert CodeRange("0001", "1200").error()

    def test_a_range_that_ends_before_it_starts_is_refused(self) -> None:
        assert CodeRange("4610", "4604").error()

    def test_what_is_not_a_number_is_not_a_range(self) -> None:
        assert CodeRange("navidad", "4604").error()

    def test_a_good_range_has_no_error(self) -> None:
        assert CodeRange("4604", "4610").error() is None

    def test_the_response_carries_the_codes_of_the_series(
        self, staff_client, series, answer
    ) -> None:
        """That is what lets the walk skip the codes a series already covered."""
        with patch("datadesk.views.research_api.SeriesResearch") as research:
            research.return_value.research.return_value = answer
            page = staff_client.post(
                BATCH_URL, data=json.dumps({"query": "castillos"}),
                content_type="application/json",
            )

        assert page.json()["codes"] == ["7001"]

    def test_the_screen_builds_the_list_to_walk(self, staff_client) -> None:
        page = staff_client.post(
            RESEARCH_URL, {"action": "range", "from": "4604", "to": "4606"}
        )

        assert page.context["range_codes"] == ["4604", "4605", "4606"]

    def test_a_refused_range_says_why_and_builds_nothing(self, staff_client) -> None:
        page = staff_client.post(
            RESEARCH_URL, {"action": "range", "from": "1", "to": "99999999"}
        )

        assert page.context["range_error"]
        assert "range_codes" not in page.context


@pytest.mark.django_db
class TestTheCreation:
    """R3: when nothing matches, the answer can become a series."""

    def test_every_value_is_offered_and_ticked(self, answer) -> None:
        facts = {fact.key: fact for fact in Creation(answer).facts()}

        assert facts["name"].incoming == "Castillos"
        assert facts["name"].ticked is True
        assert facts["printer"].ticked is True
        assert facts["printer"].current == ""
        assert "artist" not in facts

    def test_the_payload_holds_the_series_and_its_stamps(self, answer) -> None:
        creation = Creation(answer, lambda key, name: 9)

        payload = creation.payload(
            {"name", "printer"}, {0}
        )

        assert payload["issue"]["name"] == "Castillos"
        assert payload["issue"]["year"] == 2007
        assert payload["issue"]["printer"] == 9
        assert len(payload["stamps"]) == 1
        stamp = payload["stamps"][0]
        assert stamp["name"] == "Alcázar"
        assert stamp["edifil_code"] == "4349"
        assert stamp["market_value_mnh"] == "2.50"

    def test_a_compound_colour_is_written_as_separate_colours(self, answer) -> None:
        answer["stamps"][0]["color"] = "Azul cobalto y Oro"
        resolver = NamedResolver({"Azul cobalto": 3, "Oro": 4})
        creation = Creation(answer, resolver)

        assert creation.stamps()[0]["color"] == "Azul cobalto, Oro"
        payload = creation.payload({"name"}, {0})

        assert payload["stamps"][0]["colors"] == [3, 4]
        assert resolver.calls == [
            ("color", "Azul cobalto"),
            ("color", "Oro"),
        ]

    def test_a_typed_compound_colour_override_is_separate_colours(
        self, answer
    ) -> None:
        resolver = NamedResolver({"Rojo": 1, "Azul": 2})
        creation = Creation(
            answer, resolver, stamp_overrides={0: {"color": "Rojo y Azul"}}
        )

        payload = creation.payload({"name"}, {0})

        assert payload["stamps"][0]["colors"] == [1, 2]

    def test_a_stamp_without_motive_takes_the_series_name(self, answer) -> None:
        answer["stamps"][0].pop("motive")

        payload = Creation(answer, lambda key, name: 9).payload({"name"}, {0})

        assert payload["stamps"][0]["name"] == "Castillos"

    def test_a_stamp_without_face_value_gets_falta_valor_facial(
        self, answer
    ) -> None:
        answer["stamps"][0]["face_value"] = ""

        payload = Creation(answer, lambda key, name: 9).payload({"name"}, {0})

        assert payload["stamps"][0]["face_value"] == "Falta valor facial"

    def test_the_date_the_country_and_the_type_reach_a_new_series(
        self, answer
    ) -> None:
        answer["stamp_type"] = "Sello"
        creation = Creation(answer, lambda key, name: 9)

        payload = creation.payload(
            {"name", "date", "country", "stamp_type"}, set()
        )

        assert payload["issue"]["date"] == "2007-09-10"
        assert payload["issue"]["country"] == 9
        assert payload["issue"]["stamp_type"] == 9

    def test_unticked_rows_are_left_out(self, answer) -> None:
        payload = Creation(answer).payload({"name"}, set())

        assert set(payload["issue"]) == {"year", "name"}
        assert payload["stamps"] == []

    def test_a_series_needs_a_name_and_a_year(self, answer) -> None:
        answer["issue_date"] = None

        assert Creation(answer).missing()

    def test_two_emissions_of_one_year_are_not_duplicates(self, series, answer) -> None:
        """Same name and year, different day: two emissions, two series."""
        answer["issue_date"] = "2007-09-11"

        assert Creation(answer).duplicate() is None

    def test_an_existing_name_and_year_is_a_duplicate(self, series, answer) -> None:
        assert Creation(answer).duplicate() == series["issue"]

    def test_the_typed_values_replace_the_answer_before_creating(self, answer) -> None:
        resolved = []
        creation = Creation.from_post(
            answer,
            {
                "fact_name": "Serie editada",
                "fact_date": "1999-05-05",
                "fact_country": "Francia",
                "fact_printer": "Iberia",
                "stamp_0_name": "Otro motivo",
                "stamp_0_face_value": "2 PTA",
                "stamp_0_description": "Descripción editada",
                "stamp_0_color": "Rojo",
                "stamp_0_mnh": "3,50",
                "stamp_0_used": "1",
            },
            lambda key, name: resolved.append((key, name)) or 9,
        )

        payload = creation.payload(
            {"name", "date", "country", "printer"}, {0}
        )

        assert creation.name == "Serie editada"
        assert creation.year == 1999
        assert payload["issue"]["name"] == "Serie editada"
        assert payload["issue"]["date"] == "1999-05-05"
        assert payload["issue"]["year"] == 1999
        assert ("country", "Francia") in resolved
        assert ("printer", "Iberia") in resolved
        stamp = payload["stamps"][0]
        assert stamp["name"] == "Otro motivo"
        assert stamp["face_value"] == "2 PTA"
        assert stamp["description"] == "Descripción editada"
        assert stamp["market_value_mnh"] == "3.50"
        assert stamp["market_value_used"] == "1.00"
        assert ("color", "Rojo") in resolved

    def test_an_edited_name_and_date_are_what_the_duplicate_check_sees(
        self, series, answer
    ) -> None:
        creation = Creation(
            answer,
            overrides={"name": "Castillos", "date": "2007-09-10"},
        )

        assert creation.duplicate() == series["issue"]

    def test_an_invalid_typed_date_is_reported(self, answer) -> None:
        creation = Creation(answer, overrides={"date": "no es una fecha"})

        assert creation.errors()

    def test_a_non_numeric_price_is_reported_and_blank_clears_it(
        self, answer
    ) -> None:
        bad = Creation(
            answer, stamp_overrides={0: {"mnh": "mucho"}}
        )
        assert bad.errors()

        good = Creation(
            answer,
            stamp_overrides={0: {"mnh": "", "used": "2,5"}},
            resolve=lambda key, name: 9,
        )
        payload = good.payload(set(), {0})

        assert good.errors() == []
        assert payload["stamps"][0]["market_value_used"] == "2.50"
        assert "market_value_mnh" not in payload["stamps"][0]


@pytest.mark.django_db
class TestTheScreen:
    """The page: the question, the proposal and the write."""

    def test_the_gate(self, mounted) -> None:
        assert Client().get(RESEARCH_URL).status_code == 302

    def test_it_opens_on_the_question(self, staff_client) -> None:
        answer = staff_client.get(RESEARCH_URL)

        assert answer.status_code == 200
        assert answer.context["stage"] == "ask"

    def test_the_panel_leads_with_the_name_research_found(
        self, staff_client, series, answer
    ) -> None:
        """The catalogue may have the series misnamed: research comes first."""
        series["issue"].name = "Centenario de la Muerte de Mariano Fortuny"
        series["issue"].save()
        answer["issue_name"] = "Juegos Olímpicos Barcelona"
        answer["issue_date"] = "2007-09-11"
        with patch("datadesk.views.research.SeriesResearch") as research:
            research.return_value.research.return_value = answer
            page = staff_client.post(
                RESEARCH_URL, {"name": "juegos olimpicos", "date": "2007"}
            )

        content = page.content.decode()
        assert page.context["proposal"].name == "Juegos Olímpicos Barcelona"
        assert "<h2 class=\"dd-research-series\">Juegos Olímpicos Barcelona" in content
        assert "In the catalogue now" in content
        assert "Centenario de la Muerte de Mariano Fortuny" in content
        assert "11 Sep 2007" in content

    def test_the_research_renders_the_proposal(self, staff_client, series, answer) -> None:
        with patch(
            "datadesk.views.research.SeriesResearch"
        ) as research:
            research.return_value.research.return_value = answer
            page = staff_client.post(RESEARCH_URL, {"name": "castillos", "date": "2007"})

        assert page.context["stage"] == "proposal"
        assert page.context["issue"] == series["issue"]
        assert page.context["reason"] == "code"

    def test_a_code_researches_without_a_name(self, staff_client, series, answer) -> None:
        """R5: the code box is a second way in, and the name can stay empty."""
        with patch("datadesk.views.research.SeriesResearch") as research:
            research.return_value.research.return_value = answer
            page = staff_client.post(RESEARCH_URL, {"code": "7001"})

        research.return_value.research.assert_called_once_with("", "", "7001")
        assert page.context["stage"] == "proposal"
        assert page.context["issue"] == series["issue"]

    def test_the_research_button_says_it_is_working(self, staff_client) -> None:
        content = staff_client.get(RESEARCH_URL).content.decode()

        assert 'data-busy="Researching…"' in content

    def test_a_numeric_batch_line_is_a_code(self, staff_client, series, answer) -> None:
        with patch("datadesk.views.research_api.SeriesResearch") as research:
            research.return_value.research.return_value = answer
            page = staff_client.post(
                BATCH_URL, data=json.dumps({"query": "7001"}),
                content_type="application/json",
            )

        research.return_value.research.assert_called_once_with("", "", "7001")
        assert page.json()["status"] == "updated"
        # The stamps we already hold are what a range walk trusts: the model copies
        # codes and can leave one out.
        assert "7001" in page.json()["codes"]

    def test_a_name_batch_line_is_a_name(self, staff_client, series, answer) -> None:
        with patch("datadesk.views.research_api.SeriesResearch") as research:
            research.return_value.research.return_value = answer
            staff_client.post(
                BATCH_URL, data=json.dumps({"query": "castillos 2007"}),
                content_type="application/json",
            )

        research.return_value.research.assert_called_once_with("castillos 2007", "", "")

    def test_a_name_with_no_match_says_so(self, staff_client, answer) -> None:
        answer["issue_name"] = "No existe"
        answer["stamps"] = []
        with patch("datadesk.views.research.SeriesResearch") as research:
            research.return_value.research.return_value = answer
            page = staff_client.post(RESEARCH_URL, {"name": "zzzz"})

        assert page.context["stage"] == "proposal"
        assert not page.context["candidates"]

    def test_the_ticks_are_written_and_audited(self, staff_client, series, answer) -> None:
        from datadesk.models import DataDeskChange

        with patch("datadesk.views.research.SeriesResearch") as research:
            research.return_value.research.return_value = answer
            staff_client.post(RESEARCH_URL, {"name": "castillos", "date": "2007"})

        page = staff_client.post(
            RESEARCH_URL,
            {
                "action": "apply",
                "issue": series["issue"].pk,
                "fact": ["perforation"],
                "stamp": [series["stamp"].pk],
            },
        )

        series["issue"].refresh_from_db()
        series["stamp"].refresh_from_db()
        assert page.context["stage"] == "result"
        assert series["issue"].perforation == "13 1/4 x 13"
        assert series["stamp"].market_value_mnh == Decimal("2.50")
        assert DataDeskChange.objects.filter(object_id=str(series["issue"].pk)).exists()

    def test_a_code_with_no_series_offers_creation_not_the_name_match(
        self, staff_client, series, answer
    ) -> None:
        answer["stamps"] = [
            {**answer["stamps"][0], "edifil_code": "8888", "fesofi_code": "8888"}
        ]
        with patch("datadesk.views.research.SeriesResearch") as research:
            research.return_value.research.return_value = answer
            research.return_value.emissions.return_value = []
            page = staff_client.post(
                RESEARCH_URL, {"code": "8888", "date": "2007"}
            )

        assert page.context["stage"] == "proposal"
        assert page.context["candidates"] == []
        assert page.context.get("creation") is not None

    def test_a_missing_stamp_is_offered_and_created(
        self, staff_client, series, answer
    ) -> None:
        """The panel offers the stamps the series lacks; ticking one creates it."""
        answer["stamps"] = [
            {
                "edifil_code": "0005",
                "fesofi_code": "0005",
                "face_value": "1 pta",
                "description": "Sello verde",
                "description_source": "llm",
                "color": "verde",
                "market_value_mnh": None,
                "market_value_used": None,
            }
        ]
        with patch("datadesk.views.research.SeriesResearch") as research:
            research.return_value.research.return_value = answer
            page = staff_client.post(
                RESEARCH_URL, {"name": "castillos", "date": "2007"}
            )

        assert 'name="new_stamp"' in page.content.decode()

        result = staff_client.post(
            RESEARCH_URL,
            {
                "action": "apply",
                "issue": series["issue"].pk,
                "new_stamp": ["0"],
            },
        )

        created = series["issue"].stamps.get(fesofi_code="0005")
        assert result.context["stage"] == "result"
        assert created.name == "Sello verde"
        assert created.face_value == "1 pta"

    def test_a_model_that_returns_nothing_says_so(self, staff_client) -> None:
        """An unusable answer is said, not hidden behind "try again"."""
        with patch("datadesk.views.research.SeriesResearch") as research:
            research.return_value.research.side_effect = ValueError(
                "Empty response from AI service"
            )
            page = staff_client.post(
                RESEARCH_URL, {"name": "uniformes militares", "date": "1975"}
            )

        assert page.context["stage"] == "ask"
        assert "Empty response" in page.context["error"]

    def test_a_title_with_two_emissions_is_said_with_code_buttons(
        self, staff_client, series, answer
    ) -> None:
        emissions = [
            {"date": "07-ene-75", "code": "2236", "stamps": 5},
            {"date": "17-jul-75", "code": "2277", "stamps": 5},
        ]
        with patch("datadesk.views.research.SeriesResearch") as research:
            research.return_value.research.return_value = answer
            research.return_value.emissions.return_value = emissions
            page = staff_client.post(
                RESEARCH_URL, {"name": "castillos", "date": "2007"}
            )

        content = page.content.decode()
        assert page.context["emissions"] == emissions
        assert page.context["emissions_only"] is True
        assert 'value="2236"' in content
        assert 'value="2277"' in content
        research.return_value.research.assert_not_called()

    def test_two_candidates_offer_their_code_and_a_research_button(
        self, staff_client, series, answer
    ) -> None:
        other = Issue.objects.create(
            year=Year.objects.get(year=2007), name="Castillos", date=date(2007, 5, 5)
        )
        Stamp.objects.create(
            issue=other, name="X", face_value="1", fesofi_code="7100"
        )
        with patch("datadesk.views.research.SeriesResearch") as research:
            research.return_value.research.return_value = {
                **answer,
                "stamps": [*answer["stamps"], {"fesofi_code": "7100"}],
            }
            page = staff_client.post(
                RESEARCH_URL, {"name": "castillos", "date": "2007"}
            )

        content = page.content.decode()
        assert len(page.context["candidate_rows"]) == 2
        assert 'value="7001"' in content
        assert 'value="7100"' in content
        assert "Research this one" in content
        assert 'name="code"' in content

    def test_a_research_with_no_match_offers_creation(        self, staff_client, series, answer
    ) -> None:
        answer["issue_name"] = "Serie Nueva"
        answer["issue_date"] = "1999-05-05"
        answer["stamps"][0]["edifil_code"] = "8888"
        answer["stamps"][0]["fesofi_code"] = "8888"
        with patch("datadesk.views.research.SeriesResearch") as research:
            research.return_value.research.return_value = answer
            page = staff_client.post(RESEARCH_URL, {"name": "serie nueva"})

        assert page.context["stage"] == "proposal"
        assert page.context["creation"] is not None
        assert not page.context["candidates"]

    def test_creating_writes_the_series_and_its_stamps(
        self, staff_client, series, answer
    ) -> None:
        """R3: the series and its stamps, in one transaction, audited."""
        from datadesk.models import DataDeskChange

        answer["issue_name"] = "Serie Nueva"
        answer["issue_date"] = "1999-05-05"
        with patch("datadesk.views.research.SeriesResearch") as research:
            research.return_value.research.return_value = answer
            staff_client.post(RESEARCH_URL, {"name": "serie nueva"})

        page = staff_client.post(
            RESEARCH_URL,
            {"action": "create", "fact": ["name"], "stamp": ["0"]},
        )

        created = Issue.objects.get(name="Serie Nueva")
        assert page.context["stage"] == "result"
        assert page.context["created"] is True
        assert created.stamps.count() == 1
        assert created.stamps.first().name == "Alcázar"
        assert created.stamps.first().edifil_code == "4349"
        assert DataDeskChange.objects.filter(object_id=str(created.pk)).exists()

    def test_creation_values_are_editable_before_creating(
        self, staff_client, series, answer
    ) -> None:
        answer["issue_name"] = "Serie Nueva"
        answer["issue_date"] = "1999-05-05"
        with patch("datadesk.views.research.SeriesResearch") as research:
            research.return_value.research.return_value = answer
            page = staff_client.post(RESEARCH_URL, {"name": "serie nueva"})

        content = page.content.decode()
        assert 'name="fact_name"' in content
        assert 'name="fact_date"' in content
        assert 'name="stamp_0_name"' in content
        assert 'name="stamp_0_face_value"' in content

        page = staff_client.post(
            RESEARCH_URL,
            {
                "action": "create",
                "fact": ["name", "date", "printer"],
                "stamp": ["0"],
                "fact_name": "Serie Cambiada",
                "fact_date": "2000-01-02",
                "fact_country": "España",
                "fact_stamp_type": "Sello",
                "fact_printer": "Iberia",
                "fact_print_type": "Offset",
                "fact_perforation": "13 1/4 x 13",
                "fact_total_printed": "100000",
                "stamp_0_name": "Motivo editado",
                "stamp_0_face_value": "2 PTA",
                "stamp_0_description": "Descripción editada",
                "stamp_0_color": "Rojo",
                "stamp_0_mnh": "3,50",
                "stamp_0_used": "1",
            },
        )

        created = Issue.objects.get(name="Serie Cambiada")
        stamp = created.stamps.first()
        assert page.context["stage"] == "result"
        assert created.year.year == 2000
        assert created.printer.name == "Iberia"
        assert stamp.name == "Motivo editado"
        assert stamp.face_value == "2 PTA"
        assert stamp.description == "Descripción editada"
        assert stamp.colors.first().name == "Rojo"
        assert stamp.market_value_mnh == Decimal("3.50")
        assert stamp.market_value_used == Decimal("1.00")

    def test_an_invalid_typed_date_is_shown_with_what_was_typed(
        self, staff_client, series, answer
    ) -> None:
        answer["issue_name"] = "Serie Nueva"
        answer["issue_date"] = "1999-05-05"
        with patch("datadesk.views.research.SeriesResearch") as research:
            research.return_value.research.return_value = answer
            staff_client.post(RESEARCH_URL, {"name": "serie nueva"})

        page = staff_client.post(
            RESEARCH_URL,
            {
                "action": "create",
                "fact": ["name", "date"],
                "stamp": ["0"],
                "fact_name": "Serie Mala",
                "fact_date": "no es una fecha",
            },
        )

        assert page.context["stage"] == "proposal"
        assert page.context["error"]
        assert 'value="Serie Mala"' in page.content.decode()
        assert not Issue.objects.filter(name="Serie Mala").exists()

    def test_a_duplicate_is_refused_and_named(self, staff_client, series, answer) -> None:
        """A series with that name and year appeared: refuse, with a link to it."""
        answer["issue_name"] = "Serie Nueva"
        answer["issue_date"] = "1999-05-05"
        with patch("datadesk.views.research.SeriesResearch") as research:
            research.return_value.research.return_value = answer
            staff_client.post(RESEARCH_URL, {"name": "serie nueva"})

        # The database gained that series between the proposal and the write.
        duplicate = Issue.objects.create(
            year=Year.objects.create(year=1999), name="Serie Nueva", date="1999-05-05"
        )

        page = staff_client.post(
            RESEARCH_URL, {"action": "create", "fact": ["name"], "stamp": ["0"]}
        )

        assert page.context["stage"] == "proposal"
        assert page.context["duplicate"] == duplicate
        assert Issue.objects.filter(name="Serie Nueva").count() == 1

    def test_nothing_ticked_writes_nothing(self, staff_client, series, answer) -> None:
        with patch("datadesk.views.research.SeriesResearch") as research:
            research.return_value.research.return_value = answer
            staff_client.post(RESEARCH_URL, {"name": "castillos", "date": "2007"})

        page = staff_client.post(
            RESEARCH_URL, {"action": "apply", "issue": series["issue"].pk}
        )

        series["issue"].refresh_from_db()
        assert page.context["stage"] == "proposal"
        assert series["issue"].perforation == ""

    def test_an_apply_without_the_proposal_asks_again(self, staff_client, series) -> None:
        page = staff_client.post(
            RESEARCH_URL, {"action": "apply", "issue": series["issue"].pk}
        )

        assert page.context["stage"] == "ask"
        assert page.context["error"]

    def test_the_answer_survives_in_the_session(self, staff_client, series, answer) -> None:
        with patch("datadesk.views.research.SeriesResearch") as research:
            research.return_value.research.return_value = answer
            staff_client.post(RESEARCH_URL, {"name": "castillos", "date": "2007"})

        stored = staff_client.session["datadesk.research"]

        assert json.loads(stored)["issue_name"] == "Castillos"


@pytest.fixture
def cover_answer(answer) -> dict:
    """The same answer, with a first-day cover the store lists for its code."""
    answer["covers"] = [
        {
            "code": "SPD4349",
            "codes": ["4349"],
            "format": "170 x 100 mm",
            "sku": "1950005",
        }
    ]
    return answer


@pytest.mark.django_db
class TestTheCovers:
    """A first-day cover is offered as a series of its own, never as a stamp."""

    def test_an_existing_series_offers_it_unticked(self, series, cover_answer) -> None:
        rows = Proposal(cover_answer, series["issue"]).covers()

        assert rows == [
            {
                "code": "SPD4349",
                "codes": ["4349"],
                "format": "170 x 100 mm",
                "series_name": "Castillos",
                "stamp_name": "Alcázar",
                "exists": False,
                "ticked": False,
            }
        ]

    def test_a_creation_names_the_series_and_the_cover_stamp(
        self, cover_answer
    ) -> None:
        payload = Creation(
            cover_answer, lambda key, name: 9
        ).cover_offers().payload("SPD4349")

        assert payload["issue"]["name"] == "Castillos"
        assert payload["issue"]["date"] == "2007-09-10"
        assert payload["stamps"][0]["name"] == "Alcázar"

    def test_a_creation_leaves_it_unticked(self, cover_answer) -> None:
        rows = Creation(cover_answer, lambda key, name: 9).covers()

        assert rows[0]["ticked"] is False

    def test_a_cover_the_catalogue_has_is_not_offered_again(
        self, series, cover_answer
    ) -> None:
        Stamp.objects.create(
            issue=series["issue"],
            name="Sobre",
            face_value="1",
            fesofi_code="SPD4349",
        )

        proposal = Proposal(cover_answer, series["issue"], lambda key, name: 9)

        assert proposal.covers()[0]["exists"] is True
        assert proposal.covers()[0]["ticked"] is False
        assert proposal.cover_offers().payload("SPD4349") is None

    def test_its_payload_is_its_own_series_and_one_stamp(
        self, series, cover_answer
    ) -> None:
        covers = Proposal(
            cover_answer, series["issue"], lambda key, name: 9
        ).cover_offers()

        payload = covers.payload("SPD4349")

        assert payload["issue"] == {
            "year": 2007,
            "name": "Castillos",
            "date": date(2007, 9, 10),
            "stamp_type": 9,
            "country": 9,
        }
        assert payload["stamps"] == [
            {
                "name": "Alcázar",
                "fesofi_code": "SPD4349",
                "face_value": "Sin valor facial",
            }
        ]

    def test_a_code_the_answer_does_not_offer_is_not_created(
        self, series, cover_answer
    ) -> None:
        covers = Proposal(cover_answer, series["issue"]).cover_offers()

        assert covers.payload("SPD9999") is None

    def test_the_cover_takes_the_name_date_and_motive_the_answer_brought(
        self, series, cover_answer
    ) -> None:
        cover_answer["issue_name"] = "Día del Sello"
        cover_answer["issue_date"] = "2007-09-11"
        cover_answer["stamps"][0]["motive"] = "Otro motivo"

        payload = Proposal(
            cover_answer, series["issue"], lambda key, name: 9
        ).cover_offers().payload("SPD4349")

        assert payload["issue"]["name"] == "Día del Sello"
        assert payload["issue"]["date"] == date(2007, 9, 11)
        assert payload["stamps"][0]["name"] == "Otro motivo"

    def test_all_ticked_covers_become_one_series_with_one_stamp_each(
        self, cover_answer
    ) -> None:
        cover_answer["covers"].append(
            {
                "code": "SPD4350",
                "codes": ["4350"],
                "format": "180 x 100 mm",
                "sku": "1950006",
            }
        )

        payload = Creation(
            cover_answer, lambda key, name: 9
        ).cover_offers().payload(["SPD4349", "SPD4350"])

        assert payload["issue"]["name"] == "Castillos"
        assert payload["issue"]["date"] == "2007-09-10"
        assert [stamp["fesofi_code"] for stamp in payload["stamps"]] == [
            "SPD4349",
            "SPD4350",
        ]
        assert [stamp["name"] for stamp in payload["stamps"]] == [
            "Alcázar",
            "Castillos",
        ]
        assert all(
            stamp["face_value"] == "Sin valor facial"
            for stamp in payload["stamps"]
        )

    def test_an_existing_or_unknown_cover_is_left_out_of_the_series(
        self, series, cover_answer
    ) -> None:
        Stamp.objects.create(
            issue=series["issue"],
            name="Sobre",
            face_value="1",
            fesofi_code="SPD4349",
        )
        covers = Proposal(
            cover_answer, series["issue"], lambda key, name: 9
        ).cover_offers()

        assert covers.payload(["SPD4349", "SPD9999"]) is None


@pytest.fixture
def proof_answer(answer) -> dict:
    """The same answer, with an official proof the shop lists for the series."""
    answer["proofs"] = [
        {
            "code": "PO21",
            "number": "21",
            "title": "EXFILNA 90 Zaragoza",
            "type": "Prueba de artista",
            "date": "1990-05-25",
            "sku": "PRUEBA OFICIAL 21",
        }
    ]
    return answer


@pytest.mark.django_db
class TestTheProofs:
    """An official proof is offered as a series of its own, like a cover."""

    def test_an_existing_series_offers_it_unticked(self, series, proof_answer) -> None:
        rows = Proposal(proof_answer, series["issue"]).proofs()

        assert rows == [
            {
                "code": "PO21",
                "series_name": "Castillos",
                "exists": False,
                "ticked": False,
                "number": "21",
                "title": "EXFILNA 90 Zaragoza",
                "type": "Prueba de artista",
                "date": "1990-05-25",
                "sku": "PRUEBA OFICIAL 21",
                "stamp_name": "EXFILNA 90 Zaragoza",
                "description": "",
                "print_type": "",
                "printer": "",
                "total_printed": None,
                "perforation": "",
                "format": "",
            }
        ]

    def test_a_creation_leaves_it_unticked(self, proof_answer) -> None:
        rows = Creation(proof_answer, lambda key, name: 9).proofs()

        assert rows[0]["ticked"] is False

    def test_a_proof_the_catalogue_has_is_not_offered_again(
        self, series, proof_answer
    ) -> None:
        Stamp.objects.create(
            issue=series["issue"],
            name="Prueba",
            face_value="1",
            fesofi_code="PO21",
        )

        proposal = Proposal(proof_answer, series["issue"], lambda key, name: 9)

        assert proposal.proofs()[0]["exists"] is True
        assert proposal.proofs()[0]["ticked"] is False
        assert proposal.proof_offers().payload("PO21") is None

    def test_its_payload_is_its_own_series_with_the_proof_type(
        self, series, proof_answer
    ) -> None:
        proof_answer["issue_name"] = "Exfilna 90"
        proof_answer["issue_date"] = "1990-05-25"
        calls = []

        def resolve(key: str, name: str) -> int:
            calls.append((key, name))
            return 9

        proofs = Proposal(proof_answer, series["issue"], resolve).proof_offers()

        payload = proofs.payload("PO21")

        assert payload["issue"] == {
            "year": 1990,
            "name": "Exfilna 90",
            "date": date(1990, 5, 25),
            "description": "Una serie de castillos.",
            "stamp_type": 9,
            "country": 9,
        }
        assert payload["stamps"] == [
            {
                "name": "EXFILNA 90 Zaragoza",
                "fesofi_code": "PO21",
                "face_value": "Sin valor facial",
            }
        ]
        assert ("stamp_type", "Prueba de artista") in calls

    def test_its_payload_writes_the_description_and_technical_data(
        self, series, proof_answer
    ) -> None:
        series["issue"].description = "La serie de los castillos."
        series["issue"].save()
        proof_answer["proofs"][0].update(
            {
                "description": "El monasterio se alza en un profundo valle.",
                "print_type": "Calcografía y Offset",
                "printer": "Fábrica Nacional de Moneda y Timbre",
                "total_printed": 55000,
                "perforation": "Sin dentar",
                "format": "106 x 78 mm (horizontal)",
            }
        )
        calls = []

        def resolve(key: str, name: str) -> int:
            calls.append((key, name))
            return 9

        proofs = Proposal(proof_answer, series["issue"], resolve).proof_offers()

        payload = proofs.payload("PO21")

        assert payload["issue"] == {
            "year": 2007,
            "name": "Castillos",
            "date": date(2007, 9, 10),
            "description": "La serie de los castillos.",
            "print_type": 9,
            "printer": 9,
            "total_printed": 55000,
            "perforation": "Sin dentar",
            "note": "Formato: 106 x 78 mm (horizontal)",
            "stamp_type": 9,
            "country": 9,
        }
        assert payload["stamps"] == [
            {
                "name": "EXFILNA 90 Zaragoza",
                "fesofi_code": "PO21",
                "face_value": "Sin valor facial",
                "description": "El monasterio se alza en un profundo valle.",
            }
        ]
        assert ("print_type", "Calcografía y Offset") in calls
        assert ("printer", "Fábrica Nacional de Moneda y Timbre") in calls

    def test_two_ticked_proofs_become_one_series_with_one_stamp_each(
        self, proof_answer
    ) -> None:
        proof_answer["proofs"].append(
            {
                "code": "PO26",
                "number": "26",
                "title": "OLYMPHILEX 92 Barcelona",
                "type": "Prueba de artista",
                "date": "1992-07-29",
                "sku": "PRUEBA OFICIAL 26",
            }
        )

        payload = Creation(
            proof_answer, lambda key, name: 9
        ).proof_offers().payload(["PO21", "PO26"])

        assert [stamp["fesofi_code"] for stamp in payload["stamps"]] == [
            "PO21",
            "PO26",
        ]
        assert [stamp["name"] for stamp in payload["stamps"]] == [
            "EXFILNA 90 Zaragoza",
            "OLYMPHILEX 92 Barcelona",
        ]

    def test_a_luxury_proof_uses_the_luxury_type(self, proof_answer) -> None:
        proof_answer["proofs"][0]["type"] = "Prueba de lujo"
        calls = []

        def resolve(key: str, name: str) -> int:
            calls.append((key, name))
            return 9

        Creation(proof_answer, resolve).proof_offers().payload("PO21")

        assert ("stamp_type", "Prueba de lujo") in calls

    def test_an_unknown_proof_is_not_created(self, series, proof_answer) -> None:
        proofs = Proposal(proof_answer, series["issue"]).proof_offers()

        assert proofs.payload("PO9999") is None


@pytest.mark.django_db
class TestTheEmissions:
    """The emission menu merges the date groups the database knows as one."""

    def test_date_groups_of_one_series_are_one_emission(self, series) -> None:
        Stamp.objects.create(
            issue=series["issue"],
            name="Otra",
            face_value="1",
            edifil_code="4350",
            fesofi_code="7002",
        )
        rows = [
            {
                "date": "10 septiembre 2007",
                "code": "4349",
                "codes": ["4349"],
                "stamps": 1,
            },
            {
                "date": "12 septiembre 2007",
                "code": "4350",
                "codes": ["4350"],
                "stamps": 1,
            },
        ]

        merged = SeriesEmissions.collapse(rows)

        assert len(merged) == 1
        assert merged[0]["stamps"] == 2
        assert merged[0]["codes"] == ["4349", "4350"]

    def test_two_series_of_one_title_keep_their_emissions(self, series) -> None:
        other = Issue.objects.create(
            year=series["issue"].year,
            name="Castillos",
            date=date(2007, 5, 5),
        )
        Stamp.objects.create(
            issue=other,
            name="X",
            face_value="1",
            edifil_code="9999",
            fesofi_code="9999",
        )
        rows = [
            {
                "date": "10 septiembre 2007",
                "code": "4349",
                "codes": ["4349"],
                "stamps": 1,
            },
            {
                "date": "5 mayo 2007",
                "code": "9999",
                "codes": ["9999"],
                "stamps": 1,
            },
        ]

        assert len(SeriesEmissions.collapse(rows)) == 2


@pytest.mark.django_db
class TestTheCoversOnScreen:
    """The panel offers the cover and the write makes it a series of its own."""

    def test_the_panel_shows_the_covers_table(
        self, staff_client, series, cover_answer
    ) -> None:
        with patch("datadesk.views.research.SeriesResearch") as research:
            research.return_value.research.return_value = cover_answer
            page = staff_client.post(
                RESEARCH_URL, {"name": "castillos", "date": "2007"}
            )

        content = page.content.decode()
        assert page.context["covers"][0]["code"] == "SPD4349"
        assert 'name="cover"' in content
        assert "First-day covers" in content

    def test_a_ticked_cover_is_created_as_its_own_series(
        self, staff_client, series, cover_answer
    ) -> None:
        with patch("datadesk.views.research.SeriesResearch") as research:
            research.return_value.research.return_value = cover_answer
            staff_client.post(RESEARCH_URL, {"name": "castillos", "date": "2007"})

        page = staff_client.post(
            RESEARCH_URL,
            {
                "action": "apply",
                "issue": series["issue"].pk,
                "cover": ["SPD4349"],
            },
        )

        created = Issue.objects.get(stamps__fesofi_code="SPD4349")
        stamp = created.stamps.first()
        assert page.context["stage"] == "result"
        assert page.context["covers"] == [created]
        assert created.name == "Castillos"
        assert created.date == date(2007, 9, 10)
        assert created.year.year == 2007
        assert created.stamps.count() == 1
        assert stamp.name == "Alcázar"
        assert stamp.fesofi_code == "SPD4349"
        assert stamp.face_value == "Sin valor facial"
        assert created.stamp_type.name == "Sobre primer día de circulación"
        # The covered series keeps its own stamps: the cover is not one of them.
        assert series["issue"].stamps.count() == 1

    def test_a_creation_creates_its_ticked_cover(
        self, staff_client, series, cover_answer
    ) -> None:
        cover_answer["issue_name"] = "Serie Nueva"
        cover_answer["issue_date"] = "1999-05-05"
        cover_answer["stamps"][0]["edifil_code"] = "8888"
        cover_answer["stamps"][0]["fesofi_code"] = "8888"
        with patch("datadesk.views.research.SeriesResearch") as research:
            research.return_value.research.return_value = cover_answer
            staff_client.post(RESEARCH_URL, {"name": "serie nueva"})

        page = staff_client.post(
            RESEARCH_URL,
            {
                "action": "create",
                "fact": ["name"],
                "stamp": ["0"],
                "cover": ["SPD4349"],
            },
        )

        created = Issue.objects.get(stamps__fesofi_code="SPD4349")
        assert page.context["stage"] == "result"
        assert created.name == "Serie Nueva"
        assert created.date == date(1999, 5, 5)
        assert created.year.year == 1999
        assert created.stamps.count() == 1
        assert created.stamps.first().fesofi_code == "SPD4349"

    def test_two_ticked_covers_are_created_as_one_series(
        self, staff_client, series, cover_answer
    ) -> None:
        cover_answer["issue_name"] = "Serie Nueva"
        cover_answer["issue_date"] = "1999-05-05"
        cover_answer["stamps"][0]["edifil_code"] = "8888"
        cover_answer["stamps"][0]["fesofi_code"] = "8888"
        cover_answer["covers"].append(
            {
                "code": "SPD4350",
                "codes": ["4350"],
                "format": "180 x 100 mm",
                "sku": "1950006",
            }
        )
        with patch("datadesk.views.research.SeriesResearch") as research:
            research.return_value.research.return_value = cover_answer
            staff_client.post(RESEARCH_URL, {"name": "serie nueva"})

        page = staff_client.post(
            RESEARCH_URL,
            {
                "action": "create",
                "fact": ["name"],
                "stamp": ["0"],
                "cover": ["SPD4349", "SPD4350"],
            },
        )

        assert page.context["stage"] == "result"
        assert len(page.context["covers"]) == 1
        created = page.context["covers"][0]
        assert created.stamps.count() == 2
        assert set(
            created.stamps.values_list("fesofi_code", flat=True)
        ) == {"SPD4349", "SPD4350"}
        assert Issue.objects.filter(
            stamps__fesofi_code__in=["SPD4349", "SPD4350"]
        ).distinct().count() == 1


@pytest.mark.django_db
class TestTheProofsOnScreen:
    """The panel offers the proofs and the write makes them a series of its own."""

    def test_the_panel_shows_the_proofs_table(
        self, staff_client, series, proof_answer
    ) -> None:
        with patch("datadesk.views.research.SeriesResearch") as research:
            research.return_value.research.return_value = proof_answer
            page = staff_client.post(
                RESEARCH_URL, {"name": "castillos", "date": "2007"}
            )

        content = page.content.decode()
        assert page.context["proofs"][0]["code"] == "PO21"
        assert 'name="proof"' in content
        assert "Proofs" in content
        assert "Prueba de artista" in content

    def test_a_ticked_proof_is_created_as_its_own_series(
        self, staff_client, series, proof_answer
    ) -> None:
        with patch("datadesk.views.research.SeriesResearch") as research:
            research.return_value.research.return_value = proof_answer
            staff_client.post(RESEARCH_URL, {"name": "castillos", "date": "2007"})

        page = staff_client.post(
            RESEARCH_URL,
            {
                "action": "apply",
                "issue": series["issue"].pk,
                "proof": ["PO21"],
            },
        )

        created = Issue.objects.get(stamps__fesofi_code="PO21")
        stamp = created.stamps.first()
        assert page.context["stage"] == "result"
        assert page.context["proofs"] == [created]
        assert created.name == "Castillos"
        assert created.date == date(2007, 9, 10)
        assert created.year.year == 2007
        assert created.stamp_type.name == "Prueba de artista"
        assert created.stamps.count() == 1
        assert stamp.name == "EXFILNA 90 Zaragoza"
        assert stamp.fesofi_code == "PO21"
        assert stamp.face_value == "Sin valor facial"
        assert series["issue"].stamps.count() == 1

    def test_a_ticked_proof_writes_the_filatelia_details(
        self, staff_client, series, proof_answer
    ) -> None:
        series["issue"].description = "La serie de los castillos."
        series["issue"].save()
        proof_answer["proofs"][0].update(
            {
                "description": "El monasterio se alza en un profundo valle.",
                "print_type": "Calcografía y Offset",
                "printer": "Fábrica Nacional de Moneda y Timbre",
                "total_printed": 55000,
                "perforation": "Sin dentar",
                "format": "106 x 78 mm (horizontal)",
            }
        )
        with patch("datadesk.views.research.SeriesResearch") as research:
            research.return_value.research.return_value = proof_answer
            staff_client.post(RESEARCH_URL, {"name": "castillos", "date": "2007"})

        staff_client.post(
            RESEARCH_URL,
            {
                "action": "apply",
                "issue": series["issue"].pk,
                "proof": ["PO21"],
            },
        )

        created = Issue.objects.get(stamps__fesofi_code="PO21")
        stamp = created.stamps.first()
        assert created.description == "La serie de los castillos."
        assert created.print_type.name == "Calcografía y Offset"
        assert created.printer.name == "Fábrica Nacional de Moneda y Timbre"
        assert created.total_printed == 55000
        assert created.perforation == "Sin dentar"
        assert created.note == "Formato: 106 x 78 mm (horizontal)"
        assert stamp.description == "El monasterio se alza en un profundo valle."

    def test_a_creation_creates_its_ticked_proof(
        self, staff_client, series, proof_answer
    ) -> None:
        proof_answer["issue_name"] = "Serie Nueva"
        proof_answer["issue_date"] = "1999-05-05"
        proof_answer["stamps"][0]["edifil_code"] = "8888"
        proof_answer["stamps"][0]["fesofi_code"] = "8888"
        with patch("datadesk.views.research.SeriesResearch") as research:
            research.return_value.research.return_value = proof_answer
            staff_client.post(RESEARCH_URL, {"name": "serie nueva"})

        page = staff_client.post(
            RESEARCH_URL,
            {
                "action": "create",
                "fact": ["name"],
                "stamp": ["0"],
                "proof": ["PO21"],
            },
        )

        created = Issue.objects.get(stamps__fesofi_code="PO21")
        assert page.context["stage"] == "result"
        assert created.name == "Serie Nueva"
        assert created.date == date(1999, 5, 5)
        assert created.year.year == 1999
        assert created.stamp_type.name == "Prueba de artista"
        assert created.stamps.count() == 1
        assert created.stamps.first().fesofi_code == "PO21"
