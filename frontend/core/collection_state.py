"""The collection list state that survives the valuation screens (V7).

The collection screen keeps its filters, sort and page. When a valuation screen
opens, that state travels in its query string, so the back link can rebuild the
same list; the two valuation tabs also carry it while switching.
"""

from __future__ import annotations

import base64
from dataclasses import dataclass
from typing import Any, Mapping, Optional
from urllib.parse import parse_qs, urlencode, urlsplit


@dataclass(frozen=True)
class CollectionListState:
    """The filters, sort and page of one collection's series list.

    Attributes:
        name: the name filter.
        year: the year or `start-end` range filter.
        sort: `date_asc`, `date_desc` or `name`.
        completion: `all`, `open` or `complete`.
        page: the page number, 1-based.
        size: the page size.
        loaded: rows already loaded in the incremental mobile list (0 on desktop).
        scroll: vertical scroll offset in pixels in the incremental list.
    """

    name: str = ""
    year: str = ""
    sort: str = "date_asc"
    completion: str = "all"
    page: int = 1
    size: int = 5
    loaded: int = 0
    scroll: int = 0

    @classmethod
    def from_route(cls, route: Optional[str]) -> "CollectionListState":
        """Reads the state carried by a route; absent values are the defaults."""
        return cls.from_query(parse_qs(urlsplit(route or "").query))

    @classmethod
    def from_query(cls, query: Mapping[str, Any]) -> "CollectionListState":
        """Reads the state from Flet's query dictionary.

        Flet keeps the query string in ``page.query`` rather than in
        ``page.route``. Values may arrive as a list (a repeated parameter) or as a
        bare string depending on the client, so both are accepted.
        """

        def first(key: str, default: str) -> str:
            value = query.get(key, default)
            if isinstance(value, (list, tuple)):
                return str(value[0]) if value else default
            return str(value) if value not in (None, "") else default

        loaded = first("loaded", "0")
        scroll = first("scroll", "0")
        return cls(
            name=first("name", ""),
            year=first("year", ""),
            sort=first("sort", "date_asc"),
            completion=first("completion", "all"),
            page=_positive(first("page", "1"), 1),
            size=_positive(first("size", "5"), 5),
            loaded=int(loaded) if loaded.isdigit() else 0,
            scroll=int(scroll) if scroll.isdigit() else 0,
        )

    @classmethod
    def from_page(cls, page: Any) -> "CollectionListState":
        """Reads the state from a Flet page.

        Flet keeps the query in the route it hands to the view in the web build,
        so the route is the first source; ``page.query`` is the fallback for
        clients that expose it separately.
        """
        route = getattr(page, "route", "")
        if urlsplit(route or "").query:
            return cls.from_route(route)
        query = getattr(page, "query", None)
        if isinstance(query, dict) and query:
            return cls.from_query(query)
        return cls.from_route(route)

    def query(self) -> dict[str, str | int]:
        """The state as query parameters, defaults included."""
        params: dict[str, str | int] = {
            "name": self.name,
            "year": self.year,
            "sort": self.sort,
            "completion": self.completion,
            "page": self.page,
            "size": self.size,
        }
        if self.loaded > 0:
            params["loaded"] = self.loaded
        if self.scroll > 0:
            params["scroll"] = self.scroll
        return params

    def collection_route(self, collection_id: int) -> str:
        """The collection screen with this state restored."""
        return f"/collections/{collection_id}?{urlencode(self.query())}"

    def valuation_route(self, collection_id: int, mode: str) -> str:
        """One valuation screen, carrying this collection state."""
        return (
            f"/collections/{collection_id}/valuation/{mode}?"
            f"{urlencode(self.query())}"
        )

    @staticmethod
    def encode_route(route: str) -> str:
        """Encode a route for a query parameter without nested `?` and `&`."""
        token = base64.urlsafe_b64encode(route.encode("utf-8")).decode("ascii")
        return token.rstrip("=")

    @staticmethod
    def decode_route(token: str) -> str:
        """Decode a route made by :meth:`encode_route`."""
        padded = token + "=" * (-len(token) % 4)
        try:
            return base64.urlsafe_b64decode(padded.encode("ascii")).decode("utf-8")
        except (ValueError, UnicodeDecodeError):
            return ""

    def year_parts(self) -> tuple[str, str]:
        """The year filter split into the two boxes' values."""
        if "-" not in self.year:
            return (self.year, "") if self.year else ("", "")
        start, end = self.year.split("-", 1)
        return start, end


def _positive(value: str, default: int) -> int:
    """A positive integer from a query value, or the default."""
    try:
        number = int(value)
    except (TypeError, ValueError):
        return default
    return number if number > 0 else default
