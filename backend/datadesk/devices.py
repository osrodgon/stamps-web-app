"""Browser device checks for DataDesk."""

from __future__ import annotations

import re

from django.http import HttpRequest

MOBILE_USER_AGENT = re.compile(
    r"(Mobi|Android|iPhone|iPad|iPod|Windows Phone|BlackBerry|Opera Mini|IEMobile)",
    re.IGNORECASE,
)


class MobileClient:
    """Tells whether a request comes from a phone or tablet browser."""

    @classmethod
    def is_mobile(cls, request: HttpRequest) -> bool:
        """Return True for a mobile User-Agent or client hint."""
        if request.headers.get("Sec-CH-UA-Mobile") == "?1":
            return True
        user_agent = request.headers.get("User-Agent", "")
        return MOBILE_USER_AGENT.search(user_agent) is not None
