from __future__ import annotations

import time
from collections.abc import Iterator
from contextlib import ExitStack, contextmanager
from threading import Lock

import httpx
from google import genai

_lock = Lock()
_cleanup = ExitStack()
_http_clients: dict[type[httpx.Client], httpx.Client] = {}
_gemini_clients: dict[tuple[type[genai.Client], str], genai.Client] = {}


@contextmanager
def http_client(factory: type[httpx.Client]) -> Iterator[httpx.Client]:
    """依建構函式分開管理連線池，僅在應用程式關閉時釋放。"""
    with _lock:
        if factory not in _http_clients:
            limits = httpx.Limits(keepalive_expiry=30.0)
            _http_clients[factory] = _cleanup.enter_context(factory(timeout=45.0, limits=limits))
        client = _http_clients[factory]
    yield client


def gemini_client(factory: type[genai.Client], api_key: str) -> genai.Client:
    key = (factory, api_key)
    with _lock:
        if key not in _gemini_clients:
            client = factory(api_key=api_key)
            _cleanup.callback(client.close)
            _gemini_clients[key] = client
        return _gemini_clients[key]


def close_clients() -> None:
    with _lock:
        _http_clients.clear()
        _gemini_clients.clear()
        _cleanup.close()


def poll_delays(interval: float, max_wait: float) -> Iterator[float]:
    deadline = time.monotonic() + max_wait
    delay = min(0.5, interval)
    while (remaining := deadline - time.monotonic()) > 0:
        yield min(delay, remaining)
        delay = min(delay * 1.6, interval, 1.2)
