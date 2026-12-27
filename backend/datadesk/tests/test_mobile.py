"""DataDesk is a desktop tool and refuses mobile browsers with a notice."""

import pytest
from django.conf import settings
from django.test import Client

LOGIN_URL = "/datadesk/login/"
DASHBOARD_URL = "/datadesk/"
LOGOUT_URL = "/datadesk/logout/"
IPHONE = (
    "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) "
    "AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148"
)
ANDROID = (
    "Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/120.0 Mobile Safari/537.36"
)
DESKTOP = (
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/120.0 Safari/537.36"
)
MESSAGE = "only available on a computer"


@pytest.mark.django_db
class TestMobileOnly:
    """Phones and tablets get the notice instead of the login or the app."""

    def test_mobile_login_shows_the_desktop_only_notice(self, mounted) -> None:
        response = Client(HTTP_USER_AGENT=IPHONE).get(LOGIN_URL)

        assert response.status_code == 200
        assert MESSAGE in response.content.decode()
        assert 'name="password"' not in response.content.decode()

    def test_android_dashboard_is_blocked_even_when_staff(
        self, mounted, django_user_model
    ) -> None:
        django_user_model.objects.create_user(
            username="curator", password="s3cret-pass", is_staff=True
        )
        client = Client(HTTP_USER_AGENT=ANDROID)
        client.login(username="curator", password="s3cret-pass")

        response = client.get(DASHBOARD_URL)

        assert response.status_code == 200
        assert MESSAGE in response.content.decode()

    def test_client_hint_marks_a_request_as_mobile(self, mounted) -> None:
        response = Client(
            HTTP_USER_AGENT=DESKTOP, HTTP_SEC_CH_UA_MOBILE="?1"
        ).get(LOGIN_URL)

        assert MESSAGE in response.content.decode()

    def test_desktop_browser_still_reaches_the_login(self, mounted) -> None:
        response = Client(HTTP_USER_AGENT=DESKTOP).get(DASHBOARD_URL)

        assert response.status_code == 302
        assert response["Location"] == f"{LOGIN_URL}?next={DASHBOARD_URL}"

    def test_notice_is_translated(self, mounted) -> None:
        client = Client(HTTP_USER_AGENT=IPHONE)
        client.cookies[settings.LANGUAGE_COOKIE_NAME] = "es"

        response = client.get(LOGIN_URL)

        content = response.content.decode()
        assert "solo está disponible en un ordenador" in content
        assert "Volver al inicio de sesión" in content

    def test_notice_offers_back_to_login(
        self, mounted, settings
    ) -> None:
        settings.DATADESK_FRONTEND_LOGOUT_URL = (
            "https://frontend.example.com/logout"
        )

        response = Client(HTTP_USER_AGENT=IPHONE).get(LOGIN_URL)

        content = response.content.decode()
        assert 'href="https://frontend.example.com/logout"' in content
        assert "Back to login" in content

    def test_mobile_can_still_sign_out(self, mounted) -> None:
        response = Client(HTTP_USER_AGENT=IPHONE).post(LOGOUT_URL)

        assert response.status_code == 302
        assert response["Location"] == LOGIN_URL

    def test_mobile_json_caller_gets_403(self, mounted) -> None:
        response = Client(
            HTTP_USER_AGENT=IPHONE, HTTP_ACCEPT="application/json"
        ).get(LOGIN_URL)

        assert response.status_code == 403
        assert response.json()["success"] is False
