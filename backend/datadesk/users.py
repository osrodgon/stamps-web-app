"""Collection-account maintenance for DataDesk.

The public app authenticates ``users_api.UserCollection``; DataDesk can create
them, edit their details, reset passwords, toggle active/admin flags and delete
them. Password changes and status/role changes invalidate the user's JWT so the
public frontend cannot keep using a stale session.
"""

from __future__ import annotations

from typing import Any, Optional

from django import forms
from django.contrib.auth.hashers import make_password
from django.db.models import Count
from django.utils.translation import gettext_lazy as _

from collection_items_api.models import CollectionItem
from collections_api.models import Collection
from users_api.models import UserCollection, UserToken

PASSWORD_MIN_LENGTH = 8


class UserMaintenanceError(Exception):
    """A refused user change; its message is safe to show in the form."""

    def __init__(self, message: str) -> None:
        """Store the translated refusal message."""
        super().__init__(str(message))
        self.message = str(message)


class UserFieldsForm(forms.Form):
    """Shared fields for creating and editing a collection account."""

    username = forms.CharField(max_length=100)
    email = forms.EmailField(max_length=100)
    first_name = forms.CharField(max_length=100)
    last_name = forms.CharField(max_length=100)
    is_admin = forms.BooleanField(required=False)
    is_active = forms.BooleanField(required=False, initial=True)

    def __init__(
        self,
        *args: Any,
        user: Optional[UserCollection] = None,
        **kwargs: Any,
    ) -> None:
        """Prepare widget styles and initial values for an edit form."""
        self._user = user
        bound = bool(args) or kwargs.get("data") is not None
        if user is not None and not bound:
            kwargs["initial"] = {
                "username": user.username,
                "email": user.email,
                "first_name": user.first_name,
                "last_name": user.last_name,
                "is_admin": user.is_admin,
                "is_active": user.is_active,
            }
        super().__init__(*args, **kwargs)
        for name in ("username", "email", "first_name", "last_name"):
            self.fields[name].widget.attrs.update(
                {"class": "dd-input", "autocomplete": "off"}
            )
        for name in ("is_admin", "is_active"):
            self.fields[name].widget.attrs.update({"class": "dd-check"})

    def clean_username(self) -> str:
        """Validate uniqueness ignoring the edited account."""
        value = (self.cleaned_data.get("username") or "").strip()
        existing = UserCollection.objects.filter(username__iexact=value)
        if self._user is not None:
            existing = existing.exclude(pk=self._user.pk)
        if existing.exists():
            raise forms.ValidationError(
                _("A user with this username already exists.")
            )
        return value

    def clean_email(self) -> str:
        """Validate email uniqueness ignoring the edited account."""
        value = (self.cleaned_data.get("email") or "").strip()
        existing = UserCollection.objects.filter(email__iexact=value)
        if self._user is not None:
            existing = existing.exclude(pk=self._user.pk)
        if existing.exists():
            raise forms.ValidationError(
                _("A user with this email already exists.")
            )
        return value


class NewUserForm(UserFieldsForm):
    """Create a collection account with its first password."""

    password = forms.CharField(
        min_length=PASSWORD_MIN_LENGTH,
        strip=False,
        widget=forms.PasswordInput(
            attrs={"class": "dd-input", "autocomplete": "new-password"}
        ),
    )
    password_confirm = forms.CharField(
        label=_("Confirm password"),
        strip=False,
        widget=forms.PasswordInput(
            attrs={"class": "dd-input", "autocomplete": "new-password"}
        ),
    )

    def clean(self) -> dict[str, Any]:
        """Require the repeated password to match."""
        cleaned = super().clean()
        if cleaned.get("password") != cleaned.get("password_confirm"):
            self.add_error("password_confirm", _("The passwords do not match."))
        return cleaned


class PasswordResetForm(forms.Form):
    """Set a new password for one collection account."""

    password = forms.CharField(
        min_length=PASSWORD_MIN_LENGTH,
        strip=False,
        widget=forms.PasswordInput(
            attrs={"class": "dd-input", "autocomplete": "new-password"}
        ),
    )
    password_confirm = forms.CharField(
        label=_("Confirm password"),
        strip=False,
        widget=forms.PasswordInput(
            attrs={"class": "dd-input", "autocomplete": "new-password"}
        ),
    )

    def clean(self) -> dict[str, Any]:
        """Require the repeated password to match."""
        cleaned = super().clean()
        if cleaned.get("password") != cleaned.get("password_confirm"):
            self.add_error("password_confirm", _("The passwords do not match."))
        return cleaned


