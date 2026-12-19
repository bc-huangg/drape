import time
from threading import Barrier
from unittest.mock import MagicMock
from uuid import uuid4

import httpx

from app import apimart_service, gemini_service, kie_service, provider_clients


def test_http_reuse_and_poll_delays(monkeypatch):
    factory = MagicMock()
    client = factory.return_value.__enter__.return_value
    client.post.return_value = httpx.Response(200, json={"task_id": "task"})
    waiting = httpx.Response(200, json={"status": "waiting"})
    done = httpx.Response(200, json={"status": "success", "b64_json": "AA=="})
    client.get.side_effect = [waiting, waiting, waiting, done, done]
    delays = []
    monkeypatch.setattr(time, "sleep", delays.append)
    monkeypatch.setattr(httpx, "Client", factory)
    monkeypatch.setattr(apimart_service, "get_apimart_api_key", lambda: uuid4().hex)
    apimart_service.generate_image_with_apimart(prompt="", images=[])
    apimart_service.generate_image_with_apimart(prompt="", images=[], poll_interval_sec=0)
    assert delays == [0.5, 0.8, 1.2, 1.2, 0]
    assert factory.call_count == 1
    provider_clients.close_clients()
    factory.return_value.__exit__.assert_called_once()


def test_gemini_client_per_key(monkeypatch):
    factory = MagicMock(side_effect=lambda **kwargs: MagicMock())
    monkeypatch.setattr(gemini_service.genai, "Client", factory)
    key = uuid4().hex
    monkeypatch.setattr(gemini_service, "get_gemini_api_key", lambda: key)
    first = gemini_service._build_client()
    assert gemini_service._build_client() is first
    key = uuid4().hex
    second = gemini_service._build_client()
    assert second is not first
    provider_clients.close_clients()
    first.close.assert_called_once()
    second.close.assert_called_once()


def test_kie_uploads_overlap_and_keep_input_order(monkeypatch):
    barrier = Barrier(3, timeout=2)

    def upload(client, api_key, img, idx):
        barrier.wait()
        return img["filename"]

    factory = MagicMock()
    client = factory.return_value.__enter__.return_value
    client.post.return_value = httpx.Response(200, json={"data": {"taskId": "task"}})
    client.get.side_effect = [
        httpx.Response(200, json={"data": {"state": "success", "resultJson": {"resultUrls": ["out"]}}}),
        httpx.Response(200, request=httpx.Request("GET", "https://example.invalid"), content=b"out"),
    ]
    monkeypatch.setattr(httpx, "Client", factory)
    monkeypatch.setattr(kie_service, "_upload_image_base64", upload)
    monkeypatch.setattr(kie_service, "get_kie_api_key", lambda: uuid4().hex)
    images = [{"filename": name} for name in ("a", "b", "c")]
    kie_service.generate_image_with_kie(prompt="", images=images, poll_interval_sec=0)
    assert client.post.call_args.kwargs["json"]["input"]["image_input"] == ["a", "b", "c"]
    provider_clients.close_clients()
