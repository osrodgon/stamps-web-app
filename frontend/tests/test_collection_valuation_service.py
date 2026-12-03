"""Unit tests for the collection valuation service (plan V4).

The HTTP call is mocked; what matters is the URL, the JWT and that the response
comes back untouched.
"""

from unittest.mock import AsyncMock, MagicMock, patch

import pytest
import requests

from core.urls import URLs
from services.collection_valuation_service import CollectionValuationService

TOKEN = "header.payload.signature"


class ServiceTest:
    """Fixtures shared by the tests below."""

    @pytest.fixture
    def service(self) -> CollectionValuationService:
        return CollectionValuationService(TOKEN)

    @pytest.fixture
    def response(self) -> MagicMock:
        response = MagicMock(spec=requests.Response)
        response.status_code = 200
        return response


class TestSummary(ServiceTest):
    async def test_it_calls_the_collection_valuation_url(self, service, response):
        with patch.object(
            service, "_make_request", new_callable=AsyncMock, return_value=response
        ) as mock_request:
            result = await service.summary(7)

        call = mock_request.call_args[1]
        assert result is response
        assert call["request_type"] == service.GET
        assert call["url"] == f"{URLs.Backend.collections}7/valuation/"

    async def test_it_sends_the_jwt(self, service, response):
        with patch.object(
            service, "_make_request", new_callable=AsyncMock, return_value=response
        ) as mock_request:
            await service.summary(7)

        assert mock_request.call_args[1]["headers"] == {
            "Authorization": f"JWT {TOKEN}"
        }

    async def test_a_network_error_is_none(self, service):
        with patch.object(
            service, "_make_request", new_callable=AsyncMock, return_value=None
        ):
            assert await service.summary(7) is None
