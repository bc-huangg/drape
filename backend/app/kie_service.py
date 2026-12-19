from __future__ import annotations

import base64
import json
import re
import time
from concurrent.futures import ThreadPoolExecutor
from typing import Any, TypeVar

import httpx
from pydantic import BaseModel

from .config import get_kie_api_key
from .provider_clients import http_client, poll_delays

T = TypeVar("T", bound=BaseModel)

KIE_API_BASE = "https://api.kie.ai"
KIE_UPLOAD_URL = "https://kieai.redpandaai.co/api/file-base64-upload"
KIE_CREATE_TASK_URL = f"{KIE_API_BASE}/api/v1/jobs/createTask"
KIE_RECORD_INFO_URL = f"{KIE_API_BASE}/api/v1/jobs/recordInfo"


class KieServiceError(RuntimeError):
    """對外安全呈現的 kie.ai API 呼叫錯誤（不暴露金鑰）。"""


def _sanitize(msg: str, api_key: str) -> str:
    if api_key and api_key in msg:
        return msg.replace(api_key, "[REDACTED]")
    return msg


def _upload_image_base64(client: httpx.Client, api_key: str, img: dict[str, str], idx: int) -> str:
    mime = img.get("mime_type") or "image/jpeg"
    data_url = f"data:{mime};base64,{img['b64']}"
    filename = img.get("filename") or f"drape_{idx}.jpg"
    try:
        resp = client.post(
            KIE_UPLOAD_URL,
            headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
            json={
                "base64Data": data_url,
                "uploadPath": "drape",
                "fileName": filename,
            },
            timeout=30.0,
        )
    except Exception as exc:
        raise KieServiceError(f"上傳參考圖片至 kie.ai 失敗：{_sanitize(str(exc), api_key)}") from exc

    if resp.status_code != 200:
        raise KieServiceError(
            f"上傳參考圖片至 kie.ai 失敗（HTTP {resp.status_code}）：{_sanitize(resp.text[:300], api_key)}"
        )

    body = resp.json()
    download_url = (body.get("data") or {}).get("downloadUrl")
    if not download_url:
        raise KieServiceError(f"kie.ai 上傳成功但未回傳 downloadUrl：{str(body)[:300]}")
    return str(download_url)


def _upload_images(client: httpx.Client, api_key: str, images: list[dict[str, str]]) -> list[str]:
    if len(images) < 2:
        return [_upload_image_base64(client, api_key, img, 1) for img in images]

    # 依輸入順序取得結果，避免將人物、衣物或對戰編號對調。
    with ThreadPoolExecutor(max_workers=min(3, len(images))) as pool:
        uploads = [
            pool.submit(_upload_image_base64, client, api_key, img, idx)
            for idx, img in enumerate(images, start=1)
        ]
        return [upload.result() for upload in uploads]


def generate_image_with_kie(
    *,
    prompt: str,
    images: list[dict[str, str]],
    model: str = "nano-banana-3",
    aspect_ratio: str | None = None,
    poll_interval_sec: float = 2.5,
    max_wait_sec: float = 150.0,
) -> tuple[str, str, dict[str, Any]]:
    """
    透過 kie.ai Unified Jobs API 呼叫 Nano Banana 系列圖像編輯／生成模型。
    回傳 (output_b64, output_mime_type, model_params)。
    """
    api_key = get_kie_api_key()
    if not api_key:
        raise KieServiceError(
            "尚未設定 KIE_API_KEY。請在 backend/.env 填入 kie.ai 金鑰後重新啟動後端。"
        )

    chosen_model = (model or "nano-banana-3").strip()
    headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}

    with http_client(httpx.Client) as client:
        image_urls = _upload_images(client, api_key, images)

        input_payload: dict[str, Any] = {
            "prompt": prompt,
            "output_format": "png",
        }
        # nano-banana-edit 使用 image_urls，其他版本（nano-banana-pro / nano-banana-3）使用 image_input
        if "edit" in chosen_model.lower():
            input_payload["image_urls"] = image_urls
        else:
            input_payload["image_input"] = image_urls
            input_payload["resolution"] = "1K"

        if aspect_ratio:
            input_payload["aspect_ratio"] = aspect_ratio
        elif "edit" not in chosen_model.lower():
            input_payload["aspect_ratio"] = "auto"

        try:
            create_resp = client.post(
                KIE_CREATE_TASK_URL,
                headers=headers,
                json={"model": chosen_model, "input": input_payload},
                timeout=30.0,
            )
        except Exception as exc:
            raise KieServiceError(f"建立 kie.ai 任務失敗：{_sanitize(str(exc), api_key)}") from exc

        if create_resp.status_code != 200:
            raise KieServiceError(
                f"建立 kie.ai 任務失敗（HTTP {create_resp.status_code}）：{_sanitize(create_resp.text[:300], api_key)}"
            )

        create_body = create_resp.json()
        task_id = (create_body.get("data") or {}).get("taskId")
        if create_body.get("code") not in (None, 200) or not task_id:
            msg = create_body.get("msg") or str(create_body)[:300]
            raise KieServiceError(f"kie.ai 未回傳 taskId：{_sanitize(str(msg), api_key)}")

        result_url: str | None = None
        last_state = "waiting"

        for delay in poll_delays(poll_interval_sec, max_wait_sec):
            time.sleep(delay)
            try:
                poll_resp = client.get(
                    KIE_RECORD_INFO_URL,
                    headers={"Authorization": f"Bearer {api_key}"},
                    params={"taskId": task_id},
                    timeout=20.0,
                )
            except Exception:
                continue

            if poll_resp.status_code != 200:
                if poll_resp.status_code in (401, 402, 403, 404):
                    raise KieServiceError(
                        f"查詢 kie.ai 任務狀態失敗（HTTP {poll_resp.status_code}）：{_sanitize(poll_resp.text[:300], api_key)}"
                    )
                continue

            data = (poll_resp.json().get("data") or {})
            state = str(data.get("state") or "").lower()
            last_state = state

            if state == "success":
                raw_result = data.get("resultJson") or "{}"
                parsed_result = json.loads(raw_result) if isinstance(raw_result, str) else raw_result
                urls = parsed_result.get("resultUrls") or []
                if not urls:
                    raise KieServiceError(f"kie.ai 任務完成但未包含圖片 URL（taskId={task_id}）。")
                result_url = str(urls[0])
                break

            if state == "fail":
                fail_msg = data.get("failMsg") or data.get("failCode") or "未知錯誤"
                raise KieServiceError(f"kie.ai 圖像生成失敗：{_sanitize(str(fail_msg), api_key)}")

        if not result_url:
            raise KieServiceError(f"kie.ai 任務逾時（最後狀態：{last_state}，taskId={task_id}）。")

        try:
            img_resp = client.get(result_url, timeout=45.0)
            img_resp.raise_for_status()
        except Exception as exc:
            raise KieServiceError(f"下載 kie.ai 生成圖片失敗：{_sanitize(str(exc), api_key)}") from exc

        content_type = img_resp.headers.get("content-type", "image/png").split(";")[0].strip().lower()
        if not content_type.startswith("image/"):
            content_type = "image/png"

        b64_data = base64.b64encode(img_resp.content).decode("ascii")
        model_params: dict[str, Any] = {
            "provider": "kie.ai",
            "task_id": task_id,
            "reference_image_count": len(images),
            "aspect_ratio": input_payload.get("aspect_ratio"),
            "resolution": input_payload.get("resolution"),
        }
        return b64_data, content_type, model_params


