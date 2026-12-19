from __future__ import annotations

from typing import Any, TypeVar
from google import genai
from pydantic import BaseModel

from . import apimart_service, kie_service
from .provider_clients import gemini_client
from .config import (
    DEFAULT_IMAGE_MODEL,
    DEFAULT_IMAGE_RESOLUTION,
    DEFAULT_TEXT_MODEL,
    get_gemini_api_key,
    get_image_provider,
    get_text_provider,
)

T = TypeVar("T", bound=BaseModel)


class GeminiServiceError(RuntimeError):
    """對外安全呈現的 Gemini API 呼叫錯誤（不暴露金鑰）。"""


def _build_client() -> genai.Client:
    api_key = get_gemini_api_key()
    if not api_key:
        raise GeminiServiceError(
            "尚未設定 GEMINI_API_KEY。請複製 backend/.env.example 為 backend/.env 並填入 Google AI Studio 金鑰後重新啟動後端。"
        )
    return gemini_client(genai.Client, api_key)


def _sanitize_error(exc: Exception) -> str:
    msg = str(exc)
    key = get_gemini_api_key()
    if key and key in msg:
        msg = msg.replace(key, "[REDACTED]")
    return msg


def generate_image_with_references(
    *,
    prompt: str,
    images: list[dict[str, str]],
    model: str | None = None,
    aspect_ratio: str | None = None,
) -> tuple[str, str, dict[str, Any]]:
    """
    依設定之 image_provider（apimart、kie 或 gemini）進行多圖參考生成／試穿。
    回傳 (output_b64, output_mime_type, model_params)。
    """
    chosen_model = (model or DEFAULT_IMAGE_MODEL).strip()
    img_provider = get_image_provider()
    if img_provider == "apimart":
        try:
            return apimart_service.generate_image_with_apimart(
                prompt=prompt,
                images=images,
                model=chosen_model,
                aspect_ratio=aspect_ratio,
                resolution=DEFAULT_IMAGE_RESOLUTION,
            )
        except apimart_service.ApimartServiceError as exc:
            raise GeminiServiceError(str(exc)) from exc
    if img_provider == "kie":
        try:
            return kie_service.generate_image_with_kie(
                prompt=prompt,
                images=images,
                model=chosen_model,
                aspect_ratio=aspect_ratio,
            )
        except kie_service.KieServiceError as exc:
            raise GeminiServiceError(str(exc)) from exc

    client = _build_client()

    input_parts: list[dict[str, Any]] = [{"type": "text", "text": prompt}]
    for img in images:
        input_parts.append(
            {
                "type": "image",
                "mime_type": img["mime_type"],
                "data": img["b64"],
            }
        )

    response_format: dict[str, Any] = {"type": "image"}
    model_params: dict[str, Any] = {"response_format": "image", "reference_image_count": len(images)}
    if aspect_ratio:
        response_format["aspect_ratio"] = aspect_ratio
        model_params["aspect_ratio"] = aspect_ratio

    try:
        interaction = client.interactions.create(
            model=chosen_model,
            input=input_parts,
            response_format=response_format,
            timeout=120.0,
        )
    except Exception as exc:
        raise GeminiServiceError(f"圖像生成模型呼叫失敗（{chosen_model}）：{_sanitize_error(exc)}") from exc

    out_img = getattr(interaction, "output_image", None)
    if not out_img or not getattr(out_img, "data", None):
        fallback_text = getattr(interaction, "output_text", None) or "模型未回傳圖片，可能觸發安全過濾或輸入格式不支援。"
        raise GeminiServiceError(f"模型未回傳圖片：{fallback_text}")

    mime = getattr(out_img, "mime_type", None) or "image/png"
    return out_img.data, mime, model_params


def analyze_images_structured(
    *,
    prompt: str,
    images: list[dict[str, str]],
    schema_model: type[T],
    model: str | None = None,
) -> tuple[T, str, dict[str, Any]]:
    """
    依設定之 text_provider（kie 或 gemini）進行多模態結構化分析。
    回傳 (parsed_pydantic_obj, raw_json_text, model_params)。
    """
    chosen_model = (model or DEFAULT_TEXT_MODEL).strip()
    if get_text_provider() == "kie":
        try:
            return kie_service.analyze_images_structured_with_kie(
                prompt=prompt,
                images=images,
                schema_model=schema_model,
                model=chosen_model,
            )
        except kie_service.KieServiceError as exc:
            raise GeminiServiceError(str(exc)) from exc

    client = _build_client()

    input_parts: list[dict[str, Any]] = [{"type": "text", "text": prompt}]
    for img in images:
        input_parts.append(
            {
                "type": "image",
                "mime_type": img["mime_type"],
                "data": img["b64"],
            }
        )

    schema = schema_model.model_json_schema()
    model_params: dict[str, Any] = {
        "response_format": "application/json",
        "schema_name": schema_model.__name__,
        "image_count": len(images),
    }

    try:
        interaction = client.interactions.create(
            model=chosen_model,
            input=input_parts,
            response_format={
                "type": "text",
                "mime_type": "application/json",
                "schema": schema,
            },
            timeout=90.0,
        )
    except Exception as exc:
        raise GeminiServiceError(f"多模態分析模型呼叫失敗（{chosen_model}）：{_sanitize_error(exc)}") from exc

    raw_text = (getattr(interaction, "output_text", None) or "").strip()
    if not raw_text:
        raise GeminiServiceError("模型未回傳任何文字分析結果。")

    try:
        parsed = schema_model.model_validate_json(raw_text)
    except Exception as exc:
        raise GeminiServiceError(f"模型回傳的 JSON 無法通過 Schema 驗證：{exc}") from exc

    return parsed, raw_text, model_params
