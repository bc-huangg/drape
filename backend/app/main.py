from __future__ import annotations

import asyncio
import json
import re
import time
from contextlib import asynccontextmanager
from functools import lru_cache
from importlib.util import find_spec
from typing import Any

from fastapi import FastAPI, File, Form, HTTPException, Query, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import JSONResponse, PlainTextResponse, Response
from fastapi.staticfiles import StaticFiles
from starlette.types import Scope

from . import db, gemini_service, prompts, provider_clients, storage
from .config import (
    DEFAULT_IMAGE_MODEL,
    DEFAULT_TEXT_MODEL,
    OUTPUTS_DIR,
    UPLOADS_DIR,
    get_image_provider,
    get_text_provider,
    has_api_key,
)
from .schemas import (
    GenerationRecord,
    HealthResponse,
    OutfitAnalysisResult,
    OutfitBattleResult,
    RecordUpdateRequest,
)


@asynccontextmanager
async def lifespan(_: FastAPI):
    await asyncio.to_thread(db.init_db)
    try:
        yield
    finally:
        await asyncio.to_thread(provider_clients.close_clients)


app = FastAPI(
    title="DRAPE API",
    description="基於多模態生成式 AI 的虛擬試穿、一鍵風格改造、穿搭分析、Outfit Battle 與 AI Generation Lab 後端服務。",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(GZipMiddleware, minimum_size=500, compresslevel=3)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:3000",
        "http://127.0.0.1:3000",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class MediaFiles(StaticFiles):
    async def get_response(self, path: str, scope: Scope) -> Response:
        response = await super().get_response(path, scope)
        # 只有檔名含 UUID 前 12 碼的圖片才適合長期快取。
        if re.search(r"(?:^|_)[0-9a-f]{12}\.(?:jpg|png|webp)$", path):
            response.headers["Cache-Control"] = "public, max-age=31536000, immutable"
        return response


app.mount("/static/uploads", MediaFiles(directory=str(UPLOADS_DIR)), name="uploads")
app.mount("/static/outputs", MediaFiles(directory=str(OUTPUTS_DIR)), name="outputs")


@app.get("/api/health", response_model=HealthResponse)
def health_check() -> HealthResponse:
    return HealthResponse(
        status="ok",
        api_key_configured=has_api_key(),
        image_model=DEFAULT_IMAGE_MODEL,
        text_model=DEFAULT_TEXT_MODEL,
        record_count=db.count_records(),
    )


if find_spec("orjson") is not None:
    from fastapi.responses import ORJSONResponse as MetaResponse
else:
    MetaResponse = JSONResponse


@app.get("/api/meta", response_model=dict[str, Any])
async def get_meta() -> Response:
    body = _meta_body(get_image_provider(), get_text_provider(), has_api_key())
    return Response(body, media_type="application/json")


@lru_cache(maxsize=12)
def _meta_body(image_provider: str, text_provider: str, configured: bool) -> bytes:
    return MetaResponse({
        "image_provider": image_provider,
        "text_provider": text_provider,
        "image_model": DEFAULT_IMAGE_MODEL,
        "text_model": DEFAULT_TEXT_MODEL,
        "api_key_configured": configured,
        "tryon_prompt_versions": [
            {
                "version": tpl.version,
                "label": tpl.label,
                "description": tpl.description,
                "template": tpl.template,
            }
            for tpl in prompts.TRYON_PROMPT_VERSIONS.values()
        ],
        "style_presets": prompts.STYLE_PRESETS,
        "battle_occasions": prompts.BATTLE_OCCASIONS,
    }).body


async def _save_upload(upload: UploadFile, role: str) -> dict[str, str]:
    raw = await upload.read(storage.MAX_UPLOAD_BYTES + 1)
    return await asyncio.to_thread(storage.save_uploaded_image, raw, role)


async def _save_uploads(uploads: list[tuple[UploadFile, str]]) -> list[dict[str, str]]:
    # 整批驗證通過才寫入，避免其他圖片驗證失敗時留下孤立檔案。
    raw = await asyncio.gather(*(upload.read(storage.MAX_UPLOAD_BYTES + 1) for upload, _ in uploads))
    images = await asyncio.gather(*(asyncio.to_thread(storage.normalize_image_bytes, data) for data in raw))
    saves = [
        asyncio.to_thread(storage.save_normalized_image, image, role)
        for image, (_, role) in zip(images, uploads)
    ]
    return await asyncio.gather(*saves)


@app.post("/api/tryon", response_model=GenerationRecord)
async def virtual_tryon(
    person_image: UploadFile = File(...),
    garment_image: UploadFile = File(...),
    prompt_version: str = Form("V3"),
    custom_prompt: str = Form(""),
    user_note: str = Form(""),
    experiment_tag: str = Form(""),
    aspect_ratio: str = Form(""),
) -> GenerationRecord:
    try:
        inputs = await _save_uploads([(person_image, "person"), (garment_image, "garment")])
    except storage.ImageValidationError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    resolved_ver, full_prompt = prompts.build_tryon_prompt(
        prompt_version=prompt_version,
        custom_prompt=custom_prompt,
        user_note=user_note,
    )
    t0 = time.perf_counter()

    try:
        out_b64, out_mime, params = await asyncio.to_thread(
            gemini_service.generate_image_with_references,
            prompt=full_prompt,
            images=inputs,
            model=DEFAULT_IMAGE_MODEL,
            aspect_ratio=aspect_ratio.strip() or None,
        )
        saved_out = await asyncio.to_thread(
            storage.save_output_image, out_b64, out_mime, prefix=f"tryon_{resolved_ver}"
        )
        duration_ms = int((time.perf_counter() - t0) * 1000)
        return await asyncio.to_thread(
            db.create_record,
            feature="tryon",
            model_name=DEFAULT_IMAGE_MODEL,
            prompt_version=resolved_ver,
            experiment_tag=experiment_tag.strip() or resolved_ver,
            user_request=user_note.strip() or f"虛擬試穿（{resolved_ver}）",
            full_prompt=full_prompt,
            model_params=params,
            input_images=inputs,
            output_image_url=saved_out["url"],
            duration_ms=duration_ms,
            status="success",
        )
    except gemini_service.GeminiServiceError as exc:
        duration_ms = int((time.perf_counter() - t0) * 1000)
        await asyncio.to_thread(
            db.create_record,
            feature="tryon",
            model_name=DEFAULT_IMAGE_MODEL,
            prompt_version=resolved_ver,
            experiment_tag=experiment_tag.strip() or resolved_ver,
            user_request=user_note.strip() or f"虛擬試穿（{resolved_ver}）",
            full_prompt=full_prompt,
            model_params={"aspect_ratio": aspect_ratio.strip() or None},
            input_images=inputs,
            duration_ms=duration_ms,
            status="error",
            error_message=str(exc),
        )
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@app.post("/api/style-makeover", response_model=GenerationRecord)
async def style_makeover(
    person_image: UploadFile = File(...),
    style_id: str = Form(""),
    custom_request: str = Form(""),
    experiment_tag: str = Form(""),
    aspect_ratio: str = Form(""),
) -> GenerationRecord:
    try:
        person_saved = await _save_upload(person_image, "person")
    except storage.ImageValidationError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    user_summary, full_prompt = prompts.build_style_makeover_prompt(
        style_id=style_id,
        custom_request=custom_request,
    )
    inputs = [person_saved]
    t0 = time.perf_counter()

    try:
        out_b64, out_mime, params = await asyncio.to_thread(
            gemini_service.generate_image_with_references,
            prompt=full_prompt,
            images=inputs,
            model=DEFAULT_IMAGE_MODEL,
            aspect_ratio=aspect_ratio.strip() or None,
        )
        saved_out = await asyncio.to_thread(storage.save_output_image, out_b64, out_mime, prefix="style")
        duration_ms = int((time.perf_counter() - t0) * 1000)
        return await asyncio.to_thread(
            db.create_record,
            feature="style_makeover",
            model_name=DEFAULT_IMAGE_MODEL,
            prompt_version=style_id.strip() or "custom",
            experiment_tag=experiment_tag.strip() or (style_id.strip() or "custom"),
            user_request=user_summary,
            full_prompt=full_prompt,
            model_params=params,
            input_images=inputs,
            output_image_url=saved_out["url"],
            duration_ms=duration_ms,
            status="success",
        )
    except gemini_service.GeminiServiceError as exc:
        duration_ms = int((time.perf_counter() - t0) * 1000)
        await asyncio.to_thread(
            db.create_record,
            feature="style_makeover",
            model_name=DEFAULT_IMAGE_MODEL,
            prompt_version=style_id.strip() or "custom",
            experiment_tag=experiment_tag.strip() or (style_id.strip() or "custom"),
            user_request=user_summary,
            full_prompt=full_prompt,
            model_params={"style_id": style_id, "aspect_ratio": aspect_ratio.strip() or None},
            input_images=inputs,
            duration_ms=duration_ms,
            status="error",
            error_message=str(exc),
        )
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@app.post("/api/analyze", response_model=GenerationRecord)
async def analyze_outfit(
    outfit_image: UploadFile | None = File(None),
    record_id: str = Form(""),
    context_note: str = Form(""),
) -> GenerationRecord:
    try:
        if outfit_image is not None:
            img_input = await _save_upload(outfit_image, "outfit")
        elif record_id.strip():
            rec = await asyncio.to_thread(db.get_record, record_id.strip())
            if not rec or not rec.output_image_url:
                raise HTTPException(status_code=404, detail="找不到指定的穿搭生成紀錄或圖片。")
            img_input = await asyncio.to_thread(
                storage.load_static_image_as_input, rec.output_image_url, "outfit"
            )
        else:
            raise HTTPException(status_code=400, detail="請上傳穿搭照片或提供既有的 record_id。")
    except storage.ImageValidationError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    full_prompt = prompts.build_analysis_prompt(context_note=context_note)
    inputs = [img_input]
    t0 = time.perf_counter()

    try:
        parsed, raw_text, params = await asyncio.to_thread(
            gemini_service.analyze_images_structured,
            prompt=full_prompt,
            images=inputs,
            schema_model=OutfitAnalysisResult,
            model=DEFAULT_TEXT_MODEL,
        )
        duration_ms = int((time.perf_counter() - t0) * 1000)
        return await asyncio.to_thread(
            db.create_record,
            feature="analyze",
            model_name=DEFAULT_TEXT_MODEL,
            user_request=context_note.strip() or "穿搭分析",
            full_prompt=full_prompt,
            model_params=params,
            input_images=inputs,
            output_text=raw_text,
            output_json=parsed.model_dump(),
            duration_ms=duration_ms,
            status="success",
        )
    except gemini_service.GeminiServiceError as exc:
        duration_ms = int((time.perf_counter() - t0) * 1000)
        await asyncio.to_thread(
            db.create_record,
            feature="analyze",
            model_name=DEFAULT_TEXT_MODEL,
            user_request=context_note.strip() or "穿搭分析",
            full_prompt=full_prompt,
            input_images=inputs,
            duration_ms=duration_ms,
            status="error",
            error_message=str(exc),
        )
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@app.post("/api/battle", response_model=GenerationRecord)
async def outfit_battle(
    occasion: str = Form("約會"),
    custom_occasion: str = Form(""),
    outfit_images: list[UploadFile] = File(default=[]),
    record_ids: str = Form(""),
) -> GenerationRecord:
    """比較 2 至 3 套穿搭，可上傳新圖或以逗號分隔的 record_ids 帶入既有成果。"""
    resolved_occasion = custom_occasion.strip() or occasion.strip() or "日常通勤"
    id_list = [x.strip() for x in record_ids.split(",") if x.strip()]
    total_count = len(outfit_images) + len(id_list)
    if total_count < 2 or total_count > 3:
        raise HTTPException(status_code=400, detail="穿搭對決需要提供 2 至 3 套穿搭圖片。")

    async def load_record(rid: str, role: str) -> dict[str, str]:
        rec = await asyncio.to_thread(db.get_record, rid)
        if not rec or not rec.output_image_url:
            raise HTTPException(status_code=404, detail=f"找不到指定紀錄：{rid}")
        return await asyncio.to_thread(storage.load_static_image_as_input, rec.output_image_url, role)

    try:
        existing = await asyncio.gather(
            *(load_record(rid, f"battle_{i}") for i, rid in enumerate(id_list, len(outfit_images) + 1)),
        )
        inputs = await _save_uploads([(upload, f"battle_{i}") for i, upload in enumerate(outfit_images, 1)])
        inputs.extend(existing)
    except storage.ImageValidationError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    full_prompt = prompts.build_battle_prompt(occasion=resolved_occasion, count=len(inputs))
    t0 = time.perf_counter()

    try:
        parsed, raw_text, params = await asyncio.to_thread(
            gemini_service.analyze_images_structured,
            prompt=full_prompt,
            images=inputs,
            schema_model=OutfitBattleResult,
            model=DEFAULT_TEXT_MODEL,
        )
        if not (1 <= parsed.winner_index <= len(inputs)):
            raise gemini_service.GeminiServiceError(f"模型回傳無效的勝出編號：{parsed.winner_index}")
        duration_ms = int((time.perf_counter() - t0) * 1000)
        return await asyncio.to_thread(
            db.create_record,
            feature="battle",
            model_name=DEFAULT_TEXT_MODEL,
            user_request=f"場合：{resolved_occasion}（{len(inputs)} 套對決）",
            full_prompt=full_prompt,
            model_params={**params, "occasion": resolved_occasion},
            input_images=inputs,
            output_text=raw_text,
            output_json=parsed.model_dump(),
            duration_ms=duration_ms,
            status="success",
        )
    except gemini_service.GeminiServiceError as exc:
        duration_ms = int((time.perf_counter() - t0) * 1000)
        await asyncio.to_thread(
            db.create_record,
            feature="battle",
            model_name=DEFAULT_TEXT_MODEL,
            user_request=f"場合：{resolved_occasion}（{len(inputs)} 套對決）",
            full_prompt=full_prompt,
            model_params={"occasion": resolved_occasion},
            input_images=inputs,
            duration_ms=duration_ms,
            status="error",
            error_message=str(exc),
        )
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@app.get("/api/records", response_model=list[GenerationRecord])
def list_records(
    feature: str | None = Query(None),
    favorite_only: bool = Query(False),
    experiment_tag: str | None = Query(None),
    status: str | None = Query(None),
    limit: int = Query(100, ge=1, le=500),
) -> list[GenerationRecord]:
    return db.list_records(
        feature=feature,
        favorite_only=favorite_only,
        experiment_tag=experiment_tag,
        status=status,
        limit=limit,
    )


@app.get("/api/records/{record_id}", response_model=GenerationRecord)
def get_record(record_id: str) -> GenerationRecord:
    rec = db.get_record(record_id)
    if not rec:
        raise HTTPException(status_code=404, detail="找不到該筆生成紀錄。")
    return rec


@app.patch("/api/records/{record_id}", response_model=GenerationRecord)
def patch_record(record_id: str, payload: RecordUpdateRequest) -> GenerationRecord:
    rec = db.update_record(
        record_id,
        is_favorite=payload.is_favorite,
        experiment_tag=payload.experiment_tag,
        reflection_notes=payload.reflection_notes,
        is_offline_demo=payload.is_offline_demo,
    )
    if not rec:
        raise HTTPException(status_code=404, detail="找不到該筆生成紀錄。")
    return rec


@app.delete("/api/records/{record_id}")
def delete_record(record_id: str) -> dict[str, Any]:
    rec = db.get_record(record_id)
    if not rec:
        raise HTTPException(status_code=404, detail="找不到該筆生成紀錄。")
    candidates = [img.url for img in rec.input_images]
    if rec.output_image_url:
        candidates.append(rec.output_image_url)
    db.delete_record(record_id)
    storage.delete_unreferenced_urls(candidates, db.collect_referenced_urls())
    return {"deleted": True, "id": record_id}


@app.delete("/api/records")
def clear_records(confirm: bool = Query(False)) -> dict[str, Any]:
    if not confirm:
        raise HTTPException(status_code=400, detail="清除全部本機紀錄必須加上 ?confirm=true。")
    count = db.clear_all_records()
    storage.clear_media_dirs()
    return {"cleared": True, "deleted_count": count}


@app.get("/api/lab/export")
def export_lab_records(
    format: str = Query("markdown", pattern="^(markdown|json)$"),
    ids: str = Query(""),
) -> PlainTextResponse:
    if ids.strip():
        target_ids = [x.strip() for x in ids.split(",") if x.strip()]
        records = [r for rid in target_ids if (r := db.get_record(rid)) is not None]
    else:
        records = db.list_records(limit=500)

    if format == "json":
        payload = json.dumps([r.model_dump() for r in records], ensure_ascii=False, indent=2)
        return PlainTextResponse(
            content=payload,
            media_type="application/json; charset=utf-8",
            headers={"Content-Disposition": 'attachment; filename="drape-lab-records.json"'},
        )

    md = db.export_records_markdown(records)
    return PlainTextResponse(
        content=md,
        media_type="text/markdown; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="drape-lab-records.md"'},
    )
