"""Browser entry into DataDesk for admin users.

The frontend authenticates UserCollection accounts with a JWT; DataDesk keeps
its own Django session. This class exchanges the admin's JWT for a one-time
ticket on DataDesk and sends the browser to the ticket URL in the same tab.
"""

from __future__ import annotations

from typing import Optional

import requests
from flet import UrlLauncher, UrlTarget

from core.base_ui import BaseUI
from services.auth_service import AuthService
from settings import DATADESK_BASE_URL


class DataDeskEntry(BaseUI):
    """Opens DataDesk for an admin with a one-time SSO ticket."""

    def __init__(self, service: Optional[AuthService] = None) -> None:
        """Take the auth service, or build the default one."""
        super().__init__()
        self._service: AuthService = service or AuthService()

    async def open(self, token: str) -> bool:
        """Ask for a ticket and navigate the browser to DataDesk.

        Args:
            token: the admin's JWT from the frontend login.

        Returns:
            True when the browser was sent to DataDesk, False otherwise.
        """
        response = await self._service.data_desk_ticket(token)
        if response is None or response.status_code != requests.codes.ok:
            self.log.error("DataDesk SSO ticket request failed.")
            return False

        ticket = self._ticket(response)
        if not ticket:
            self.log.error("DataDesk SSO response carried no ticket.")
            return False

        await UrlLauncher().launch_url(
            self.entry_url(ticket),
            web_only_window_name=UrlTarget.SELF,
        )
        self.log.debug("Browser sent to DataDesk.")
        return True

    @staticmethod
    def entry_url(ticket: str) -> str:
        """Build the browser URL for the ticket from the configured base."""
        return f"{DATADESK_BASE_URL}/sso/{ticket}/"

    @staticmethod
    def _ticket(response: requests.Response) -> str:
        """Reads the ticket from the backend's envelope."""
        try:
            data = response.json().get("data") or {}
            return str(data.get("ticket") or "")
        except (ValueError, AttributeError):
            return ""
