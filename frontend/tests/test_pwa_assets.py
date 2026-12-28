"""Tests for the installable web app shell served from ``frontend/assets``."""

from __future__ import annotations

import json
import struct
from pathlib import Path

from settings import ASSETS_DIR, APP_NAME


class PwaFiles:
    """Reads the files Flet copies into the web root at startup."""

    ROOT: Path = Path(ASSETS_DIR)

    @classmethod
    def manifest(cls) -> dict:
        return json.loads((cls.ROOT / "manifest.json").read_text("utf-8"))

    @classmethod
    def index(cls) -> str:
        return (cls.ROOT / "index.html").read_text("utf-8")

    @classmethod
    def service_worker(cls) -> str:
        return (cls.ROOT / "service-worker.js").read_text("utf-8")

    @classmethod
    def png_size(cls, relative: str) -> tuple[int, int]:
        data = (cls.ROOT / relative).read_bytes()
        assert data[:8] == b"\x89PNG\r\n\x1a\n"
        width, height = struct.unpack(">II", data[16:24])
        return width, height


class TestManifest:
    """The manifest names the app and offers the icons installers ask for."""

    def test_it_uses_the_app_brand_and_standalone_display(self) -> None:
        manifest = PwaFiles.manifest()

        assert manifest["name"] == APP_NAME == "Coleccionables"
        assert manifest["short_name"] == "Coleccionables"
        assert manifest["start_url"] == "/"
        assert manifest["scope"] == "/"
        assert manifest["display"] == "standalone"
        assert manifest["theme_color"] == "#1e2b3c"
        assert manifest["background_color"] == "#f0f4f8"

    def test_it_declares_any_and_maskable_icons_in_both_sizes(self) -> None:
        icons = PwaFiles.manifest()["icons"]
        paths = {(icon["src"], icon["sizes"], icon["purpose"]) for icon in icons}

        assert paths == {
            ("icons/icon-192.png", "192x192", "any"),
            ("icons/icon-512.png", "512x512", "any"),
            ("icons/icon-maskable-192.png", "192x192", "maskable"),
            ("icons/icon-maskable-512.png", "512x512", "maskable"),
        }

    def test_every_manifest_icon_exists_with_its_declared_size(self) -> None:
        for icon in PwaFiles.manifest()["icons"]:
            width, height = PwaFiles.png_size(icon["src"])
            expected = tuple(int(part) for part in icon["sizes"].split("x"))
            assert (width, height) == expected

    def test_the_ios_and_favicon_files_exist(self) -> None:
        assert PwaFiles.png_size("icons/apple-touch-icon.png") == (180, 180)
        assert PwaFiles.png_size("favicon.png") == (64, 64)


class TestIndex:
    """The HTML links the manifest, icons and the installable title."""

    def test_it_links_the_manifest_and_brand_icons(self) -> None:
        index = PwaFiles.index()

        assert '<link rel="manifest" href="manifest.json">' in index
        assert '<link rel="icon" type="image/png" href="favicon.png">' in index
        assert '<link rel="apple-touch-icon" href="icons/apple-touch-icon.png">' in index

    def test_it_sets_the_install_title_and_theme_colour(self) -> None:
        index = PwaFiles.index()

        assert "<title>Coleccionables</title>" in index
        assert '<meta name="apple-mobile-web-app-title" content="Coleccionables">' in index
        assert '<meta name="theme-color" content="#1e2b3c">' in index
        assert '<meta name="viewport"' in index

    def test_it_keeps_the_client_timezone_bridge(self) -> None:
        index = PwaFiles.index()

        assert 'localStorage.setItem("flutter.stamps_app._timezone"' in index
        assert 'src="main.dart.js"' in index

    def test_it_registers_the_service_worker_after_load(self) -> None:
        index = PwaFiles.index()

        assert "navigator.serviceWorker.register('service-worker.js')" in index
        assert "window.addEventListener('load'" in index


class TestServiceWorker:
    """A real service worker is shipped; Flet's stub unregisters itself."""

    def test_it_caches_the_shell_and_answers_offline_navigation(self) -> None:
        worker = PwaFiles.service_worker()

        assert "caches.open(CACHE_NAME)" in worker
        assert "self.addEventListener('install'" in worker
        assert "self.addEventListener('activate'" in worker
        assert "self.addEventListener('fetch'" in worker
        assert "caches.match('./')" in worker

    def test_it_does_not_unregister_itself(self) -> None:
        worker = PwaFiles.service_worker()

        assert "unregister" not in worker

    def test_it_does_not_cache_datadesk_pages_or_assets(self) -> None:
        worker = PwaFiles.service_worker()

        assert "relative.startsWith('datadesk/')" in worker
        assert "relative.startsWith('static/datadesk/')" in worker

    def test_every_precached_file_exists(self) -> None:
        for relative in (
            "manifest.json",
            "icons/icon-192.png",
            "icons/icon-512.png",
        ):
            assert (PwaFiles.ROOT / relative).is_file()
