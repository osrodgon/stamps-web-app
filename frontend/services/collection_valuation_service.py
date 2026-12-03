"""The valuation of one collection, asked with the user's JWT (plan V4, V5).

The collection screen reads the summary when it loads; the two paginated lists are
requested when the valuation card is opened and again whenever a page changes.
"""

from __future__ import annotations

from urllib.parse import urlencode

import requests

from core.urls import URLs
from services.base_service import BaseService


class CollectionValuationService(BaseService):
    """Service for the catalogue value of one collection.

    Public methods:
        summary:     The value, paid price, difference and coverage of the collection.
        series_page: One page of the series, by value.
        stamps_page: One page of the individual copies, by value.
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

    async def series_page(
        self,
        collection_id: int,
        page: int,
        page_size: int,
    ) -> requests.Response | None:
        """Fetch one page of the collection's series, ordered by value.

        Args:
            collection_id: the collection to value.
            page: page number, 1-based.
            page_size: series per page; 0 means all.

        Returns:
            Raw requests.Response with `series` and `pagination`, or None on a
            network error.
        """
        params = {"page": page, "pageSize": page_size}
        url = (
            f"{URLs.Backend.collections}{collection_id}/valuation/series/"
            f"?{urlencode(params)}"
        )
        return await self._make_request(
            request_type=self.GET,
            url=url,
            headers=self._auth_headers,
        )

    async def stamps_page(
        self,
        collection_id: int,
        page: int,
        page_size: int,
    ) -> requests.Response | None:
        """Fetch one page of the collection's individual copies, by value.

        Args:
            collection_id: the collection to value.
            page: page number, 1-based.
            page_size: stamps per page; 0 means all.

        Returns:
            Raw requests.Response with `stamps` and `pagination`, or None on a
            network error.
        """
        params = {"page": page, "pageSize": page_size}
        url = (
            f"{URLs.Backend.collections}{collection_id}/valuation/stamps/"
            f"?{urlencode(params)}"
        )
        return await self._make_request(
            request_type=self.GET,
            url=url,
            headers=self._auth_headers,
        )
