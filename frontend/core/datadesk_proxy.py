"""Serve DataDesk through the frontend origin over the Docker network.

The browser cannot resolve container names such as ``stamps-backend``. The
frontend container already reaches the backend for the API, so it also forwards
DataDesk's HTML, forms, cookies and static assets through the same network.
"""

from __future__ import annotations

from typing import Any, AsyncIterator, Optional
from urllib.parse import urlsplit, urlunsplit

import httpx
from starlette.requests import Request
from starlette.responses import PlainTextResponse, Response, StreamingResponse

from flet_web.fastapi.flet_fastapi import FastAPI as FletFastAPI


class DataDeskProxy:
    """Forwards DataDesk HTTP traffic to the internal backend container."""

    METHODS = ["GET", "POST", "PUT", "PATCH", "DELETE", "HEAD", "OPTIONS"]
    HOP_HEADERS = frozenset(
        {
            "connection",
            "keep-alive",
            "proxy-authenticate",
            "proxy-authorization",
            "te",
            "trailers",
            "transfer-encoding",
            "upgrade",
        }
    )

    def __init__(
        self,
        base_url: str,
        client: Optional[httpx.AsyncClient] = None,
    ) -> None:
        """Store the internal backend URL and optional HTTP client."""
        self._base_url = base_url.rstrip("/")
        self._client = client

    def _http(self) -> httpx.AsyncClient:
        """Build the shared async client lazily."""
        if self._client is None:
            self._client = httpx.AsyncClient(
                follow_redirects=False,
                timeout=httpx.Timeout(60.0),
            )
        return self._client

    async def forward(self, request: Request) -> Response:
        """Forward one request and stream the backend's answer back."""
        target = f"{self._base_url}{request.url.path}"
        if request.url.query:
            target = f"{target}?{request.url.query}"
        headers = self._request_headers(request)
        try:
            body = await request.body()
            upstream_request = self._http().build_request(
                request.method,
                target,
                headers=headers,
                content=body,
            )
            upstream = await self._http().send(upstream_request, stream=True)
        except httpx.RequestError:
            return PlainTextResponse(
                "DataDesk is unavailable.", status_code=502
            )
        return self._response(upstream)

    def _request_headers(self, request: Request) -> dict[str, str]:
        """Copy the browser's headers, keeping cookies and CSRF context."""
        headers = {
            key: value
            for key, value in request.headers.items()
            if key.lower() not in self.HOP_HEADERS
            and key.lower() not in {"content-length", "accept-encoding"}
        }
        host = request.headers.get("host")
        if host:
            headers["host"] = host
        headers["accept-encoding"] = "identity"
        if "x-forwarded-proto" not in headers:
            headers["x-forwarded-proto"] = request.url.scheme
        return headers

    def _response(self, upstream: httpx.Response) -> Response:
        """Build a streaming response preserving multiple Set-Cookie headers."""
        response = StreamingResponse(
            self._stream(upstream),
            status_code=upstream.status_code,
        )
        raw_headers: list[tuple[bytes, bytes]] = []
        for name, value in upstream.headers.multi_items():
            lower = name.lower()
            if lower in self.HOP_HEADERS:
                continue
            if lower == "location":
                value = self._relative_location(value)
            raw_headers.append(
                (lower.encode("latin-1"), value.encode("latin-1"))
            )
        response.raw_headers = raw_headers
        return response

    async def _stream(
        self, upstream: httpx.Response
    ) -> AsyncIterator[bytes]:
        """Stream raw bytes and close the upstream response at the end."""
        try:
            async for chunk in upstream.aiter_raw():
                yield chunk
        finally:
            await upstream.aclose()

    def _relative_location(self, location: str) -> str:
        """Turn an absolute backend redirect into a same-origin path."""
        if not location.startswith(("http://", "https://")):
            return location
        parsed = urlsplit(location)
        base = urlsplit(self._base_url)
        if parsed.netloc != base.netloc:
            return location
        return urlunsplit(("", "", parsed.path, parsed.query, parsed.fragment))


class FrontendApp:
    """Combines the DataDesk proxy routes with the Flet web application."""

    def __init__(
        self,
        flet_app: Any,
        proxy: Optional[DataDeskProxy] = None,
        backend_url: str = "",
    ) -> None:
        """Keep the Flet ASGI app and build the proxy for the backend URL."""
        self._flet_app = flet_app
        self._proxy = proxy or DataDeskProxy(backend_url)

    def build(self) -> FletFastAPI:
        """Build the ASGI app: proxy routes first, Flet as the fallback."""
        app = FletFastAPI(docs_url=None, redoc_url=None, openapi_url=None)
        for path in ("/datadesk", "/datadesk/", "/datadesk/{path:path}"):
            app.add_api_route(
                path,
                self._proxy.forward,
                methods=DataDeskProxy.METHODS,
                include_in_schema=False,
            )
        app.add_api_route(
            "/static/datadesk/{path:path}",
            self._proxy.forward,
            methods=["GET", "HEAD"],
            include_in_schema=False,
        )
        app.mount("/", self._flet_app)
        return app

    def serve(self, port: int, host: str = "0.0.0.0") -> None:
        """Run the combined app with uvicorn and trusted proxy headers."""
        import uvicorn

        uvicorn.run(
            self.build(),
            host=host,
            port=port,
            proxy_headers=True,
            forwarded_allow_ips="*",
        )
