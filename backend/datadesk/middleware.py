"""Path-level gate for DataDesk.

The views also use ``DataDeskAccessMixin``; this middleware is the belt for the
JSON endpoints that will be added later (S8, S12) and for anything that forgets
the mixin. It only looks at paths under ``/datadesk/``, so ``/health`` and
``/api/v1/`` keep working exactly as before.
"""
from django.conf import settings
from django.http import HttpRequest, HttpResponseRedirect, JsonResponse
from django.http.response import HttpResponseBase
from django.shortcuts import render
from django.urls import NoReverseMatch, reverse

from datadesk.devices import MobileClient
from datadesk.mixins import wants_json

EXEMPT_URL_NAMES = ("datadesk:login", "datadesk:logout")
EXEMPT_PATH_PREFIXES = ("sso/",)
"""SSO endpoints carry their own JWT/ticket auth and happen before any session."""

MOBILE_ONLY_MESSAGE = "DataDesk is only available on a computer."


class DataDeskGateMiddleware:
    """Requires an active staff user for every DataDesk path but login/logout."""

    def __init__(self, get_response) -> None:
        """Stores the next callable in the chain."""
        self.get_response = get_response

    def __call__(self, request: HttpRequest) -> HttpResponseBase:
        """Rejects mobile callers and non-staff callers before the view runs."""
        if self._blocks_mobile(request):
            return self._mobile_only(request)
        if self._requires_staff(request):
            return self._deny(request)
        return self.get_response(request)

    def _blocks_mobile(self, request: HttpRequest) -> bool:
        """Tells whether a mobile browser is trying to use DataDesk."""
        if not settings.DATADESK_ENABLED:
            return False

        root = f"/{settings.DATADESK_URL}"
        if not request.path.startswith(root):
            return False

        try:
            logout_url = reverse("datadesk:logout")
        except NoReverseMatch:
            return False
        if request.path == logout_url:
            return False

        return MobileClient.is_mobile(request)

    def _mobile_only(self, request: HttpRequest) -> HttpResponseBase:
        """Answers mobile browsers with the desktop-only notice."""
        if wants_json(request):
            return JsonResponse(
                {"success": False, "message": MOBILE_ONLY_MESSAGE},
                status=403,
            )
        return render(
            request,
            "datadesk/mobile_only.html",
            {"login_url": settings.DATADESK_FRONTEND_LOGOUT_URL},
        )

    def _requires_staff(self, request: HttpRequest) -> bool:
        """Tells whether this request must pass the staff gate."""
        if not settings.DATADESK_ENABLED:
            return False

        root = f"/{settings.DATADESK_URL}"
        if not request.path.startswith(root):
            return False

        exempt = self._exempt_paths()
        if exempt is None:
            return False
        if request.path in exempt:
            return False
        if any(
            request.path.startswith(f"{root}{prefix}")
            for prefix in EXEMPT_PATH_PREFIXES
        ):
            return False

        user = getattr(request, "user", None)
        return not (user and user.is_authenticated and user.is_active and user.is_staff)

    def _exempt_paths(self) -> set[str] | None:
        """Resolves the login/logout URLs, or ``None`` if DataDesk is not mounted."""
        try:
            return {reverse(name) for name in EXEMPT_URL_NAMES}
        except NoReverseMatch:
            return None

    def _deny(self, request: HttpRequest) -> HttpResponseBase:
        """Answers JSON callers with 401, non-staff with 403, browsers with a redirect."""
        user = getattr(request, "user", None)
        authenticated = bool(user and user.is_authenticated)
        if authenticated:
            if wants_json(request):
                return JsonResponse(
                    {"success": False, "message": "Staff access required."},
                    status=403,
                )
            return render(request, "datadesk/forbidden.html", status=403)

        if wants_json(request):
            return JsonResponse(
                {"success": False, "message": "Staff access required."},
                status=401,
            )

        login_url = reverse("datadesk:login")
        return HttpResponseRedirect(f"{login_url}?next={request.path}")
