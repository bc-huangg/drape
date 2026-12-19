from __future__ import annotations

import base64
import time
from typing import Any

import httpx

from .config import get_apimart_api_key, get_apimart_base_url
from .provider_clients import http_client, poll_delays


class ApimartServiceError(RuntimeError):
    """對外安全呈現的 APIMart API 呼叫錯誤（不暴露金鑰）。"""


def _sanitize(msg: str, api_key: str) -> str:
    if api_key and api_key in msg:
        return msg.replace(api_key, "[REDACTED]")
    return msg


def _extract_image_source(obj: Any) -> tuple[str | None, str | None]:
    """從 APIMart 同步或任務完成回應中擷取 (url, b64_json)。"""
    if not isinstance(obj, dict):
        return None, None

    # 1. result.images[0].url（支援字串或字串陣列）或 b64_json
    images = obj.get("images")
    if isinstance(images, list) and images:
        first = images[0]
        if isinstance(first, str) and first.startswith(("http://", "https://")):
            return first, None
        if isinstance(first, dict):
            url_val = first.get("url")
            if isinstance(url_val, list) and url_val and isinstance(url_val[0], str):
                return url_val[0], None
            if isinstance(url_val, str) and url_val:
                return url_val, None
            b64_val = first.get("b64_json")
            if isinstance(b64_val, str) and b64_val:
                return None, b64_val

    # 2. result.url / top-level url / b64_json
    direct_url = obj.get("url")
    if isinstance(direct_url, list) and direct_url and isinstance(direct_url[0], str):
        return direct_url[0], None
    if isinstance(direct_url, str) and direct_url:
        return direct_url, None
    direct_b64 = obj.get("b64_json")
    if isinstance(direct_b64, str) and direct_b64:
        return None, direct_b64

    # 3. 遞迴檢查 data（支援 dict 或 list）與 result
    data = obj.get("data")
    if isinstance(data, list) and data:
        found = _extract_image_source(data[0])
        if found != (None, None):
            return found
    elif isinstance(data, dict):
        found = _extract_image_source(data)
        if found != (None, None):
            return found

    result = obj.get("result")
    if isinstance(result, dict):
        return _extract_image_source(result)

    return None, None


def _extract_task_id(body: Any) -> str | None:
    if not isinstance(body, dict):
        return None
    for key in ("task_id", "taskId", "id"):
        val = body.get(key)
        if isinstance(val, str) and val.strip():
            return val.strip()
    data = body.get("data")
    if isinstance(data, dict):
        return _extract_task_id(data)
    if isinstance(data, list) and data and isinstance(data[0], dict):
        return _extract_task_id(data[0])
    return None


