"""SSO handoff from a frontend admin session to a DataDesk session."""

import pytest
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import Client

from common.core.jwt_token import JwtToken
from datadesk import sso
from users_api.models import UserCollection

TICKET_URL = "/datadesk/sso/ticket"
LOGIN_URL = "/datadesk/login/"
DASHBOARD_URL = "/datadesk/"


@pytest.fixture
def local_cache(settings) -> None:
    """Keeps the one-time tickets in memory, so tests never touch .cache/."""
    settings.CACHES = {
        "default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}
    }
    cache.clear()
    yield
    cache.clear()


class SsoTest:
    """Helpers for the public admin and its JWT."""

    @staticmethod
    def public_user(**overrides) -> UserCollection:
        data = {
            "username": "admin",
            "email": "admin@example.com",
            "password_hash": "x",
            "first_name": "Admin",
            "last_name": "User",
            "is_admin": True,
        }
        data.update(overrides)
        return UserCollection.objects.create(**data)

    @staticmethod
    def jwt(user: UserCollection) -> str:
        return JwtToken().create(user)["token"]

    @staticmethod
    def ticket(client: Client, token: str) -> str:
        response = client.post(
            TICKET_URL, headers={"Authorization": f"JWT {token}"}
        )
        assert response.status_code == 200
        return response.json()["data"]["ticket"]


@pytest.mark.django_db
class TestTicket(SsoTest):
    """Only an active admin JWT gets a one-time ticket."""

    def test_missing_header_is_refused(self, mounted, local_cache) -> None:
        response = Client().post(TICKET_URL)

        assert response.status_code == 401
        assert response.json()["success"] is False

    def test_invalid_jwt_is_refused(self, mounted, local_cache) -> None:
        response = Client().post(
            TICKET_URL, headers={"Authorization": "JWT not-a-token"}
        )

        assert response.status_code == 401

    def test_non_admin_is_refused(self, mounted, local_cache) -> None:
        user = self.public_user(is_admin=False)

        response = Client().post(
            TICKET_URL, headers={"Authorization": f"JWT {self.jwt(user)}"}
        )

        assert response.status_code == 403

    def test_inactive_admin_is_refused(self, mounted, local_cache) -> None:
        user = self.public_user(is_active=False)

        response = Client().post(
            TICKET_URL, headers={"Authorization": f"JWT {self.jwt(user)}"}
        )

        assert response.status_code == 403

    def test_admin_gets_a_ticket(self, mounted, local_cache) -> None:
        user = self.public_user()

        response = Client().post(
            TICKET_URL, headers={"Authorization": f"JWT {self.jwt(user)}"}
        )

        assert response.status_code == 200
        assert response.json()["success"] is True
        assert response.json()["data"]["ticket"]

    def test_it_bypasses_the_staff_gate_and_csrf(
        self, mounted, local_cache
    ) -> None:
        user = self.public_user()
        client = Client(enforce_csrf_checks=True)

        response = client.post(
            TICKET_URL, headers={"Authorization": f"JWT {self.jwt(user)}"}
        )

        assert response.status_code == 200


