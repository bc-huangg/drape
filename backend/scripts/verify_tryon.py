"""
DRAPE 真實虛擬試穿模型可行性驗證與 V1/V2/V3 Prompt 實驗腳本。

用法（需先於 backend/.env 填入 KIE_API_KEY，或於 provider=gemini 時填入 GEMINI_API_KEY）：
  .venv\\Scripts\\python.exe scripts\\verify_tryon.py --person path\\to\\person.jpg --garment path\\to\\garment.jpg
"""
from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))

from app import db, gemini_service, prompts, storage  # noqa: E402
from app.config import DEFAULT_IMAGE_MODEL, has_api_key  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description="執行真實虛擬試穿模型 V1/V2/V3 對照實驗")
    parser.add_argument("--person", required=True, help="人物半身或全身照片路徑")
    parser.add_argument("--garment", required=True, help="服裝商品照或平拍照路徑")
    parser.add_argument("--versions", nargs="+", default=["V1", "V2", "V3"], help="欲測試的 Prompt 版本（預設 V1 V2 V3）")
    parser.add_argument("--model", default=DEFAULT_IMAGE_MODEL, help="指定圖像模型名稱")
    parser.add_argument("--mark-offline-demo", action="store_true", help="將產生的紀錄標記為離線預生成示範")
    args = parser.parse_args()

    if not has_api_key():
        print("[ERROR] 尚未設定 API 金鑰（KIE_API_KEY 或備援 GEMINI_API_KEY）。請先建立 backend/.env 並填入有效金鑰。")
        return 1

    person_path = Path(args.person)
    garment_path = Path(args.garment)
    if not person_path.is_file() or not garment_path.is_file():
        print("[ERROR] 找不到人物照或服裝照，請確認檔案路徑。")
        return 1

    db.init_db()
    person_saved = storage.save_uploaded_image(person_path.read_bytes(), "person")
    garment_saved = storage.save_uploaded_image(garment_path.read_bytes(), "garment")
    inputs = [person_saved, garment_saved]

    print(f"使用模型：{args.model}")
    print(f"人物圖：{person_saved['url']} | 服裝圖：{garment_saved['url']}\n")

    for ver in args.versions:
        resolved_ver, full_prompt = prompts.build_tryon_prompt(prompt_version=ver)
        print(f"--- 執行 {resolved_ver} ---")
        t0 = time.perf_counter()
        try:
            out_b64, out_mime, params = gemini_service.generate_image_with_references(
                prompt=full_prompt,
                images=inputs,
                model=args.model,
            )
            saved_out = storage.save_output_image(out_b64, out_mime, prefix=f"exp_{resolved_ver}")
            duration_ms = int((time.perf_counter() - t0) * 1000)
            rec = db.create_record(
                feature="tryon",
                model_name=args.model,
                prompt_version=resolved_ver,
                experiment_tag=resolved_ver,
                user_request=f"Prompt Engineering 對照實驗（{resolved_ver}）",
                full_prompt=full_prompt,
                model_params=params,
                input_images=inputs,
                output_image_url=saved_out["url"],
                duration_ms=duration_ms,
                status="success",
                is_offline_demo=args.mark_offline_demo,
            )
            print(f"[OK] {resolved_ver} 完成（{duration_ms} ms）-> {saved_out['url']}（record_id={rec.id}）")
        except gemini_service.GeminiServiceError as exc:
            duration_ms = int((time.perf_counter() - t0) * 1000)
            db.create_record(
                feature="tryon",
                model_name=args.model,
                prompt_version=resolved_ver,
                experiment_tag=resolved_ver,
                user_request=f"Prompt Engineering 對照實驗（{resolved_ver}）",
                full_prompt=full_prompt,
                input_images=inputs,
                duration_ms=duration_ms,
                status="error",
                error_message=str(exc),
            )
            print(f"[FAIL] {resolved_ver} 失敗（{duration_ms} ms）：{exc}")

    print("\n實驗結束！啟動前後端後可直接至「生成實驗室 Generation Lab」並排比較與匯出 Markdown 報告。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