def generate_image_with_apimart(
    *,
    prompt: str,
    images: list[dict[str, str]],
    model: str = "seedream-5-0-flash",
    aspect_ratio: str | None = None,
    resolution: str = "1K",
    poll_interval_sec: float = 2.0,
    max_wait_sec: float = 180.0,
) -> tuple[str, str, dict[str, Any]]:
    """
    透過 APIMart OpenAI-compatible Async Image API 呼叫生圖／多圖參考改圖模型。
    回傳 (output_b64, output_mime_type, model_params)。
    """
    api_key = get_apimart_api_key()
    if not api_key:
        raise ApimartServiceError(
            "尚未設定 APIMART_API_KEY。請在 backend/.env 填入 APIMart 金鑰後重新啟動後端。"
        )

    base_url = get_apimart_base_url().rstrip("/")
    chosen_model = (model or "seedream-5-0-flash").strip()
    chosen_res = (resolution or "1K").strip()
    headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}

    payload: dict[str, Any] = {
        "model": chosen_model,
        "prompt": prompt,
        "n": 1,
        "resolution": chosen_res,
    }
    if images:
        payload["image_urls"] = [
            f"data:{img.get('mime_type') or 'image/jpeg'};base64,{img['b64']}"
            for img in images
        ]
    if aspect_ratio and aspect_ratio.strip():
        payload["size"] = aspect_ratio.strip()

    task_id: str | None = None
    result_url: str | None = None
    result_b64: str | None = None

    with http_client(httpx.Client) as client:
        try:
            create_resp = client.post(
                f"{base_url}/images/generations",
                headers=headers,
                json=payload,
                timeout=45.0,
            )
        except Exception as exc:
            raise ApimartServiceError(f"建立 APIMart 生圖任務失敗：{_sanitize(str(exc), api_key)}") from exc

        if create_resp.status_code != 200:
            raise ApimartServiceError(
                f"建立 APIMart 生圖任務失敗（HTTP {create_resp.status_code}）：{_sanitize(create_resp.text[:300], api_key)}"
            )

        try:
            create_body = create_resp.json()
        except Exception as exc:
            raise ApimartServiceError(f"APIMart 回傳非 JSON 內容：{_sanitize(create_resp.text[:300], api_key)}") from exc

        # 同步路徑：若回應已直接包含圖片 URL 或 base64
        result_url, result_b64 = _extract_image_source(create_body)

        # 非同步路徑：取得 task_id 並輪詢 /tasks/{task_id}
        if not result_url and not result_b64:
            task_id = _extract_task_id(create_body)
            if not task_id:
                raise ApimartServiceError(
                    f"APIMart 未回傳 task_id 或圖片結果：{_sanitize(str(create_body)[:300], api_key)}"
                )

            last_status = "pending"
            for delay in poll_delays(poll_interval_sec, max_wait_sec):
                time.sleep(delay)
                try:
                    poll_resp = client.get(
                        f"{base_url}/tasks/{task_id}",
                        headers={"Authorization": f"Bearer {api_key}"},
                        timeout=25.0,
                    )
                except Exception:
                    continue

                if poll_resp.status_code != 200:
                    if poll_resp.status_code in (401, 402, 403, 404):
                        raise ApimartServiceError(
                            f"查詢 APIMart 任務狀態失敗（HTTP {poll_resp.status_code}）：{_sanitize(poll_resp.text[:300], api_key)}"
                        )
                    continue

                poll_body = poll_resp.json()
                data = poll_body.get("data") if isinstance(poll_body.get("data"), dict) else poll_body
                status = str(data.get("status") or data.get("state") or "").strip().lower()
                last_status = status or last_status

                if status in ("completed", "succeeded", "success"):
                    source_obj = data.get("result") if isinstance(data.get("result"), dict) else data
                    result_url, result_b64 = _extract_image_source(source_obj)
                    if not result_url and not result_b64:
                        result_url, result_b64 = _extract_image_source(data)
                    if not result_url and not result_b64:
                        raise ApimartServiceError(f"APIMart 任務完成但未包含圖片（task_id={task_id}）。")
                    break

                if status in ("failed", "cancelled", "canceled", "error"):
                    err_info = data.get("error") or data.get("message") or data.get("fail_reason") or "未知錯誤"
                    raise ApimartServiceError(f"APIMart 生圖失敗：{_sanitize(str(err_info)[:300], api_key)}")

            if not result_url and not result_b64:
                raise ApimartServiceError(f"APIMart 任務逾時（最後狀態：{last_status}，task_id={task_id}）。")

        if result_b64:
            content_type = "image/png"
            b64_data = result_b64
        else:
            try:
                img_resp = client.get(result_url, timeout=45.0)  # type: ignore[arg-type]
                img_resp.raise_for_status()
            except Exception as exc:
                raise ApimartServiceError(f"下載 APIMart 生成圖片失敗：{_sanitize(str(exc), api_key)}") from exc

            content_type = img_resp.headers.get("content-type", "image/png").split(";")[0].strip().lower()
            if content_type not in ("image/png", "image/jpeg", "image/webp"):
                content_type = "image/png"
            b64_data = base64.b64encode(img_resp.content).decode("ascii")

    model_params: dict[str, Any] = {
        "provider": "apimart",
        "task_id": task_id,
        "reference_image_count": len(images),
        "aspect_ratio": aspect_ratio.strip() if aspect_ratio and aspect_ratio.strip() else None,
        "resolution": chosen_res,
    }
    return b64_data, content_type, model_params
