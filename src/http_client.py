from __future__ import annotations

import email.utils
import time
from typing import Any

import httpx

from .network_monitor import NetworkMonitor


class AccessDenied(RuntimeError):
    pass


class HttpClient:
    def __init__(self, timeout: float, delay: float, retries: int, user_agent: str,
                 monitor: NetworkMonitor | None = None):
        self.delay, self.retries, self.monitor = delay, retries, monitor
        self.client = httpx.Client(timeout=timeout, follow_redirects=True, headers={"User-Agent": user_agent})
        self._last_request = 0.0

    def close(self) -> None:
        self.client.close()

    def _pace(self) -> None:
        wait = self.delay - (time.monotonic() - self._last_request)
        if wait > 0:
            time.sleep(wait)

    def request(self, method: str, url: str, **kwargs: Any) -> httpx.Response:
        error: Exception | None = None
        for attempt in range(self.retries + 1):
            self._pace()
            started = time.monotonic()
            try:
                response = self.client.request(method, url, **kwargs)
                self._last_request = time.monotonic()
                elapsed = self._last_request - started
                if self.monitor:
                    self.monitor.record(method, url, response.status_code, elapsed)
                if response.status_code in (401, 403):
                    raise AccessDenied(f"Access denied ({response.status_code}) for {url}")
                if response.status_code == 429:
                    retry_after = response.headers.get("Retry-After")
                    seconds = float(retry_after) if retry_after and retry_after.isdigit() else 2 ** attempt
                    time.sleep(min(seconds, 60))
                    continue
                response.raise_for_status()
                return response
            except (httpx.TimeoutException, httpx.TransportError, httpx.HTTPStatusError) as exc:
                error = exc
                if attempt < self.retries:
                    time.sleep(min(2 ** attempt, 30))
        raise RuntimeError(f"Request failed after {self.retries + 1} attempts: {error}")