@pytest.mark.django_db
class TestTicketLogin(SsoTest):
    """A valid ticket signs the mapped Django staff user in."""

    def test_valid_ticket_opens_the_dashboard(
        self, mounted, local_cache
    ) -> None:
        user = self.public_user()
        ticket = self.ticket(Client(), self.jwt(user))
        client = Client()

        response = client.get(f"/datadesk/sso/{ticket}/")

        assert response.status_code == 302
        assert response["Location"] == DASHBOARD_URL
        assert client.get(DASHBOARD_URL).status_code == 200

    def test_ticket_creates_a_staff_actor_without_a_password(
        self, mounted, local_cache
    ) -> None:
        user = self.public_user()
        ticket = self.ticket(Client(), self.jwt(user))

        Client().get(f"/datadesk/sso/{ticket}/")

        actor = get_user_model().objects.get(username="admin")
        assert actor.is_staff is True
        assert actor.is_active is True
        assert actor.has_usable_password() is False

    def test_sso_logout_goes_to_the_frontend_logout(
        self, mounted, local_cache, settings
    ) -> None:
        settings.DATADESK_FRONTEND_LOGOUT_URL = "/logout"
        user = self.public_user()
        ticket = self.ticket(Client(), self.jwt(user))
        client = Client()
        client.get(f"/datadesk/sso/{ticket}/")

        response = client.post("/datadesk/logout/")

        assert response.status_code == 302
        assert response["Location"] == "/logout"
        assert client.get(DASHBOARD_URL).status_code == 302

    def test_sso_logout_invalidates_the_frontend_jwt(
        self, mounted, local_cache
    ) -> None:
        user = self.public_user()
        token = self.jwt(user)
        ticket = self.ticket(Client(), token)
        client = Client()
        client.get(f"/datadesk/sso/{ticket}/")

        client.post("/datadesk/logout/")

        response = Client().post(
            TICKET_URL, headers={"Authorization": f"JWT {token}"}
        )
        assert response.status_code == 401

    def test_sso_logout_uses_the_configured_frontend_url(
        self, mounted, local_cache, settings
    ) -> None:
        settings.DATADESK_FRONTEND_LOGOUT_URL = (
            "http://localhost:8080/logout"
        )
        user = self.public_user()
        ticket = self.ticket(Client(), self.jwt(user))
        client = Client()
        client.get(f"/datadesk/sso/{ticket}/")

        response = client.post("/datadesk/logout/")

        assert response["Location"] == "http://localhost:8080/logout"

    def test_normal_login_logout_stays_in_datadesk(
        self, mounted, local_cache, django_user_model
    ) -> None:
        django_user_model.objects.create_user(
            username="curator", password="s3cret-pass", is_staff=True
        )
        client = Client()
        client.login(username="curator", password="s3cret-pass")

        response = client.post("/datadesk/logout/")

        assert response["Location"] == LOGIN_URL

    def test_normal_login_logout_keeps_the_frontend_jwt(
        self, mounted, local_cache, django_user_model
    ) -> None:
        user = self.public_user()
        token = self.jwt(user)
        django_user_model.objects.create_user(
            username="curator", password="s3cret-pass", is_staff=True
        )
        client = Client()
        client.login(username="curator", password="s3cret-pass")

        client.post("/datadesk/logout/")

        response = Client().post(
            TICKET_URL, headers={"Authorization": f"JWT {token}"}
        )
        assert response.status_code == 200

    def test_ticket_is_single_use(self, mounted, local_cache) -> None:
        user = self.public_user()
        ticket = self.ticket(Client(), self.jwt(user))
        Client().get(f"/datadesk/sso/{ticket}/")

        response = Client().get(f"/datadesk/sso/{ticket}/")

        assert response.status_code == 302
        assert response["Location"] == LOGIN_URL

    def test_unknown_or_expired_ticket_goes_to_the_login(
        self, mounted, local_cache
    ) -> None:
        response = Client().get("/datadesk/sso/missing/")

        assert response.status_code == 302
        assert response["Location"] == LOGIN_URL

    def test_existing_django_user_is_reused(
        self, mounted, local_cache
    ) -> None:
        user = self.public_user()
        actor = get_user_model().objects.create_user(
            username="admin", password="s3cret-pass", is_staff=True
        )
        ticket = self.ticket(Client(), self.jwt(user))

        Client().get(f"/datadesk/sso/{ticket}/")

        assert get_user_model().objects.filter(username="admin").count() == 1
        assert get_user_model().objects.get(pk=actor.pk).is_staff is True

    def test_existing_non_staff_user_is_promoted_for_datadesk(
        self, mounted, local_cache
    ) -> None:
        user = self.public_user()
        actor = get_user_model().objects.create_user(
            username="admin", password="s3cret-pass", is_staff=False
        )
        ticket = self.ticket(Client(), self.jwt(user))
        client = Client()

        client.get(f"/datadesk/sso/{ticket}/")

        actor.refresh_from_db()
        assert actor.is_staff is True
        assert client.get(DASHBOARD_URL).status_code == 200

    def test_a_disabled_account_mid_flight_is_refused(
        self, mounted, local_cache
    ) -> None:
        user = self.public_user()
        ticket = self.ticket(Client(), self.jwt(user))
        user.is_admin = False
        user.save(update_fields=["is_admin"])

        response = Client().get(f"/datadesk/sso/{ticket}/")

        assert response.status_code == 302
        assert response["Location"] == LOGIN_URL

    def test_ticket_key_has_a_short_ttl(
        self, mounted, local_cache, mocker
    ) -> None:
        user = self.public_user()
        set_mock = mocker.patch.object(sso.cache, "set")
        token = self.jwt(user)

        Client().post(
            TICKET_URL, headers={"Authorization": f"JWT {token}"}
        )

        assert set_mock.call_args.kwargs.get("timeout", set_mock.call_args.args[2]) == 60
