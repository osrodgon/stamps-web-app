"""Shared fixtures for frontend unit tests."""

import pytest

from core.collection_names import CollectionNames
from core.edit_mode import EditMode


@pytest.fixture(autouse=True)
def clean_collection_names():
    """The name cache lives for the life of the process; each test starts empty."""
    CollectionNames.clear()
    yield
    CollectionNames.clear()


@pytest.fixture(autouse=True)
def clean_edit_mode():
    """The edit-mode flag is process-wide; each test starts in view mode."""
    EditMode.clear()
    yield
    EditMode.clear()


@pytest.fixture
def valid_email() -> str:
    """Return a valid email address for testing."""
    return "user@example.com"


@pytest.fixture
def invalid_email() -> str:
    """Return an invalid email address for testing."""
    return "invalid-email"


@pytest.fixture
def strong_password() -> str:
    """Return a password that meets all strength requirements."""
    return "SecurePass1!"


@pytest.fixture
def weak_password() -> str:
    """Return a password that fails strength requirements."""
    return "weak"
