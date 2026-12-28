"""DataDesk screens for collection-account maintenance."""

from __future__ import annotations

from typing import Any

from django.contrib import messages
from django.http import HttpRequest, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.translation import gettext_lazy as _
from django.views import View
from django.views.generic import TemplateView

from datadesk.mixins import DataDeskAccessMixin
from datadesk.users import (
    CollectionUsers,
    NewUserForm,
    PasswordResetForm,
    UserFieldsForm,
    UserMaintenanceError,
)
from users_api.models import UserCollection

USERS_TEMPLATE = "datadesk/users.html"
FORM_TEMPLATE = "datadesk/user_form.html"
PASSWORD_TEMPLATE = "datadesk/user_password.html"
DELETE_TEMPLATE = "datadesk/user_delete.html"


class UsersView(DataDeskAccessMixin, TemplateView):
    """Lists collection accounts with their maintenance actions."""

    template_name = USERS_TEMPLATE

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        """Add every account and its collection count."""
        context = super().get_context_data(**kwargs)
        context["users"] = CollectionUsers.all()
        return context


class UserNewView(DataDeskAccessMixin, View):
    """Creates one collection account."""

    def get(self, request: HttpRequest) -> HttpResponse:
        """Show the empty form."""
        return self._render(request, NewUserForm())

    def post(self, request: HttpRequest) -> HttpResponse:
        """Validate and create the account."""
        form = NewUserForm(request.POST)
        if not form.is_valid():
            return self._render(request, form, status=400)
        CollectionUsers.create(form.cleaned_data)
        messages.success(request, _("User created."))
        return redirect("datadesk:users")

    @staticmethod
    def _render(
        request: HttpRequest, form: NewUserForm, status: int = 200
    ) -> HttpResponse:
        """Render the create form."""
        return render(
            request,
            FORM_TEMPLATE,
            {
                "form": form,
                "heading": _("New user"),
                "submit_label": _("Create user"),
                "is_new": True,
            },
            status=status,
        )


class UserEditView(DataDeskAccessMixin, View):
    """Edits an account's details and flags."""

    def get(self, request: HttpRequest, pk: int) -> HttpResponse:
        """Show the account's current fields."""
        user = get_object_or_404(UserCollection, pk=pk)
        return self._render(request, user, UserFieldsForm(user=user))

    def post(self, request: HttpRequest, pk: int) -> HttpResponse:
        """Save the account's fields, refusing unsafe removals."""
        user = get_object_or_404(UserCollection, pk=pk)
        form = UserFieldsForm(request.POST, user=user)
        if not form.is_valid():
            return self._render(request, user, form, status=400)
        try:
            CollectionUsers.update(
                user, form.cleaned_data, request.user.get_username()
            )
        except UserMaintenanceError as error:
            form.add_error(None, error.message)
            return self._render(request, user, form, status=400)
        messages.success(request, _("User updated."))
        return redirect("datadesk:users")

    @staticmethod
    def _render(
        request: HttpRequest,
        user: UserCollection,
        form: Any,
        status: int = 200,
    ) -> HttpResponse:
        """Render the edit form."""
        return render(
            request,
            FORM_TEMPLATE,
            {
                "form": form,
                "user": user,
                "heading": _("Edit user"),
                "submit_label": _("Save changes"),
                "is_new": False,
            },
            status=status,
        )


class UserPasswordView(DataDeskAccessMixin, View):
    """Resets one account's password."""

    def get(self, request: HttpRequest, pk: int) -> HttpResponse:
        """Show the new-password form."""
        user = get_object_or_404(UserCollection, pk=pk)
        return self._render(request, user, PasswordResetForm())

    def post(self, request: HttpRequest, pk: int) -> HttpResponse:
        """Store the new password and invalidate the old JWT."""
        user = get_object_or_404(UserCollection, pk=pk)
        form = PasswordResetForm(request.POST)
        if not form.is_valid():
            return self._render(request, user, form, status=400)
        CollectionUsers.set_password(user, form.cleaned_data["password"])
        messages.success(request, _("Password changed."))
        return redirect("datadesk:users")

    @staticmethod
    def _render(
        request: HttpRequest,
        user: UserCollection,
        form: PasswordResetForm,
        status: int = 200,
    ) -> HttpResponse:
        """Render the password form."""
        return render(
            request,
            PASSWORD_TEMPLATE,
            {"form": form, "user": user},
            status=status,
        )


class UserToggleView(DataDeskAccessMixin, View):
    """Activates or deactivates one account."""

    def post(self, request: HttpRequest, pk: int) -> HttpResponse:
        """Flip the flag and return to the user list."""
        user = get_object_or_404(UserCollection, pk=pk)
        try:
            CollectionUsers.toggle_active(user, request.user.get_username())
        except UserMaintenanceError as error:
            messages.error(request, error.message)
        else:
            label = _("User activated.") if user.is_active else _("User deactivated.")
            messages.success(request, label)
        return redirect("datadesk:users")


class UserDeleteView(DataDeskAccessMixin, View):
    """Deletes one account after a warning about its collections."""

    def get(self, request: HttpRequest, pk: int) -> HttpResponse:
        """Show the confirmation with the cascade impact."""
        user = get_object_or_404(UserCollection, pk=pk)
        return self._render(request, user)

    def post(self, request: HttpRequest, pk: int) -> HttpResponse:
        """Delete the account and its collections."""
        user = get_object_or_404(UserCollection, pk=pk)
        try:
            CollectionUsers.delete(user, request.user.get_username())
        except UserMaintenanceError as error:
            messages.error(request, error.message)
            return redirect("datadesk:users")
        messages.success(request, _("User deleted."))
        return redirect("datadesk:users")

    @staticmethod
    def _render(
        request: HttpRequest, user: UserCollection
    ) -> HttpResponse:
        """Render the delete confirmation."""
        return render(
            request,
            DELETE_TEMPLATE,
            {
                "target": user,
                "impact": CollectionUsers.delete_impact(user),
            },
        )
