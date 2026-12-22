"""Unit tests for core/edit_mode.py — edit/view state and its storage adapter."""

from unittest.mock import AsyncMock, MagicMock

import pytest

from core.edit_mode import EditMode, EditModeStorage
from settings import EDIT_MODE


class TestEditModeStorage:
    """The local storage adapter persists the flag under stamps_app.edit_mode."""

    def test_the_key_is_the_documented_preference(self) -> None:
        assert EditModeStorage.KEY == "stamps_app.edit_mode"
        assert EDIT_MODE == "stamps_app.edit_mode"

    @pytest.mark.asyncio
    async def test_a_missing_value_defaults_to_view_mode(self) -> None:
        prefs = MagicMock()
        prefs.get = AsyncMock(return_value=None)

        assert await EditModeStorage().load(prefs) is False
        prefs.get.assert_awaited_once_with(EDIT_MODE)

    @pytest.mark.asyncio
    async def test_a_stored_true_is_restored(self) -> None:
        prefs = MagicMock()
        prefs.get = AsyncMock(return_value=True)

        assert await EditModeStorage().load(prefs) is True

    @pytest.mark.asyncio
    async def test_a_storage_error_defaults_to_view_mode(self) -> None:
        prefs = MagicMock()
        prefs.get = AsyncMock(side_effect=RuntimeError("storage down"))

        assert await EditModeStorage().load(prefs) is False

    @pytest.mark.asyncio
    async def test_save_writes_a_boolean(self) -> None:
        prefs = MagicMock()
        prefs.set = AsyncMock()

        await EditModeStorage().save(True, prefs)

        prefs.set.assert_awaited_once_with(EDIT_MODE, True)

    @pytest.mark.asyncio
    async def test_reset_removes_the_key(self) -> None:
        prefs = MagicMock()
        prefs.remove = AsyncMock()

        await EditModeStorage().reset(prefs)

        prefs.remove.assert_awaited_once_with(EDIT_MODE)


class TestEditMode:
    """The process-wide mode starts in view, persists and notifies listeners."""

    def test_it_starts_in_view_mode(self) -> None:
        assert EditMode.is_editing is False

    @pytest.mark.asyncio
    async def test_load_restores_the_persisted_mode(self) -> None:
        prefs = MagicMock()
        prefs.get = AsyncMock(return_value=True)

        loaded = await EditMode.load(prefs)

        assert loaded is True
        assert EditMode.is_editing is True

    @pytest.mark.asyncio
    async def test_load_defaults_to_view_mode_without_a_value(self) -> None:
        prefs = MagicMock()
        prefs.get = AsyncMock(return_value=None)

        assert await EditMode.load(prefs) is False
        assert EditMode.is_editing is False

    @pytest.mark.asyncio
    async def test_set_persists_and_updates_the_session(self) -> None:
        prefs = MagicMock()
        prefs.set = AsyncMock()

        result = await EditMode.set(True, prefs)

        assert result is True
        assert EditMode.is_editing is True
        prefs.set.assert_awaited_once_with(EDIT_MODE, True)

    @pytest.mark.asyncio
    async def test_set_notifies_listeners_only_on_a_change(self) -> None:
        prefs = MagicMock()
        prefs.set = AsyncMock()
        seen: list[bool] = []
        EditMode.subscribe(seen.append)

        await EditMode.set(True, prefs)
        await EditMode.set(True, prefs)
        await EditMode.set(False, prefs)

        assert seen == [True, False]

    @pytest.mark.asyncio
    async def test_unsubscribe_stops_notifications(self) -> None:
        prefs = MagicMock()
        prefs.set = AsyncMock()
        seen: list[bool] = []
        EditMode.subscribe(seen.append)
        EditMode.unsubscribe(seen.append)

        await EditMode.set(True, prefs)

        assert seen == []

    @pytest.mark.asyncio
    async def test_reset_removes_the_preference_and_returns_to_view(self) -> None:
        prefs = MagicMock()
        prefs.set = AsyncMock()
        prefs.remove = AsyncMock()
        seen: list[bool] = []
        EditMode.subscribe(seen.append)
        await EditMode.set(True, prefs)

        await EditMode.reset(prefs)

        assert EditMode.is_editing is False
        assert seen == [True, False]
        prefs.remove.assert_awaited_once_with(EDIT_MODE)

    @pytest.mark.asyncio
    async def test_reset_returns_to_view_even_if_storage_fails(self) -> None:
        prefs = MagicMock()
        prefs.remove = AsyncMock(side_effect=RuntimeError("storage down"))
        EditMode.is_editing = True

        await EditMode.reset(prefs)

        assert EditMode.is_editing is False

    @pytest.mark.asyncio
    async def test_a_future_storage_adapter_can_replace_the_local_one(self) -> None:
        storage = MagicMock()
        storage.load = AsyncMock(return_value=True)
        storage.save = AsyncMock()
        storage.reset = AsyncMock()
        EditMode.set_storage(storage)
        prefs = MagicMock()

        await EditMode.load(prefs)
        await EditMode.set(False, prefs)
        await EditMode.reset(prefs)

        storage.load.assert_awaited_once_with(prefs)
        storage.save.assert_awaited_once_with(False, prefs)
        storage.reset.assert_awaited_once_with(prefs)
        assert EditMode.is_editing is False

    def test_clear_restores_the_defaults(self) -> None:
        EditMode.is_editing = True
        EditMode.subscribe(MagicMock())

        EditMode.clear()

        assert EditMode.is_editing is False
        assert EditMode._listeners == []
