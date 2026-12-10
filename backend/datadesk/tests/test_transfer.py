"""T2: resolving the codes of a transfer without writing anything.

The preview is the decision screen: which stamps the typed codes name, what is
ambiguous, what is already in the target and what a move would leave behind.
"""

import json
from datetime import date

import pytest
from django.core.cache import cache
from django.test import Client, override_settings

from collections_api.models import Collection
from collection_items_api.models import CollectionItem
from colors_api.models import Color
from countries_api.models import Country
from datadesk.transfer import (
    AMBIGUOUS,
    FOUND,
    IGNORED,
    MISSING,
    SeriesSearch,
    StampTransfer,
    TransferError,
)
from issues_api.models import Issue
from stamps_api.models import Stamp
from years_api.models import Year

SEARCH_URL = "/datadesk/series/search"
PREVIEW_URL = "/datadesk/transfer/preview"


@pytest.fixture
def transfer_data(db, tmp_path, settings) -> dict:
    """Two series whose codes cover found, ignored, ambiguous and missing."""
    pictures = tmp_path / "stamps"
    (pictures / "1998").mkdir(parents=True)
    (pictures / "1998" / "0583.webp").write_bytes(b"RIFF\x00\x00\x00\x00WEBPVP8 ")
    settings.DATADESK_STAMP_IMAGES = pictures
    cache.clear()

    source_year = Year.objects.create(year=1987)
    target_year = Year.objects.create(year=1998)
    spain = Country.objects.create(name="España")
    red = Color.objects.create(name="Carmín")

    source = Issue.objects.create(
        year=source_year, date=date(1987, 1, 1), name="Origen", country=spain
    )
    target = Issue.objects.create(
        year=target_year, date=date(1998, 1, 1), name="Destino", country=spain
    )

    first = Stamp.objects.create(
        issue=source,
        name="Homenaje",
        face_value="1 PTA",
        fesofi_code="0583",
        edifil_code="583",
    )
    second = Stamp.objects.create(
        issue=source,
        name="Bandera",
        face_value="1 PTA",
        fesofi_code="0584",
        edifil_code="584",
    )
    third = Stamp.objects.create(
        issue=source,
        name="Alegoría",
        face_value="2 PTA",
        fesofi_code="0587",
        edifil_code="586",
    )
    fourth = Stamp.objects.create(
        issue=source,
        name="Sello H.B. Cristóbal Colón",
        face_value="—",
        fesofi_code="3199",
        edifil_code="3199",
    )
    fifth = Stamp.objects.create(
        issue=source,
        name="Solicitando el apoyo Real",
        face_value="—",
        fesofi_code="3199",
        edifil_code="3199",
    )
    block = Stamp.objects.create(
        issue=source,
        name="Hoja bloque",
        face_value="5 PTA",
        fesofi_code="",
        edifil_code="HB2007A",
    )
    by_edifil = Stamp.objects.create(
        issue=source,
        name="Solo Edifil",
        face_value="1 PTA",
        fesofi_code="0999",
        edifil_code="588",
    )
    first.colors.set([red])
    third.colors.set([red])

    # The target already has 0584 by Fesofi and 588 by Edifil.
    Stamp.objects.create(
        issue=target, name="Bandera repetida", fesofi_code="0584", edifil_code="7000"
    )
    Stamp.objects.create(
        issue=target, name="Otra con 588", fesofi_code="8000", edifil_code="588"
    )

    one = Collection.objects.create(name="Uno")
    two = Collection.objects.create(name="Dos")
    CollectionItem.objects.create(collection=one, stamp=first)
    CollectionItem.objects.create(collection=two, stamp=first)
    CollectionItem.objects.create(collection=one, stamp=third)

    return {
        "source": source,
        "target": target,
        "first": first,
        "second": second,
        "third": third,
        "fourth": fourth,
        "fifth": fifth,
        "block": block,
        "by_edifil": by_edifil,
    }


def preview(transfer_data, text: str, mode: str = "move"):
    """The service preview, with the fixture's two series."""
    return StampTransfer.preview(
        transfer_data["source"].pk,
        transfer_data["target"].pk,
        text,
        mode,
    )


