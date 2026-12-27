"""Tests for the frontend's DataDesk SSO entry."""

from unittest.mock import AsyncMock, MagicMock

import pytest
import requests
from flet import UrlTarget

from core.data_desk import DataDeskEntry


class EntryTest:
    """Builds the entry with a mocked auth service and launcher."""

    @staticmethod
    def answer(ticket: str = "ticket-123", status: int = 200) -> MagicMock:
        response = MagicMock(spec=requests.Response)
        response.status_code = status
        response.json.return_value = {
            "success": status == 200,
            "data": {"ticket": ticket},
        }
        return response

    @staticmethod
    def service(response) -> MagicMock:
        service = MagicMock()
        service.data_desk_ticket = AsyncMock(return_value=response)
        return service


class TestDataDeskEntry:
    """The admin JWT is exchanged for a ticket and opened in the same tab."""

    @pytest.mark.asyncio
    async def test_open_sends_the_browser_to_the_ticket_url(self, mocker) -> None:
        service = EntryTest.service(EntryTest.answer())
        launcher = MagicMock()
        launcher.launch_url = AsyncMock()
        mocker.patch("core.data_desk.UrlLauncher", return_value=launcher)
        mocker.patch(
            "core.data_desk.DATADESK_BASE_URL", "http://localhost:8000/datadesk"
        )

        opened = await DataDeskEntry(service).open("admin-jwt")

        assert opened is True
        service.data_desk_ticket.assert_awaited_once_with("admin-jwt")
        launcher.launch_url.assert_awaited_once_with(
            "http://localhost:8000/datadesk/sso/ticket-123/",
            web_only_window_name=UrlTarget.SELF,
        )

    @pytest.mark.asyncio
    async def test_a_relative_base_builds_a_same_origin_url(self, mocker) -> None:
        service = EntryTest.service(EntryTest.answer())
        launcher = MagicMock()
        launcher.launch_url = AsyncMock()
        mocker.patch("core.data_desk.UrlLauncher", return_value=launcher)
        mocker.patch("core.data_desk.DATADESK_BASE_URL", "/datadesk")

        await DataDeskEntry(service).open("admin-jwt")

        launcher.launch_url.assert_awaited_once_with(
            "/datadesk/sso/ticket-123/",
            web_only_window_name=UrlTarget.SELF,
        )

    @pytest.mark.asyncio
    async def test_a_refused_ticket_does_not_navigate(self, mocker) -> None:
        service = EntryTest.service(EntryTest.answer(status=403))
        launcher = MagicMock()
        launcher.launch_url = AsyncMock()
        mocker.patch("core.data_desk.UrlLauncher", return_value=launcher)

        assert await DataDeskEntry(service).open("admin-jwt") is False
        launcher.launch_url.assert_not_awaited()

    @pytest.mark.asyncio
    async def test_a_network_error_does_not_navigate(self, mocker) -> None:
        service = EntryTest.service(None)
        launcher = MagicMock()
        launcher.launch_url = AsyncMock()
        mocker.patch("core.data_desk.UrlLauncher", return_value=launcher)

        assert await DataDeskEntry(service).open("admin-jwt") is False
        launcher.launch_url.assert_not_awaited()

    @pytest.mark.asyncio
    async def test_an_answer_without_ticket_does_not_navigate(self, mocker) -> None:
        service = EntryTest.service(EntryTest.answer(ticket=""))
        launcher = MagicMock()
        launcher.launch_url = AsyncMock()
        mocker.patch("core.data_desk.UrlLauncher", return_value=launcher)

        assert await DataDeskEntry(service).open("admin-jwt") is False
        launcher.launch_url.assert_not_awaited()
