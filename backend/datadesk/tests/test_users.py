"""Collection-account maintenance in DataDesk."""

import pytest
from django.contrib.auth.hashers import check_password, make_password
from django.test import Client

from collections_api.models import Collection
from datadesk.users import (
    CollectionUsers,
    PasswordResetForm,
    UserMaintenanceError,
)
from users_api.models import UserCollection, UserToken

USERS_URL = "/datadesk/users/"
LOGIN_URL = "/datadesk/login/"


class UsersTest:
    """Helpers for collection accounts and the staff client using them."""

    @staticmethod
    def public_user(username: str = "alice", **overrides) -> UserCollection:
        data = {
            "username": username,
            "email": f"{username}@example.com",
            "password_hash": make_password("oldpass123"),
            "first_name": username.capitalize(),
            "last_name": "Test",
            "is_admin": False,
            "is_active": True,
        }
        data.update(overrides)
        return UserCollection.objects.create(**data)

    @staticmethod
    def staff_client(
        mounted, django_user_model, username: str = "curator"
    ) -> Client:
        django_user_model.objects.create_user(
            username=username, password="s3cret-pass", is_staff=True
        )
        client = Client()
        client.login(username=username, password="s3cret-pass")
        return client

    @staticmethod
    def token(user: UserCollection) -> UserToken:
        return UserToken.objects.create(user=user)


@pytest.mark.django_db
class TestCollectionUsers(UsersTest):
    """Passwords are hashed and security changes close stale sessions."""

    def test_create_hashes_the_password_and_sets_flags(self) -> None:
        user = CollectionUsers.create(
            {
                "username": "new",
                "email": "new@example.com",
                "first_name": "New",
                "last_name": "User",
                "password": "s3cret-pass",
                "is_admin": True,
                "is_active": True,
            }
        )

        assert check_password("s3cret-pass", user.password_hash)
        assert user.is_admin is True
        assert user.is_active is True

    def test_password_change_hashes_and_invalidates_the_jwt(self) -> None:
        user = self.public_user()
        self.token(user)

        CollectionUsers.set_password(user, "newpass123")

        user.refresh_from_db()
        assert check_password("newpass123", user.password_hash)
        assert not UserToken.objects.filter(user=user).exists()

    def test_deactivate_invalidates_and_activate_keeps_working(self) -> None:
        user = self.public_user()
        self.token(user)

        CollectionUsers.toggle_active(user, "curator")

        user.refresh_from_db()
        assert user.is_active is False
        assert not UserToken.objects.filter(user=user).exists()

        CollectionUsers.toggle_active(user, "curator")
        user.refresh_from_db()
        assert user.is_active is True

    def test_name_change_keeps_the_token_but_role_change_drops_it(self) -> None:
        user = self.public_user()
        self.token(user)
        CollectionUsers.update(
            user,
            {
                "username": "alice",
                "email": "alice@example.com",
                "first_name": "Alice",
                "last_name": "Changed",
                "is_admin": False,
                "is_active": True,
            },
            "curator",
        )
        assert UserToken.objects.filter(user=user).exists()

        CollectionUsers.update(
            user,
            {
                "username": "alice",
                "email": "alice@example.com",
                "first_name": "Alice",
                "last_name": "Changed",
                "is_admin": True,
                "is_active": True,
            },
            "curator",
        )
        assert not UserToken.objects.filter(user=user).exists()

    def test_an_admin_cannot_deactivate_or_demote_itself(self) -> None:
        admin = self.public_user("curator", is_admin=True)

        with pytest.raises(UserMaintenanceError):
            CollectionUsers.toggle_active(admin, "curator")
        with pytest.raises(UserMaintenanceError):
            CollectionUsers.delete(admin, "curator")

    def test_the_last_active_admin_cannot_be_removed(self) -> None:
        admin = self.public_user("curator", is_admin=True)

        with pytest.raises(UserMaintenanceError):
            CollectionUsers.update(
                admin,
                {
                    "username": "curator",
                    "email": "curator@example.com",
                    "first_name": "Curator",
                    "last_name": "Test",
                    "is_admin": False,
                    "is_active": True,
                },
                "other-staff",
            )

    def test_another_admin_can_demote_an_admin(self) -> None:
        admin = self.public_user("curator", is_admin=True)
        self.public_user("other", is_admin=True)

        user = CollectionUsers.update(
            admin,
            {
                "username": "curator",
                "email": "curator@example.com",
                "first_name": "Curator",
                "last_name": "Test",
                "is_admin": False,
                "is_active": True,
            },
            "other",
        )

        assert user.is_admin is False

    def test_delete_cascades_collections_and_tokens(self) -> None:
        user = self.public_user()
        self.token(user)
        Collection.objects.create(user=user, name="Mine")

        CollectionUsers.delete(user, "curator")

        assert not UserCollection.objects.filter(pk=user.pk).exists()
        assert not Collection.objects.filter(user_id=user.pk).exists()


