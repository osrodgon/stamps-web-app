"""One-time handoff from the public app's JWT to a DataDesk session.

The frontend signs an admin in with the public API and asks DataDesk for a
ticket. The browser then opens ``/datadesk/sso/<ticket>/`` and DataDesk
consumes it: the ticket is single use and short-lived, lives in the shared
cache so every gunicorn worker sees it, and maps the ``UserCollection`` admin
to a Django staff user for the session and the audit trail.
"""

from __future__ import annotations

import secrets

from django.contrib.auth import get_user_model, login
from django.contrib.auth.base_user import AbstractBaseUser
from django.core.cache import cache
from django.http import HttpRequest
from rest_framework.exceptions import PermissionDenied

from common.core.current_user import CurrentUser
from users_api.models import UserCollection, UserToken

TICKET_PREFIX = "datadesk:sso:"
TICKET_TTL_SECONDS = 60
SSO_SESSION_KEY = "datadesk_sso"
SSO_USER_KEY = "datadesk_sso_user"


class SsoError(Exception):
    """A refused SSO handoff, with the HTTP status it should answer."""

    def __init__(self, message: str, status: int = 403) -> None:
        """Store the message and the status of the refusal."""
        super().__init__(message)
        self.message = message
        self.status = status


class DataDeskSso:
    """Issues and consumes the one-time admin handoff tickets."""

    def issue(self, request: HttpRequest) -> str:
        """Validates the caller's JWT and returns a fresh one-time ticket.

        Args:
            request: the frontend's ticket request with its JWT header.

        Returns:
            The opaque ticket to put in the DataDesk sign-in URL.

        Raises:
            SsoError: when the JWT is invalid or belongs to a non-admin.
        """
        user = self._public_admin(request)
        ticket = secrets.token_urlsafe(32)
        cache.set(self._key(ticket), user.pk, TICKET_TTL_SECONDS)
        return ticket

    def login(self, request: HttpRequest, ticket: str) -> AbstractBaseUser:
        """Consumes a ticket, maps its admin and opens a DataDesk session.

        Args:
            request: the browser request that carries the ticket.
            ticket: the one-time value from the DataDesk URL.

        Returns:
            The Django staff user now signed in for the audit trail.

        Raises:
            SsoError: when the ticket is invalid, used or its account is gone.
        """
        user = self._consume(ticket)
        actor = self._staff_user(user)
        login(request, actor, backend="django.contrib.auth.backends.ModelBackend")
        request.session[SSO_SESSION_KEY] = True
        request.session[SSO_USER_KEY] = user.pk
        return actor

    def forget_public_session(self, request: HttpRequest) -> bool:
        """Forgets the frontend JWT behind an SSO session, if there is one.

        Args:
            request: the DataDesk logout request, read before its session flushes.

        Returns:
            True when the DataDesk session came from the frontend SSO.
        """
        if not request.session.get(SSO_SESSION_KEY):
            return False
        user_id = request.session.get(SSO_USER_KEY)
        if user_id is not None:
            UserToken.objects.filter(user_id=user_id).delete()
        return True

    def _public_admin(self, request: HttpRequest) -> UserCollection:
        """Returns the active admin named by the request's JWT."""
        try:
            user = CurrentUser(request).get()
        except PermissionDenied as error:
            raise SsoError("Authentication failed.", 401) from error

        if not user.is_active or not user.is_admin:
            raise SsoError("Admin access required.", 403)
        return user

    def _consume(self, ticket: str) -> UserCollection:
        """Reads and deletes the ticket, then returns its active admin."""
        key = self._key(ticket)
        user_id = cache.get(key)
        if user_id is None:
            raise SsoError("The sign-in link is invalid or expired.", 403)
        cache.delete(key)

        try:
            user = UserCollection.objects.get(pk=user_id)
        except UserCollection.DoesNotExist as error:
            raise SsoError("The account no longer exists.", 403) from error
        if not user.is_active or not user.is_admin:
            raise SsoError("Admin access required.", 403)
        return user

    def _staff_user(self, user: UserCollection) -> AbstractBaseUser:
        """Finds or creates the Django staff user behind a public admin."""
        model = get_user_model()
        django_user, created = model.objects.get_or_create(
            username=user.username,
            defaults={
                "email": user.email,
                "is_staff": True,
                "is_active": True,
            },
        )
        if created:
            django_user.set_unusable_password()
            django_user.save(update_fields=["password"])
        elif not (django_user.is_staff and django_user.is_active):
            django_user.is_staff = True
            django_user.is_active = True
            django_user.save(update_fields=["is_staff", "is_active"])
        return django_user

    @staticmethod
    def _key(ticket: str) -> str:
        """Builds the cache key for one ticket."""
        return f"{TICKET_PREFIX}{ticket}"