def _extract_json_text(text: str) -> str:
    """容錯移除模型可能附帶的 Markdown ```json ... ``` 圍欄或前後說明文字。"""
    cleaned = text.strip()
    fence = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", cleaned, re.DOTALL)
    if fence:
        return fence.group(1).strip()
    if not (cleaned.startswith("{") and cleaned.endswith("}")):
        start = cleaned.find("{")
        end = cleaned.rfind("}")
        if start != -1 and end > start:
            return cleaned[start : end + 1].strip()
    return cleaned


def analyze_images_structured_with_kie(
    *,
    prompt: str,
    images: list[dict[str, str]],
    schema_model: type[T],
    model: str = "gemini-4-hydrogen-openai",
) -> tuple[T, str, dict[str, Any]]:
    """
    透過 kie.ai OpenAI-compatible Vision API（如 gemini-4-hydrogen-openai）進行多模態結構化分析。
    回傳 (parsed_pydantic_obj, raw_json_text, model_params)。
    """
    api_key = get_kie_api_key()
    if not api_key:
        raise KieServiceError(
            "尚未設定 KIE_API_KEY。請在 backend/.env 填入 kie.ai 金鑰後重新啟動後端。"
        )

    route_model = (model or "gemini-4-hydrogen-openai").strip().strip("/")
    endpoint = f"{KIE_API_BASE}/{route_model}/v1/chat/completions"
    headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
    schema = schema_model.model_json_schema()
    schema_instruction = (
        f"{prompt}\n\n"
        "請**只**輸出合法 JSON 物件，不要加任何前言、解釋或 Markdown 程式碼圍欄。"
        f"JSON 必須符合以下 Schema：\n{json.dumps(schema, ensure_ascii=False)}"
    )

    with http_client(httpx.Client) as client:
        image_urls = _upload_images(client, api_key, images)
        content_parts: list[dict[str, Any]] = [{"type": "text", "text": schema_instruction}]
        for url in image_urls:
            content_parts.append({"type": "image_url", "image_url": {"url": url}})

        payload: dict[str, Any] = {
            "model": route_model,
            "messages": [{"role": "user", "content": content_parts}],
            "stream": False,
        }

        try:
            resp = client.post(endpoint, headers=headers, json=payload, timeout=120.0)
        except Exception as exc:
            raise KieServiceError(f"呼叫 kie.ai 視覺分析失敗（{route_model}）：{_sanitize(str(exc), api_key)}") from exc

        if resp.status_code != 200:
            raise KieServiceError(
                f"呼叫 kie.ai 視覺分析失敗（{route_model}, HTTP {resp.status_code}）：{_sanitize(resp.text[:300], api_key)}"
            )

        body = resp.json()
        choices = body.get("choices") or []
        raw_content = ((choices[0].get("message") or {}).get("content") if choices else None) or ""
        if isinstance(raw_content, list):
            raw_content = "".join(
                part.get("text", "") for part in raw_content if isinstance(part, dict)
            )
        raw_text = _extract_json_text(str(raw_content))
        if not raw_text:
            raise KieServiceError(f"kie.ai 未回傳文字分析結果：{str(body)[:300]}")

        try:
            parsed = schema_model.model_validate_json(raw_text)
        except Exception as exc:
            raise KieServiceError(f"kie.ai 回傳的 JSON 無法通過 Schema 驗證：{exc}") from exc

        model_params: dict[str, Any] = {
            "provider": "kie.ai",
            "response_format": "application/json",
            "schema_name": schema_model.__name__,
            "image_count": len(images),
        }
        return parsed, raw_text, model_params