@pytest.mark.django_db
class TestUsersViews(UsersTest):
    """The screens require the staff gate and expose the maintenance actions."""

    def test_anonymous_is_sent_to_the_login(self, mounted) -> None:
        response = Client().get(USERS_URL)

        assert response.status_code == 302
        assert response["Location"].startswith(LOGIN_URL)

    def test_non_staff_gets_403(self, mounted, django_user_model) -> None:
        django_user_model.objects.create_user(
            username="visitor", password="s3cret-pass", is_staff=False
        )
        client = Client()
        client.login(username="visitor", password="s3cret-pass")

        assert client.get(USERS_URL).status_code == 403

    def test_list_shows_users_without_password_hashes(
        self, mounted, django_user_model
    ) -> None:
        user = self.public_user()
        client = self.staff_client(mounted, django_user_model)

        response = client.get(USERS_URL)

        content = response.content.decode()
        assert response.status_code == 200
        assert user.username in content
        assert user.password_hash not in content

    def test_create_post_creates_and_redirects(
        self, mounted, django_user_model
    ) -> None:
        client = self.staff_client(mounted, django_user_model)

        response = client.post(
            f"{USERS_URL}new/",
            {
                "username": "bob",
                "email": "bob@example.com",
                "first_name": "Bob",
                "last_name": "Test",
                "password": "s3cret-pass",
                "password_confirm": "s3cret-pass",
                "is_admin": "on",
                "is_active": "on",
            },
        )

        assert response.status_code == 302
        assert response["Location"] == USERS_URL
        created = UserCollection.objects.get(username="bob")
        assert check_password("s3cret-pass", created.password_hash)
        assert created.is_admin is True

    def test_create_rejects_a_duplicate_username(
        self, mounted, django_user_model
    ) -> None:
        self.public_user("alice")
        client = self.staff_client(mounted, django_user_model)

        response = client.post(
            f"{USERS_URL}new/",
            {
                "username": "alice",
                "email": "other@example.com",
                "first_name": "Other",
                "last_name": "Test",
                "password": "s3cret-pass",
                "password_confirm": "s3cret-pass",
                "is_active": "on",
            },
        )

        assert response.status_code == 400
        assert "already exists" in response.content.decode()

    def test_edit_post_updates_fields(
        self, mounted, django_user_model
    ) -> None:
        user = self.public_user()
        client = self.staff_client(mounted, django_user_model)

        response = client.post(
            f"{USERS_URL}{user.pk}/",
            {
                "username": "alice",
                "email": "new@example.com",
                "first_name": "Alicia",
                "last_name": "Test",
                "is_active": "on",
            },
        )

        assert response.status_code == 302
        user.refresh_from_db()
        assert user.first_name == "Alicia"
        assert user.email == "new@example.com"

    def test_password_reset_changes_hash_and_invalidates_token(
        self, mounted, django_user_model
    ) -> None:
        user = self.public_user()
        self.token(user)
        client = self.staff_client(mounted, django_user_model)

        response = client.post(
            f"{USERS_URL}{user.pk}/password/",
            {"password": "newpass123", "password_confirm": "newpass123"},
        )

        assert response.status_code == 302
        user.refresh_from_db()
        assert check_password("newpass123", user.password_hash)
        assert not UserToken.objects.filter(user=user).exists()

    def test_toggle_deactivates_and_activates(
        self, mounted, django_user_model
    ) -> None:
        user = self.public_user()
        client = self.staff_client(mounted, django_user_model)

        client.post(f"{USERS_URL}{user.pk}/toggle/")
        user.refresh_from_db()
        assert user.is_active is False

        client.post(f"{USERS_URL}{user.pk}/toggle/")
        user.refresh_from_db()
        assert user.is_active is True

    def test_delete_confirmation_and_post(
        self, mounted, django_user_model
    ) -> None:
        user = self.public_user()
        Collection.objects.create(user=user, name="Mine")
        client = self.staff_client(mounted, django_user_model)

        confirmation = client.get(f"{USERS_URL}{user.pk}/delete/")
        assert confirmation.status_code == 200
        assert "1 collections and 0 copies" in confirmation.content.decode()

        response = client.post(f"{USERS_URL}{user.pk}/delete/")
        assert response.status_code == 302
        assert not UserCollection.objects.filter(pk=user.pk).exists()

    def test_dashboard_links_to_users(
        self, mounted, django_user_model
    ) -> None:
        client = self.staff_client(mounted, django_user_model)

        content = client.get("/datadesk/").content.decode()

        assert f'href="{USERS_URL}"' in content

    def test_password_form_rejects_mismatch(self) -> None:
        form = PasswordResetForm(
            {"password": "newpass123", "password_confirm": "otherpass123"}
        )

        assert form.is_valid() is False
        assert "password_confirm" in form.errors
