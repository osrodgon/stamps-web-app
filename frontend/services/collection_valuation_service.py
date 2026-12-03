"""The valuation of one collection, asked with the user's JWT (plan V4).

The collection screen reads the summary when it loads; the two paginated lists
arrive in V5.
"""

from __future__ import annotations

import requests

from core.urls import URLs
from services.base_service import BaseService


class CollectionValuationService(BaseService):
    """Service for the catalogue value of one collection.

    Public methods:
        summary: The value, paid price, difference and coverage of the collection.
    """

    def __init__(self, token: str) -> None:
        """Take the user's JWT.

        Args:
            token: the token the login returned, sent as `Authorization: JWT`.
        """
        super().__init__()
        self._token: str = token

    @property
    def _auth_headers(self) -> dict[str, str]:
        """The header these endpoints accept, built from the token."""
        return {"Authorization": f"JWT {self._token}"}

    async def summary(self, collection_id: int) -> requests.Response | None:
        """Fetch the valuation summary of a collection.

        Args:
            collection_id: the collection to value.

        Returns:
            Raw requests.Response with the summary, or None on a network error.
        """
        return await self._make_request(
            request_type=self.GET,
            url=f"{URLs.Backend.collections}{collection_id}/valuation/",
            headers=self._auth_headers,
        )
