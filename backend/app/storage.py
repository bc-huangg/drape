from __future__ import annotations

import base64
import io
import uuid
from pathlib import Path
from PIL import Image, ImageOps

from .config import MAX_IMAGE_EDGE, MAX_UPLOAD_BYTES, OUTPUTS_DIR, UPLOADS_DIR


class ImageValidationError(ValueError):
    """使用者上傳非合法圖片或超過檔案大小上限。"""


def normalize_image_bytes(raw: bytes) -> tuple[bytes, str, str]:
    """驗證並正規化圖片（自動套用 EXIF 轉向、過大圖等比縮放），回傳 (bytes, mime_type, ext)。"""
    if not raw:
        raise ImageValidationError("上傳的圖片內容為空。")
    if len(raw) > MAX_UPLOAD_BYTES:
        raise ImageValidationError("圖片檔案超過 15 MB 上限，請壓縮後重試。")

    try:
        with Image.open(io.BytesIO(raw)) as img:
            ImageOps.exif_transpose(img, in_place=True)
            if max(img.size) > MAX_IMAGE_EDGE:
                img.thumbnail((MAX_IMAGE_EDGE, MAX_IMAGE_EDGE), Image.Resampling.LANCZOS)

            buf = io.BytesIO()
            if img.mode in ("RGBA", "LA", "P"):
                img.save(buf, format="PNG", compress_level=2)
                return buf.getvalue(), "image/png", ".png"

            if img.mode != "RGB":
                img = img.convert("RGB")
            img.save(buf, format="JPEG", quality=92)
            return buf.getvalue(), "image/jpeg", ".jpg"
    except ImageValidationError:
        raise
    except Exception as exc:
        raise ImageValidationError(f"無法解析圖片格式，請上傳 PNG / JPG / WEBP 圖片。（{exc}）") from exc


def save_uploaded_image(raw: bytes, role: str) -> dict[str, str]:
    """驗證並儲存上傳圖檔至 data/uploads，回傳 {role, filename, url, mime_type, b64}。"""
    return save_normalized_image(normalize_image_bytes(raw), role)


def save_normalized_image(image: tuple[bytes, str, str], role: str) -> dict[str, str]:
    normalized, mime_type, ext = image
    filename = f"{role}_{uuid.uuid4().hex[:12]}{ext}"
    path = UPLOADS_DIR / filename
    path.write_bytes(normalized)
    return {
        "role": role,
        "filename": filename,
        "url": f"/static/uploads/{filename}",
        "mime_type": mime_type,
        "b64": base64.b64encode(normalized).decode("ascii"),
    }


def save_output_image(b64_data: str, mime_type: str = "image/png", prefix: str = "out") -> dict[str, str]:
    """將模型回傳的 base64 圖片寫入 data/outputs。"""
    raw = base64.b64decode(b64_data)
    mime_lower = (mime_type or "").lower()
    if "png" in mime_lower:
        ext = ".png"
    elif "webp" in mime_lower:
        ext = ".webp"
    else:
        ext = ".jpg"
    filename = f"{prefix}_{uuid.uuid4().hex[:12]}{ext}"
    path = OUTPUTS_DIR / filename
    path.write_bytes(raw)
    return {
        "filename": filename,
        "url": f"/static/outputs/{filename}",
        "mime_type": mime_type,
    }


def _resolve_static_path(static_url: str) -> Path | None:
    if static_url.startswith("/static/outputs/"):
        base_dir = OUTPUTS_DIR
        rel = static_url.removeprefix("/static/outputs/")
    elif static_url.startswith("/static/uploads/"):
        base_dir = UPLOADS_DIR
        rel = static_url.removeprefix("/static/uploads/")
    else:
        return None

    filename = Path(rel).name
    if not filename or filename == ".gitkeep":
        return None
    target = (base_dir / filename).resolve()
    if base_dir.resolve() not in target.parents:
        return None
    return target


def load_static_image_as_input(static_url: str, role: str) -> dict[str, str]:
    """將本機 /static/uploads/... 或 /static/outputs/... 圖片讀回 base64（防止路徑穿越）。"""
    target = _resolve_static_path(static_url)
    if target is None:
        raise ImageValidationError("無效的本機圖片路徑。")
    if not target.is_file():
        raise ImageValidationError(f"找不到圖片檔案：{target.name}")

    raw = target.read_bytes()
    suffix = target.suffix.lower()
    if suffix == ".png":
        mime_type = "image/png"
    elif suffix == ".webp":
        mime_type = "image/webp"
    else:
        mime_type = "image/jpeg"
    return {
        "role": role,
        "filename": target.name,
        "url": static_url,
        "mime_type": mime_type,
        "b64": base64.b64encode(raw).decode("ascii"),
    }


def delete_unreferenced_urls(candidate_urls: list[str], still_referenced: set[str]) -> int:
    """刪除不再被任何紀錄引用的本機圖片檔（不刪除 .gitkeep）。"""
    deleted = 0
    seen: set[str] = set()
    for url in candidate_urls:
        if not url or url in seen or url in still_referenced:
            continue
        seen.add(url)
        target = _resolve_static_path(url)
        if target is not None and target.is_file():
            target.unlink(missing_ok=True)
            deleted += 1
    return deleted


def clear_media_dirs() -> int:
    """清空 uploads 與 outputs 目錄內的圖片檔（保留 .gitkeep）。"""
    deleted = 0
    for base_dir in (UPLOADS_DIR, OUTPUTS_DIR):
        base_resolved = base_dir.resolve()
        if not base_resolved.is_dir():
            continue
        for entry in base_resolved.iterdir():
            if entry.is_file() and entry.name != ".gitkeep":
                entry.unlink(missing_ok=True)
                deleted += 1
    return deleted
