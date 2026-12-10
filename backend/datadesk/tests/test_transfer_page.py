"""T4: the Transfer stamps page and its way in from a series."""

from datetime import date

import pytest
from django.test import Client
from django.urls import reverse

from issues_api.models import Issue
from stamps_api.models import Stamp
from years_api.models import Year

PAGE_URL = "/datadesk/transfer/"


@pytest.fixture
def series(db) -> Issue:
    year = Year.objects.create(year=1987)
    issue = Issue.objects.create(year=year, date=date(1987, 1, 1), name="Origen")
    Stamp.objects.create(
        issue=issue, name="Homenaje", face_value="1", fesofi_code="0583"
    )
    return issue


@pytest.fixture
def staff_client(mounted, django_user_model) -> Client:
    django_user_model.objects.create_user(
        username="curator", password="s3cret-pass", is_staff=True
    )
    client = Client()
    client.login(username="curator", password="s3cret-pass")
    return client


@pytest.mark.django_db
class TestThePage:
    def test_it_renders(self, staff_client) -> None:
        response = staff_client.get(PAGE_URL)

        assert response.status_code == 200
        assert "Transfer stamps" in response.content.decode()

    def test_it_prefills_the_target_from_the_workspace(
        self, staff_client, series
    ) -> None:
        response = staff_client.get(PAGE_URL, {"to": series.pk})

        assert response.status_code == 200
        assert response.context["config"]["target"]["name"] == "Origen"
        assert reverse("datadesk:series_search") in response.content.decode()

    def test_it_carries_the_three_endpoints_and_the_script(
        self, staff_client, series
    ) -> None:
        content = staff_client.get(PAGE_URL, {"to": series.pk}).content.decode()

        assert reverse("datadesk:transfer_stamps") in content
        assert reverse("datadesk:transfer_apply") in content
        assert "transfer.js" in content

    def test_it_renders_the_mode_cards_and_the_source_hint(
        self, staff_client
    ) -> None:
        content = staff_client.get(PAGE_URL).content.decode()

        assert "Move" in content
        assert "Copy" in content
        assert "Choose a source series" in content
        assert "transfer-codes" not in content

    def test_the_page_speaks_spanish(self, staff_client) -> None:
        staff_client.post(
            "/datadesk/language/",
            {"language": "es", "next": PAGE_URL},
        )

        content = staff_client.get(PAGE_URL).content.decode()

        assert "Transferir sellos" in content
        assert "Elige una serie de origen" in content

    def test_it_is_staff_only(self, mounted) -> None:
        response = Client().get(PAGE_URL)

        assert response.status_code == 302
        assert "/datadesk/login/" in response["Location"]


@pytest.mark.django_db
class TestTheWayIn:
    def test_the_workbench_offers_the_button(self, staff_client) -> None:
        response = staff_client.get(reverse("datadesk:issues"))

        assert response.status_code == 200
        assert PAGE_URL in response.content.decode()

    def test_the_workspace_does_not(self, staff_client, series) -> None:
        response = staff_client.get(
            reverse("datadesk:issue_workspace", args=[series.pk])
        )

        assert f"{PAGE_URL}?to={series.pk}" not in response.content.decode()
