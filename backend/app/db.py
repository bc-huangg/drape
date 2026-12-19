from __future__ import annotations

import json
import sqlite3
import uuid
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .config import DB_PATH
from .schemas import GenerationRecord, InputImageRef


def _connect(db_path: Path | None = None) -> sqlite3.Connection:
    target = db_path if db_path is not None else DB_PATH
    conn = sqlite3.connect(str(target))
    conn.row_factory = sqlite3.Row
    # 這三項設定只對當前連線有效，WAL 則由 init_db 寫入資料庫。
    conn.execute("PRAGMA synchronous=NORMAL")
    conn.execute("PRAGMA temp_store=MEMORY")
    conn.execute("PRAGMA cache_size=-16000")
    return conn


def init_db(db_path: Path | None = None) -> None:
    with closing(_connect(db_path)) as conn:
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS generation_records (
                id TEXT PRIMARY KEY,
                created_at TEXT NOT NULL,
                feature TEXT NOT NULL,
                model_name TEXT NOT NULL,
                prompt_version TEXT NOT NULL DEFAULT '',
                experiment_tag TEXT NOT NULL DEFAULT '',
                user_request TEXT NOT NULL DEFAULT '',
                full_prompt TEXT NOT NULL,
                model_params_json TEXT NOT NULL DEFAULT '{}',
                input_images_json TEXT NOT NULL DEFAULT '[]',
                output_image_url TEXT,
                output_text TEXT,
                output_json TEXT,
                duration_ms INTEGER NOT NULL DEFAULT 0,
                status TEXT NOT NULL,
                error_message TEXT,
                reflection_notes TEXT NOT NULL DEFAULT '',
                is_favorite INTEGER NOT NULL DEFAULT 0,
                is_offline_demo INTEGER NOT NULL DEFAULT 0
            )
            """
        )
        # 反向掃描升冪索引時，同秒建立的紀錄也會依隱含的 rowid 遞減。
        conn.executescript("""
            CREATE INDEX IF NOT EXISTS idx_records_created ON generation_records(created_at);
            CREATE INDEX IF NOT EXISTS idx_records_feature_created ON generation_records(feature, created_at);
            CREATE INDEX IF NOT EXISTS idx_records_favorite_created ON generation_records(is_favorite, created_at);
            CREATE INDEX IF NOT EXISTS idx_records_tag_created ON generation_records(experiment_tag, created_at);
            CREATE INDEX IF NOT EXISTS idx_records_status_created ON generation_records(status, created_at);
        """)


def _row_to_record(row: sqlite3.Row) -> GenerationRecord:
    input_images_raw = json.loads(row["input_images_json"] or "[]")
    return GenerationRecord(
        id=row["id"],
        created_at=row["created_at"],
        feature=row["feature"],
        model_name=row["model_name"],
        prompt_version=row["prompt_version"] or "",
        experiment_tag=row["experiment_tag"] or "",
        user_request=row["user_request"] or "",
        full_prompt=row["full_prompt"],
        model_params=json.loads(row["model_params_json"] or "{}"),
        input_images=[InputImageRef(**item) for item in input_images_raw],
        output_image_url=row["output_image_url"],
        output_text=row["output_text"],
        output_json=json.loads(row["output_json"]) if row["output_json"] else None,
        duration_ms=row["duration_ms"],
        status=row["status"],
        error_message=row["error_message"],
        reflection_notes=row["reflection_notes"] or "",
        is_favorite=bool(row["is_favorite"]),
        is_offline_demo=bool(row["is_offline_demo"]),
    )


def create_record(
    *,
    feature: str,
    model_name: str,
    full_prompt: str,
    status: str,
    prompt_version: str = "",
    experiment_tag: str = "",
    user_request: str = "",
    model_params: dict[str, Any] | None = None,
    input_images: list[dict[str, str]] | None = None,
    output_image_url: str | None = None,
    output_text: str | None = None,
    output_json: dict[str, Any] | None = None,
    duration_ms: int = 0,
    error_message: str | None = None,
    reflection_notes: str = "",
    is_offline_demo: bool = False,
    db_path: Path | None = None,
) -> GenerationRecord:
    record_id = uuid.uuid4().hex[:12]
    created_at = datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")
    safe_inputs = [
        {"role": item["role"], "url": item["url"], "filename": item["filename"]}
        for item in (input_images or [])
    ]
    with closing(_connect(db_path)) as conn:
        conn.execute(
            """
            INSERT INTO generation_records (
                id, created_at, feature, model_name, prompt_version, experiment_tag,
                user_request, full_prompt, model_params_json, input_images_json,
                output_image_url, output_text, output_json, duration_ms, status,
                error_message, reflection_notes, is_favorite, is_offline_demo
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, ?)
            """,
            (
                record_id,
                created_at,
                feature,
                model_name,
                prompt_version,
                experiment_tag or prompt_version,
                user_request,
                full_prompt,
                json.dumps(model_params or {}, ensure_ascii=False),
                json.dumps(safe_inputs, ensure_ascii=False),
                output_image_url,
                output_text,
                json.dumps(output_json, ensure_ascii=False) if output_json is not None else None,
                duration_ms,
                status,
                error_message,
                reflection_notes,
                1 if is_offline_demo else 0,
            ),
        )
        conn.commit()
        return _fetch_record(conn, record_id)  # type: ignore[return-value]


def get_record(record_id: str, db_path: Path | None = None) -> GenerationRecord | None:
    with closing(_connect(db_path)) as conn:
        return _fetch_record(conn, record_id)


def _fetch_record(conn: sqlite3.Connection, record_id: str) -> GenerationRecord | None:
    row = conn.execute("SELECT * FROM generation_records WHERE id = ?", (record_id,)).fetchone()
    return _row_to_record(row) if row else None


def list_records(
    *,
    feature: str | None = None,
    favorite_only: bool = False,
    experiment_tag: str | None = None,
    status: str | None = None,
    limit: int = 100,
    db_path: Path | None = None,
) -> list[GenerationRecord]:
    clauses: list[str] = []
    params: list[Any] = []
    if feature:
        clauses.append("feature = ?")
        params.append(feature)
    if favorite_only:
        clauses.append("is_favorite = 1")
    if experiment_tag:
        clauses.append("experiment_tag = ?")
        params.append(experiment_tag)
    if status:
        clauses.append("status = ?")
        params.append(status)

    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    sql = f"SELECT * FROM generation_records {where} ORDER BY created_at DESC, rowid DESC LIMIT ?"
    params.append(max(1, min(limit, 500)))

    with closing(_connect(db_path)) as conn:
        rows = conn.execute(sql, params).fetchall()
    return [_row_to_record(r) for r in rows]


def update_record(
    record_id: str,
    *,
    is_favorite: bool | None = None,
    experiment_tag: str | None = None,
    reflection_notes: str | None = None,
    is_offline_demo: bool | None = None,
    db_path: Path | None = None,
) -> GenerationRecord | None:
    updates: list[str] = []
    params: list[Any] = []
    if is_favorite is not None:
        updates.append("is_favorite = ?")
        params.append(1 if is_favorite else 0)
    if experiment_tag is not None:
        updates.append("experiment_tag = ?")
        params.append(experiment_tag.strip())
    if reflection_notes is not None:
        updates.append("reflection_notes = ?")
        params.append(reflection_notes)
    if is_offline_demo is not None:
        updates.append("is_offline_demo = ?")
        params.append(1 if is_offline_demo else 0)

    if not updates:
        return get_record(record_id, db_path=db_path)

    params.append(record_id)
    with closing(_connect(db_path)) as conn:
        cur = conn.execute(f"UPDATE generation_records SET {', '.join(updates)} WHERE id = ?", params)
        conn.commit()
        if cur.rowcount == 0:
            return None
        return _fetch_record(conn, record_id)


def delete_record(record_id: str, db_path: Path | None = None) -> bool:
    with closing(_connect(db_path)) as conn:
        cur = conn.execute("DELETE FROM generation_records WHERE id = ?", (record_id,))
        conn.commit()
    return cur.rowcount > 0


def clear_all_records(db_path: Path | None = None) -> int:
    with closing(_connect(db_path)) as conn:
        cur = conn.execute("DELETE FROM generation_records")
        conn.commit()
    return cur.rowcount


def count_records(db_path: Path | None = None) -> int:
    with closing(_connect(db_path)) as conn:
        row = conn.execute("SELECT COUNT(*) AS cnt FROM generation_records").fetchone()
    return int(row["cnt"]) if row else 0


def collect_referenced_urls(db_path: Path | None = None) -> set[str]:
    """收集目前所有紀錄仍引用的本機圖片 URL。"""
    urls: set[str] = set()
    with closing(_connect(db_path)) as conn:
        rows = conn.execute("SELECT input_images_json, output_image_url FROM generation_records").fetchall()
    for row in rows:
        if row["output_image_url"]:
            urls.add(str(row["output_image_url"]))
        for item in json.loads(row["input_images_json"] or "[]"):
            if item.get("url"):
                urls.add(str(item["url"]))
    return urls


def export_records_markdown(records: list[GenerationRecord]) -> str:
    """匯出適合貼入期末報告的 AI Generation Lab Markdown 紀錄（絕不含 API Key）。"""
    lines: list[str] = [
        "# DRAPE｜AI Generation Lab 生成實驗紀錄",
        "",
        f"- 匯出時間：{datetime.now(timezone.utc).astimezone().isoformat(timespec='seconds')}",
        f"- 紀錄筆數：{len(records)}",
        "- 備註：本紀錄由 DRAPE 本機 SQLite 資料庫匯出，不含任何 API Key 或敏感憑證。",
        "",
    ]
    for idx, rec in enumerate(records, start=1):
        demo_badge = "（離線預生成示範）" if rec.is_offline_demo else ""
        lines.extend(
            [
                f"## {idx}. [{rec.feature}] {rec.experiment_tag or rec.prompt_version or '未標記'} — `{rec.id}`{demo_badge}",
                "",
                f"- **生成時間**：{rec.created_at}",
                f"- **使用模型**：`{rec.model_name}`",
                f"- **狀態／耗時**：`{rec.status}` / {rec.duration_ms} ms",
                f"- **使用者需求**：{rec.user_request or '（無額外文字需求）'}",
                f"- **模型參數**：`{json.dumps(rec.model_params, ensure_ascii=False)}`",
                f"- **輸入圖片**：{', '.join(f'{i.role}: `{i.url}`' for i in rec.input_images) or '無'}",
                f"- **輸出圖片**：`{rec.output_image_url}`" if rec.output_image_url else "- **輸出圖片**：無",
                "",
                "### 完整送出 Prompt",
                "```text",
                rec.full_prompt,
                "```",
                "",
            ]
        )
        if rec.output_json:
            lines.extend(
                [
                    "### 結構化輸出結果",
                    "```json",
                    json.dumps(rec.output_json, ensure_ascii=False, indent=2),
                    "```",
                    "",
                ]
            )
        elif rec.output_text:
            lines.extend(["### 文字輸出", rec.output_text, ""])
        if rec.error_message:
            lines.extend([f"- **錯誤訊息**：{rec.error_message}", ""])
        if rec.reflection_notes:
            lines.extend(["### 使用者反思與觀察備註", rec.reflection_notes, ""])
        lines.append("---")
        lines.append("")
    return "\n".join(lines)
