"""The edit/view mode preference and its storage adapter.

View mode is the default: the collection screens are readable without editing
controls until the user turns edit mode on. The choice is kept locally in
`SharedPreferences` under `stamps_app.edit_mode`, loaded before the first route
is built, and reset to view on logout.
"""

from __future__ import annotations

from typing import Callable, Optional

import flet as ft

from settings import EDIT_MODE


class EditModeStorage:
    """Persist the edit-mode flag (local adapter; an API adapter can replace it)."""

    KEY: str = EDIT_MODE

    async def load(self, prefs: ft.SharedPreferences) -> bool:
        """Read the stored mode, defaulting to view mode.

        Args:
            prefs: the browser preferences store.

        Returns:
            True only when edit mode was explicitly stored as on.
        """
        try:
            stored = await prefs.get(self.KEY)
        except Exception:
            return False
        return bool(stored)

    async def save(self, enabled: bool, prefs: ft.SharedPreferences) -> None:
        """Write the mode to the browser preferences.

        Args:
            enabled: whether edit mode is on.
            prefs: the browser preferences store.
        """
        await prefs.set(self.KEY, bool(enabled))

    async def reset(self, prefs: ft.SharedPreferences) -> None:
        """Remove the stored mode so the next load starts in view mode.

        Args:
            prefs: the browser preferences store.
        """
        await prefs.remove(self.KEY)


class EditMode:
    """Process-wide edit/view mode state with listeners for active screens."""

    #: The running session's mode; starts in view mode.
    is_editing: bool = False

    _storage: EditModeStorage = EditModeStorage()
    _listeners: list[Callable[[bool], None]] = []

    @classmethod
    async def load(
        cls, prefs: Optional[ft.SharedPreferences] = None
    ) -> bool:
        """Load the persisted mode before the first route is built.

        Args:
            prefs: optional preferences store; a new one is created if omitted.

        Returns:
            The loaded mode, False (view mode) when nothing is stored.
        """
        store = prefs or ft.SharedPreferences()
        try:
            cls.is_editing = bool(await cls._storage.load(store))
        except Exception:
            cls.is_editing = False
        return cls.is_editing

    @classmethod
    async def set(
        cls, enabled: bool, prefs: Optional[ft.SharedPreferences] = None
    ) -> bool:
        """Persist and apply the mode, notifying listeners on a change.

        Args:
            enabled: whether edit mode is on.
            prefs: optional preferences store; a new one is created if omitted.

        Returns:
            The stored boolean value.
        """
        value = bool(enabled)
        store = prefs or ft.SharedPreferences()
        await cls._storage.save(value, store)
        cls._apply(value)
        return value

    @classmethod
    async def reset(
        cls, prefs: Optional[ft.SharedPreferences] = None
    ) -> None:
        """Forget the stored mode and return the session to view mode.

        Args:
            prefs: optional preferences store; a new one is created if omitted.
        """
        store = prefs or ft.SharedPreferences()
        try:
            await cls._storage.reset(store)
        except Exception:
            pass
        cls._apply(False)

    @classmethod
    def set_storage(cls, storage: EditModeStorage) -> None:
        """Install the storage adapter used by load/set/reset."""
        cls._storage = storage

    @classmethod
    def subscribe(cls, listener: Callable[[bool], None]) -> None:
        """Register a callback called with the new mode when it changes."""
        if listener not in cls._listeners:
            cls._listeners.append(listener)

    @classmethod
    def unsubscribe(cls, listener: Callable[[bool], None]) -> None:
        """Remove a previously registered listener."""
        if listener in cls._listeners:
            cls._listeners.remove(listener)

    @classmethod
    def clear(cls) -> None:
        """Reset the in-memory state, listeners and storage; tests use it."""
        cls.is_editing = False
        cls._listeners.clear()
        cls._storage = EditModeStorage()

    @classmethod
    def _apply(cls, value: bool) -> None:
        """Update the in-memory mode and notify listeners when it changed."""
        changed = cls.is_editing != value
        cls.is_editing = value
        if changed:
            for listener in list(cls._listeners):
                listener(value)