class CollectionUsers:
    """Queries and safe mutations for ``UserCollection`` accounts."""

    @staticmethod
    def all() -> list[UserCollection]:
        """Return every collection account with its collection count."""
        return list(
            UserCollection.objects.annotate(
                collections_total=Count("collections")
            ).order_by("username")
        )

    @staticmethod
    def get(pk: int) -> Optional[UserCollection]:
        """Return one account by id, or None."""
        return UserCollection.objects.filter(pk=pk).first()

    @staticmethod
    def delete_impact(user: UserCollection) -> dict[str, int]:
        """Count what a delete would remove with the user."""
        return {
            "collections": Collection.objects.filter(user=user).count(),
            "items": CollectionItem.objects.filter(
                collection__user=user
            ).count(),
        }

    @classmethod
    def create(cls, data: dict[str, Any]) -> UserCollection:
        """Create a collection account with a hashed password."""
        return UserCollection.objects.create(
            username=data["username"],
            email=data["email"],
            first_name=data["first_name"],
            last_name=data["last_name"],
            password_hash=make_password(data["password"]),
            is_admin=bool(data.get("is_admin")),
            is_active=bool(data.get("is_active")),
        )

    @classmethod
    def update(
        cls,
        user: UserCollection,
        data: dict[str, Any],
        acting_username: str,
    ) -> UserCollection:
        """Update an account, keeping guards and invalidating stale JWTs."""
        new_admin = bool(data.get("is_admin"))
        new_active = bool(data.get("is_active"))
        cls._guard_change(user, new_admin, new_active, acting_username)
        security_changed = (
            user.username != data["username"]
            or user.is_admin != new_admin
            or user.is_active != new_active
        )
        user.username = data["username"]
        user.email = data["email"]
        user.first_name = data["first_name"]
        user.last_name = data["last_name"]
        user.is_admin = new_admin
        user.is_active = new_active
        user.save()
        if security_changed:
            cls._invalidate_tokens(user)
        return user

    @classmethod
    def set_password(
        cls, user: UserCollection, password: str
    ) -> UserCollection:
        """Hash and store a new password, then invalidate the JWT."""
        user.password_hash = make_password(password)
        user.save(update_fields=["password_hash"])
        cls._invalidate_tokens(user)
        return user

    @classmethod
    def toggle_active(
        cls, user: UserCollection, acting_username: str
    ) -> UserCollection:
        """Flip the active flag, guarding self and the last admin."""
        new_active = not user.is_active
        cls._guard_change(user, user.is_admin, new_active, acting_username)
        user.is_active = new_active
        user.save(update_fields=["is_active"])
        cls._invalidate_tokens(user)
        return user

    @classmethod
    def delete(
        cls, user: UserCollection, acting_username: str
    ) -> None:
        """Delete an account after the self/last-admin guards."""
        cls._guard_change(user, False, False, acting_username)
        user.delete()

    @classmethod
    def _guard_change(
        cls,
        user: UserCollection,
        new_admin: bool,
        new_active: bool,
        acting_username: str,
    ) -> None:
        """Refuse changes that remove the acting admin or the last admin."""
        is_self = user.username == acting_username
        if is_self and (
            not new_active or (user.is_admin and not new_admin)
        ):
            raise UserMaintenanceError(
                _("You cannot deactivate or remove admin from your own account.")
            )
        losing_admin = user.is_admin and user.is_active and not (
            new_admin and new_active
        )
        if losing_admin:
            others = (
                UserCollection.objects.filter(
                    is_admin=True, is_active=True
                )
                .exclude(pk=user.pk)
                .exists()
            )
            if not others:
                raise UserMaintenanceError(
                    _("At least one active admin is required.")
                )

    @staticmethod
    def _invalidate_tokens(user: UserCollection) -> None:
        """Remove the user's JWT record so the frontend must sign in again."""
        UserToken.objects.filter(user=user).delete()
