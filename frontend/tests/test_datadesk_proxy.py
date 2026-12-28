"""Tests for the frontend's DataDesk reverse proxy."""

from typing import Any

import httpx
import pytest
from starlette.applications import Starlette
from starlette.responses import PlainTextResponse
from starlette.routing import Route

from core.datadesk_proxy import DataDeskProxy, FrontendApp

BACKEND = "http://stamps-backend:8000"


class Stream(httpx.AsyncByteStream):
    """A reusable async body for mocked streaming responses."""

    def __init__(self, content: bytes) -> None:
        self._content = content

    async def __aiter__(self):
        yield self._content

    async def aclose(self) -> None:
        """Nothing to close."""


class Backend:
    """A fake backend recording requests and returning a canned response."""

    def __init__(self, response: httpx.Response | None = None) -> None:
        self.calls: list[httpx.Request] = []
        self._response = response or httpx.Response(
            200,
            headers=[
                ("content-type", "text/html; charset=utf-8"),
                ("set-cookie", "sessionid=abc; Path=/; HttpOnly"),
                ("set-cookie", "csrftoken=xyz; Path=/"),
            ],
            stream=Stream(b"<html>DataDesk</html>"),
        )

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.calls.append(request)
        return self._response


def build_app(proxy: DataDeskProxy) -> Any:
    """Wrap a tiny fallback app with the proxy routes."""
    async def fallback(request):
        return PlainTextResponse("flet")

    flet_app = Starlette(routes=[Route("/{path:path}", fallback)])
    return FrontendApp(flet_app, proxy=proxy).build()


class ProxyTest:
    """Build a proxy over a mocked HTTP transport."""

    @staticmethod
    def client(backend: Backend) -> httpx.AsyncClient:
        return httpx.AsyncClient(transport=httpx.MockTransport(backend))


class TestDataDeskProxy(ProxyTest):
    """The proxy preserves paths, cookies, headers and redirects."""

    @pytest.mark.asyncio
    async def test_get_forwards_path_query_cookies_and_host(self) -> None:
        backend = Backend()
        proxy = DataDeskProxy(BACKEND, client=self.client(backend))
        app = build_app(proxy)

        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app),
            base_url="http://localhost:8080",
        ) as client:
            response = await client.get(
                "/datadesk/login/?next=%2Fdatadesk%2F",
                headers={
                    "Cookie": "sessionid=abc; csrftoken=xyz",
                    "Origin": "http://localhost:8080",
                    "Accept": "text/html",
                },
            )

        sent = backend.calls[0]
        assert sent.url.path == "/datadesk/login/"
        assert sent.url.query == b"next=%2Fdatadesk%2F"
        assert sent.headers["cookie"] == "sessionid=abc; csrftoken=xyz"
        assert sent.headers["origin"] == "http://localhost:8080"
        assert sent.headers["host"] == "localhost:8080"
        assert sent.headers["x-forwarded-proto"] == "http"
        assert response.status_code == 200
        assert "DataDesk" in response.text
        assert response.headers.get_list("set-cookie") == [
            "sessionid=abc; Path=/; HttpOnly",
            "csrftoken=xyz; Path=/",
        ]

    @pytest.mark.asyncio
    async def test_post_forwards_form_body_and_csrf(self) -> None:
        backend = Backend()
        proxy = DataDeskProxy(BACKEND, client=self.client(backend))
        app = build_app(proxy)

        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app),
            base_url="http://localhost:8080",
        ) as client:
            response = await client.post(
                "/datadesk/users/new/",
                data={"username": "alice", "csrfmiddlewaretoken": "token"},
                headers={
                    "Cookie": "csrftoken=token",
                    "Origin": "http://localhost:8080",
                    "HX-Request": "true",
                },
            )

        sent = backend.calls[0]
        assert sent.method == "POST"
        assert sent.headers["content-type"] == (
            "application/x-www-form-urlencoded"
        )
        assert b"username=alice" in sent.content
        assert sent.headers["hx-request"] == "true"
        assert sent.headers["cookie"] == "csrftoken=token"
        assert response.status_code == 200

    @pytest.mark.asyncio
    async def test_static_datadesk_assets_are_proxied(self) -> None:
        backend = Backend(
            httpx.Response(
                200,
                headers={"content-type": "text/css"},
                stream=Stream(b"body {}"),
            )
        )
        proxy = DataDeskProxy(BACKEND, client=self.client(backend))
        app = build_app(proxy)

        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app),
            base_url="http://localhost:8080",
        ) as client:
            response = await client.get("/static/datadesk/datadesk.css")

        assert backend.calls[0].url.path == "/static/datadesk/datadesk.css"
        assert response.text == "body {}"

    @pytest.mark.asyncio
    async def test_absolute_backend_redirects_become_relative(self) -> None:
        backend = Backend(
            httpx.Response(
                302,
                headers={
                    "location": f"{BACKEND}/datadesk/",
                    "set-cookie": "sessionid=new; Path=/",
                },
                stream=Stream(b""),
            )
        )
        proxy = DataDeskProxy(BACKEND, client=self.client(backend))
        app = build_app(proxy)

        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app),
            base_url="http://localhost:8080",
        ) as client:
            response = await client.get(
                "/datadesk/sso/ticket/", follow_redirects=False
            )

        assert response.status_code == 302
        assert response.headers["location"] == "/datadesk/"
        assert response.headers["set-cookie"] == "sessionid=new; Path=/"

    @pytest.mark.asyncio
    async def test_other_paths_still_fall_back_to_flet(self) -> None:
        backend = Backend()
        proxy = DataDeskProxy(BACKEND, client=self.client(backend))
        app = build_app(proxy)

        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app),
            base_url="http://localhost:8080",
        ) as client:
            response = await client.get("/login")

        assert response.status_code == 200
        assert response.text == "flet"
        assert backend.calls == []

    @pytest.mark.asyncio
    async def test_backend_connection_error_returns_502(self) -> None:
        def fail(request: httpx.Request) -> httpx.Response:
            raise httpx.ConnectError("down")

        proxy = DataDeskProxy(
            BACKEND,
            client=httpx.AsyncClient(transport=httpx.MockTransport(fail)),
        )
        app = build_app(proxy)

        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app),
            base_url="http://localhost:8080",
        ) as client:
            response = await client.get("/datadesk/")

        assert response.status_code == 502
        assert "unavailable" in response.text
