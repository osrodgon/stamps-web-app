"""The parameterised routes of the Flet app (plan step B3).

`ROUTE_HANDLERS` in `main.py` is an exact-match dict, which is enough for `/login` or
`/collections` but not for `/collections/7`. This class holds the routes that carry an
id and builds their view, so the table stays exact and a new screen adds one pattern.
"""

from __future__ import annotations

import re
from typing import Optional

import flet as ft

from core.urls import URLs


class RouteResolver:
    """Turns a path with an id into the view that renders it."""

    #: `/collections/<id>/issues/<issue_id>` — one series and its copies.
    DETAIL = re.compile(
        rf"{re.escape(URLs.Frontend.collections)}/(?P<collection_id>\d+)"
        rf"/issues/(?P<issue_id>\d+)"
    )
    #: `/collections/<id>` — the series of one collection.
    SERIES = re.compile(
        rf"{re.escape(URLs.Frontend.collections)}/(?P<collection_id>\d+)"
    )

    @classmethod
    def detail_ids(cls, route: str) -> Optional[tuple[int, int]]:
        """The collection and series a detail path names, or None.

        The screen also asks this to know whether a route change belongs to it:
        moving between the series of one collection is a change of parameter,
        not a change of screen.

        Args:
            route: the path Flet received.

        Returns:
            A ``(collection_id, issue_id)`` pair, or None for any other path.
        """
        detail = cls.DETAIL.fullmatch(route)
        if detail is None:
            return None
        return (
            int(detail.group("collection_id")),
            int(detail.group("issue_id")),
        )

    @classmethod
    def view(cls, route: str, page: ft.Page) -> Optional[ft.View]:
        """Return the view for a parameterised route, or None.

        Args:
            route: the path Flet received.
            page: the Flet page the view is built on.

        Returns:
            The view, or None when the path has no ids this class knows.
        """
        # Imported here: the screens import this class to parse their own route,
        # so importing them at the top would close the circle.
        from pages.collection.collection_issue_page import CollectionIssuePage
        from pages.collection.collection_series_page import CollectionSeriesPage

        detail = cls.detail_ids(route)
        if detail is not None:
            return CollectionIssuePage(page, detail[0], detail[1])

        series = cls.SERIES.fullmatch(route)
        if series is not None:
            return CollectionSeriesPage(page, int(series.group("collection_id")))
        return None
