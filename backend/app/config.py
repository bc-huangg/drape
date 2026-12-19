from __future__ import annotations

import os
from pathlib import Path
from dotenv import load_dotenv

BACKEND_DIR = Path(__file__).resolve().parent.parent
PROJECT_ROOT = BACKEND_DIR.parent

# 載入 backend/.env（若存在）
load_dotenv(BACKEND_DIR / ".env")

DATA_DIR = BACKEND_DIR / "data"
UPLOADS_DIR = DATA_DIR / "uploads"
OUTPUTS_DIR = DATA_DIR / "outputs"
DB_PATH = DATA_DIR / "stylesync.db"

UPLOADS_DIR.mkdir(parents=True, exist_ok=True)
OUTPUTS_DIR.mkdir(parents=True, exist_ok=True)

DEFAULT_IMAGE_MODEL = (
    os.getenv("STYLESYNC_IMAGE_MODEL", "seedream-5-0-flash").strip() or "seedream-5-0-flash"
)
DEFAULT_IMAGE_RESOLUTION = (
    os.getenv("STYLESYNC_IMAGE_RESOLUTION", "1K").strip() or "1K"
)
DEFAULT_TEXT_MODEL = (
    os.getenv("STYLESYNC_TEXT_MODEL", "gemini-4-hydrogen-openai").strip() or "gemini-4-hydrogen-openai"
)
MAX_IMAGE_EDGE = 1600
MAX_UPLOAD_BYTES = 15 * 1024 * 1024  # 15 MB


def get_gemini_api_key() -> str:
    """從環境變數取得 Gemini API Key，不記錄也不回傳給前端。"""
    key = (os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY") or "").strip()
    if key == "your_gemini_api_key_here":
        return ""
    return key


def get_kie_api_key() -> str:
    """從環境變數取得 kie.ai API Key，不記錄也不回傳給前端。"""
    key = (os.getenv("KIE_API_KEY") or "").strip()
    if key == "your_kie_api_key_here":
        return ""
    return key


def get_apimart_api_key() -> str:
    """從環境變數取得 APIMart API Key，不記錄也不回傳給前端。"""
    key = (os.getenv("APIMART_API_KEY") or "").strip()
    if key == "your_apimart_api_key_here":
        return ""
    return key


def get_apimart_base_url() -> str:
    """取得 APIMart API Base URL，預設 https://api.apimart.ai/v1。"""
    return (os.getenv("APIMART_BASE_URL") or "https://api.apimart.ai/v1").strip().rstrip("/")


def get_image_provider() -> str:
    """決定圖像生成 Provider：可顯式設 STYLESYNC_IMAGE_PROVIDER=apimart|kie|gemini；預設有 APIMART_API_KEY 走 apimart，其次 kie。"""
    explicit = (os.getenv("STYLESYNC_IMAGE_PROVIDER") or "").strip().lower()
    if explicit in ("apimart", "kie", "gemini"):
        return explicit
    if get_apimart_api_key():
        return "apimart"
    return "kie" if get_kie_api_key() else "gemini"


def get_text_provider() -> str:
    """決定多模態文字分析 Provider：可顯式設 STYLESYNC_TEXT_PROVIDER=kie|gemini；預設有 KIE_API_KEY 就走 kie。"""
    explicit = (os.getenv("STYLESYNC_TEXT_PROVIDER") or "").strip().lower()
    if explicit in ("kie", "gemini"):
        return explicit
    return "kie" if get_kie_api_key() else "gemini"


def has_api_key() -> bool:
    """檢查目前是否具備圖像生成與文字分析所需的金鑰。"""
    img_provider = get_image_provider()
    if img_provider == "apimart":
        image_ok = bool(get_apimart_api_key())
    elif img_provider == "kie":
        image_ok = bool(get_kie_api_key())
    else:
        image_ok = bool(get_gemini_api_key())
    text_ok = bool(get_kie_api_key()) if get_text_provider() == "kie" else bool(get_gemini_api_key())
    return image_ok and text_ok