@pytest.mark.django_db
class TestTheCodes:
    def test_fesofi_is_read_first(self, transfer_data) -> None:
        row = preview(transfer_data, "0583").rows[0]

        assert row.state == FOUND
        assert row.id == transfer_data["first"].pk
        assert row.fesofi == "0583"

    def test_a_leading_zero_is_not_a_different_number(self, transfer_data) -> None:
        row = preview(transfer_data, "583").rows[0]

        assert row.state == FOUND
        assert row.id == transfer_data["first"].pk

    def test_edifil_is_the_fallback(self, transfer_data) -> None:
        row = preview(transfer_data, "586").rows[0]

        assert row.state == FOUND
        assert row.id == transfer_data["third"].pk

    def test_the_prefix_forces_a_catalogue(self, transfer_data) -> None:
        by_edifil = preview(transfer_data, "E:583").rows[0]
        by_fesofi = preview(transfer_data, "F:0583").rows[0]

        assert by_edifil.id == transfer_data["first"].pk
        assert by_fesofi.id == transfer_data["first"].pk

    def test_an_alphanumeric_code_is_case_insensitive(self, transfer_data) -> None:
        row = preview(transfer_data, "hb2007a").rows[0]

        assert row.state == FOUND
        assert row.id == transfer_data["block"].pk

    def test_an_ambiguous_code_lists_its_candidates(self, transfer_data) -> None:
        row = preview(transfer_data, "3199").rows[0]

        assert row.state == AMBIGUOUS
        assert row.id is None
        assert {candidate.id for candidate in row.candidates} == {
            transfer_data["fourth"].pk,
            transfer_data["fifth"].pk,
        }

    def test_a_duplicate_token_is_not_a_second_stamp(self, transfer_data) -> None:
        result = preview(transfer_data, "0583\n583")

        assert len(result.rows) == 1
        assert result.rows[0].id == transfer_data["first"].pk

    def test_a_missing_code_is_missing(self, transfer_data) -> None:
        row = preview(transfer_data, "9999").rows[0]

        assert row.state == MISSING
        assert row.id is None


@pytest.mark.django_db
class TestTheTarget:
    def test_a_code_already_in_the_target_is_ignored_by_fesofi(
        self, transfer_data
    ) -> None:
        row = preview(transfer_data, "0584").rows[0]

        assert row.state == IGNORED
        assert row.id == transfer_data["second"].pk

    def test_a_code_already_in_the_target_is_ignored_by_edifil(
        self, transfer_data
    ) -> None:
        row = preview(transfer_data, "588").rows[0]

        assert row.state == IGNORED
        assert row.id == transfer_data["by_edifil"].pk


@pytest.mark.django_db
class TestTheSummary:
    def test_it_counts_found_ignored_ambiguous_and_missing(self, transfer_data) -> None:
        result = preview(
            transfer_data,
            "0583\n0584\n0587\n3199\n9999\nHB2007A\n588",
        )

        assert result.summary["codes"] == 7
        assert result.summary["located"] == 6
        assert result.summary["selected"] == 3
        assert result.summary["ignored"] == 2
        assert result.summary["ambiguous"] == 1
        assert result.summary["missing"] == 1
        assert result.summary["source_stamps"] == 7
        assert result.summary["remaining"] == 4

    def test_it_counts_collection_items_and_pictures(self, transfer_data) -> None:
        result = preview(transfer_data, "0583\n0587\nHB2007A")

        assert result.summary["items"] == 3
        assert result.summary["collections"] == 2
        assert result.summary["pictures"] == 1

    def test_a_copy_leaves_the_source_whole(self, transfer_data) -> None:
        result = preview(transfer_data, "0583", mode="copy")

        assert result.summary["remaining"] == 7
        assert result.summary["source_empty"] is False

    def test_moving_the_last_stamp_marks_the_source_empty(
        self, transfer_data, db
    ) -> None:
        year = Year.objects.create(year=1975)
        source = Issue.objects.create(year=year, name="Una sola")
        Stamp.objects.create(
            issue=source, name="Solo", face_value="1", fesofi_code="0001"
        )

        result = StampTransfer.preview(
            source.pk, transfer_data["target"].pk, "0001", "move"
        )

        assert result.summary["selected"] == 1
        assert result.summary["remaining"] == 0
        assert result.summary["source_empty"] is True


