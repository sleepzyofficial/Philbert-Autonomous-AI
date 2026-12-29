"""Autonomous web browsing for Project Philbert.

Uses Playwright for independent internet exploration. Operations are
synchronous wrappers over Playwright's async API so they can be called from
the reasoning loop without an event loop already running.
"""

from __future__ import annotations

import asyncio
from typing import Optional

from playwright.async_api import async_playwright


class WebBrowser:
    """Headless browser driven by Playwright."""

    def __init__(self):
        self._playwright = None
        self._browser = None
        self._page = None

    # -- lifecycle --------------------------------------------------------
    def start(self) -> None:
        if self._page is not None:
            return
        try:
            self._playwright = asyncio.run(async_playwright().start())
            self._browser = asyncio.run(self._playwright.chromium.launch(headless=True))
            self._page = asyncio.run(self._browser.new_page())
        except Exception:
            # Playwright browsers may not be installed; degrade gracefully.
            self._playwright = None
            self._browser = None
            self._page = None

    def is_available(self) -> bool:
        return self._page is not None

    async def _close_async(self) -> None:
        if self._browser is not None:
            try:
                await self._browser.close()
            except Exception:
                pass
        if self._playwright is not None:
            try:
                await self._playwright.stop()
            except Exception:
                pass
        self._page = None
        self._browser = None
        self._playwright = None

    def close(self) -> None:
        try:
            asyncio.run(self._close_async())
        except Exception:
            pass

    # -- navigation -------------------------------------------------------
    def goto(self, url: str, timeout: int = 30000) -> Optional[str]:
        if self._page is None:
            return None
        try:
            asyncio.run(self._page.goto(url, timeout=timeout))
            return asyncio.run(self._page.content())
        except Exception:
            return None

    def get_title(self) -> Optional[str]:
        if self._page is None:
            return None
        try:
            return asyncio.run(self._page.title())
        except Exception:
            return None