@pytest.mark.django_db
class TestRefusals:
    def test_the_same_series_twice_is_refused(self, transfer_data) -> None:
        with pytest.raises(TransferError):
            StampTransfer.preview(
                transfer_data["source"].pk,
                transfer_data["source"].pk,
                "0583",
                "move",
            )

    def test_an_unknown_mode_is_refused(self, transfer_data) -> None:
        with pytest.raises(TransferError):
            preview(transfer_data, "0583", mode="delete")

    def test_an_empty_code_box_is_refused(self, transfer_data) -> None:
        with pytest.raises(TransferError):
            preview(transfer_data, "\n  \n")

    def test_an_unknown_series_is_a_404(self, transfer_data) -> None:
        with pytest.raises(TransferError) as error:
            StampTransfer.preview(99999, transfer_data["target"].pk, "0583", "move")

        assert error.value.status == 404


@pytest.mark.django_db
class TestSeriesSearch:
    def test_it_finds_a_series_by_name(self, transfer_data) -> None:
        rows = SeriesSearch.find("Origen")

        assert [row.name for row in rows] == ["Origen"]
        assert rows[0].stamps == 7

    def test_it_finds_a_series_by_a_stamp_name(self, transfer_data) -> None:
        rows = SeriesSearch.find("Homenaje")

        assert [row.name for row in rows] == ["Origen"]

    def test_an_empty_query_is_empty(self, transfer_data) -> None:
        assert SeriesSearch.find("  ") == []


@pytest.fixture
def staff_client(mounted, django_user_model) -> Client:
    """A logged-in staff client."""
    django_user_model.objects.create_user(
        username="curator", password="s3cret-pass", is_staff=True
    )
    client = Client()
    client.login(username="curator", password="s3cret-pass")
    return client


@pytest.mark.django_db
class TestTheEndpoints:
    def test_the_series_search_answers_results(
        self, staff_client, transfer_data
    ) -> None:
        response = staff_client.get(SEARCH_URL, {"q": "Origen"})

        assert response.status_code == 200
        assert response.json()["data"]["results"][0]["name"] == "Origen"

    def test_the_preview_answers_the_rows_and_summary(
        self, staff_client, transfer_data
    ) -> None:
        response = staff_client.post(
            PREVIEW_URL,
            data=json.dumps(
                {
                    "source": transfer_data["source"].pk,
                    "target": transfer_data["target"].pk,
                    "text": "0583\n9999",
                    "mode": "move",
                }
            ),
            content_type="application/json",
        )

        payload = response.json()
        assert response.status_code == 200
        assert payload["data"]["mode"] == "move"
        assert payload["data"]["summary"]["selected"] == 1
        assert payload["data"]["summary"]["missing"] == 1

    def test_the_preview_refuses_an_unusable_request(
        self, staff_client, transfer_data
    ) -> None:
        response = staff_client.post(
            PREVIEW_URL,
            data=json.dumps({"source": transfer_data["source"].pk}),
            content_type="application/json",
        )

        assert response.status_code == 400
        assert response.json()["success"] is False

    def test_the_endpoints_are_staff_only(self, mounted, transfer_data) -> None:
        response = Client().get(
            SEARCH_URL, {"q": "Origen"}, headers={"Accept": "application/json"}
        )

        assert response.status_code == 401

    def test_a_stamp_from_another_series_is_not_resolved(
        self, staff_client, transfer_data
    ) -> None:
        response = staff_client.post(
            PREVIEW_URL,
            data=json.dumps(
                {
                    "source": transfer_data["source"].pk,
                    "target": transfer_data["target"].pk,
                    "text": "7000",
                    "mode": "move",
                }
            ),
            content_type="application/json",
            HTTP_ACCEPT="application/json",
        )

        assert response.json()["data"]["rows"][0]["state"] == "missing"
