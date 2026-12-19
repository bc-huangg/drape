from __future__ import annotations

import base64
import io
from contextlib import closing
from pathlib import Path
from threading import Barrier

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from app import db, gemini_service, main, storage
from app.schemas import BattleOutfitEvaluation, OutfitAnalysisResult, OutfitBattleResult


def _make_png_bytes(color: tuple[int, int, int] = (200, 180, 160)) -> bytes:
    img = Image.new("RGB", (64, 64), color)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


@pytest.fixture()
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    db_file = tmp_path / "test.db"
    up_dir = tmp_path / "uploads"
    out_dir = tmp_path / "outputs"
    up_dir.mkdir()
    out_dir.mkdir()

    monkeypatch.setattr(db, "DB_PATH", db_file)
    monkeypatch.setattr(storage, "UPLOADS_DIR", up_dir)
    monkeypatch.setattr(storage, "OUTPUTS_DIR", out_dir)
    for route in main.app.routes:
        if route.name in ("uploads", "outputs"):
            directory = str(tmp_path / route.name)
            monkeypatch.setattr(route.app, "directory", directory)
            monkeypatch.setattr(route.app, "all_directories", [directory])
    db.init_db(db_file)

    with TestClient(main.app) as test_client:
        yield test_client


def test_health_and_meta(client: TestClient):
    r_health = client.get("/api/health")
    assert r_health.status_code == 200
    body = r_health.json()
    assert body["status"] == "ok"
    assert "image_model" in body and "text_model" in body

    r_meta = client.get("/api/meta")
    assert r_meta.status_code == 200
    meta = r_meta.json()
    assert [v["version"] for v in meta["tryon_prompt_versions"]] == ["V1", "V2", "V3"]
    assert len(meta["style_presets"]) == 8
    assert len(meta["battle_occasions"]) == 5


def test_gzip_and_meta_cache(client: TestClient, monkeypatch: pytest.MonkeyPatch):
    db.create_record(feature="tryon", model_name="mock", full_prompt="test" * 500, status="success")
    for path in ("/api/meta", "/api/records"):
        plain = client.get(path, headers={"Accept-Encoding": "identity"})
        compressed = client.get(path, headers={"Accept-Encoding": "gzip"})
        assert compressed.headers.get("content-encoding") == "gzip"
        assert int(compressed.headers["content-length"]) < len(plain.content)
        assert compressed.json() == plain.json()
    for configured in (False, True):
        monkeypatch.setattr(main, "has_api_key", lambda: configured)
        assert client.get("/api/meta").json()["api_key_configured"] is configured


def test_static_cache(client: TestClient):
    raw = _make_png_bytes()
    upload = storage.save_uploaded_image(raw, "battle_1")
    output = storage.save_output_image(base64.b64encode(raw).decode(), prefix="tryon_V3")
    for item in (upload, output):
        response = client.get(item["url"])
        assert response.status_code == 200
        assert response.headers.get("cache-control") == "public, max-age=31536000, immutable"
        assert response.headers["last-modified"]
        cached = client.get(item["url"], headers={"If-None-Match": response.headers["etag"]})
        assert cached.status_code == 304
        assert cached.headers["cache-control"] == response.headers["cache-control"]
    (storage.UPLOADS_DIR / "mutable.png").write_bytes(raw)
    assert "immutable" not in client.get("/static/uploads/mutable.png").headers.get("cache-control", "")


def test_db_performance_settings(client: TestClient):
    with closing(db._connect()) as conn:
        assert conn.execute("PRAGMA journal_mode").fetchone()[0] == "wal"
        assert conn.execute("PRAGMA synchronous").fetchone()[0] == 1
        assert conn.execute("PRAGMA temp_store").fetchone()[0] == 2
        assert conn.execute("PRAGMA cache_size").fetchone()[0] == -16000
        indexes = {row["name"] for row in conn.execute("PRAGMA index_list(generation_records)")}
        assert {
            "idx_records_created", "idx_records_feature_created", "idx_records_favorite_created",
            "idx_records_tag_created", "idx_records_status_created",
        } <= indexes


@pytest.mark.parametrize("invalid_field", ["person_image", "garment_image"])
def test_invalid_image_rejected(client: TestClient, invalid_field: str):
    res = client.post(
        "/api/tryon",
        files={
            "person_image": ("p.png", _make_png_bytes(), "image/png"),
            "garment_image": ("g.png", _make_png_bytes(), "image/png"),
            invalid_field: ("bad.txt", b"not-an-image", "text/plain"),
        },
    )
    assert res.status_code == 400
    assert not list(storage.UPLOADS_DIR.iterdir())


def test_battle_missing_record_does_not_save_upload(client: TestClient):
    response = client.post(
        "/api/battle",
        files={"outfit_images": ("p.png", _make_png_bytes(), "image/png")},
        data={"record_ids": "missing"},
    )
    assert response.status_code == 404
    assert not list(storage.UPLOADS_DIR.iterdir())


def test_tryon_and_lab_lifecycle(client: TestClient, monkeypatch: pytest.MonkeyPatch):
    fake_out_b64 = base64.b64encode(_make_png_bytes((50, 50, 50))).decode("ascii")
    normalize = storage.normalize_image_bytes
    barrier = Barrier(2, timeout=5)

    def parallel_normalize(raw):
        barrier.wait()
        return normalize(raw)

    monkeypatch.setattr(storage, "normalize_image_bytes", parallel_normalize)

    def fake_gen(*, prompt, images, model=None, aspect_ratio=None):
        assert len(images) == 2
        assert [img["role"] for img in images] == ["person", "garment"]
        assert "Person Consistency" in prompt
        return fake_out_b64, "image/png", {"response_format": "image", "reference_image_count": 2}

    monkeypatch.setattr(gemini_service, "generate_image_with_references", fake_gen)

    res = client.post(
        "/api/tryon",
        files={
            "person_image": ("p.png", _make_png_bytes((220, 200, 190)), "image/png"),
            "garment_image": ("g.png", _make_png_bytes((30, 60, 120)), "image/png"),
        },
        data={"prompt_version": "V3", "user_note": "保留自然光線"},
    )
    assert res.status_code == 200
    rec = res.json()
    assert rec["feature"] == "tryon"
    assert rec["prompt_version"] == "V3"
    assert rec["status"] == "success"
    assert rec["output_image_url"].startswith("/static/outputs/")

    # Patch favorite + reflection notes + tag
    patch = client.patch(
        f"/api/records/{rec['id']}",
        json={"is_favorite": True, "experiment_tag": "V3-test", "reflection_notes": "臉部一致性良好"},
    )
    assert patch.status_code == 200
    patched = patch.json()
    assert patched["is_favorite"] is True
    assert patched["experiment_tag"] == "V3-test"
    assert patched["reflection_notes"] == "臉部一致性良好"

    # Export Markdown & JSON
    md = client.get("/api/lab/export?format=markdown")
    assert md.status_code == 200
    assert "臉部一致性良好" in md.text
    assert "V3-test" in md.text

    js = client.get("/api/lab/export?format=json")
    assert js.status_code == 200
    assert rec["id"] in js.text


def test_analyze_and_battle_structured_output(client: TestClient, monkeypatch: pytest.MonkeyPatch):
    def fake_analyze(*, prompt, images, schema_model, model=None):
        if schema_model is OutfitAnalysisResult:
            obj = OutfitAnalysisResult(
                overall_style="韓系極簡日常風",
                color_harmony="米白與炭灰形成低對比質感層次",
                suitable_occasions=["日常通勤", "咖啡廳約會", "展覽參觀"],
                highlights=["肩線俐落", "配色乾淨協調"],
                improvements=["可加一條細皮帶強調腰線"],
                shoes_and_accessories=["白色皮革樂福鞋", "霧面銀色細錶"],
            )
            return obj, obj.model_dump_json(), {"response_format": "application/json"}
        obj = OutfitBattleResult(
            occasion="求職面試",
            winner_index=2,
            winner_reason="第 2 套線條較俐落，色彩穩重且專業感較高。",
            evaluations=[
                BattleOutfitEvaluation(
                    outfit_index=1,
                    outfit_label="寬鬆休閒丹寧風",
                    occasion_fit_score=5,
                    visual_harmony_score=8,
                    style_summary="輕鬆有活力但略偏休閒",
                    pros=["自然親和", "層次豐富"],
                    cons=["正式度偏低"],
                ),
                BattleOutfitEvaluation(
                    outfit_index=2,
                    outfit_label="炭灰西裝外套穿搭",
                    occasion_fit_score=9,
                    visual_harmony_score=9,
                    style_summary="乾淨俐落的現代商務感",
                    pros=["符合面試禮儀", "比例修長"],
                    cons=["略偏保守"],
                ),
            ],
            styling_tip="搭配簡潔手錶與深色皮鞋可再提升專業度。",
        )
        return obj, obj.model_dump_json(), {"response_format": "application/json"}

    monkeypatch.setattr(gemini_service, "analyze_images_structured", fake_analyze)

    r_an = client.post(
        "/api/analyze",
        files={"outfit_image": ("o.png", _make_png_bytes(), "image/png")},
        data={"context_note": "平日上班"},
    )
    assert r_an.status_code == 200
    assert r_an.json()["output_json"]["overall_style"] == "韓系極簡日常風"

    r_bt = client.post(
        "/api/battle",
        files=[
            ("outfit_images", ("o1.png", _make_png_bytes((100, 100, 100)), "image/png")),
            ("outfit_images", ("o2.png", _make_png_bytes((40, 40, 40)), "image/png")),
        ],
        data={"occasion": "求職面試"},
    )
    assert r_bt.status_code == 200
    battle_out = r_bt.json()["output_json"]
    assert battle_out["winner_index"] == 2
    assert "主觀" in battle_out["subjective_disclaimer"]


def test_clear_requires_confirm(client: TestClient):
    res = client.delete("/api/records")
    assert res.status_code == 400
    res_ok = client.delete("/api/records?confirm=true")
    assert res_ok.status_code == 200


def test_db_isolation_and_no_prod_db_created(client: TestClient, tmp_path: Path):
    prod_db = Path(__file__).resolve().parent.parent / "data" / "stylesync.db"
    test_db = tmp_path / "test.db"

    rec = db.create_record(
        feature="tryon",
        model_name="mock-model",
        full_prompt="p",
        status="success",
    )
    assert db.get_record(rec.id, db_path=test_db) is not None
    if prod_db.exists():
        assert db.get_record(rec.id, db_path=prod_db) is None


def test_offline_demo_patch_and_webp_roundtrip(client: TestClient, monkeypatch: pytest.MonkeyPatch):
    fake_webp_b64 = base64.b64encode(_make_png_bytes((20, 80, 120))).decode("ascii")

    def fake_gen(*, prompt, images, model=None, aspect_ratio=None):
        return fake_webp_b64, "image/webp", {"response_format": "image"}

    monkeypatch.setattr(gemini_service, "generate_image_with_references", fake_gen)

    res = client.post(
        "/api/tryon",
        files={
            "person_image": ("p.png", _make_png_bytes((200, 180, 170)), "image/png"),
            "garment_image": ("g.png", _make_png_bytes((30, 60, 120)), "image/png"),
        },
        data={"prompt_version": "V1"},
    )
    assert res.status_code == 200
    rec = res.json()
    assert rec["output_image_url"].endswith(".webp")

    loaded = storage.load_static_image_as_input(rec["output_image_url"], "outfit")
    assert loaded["mime_type"] == "image/webp"

    patched = client.patch(f"/api/records/{rec['id']}", json={"is_offline_demo": True})
    assert patched.status_code == 200
    assert patched.json()["is_offline_demo"] is True


def test_delete_cleans_unreferenced_only_and_clear_wipes_media(client: TestClient, monkeypatch: pytest.MonkeyPatch):
    fake_out_b64 = base64.b64encode(_make_png_bytes((50, 50, 50))).decode("ascii")
    monkeypatch.setattr(
        gemini_service,
        "generate_image_with_references",
        lambda **_: (fake_out_b64, "image/png", {"response_format": "image"}),
    )

    r1 = client.post(
        "/api/tryon",
        files={
            "person_image": ("p.png", _make_png_bytes((220, 200, 190)), "image/png"),
            "garment_image": ("g.png", _make_png_bytes((30, 60, 120)), "image/png"),
        },
    ).json()
    shared_out_url = r1["output_image_url"]
    shared_out_name = Path(shared_out_url).name
    r1_person_name = Path(r1["input_images"][0]["url"]).name

    r2 = db.create_record(
        feature="analyze",
        model_name="mock-text",
        full_prompt="analyze",
        status="success",
        input_images=[{"role": "outfit", "url": shared_out_url, "filename": shared_out_name}],
    )

    assert (storage.OUTPUTS_DIR / shared_out_name).is_file()
    assert (storage.UPLOADS_DIR / r1_person_name).is_file()

    # Delete r1: unreferenced input removed, shared output retained
    del1 = client.delete(f"/api/records/{r1['id']}")
    assert del1.status_code == 200
    assert not (storage.UPLOADS_DIR / r1_person_name).is_file()
    assert (storage.OUTPUTS_DIR / shared_out_name).is_file()

    # Clear all: removes remaining record and all media files
    assert r2.id
    clr = client.delete("/api/records?confirm=true")
    assert clr.status_code == 200
    assert not (storage.OUTPUTS_DIR / shared_out_name).is_file()
    assert [p for p in storage.UPLOADS_DIR.iterdir() if p.name != ".gitkeep"] == []
    assert [p for p in storage.OUTPUTS_DIR.iterdir() if p.name != ".gitkeep"] == []


def test_battle_validation_and_disclaimer_fallback(client: TestClient, monkeypatch: pytest.MonkeyPatch):
    # Single image rejected before writing uploads
    res_one = client.post(
        "/api/battle",
        files=[("outfit_images", ("o1.png", _make_png_bytes(), "image/png"))],
        data={"occasion": "約會"},
    )
    assert res_one.status_code == 400
    assert list(storage.UPLOADS_DIR.iterdir()) == []

    # Blank subjective_disclaimer falls back to default
    obj = OutfitBattleResult(
        occasion="約會",
        winner_index=1,
        winner_reason="第 1 套柔和協調。",
        evaluations=[
            BattleOutfitEvaluation(
                outfit_index=1,
                outfit_label="A",
                occasion_fit_score=8,
                visual_harmony_score=8,
                style_summary="乾淨",
                pros=["自然", "耐看"],
                cons=["略素"],
            ),
            BattleOutfitEvaluation(
                outfit_index=2,
                outfit_label="B",
                occasion_fit_score=6,
                visual_harmony_score=7,
                style_summary="街頭",
                pros=["有個性", "好活動"],
                cons=["偏休閒"],
            ),
        ],
        styling_tip="可加簡約項鍊。",
        subjective_disclaimer="   ",
    )
    assert "主觀" in obj.subjective_disclaimer

    # Out-of-range winner_index returns 502 and logs error record
    bad_obj = obj.model_copy(update={"winner_index": 3})
    monkeypatch.setattr(
        gemini_service,
        "analyze_images_structured",
        lambda **_: (bad_obj, bad_obj.model_dump_json(), {"response_format": "application/json"}),
    )
    res_bad = client.post(
        "/api/battle",
        files=[
            ("outfit_images", ("o1.png", _make_png_bytes((100, 100, 100)), "image/png")),
            ("outfit_images", ("o2.png", _make_png_bytes((40, 40, 40)), "image/png")),
        ],
        data={"occasion": "約會"},
    )
    assert res_bad.status_code == 502
    assert "無效的勝出編號" in res_bad.json()["detail"]
    records = db.list_records(status="error")
    assert len(records) == 1
    assert records[0].feature == "battle"


def test_kie_service_upload_create_poll_download(monkeypatch: pytest.MonkeyPatch):
    from app import kie_service

    png_bytes = _make_png_bytes((12, 34, 56))
    calls: list[tuple[str, str]] = []

    class FakeResp:
        def __init__(self, status_code=200, json_data=None, content=b"", headers=None):
            self.status_code = status_code
            self._json = json_data or {}
            self.content = content
            self.text = str(self._json)
            self.headers = headers or {}

        def json(self):
            return self._json

        def raise_for_status(self):
            if self.status_code >= 400:
                raise RuntimeError(f"HTTP {self.status_code}")

    class FakeClient:
        def __init__(self, *args, **kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def post(self, url, **kwargs):
            calls.append(("POST", url))
            if "file-base64-upload" in url:
                return FakeResp(json_data={"code": 200, "data": {"downloadUrl": "https://cdn.example/ref.png"}})
            if "createTask" in url:
                payload = kwargs["json"]
                assert payload["model"] == "nano-banana-pro"
                assert payload["input"]["image_input"] == ["https://cdn.example/ref.png", "https://cdn.example/ref.png"]
                return FakeResp(json_data={"code": 200, "data": {"taskId": "task_abc"}})
            raise AssertionError(f"Unexpected POST {url}")

        def get(self, url, **kwargs):
            calls.append(("GET", url))
            if "recordInfo" in url:
                return FakeResp(
                    json_data={
                        "code": 200,
                        "data": {
                            "state": "success",
                            "resultJson": '{"resultUrls":["https://cdn.example/out.png"]}',
                        },
                    }
                )
            if url == "https://cdn.example/out.png":
                return FakeResp(content=png_bytes, headers={"content-type": "image/png"})
            raise AssertionError(f"Unexpected GET {url}")

    monkeypatch.setattr(kie_service, "get_kie_api_key", lambda: "secret-kie-key")
    monkeypatch.setattr(kie_service.httpx, "Client", FakeClient)

    b64_in = base64.b64encode(png_bytes).decode("ascii")
    imgs = [
        {"role": "person", "filename": "p.png", "mime_type": "image/png", "b64": b64_in},
        {"role": "garment", "filename": "g.png", "mime_type": "image/png", "b64": b64_in},
    ]
    out_b64, mime, params = kie_service.generate_image_with_kie(
        prompt="try on",
        images=imgs,
        model="nano-banana-pro",
        poll_interval_sec=0.0,
    )
    assert mime == "image/png"
    assert base64.b64decode(out_b64) == png_bytes
    assert params["provider"] == "kie.ai"
    assert params["task_id"] == "task_abc"
    assert [c[0] for c in calls] == ["POST", "POST", "POST", "GET", "GET"]


def test_kie_service_structured_vision_analysis(monkeypatch: pytest.MonkeyPatch):
    from app import kie_service

    png_bytes = _make_png_bytes((90, 90, 90))
    fenced_json = (
        "```json\n"
        '{"overall_style":"日系簡約","color_harmony":"米白搭配炭灰層次柔和",'
        '"suitable_occasions":["日常通勤","咖啡廳"],"highlights":["比例俐落","配色乾淨"],'
        '"improvements":["可加細皮帶"],"shoes_and_accessories":["白色帆布鞋","帆布托特包"],'
        '"subjective_note":"AI 主觀建議"}\n```'
    )

    class FakeResp:
        def __init__(self, json_data):
            self.status_code = 200
            self._json = json_data
            self.text = str(json_data)

        def json(self):
            return self._json

    class FakeClient:
        def __init__(self, *args, **kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def post(self, url, **kwargs):
            if "file-base64-upload" in url:
                return FakeResp({"code": 200, "data": {"downloadUrl": "https://cdn.example/outfit.png"}})
            if "/gemini-3.1-pro/v1/chat/completions" in url:
                return FakeResp({"choices": [{"message": {"content": fenced_json}}]})
            raise AssertionError(f"Unexpected POST {url}")

    monkeypatch.setattr(kie_service, "get_kie_api_key", lambda: "secret-kie-key")
    monkeypatch.setattr(kie_service.httpx, "Client", FakeClient)

    b64_in = base64.b64encode(png_bytes).decode("ascii")
    parsed, raw_text, params = kie_service.analyze_images_structured_with_kie(
        prompt="分析穿搭",
        images=[{"role": "outfit", "filename": "o.png", "mime_type": "image/png", "b64": b64_in}],
        schema_model=OutfitAnalysisResult,
        model="gemini-3.1-pro",
    )
    assert parsed.overall_style == "日系簡約"
    assert raw_text.startswith("{")
    assert params["provider"] == "kie.ai"


def test_kie_extract_json_with_surrounding_prose():
    from app import kie_service

    raw = '以下為分析結果：\n{"overall_style": "極簡質感", "score": 9}\n以上供參考。'
    extracted = kie_service._extract_json_text(raw)
    assert extracted == '{"overall_style": "極簡質感", "score": 9}'


def test_kie_poll_fails_fast_on_401(monkeypatch: pytest.MonkeyPatch):
    from app import kie_service

    poll_count = 0

    class FakeResp:
        def __init__(self, status_code=200, json_data=None, text=""):
            self.status_code = status_code
            self._json = json_data or {}
            self.text = text or str(self._json)

        def json(self):
            return self._json

    class FakeClient:
        def __init__(self, *args, **kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def post(self, url, **kwargs):
            if "file-base64-upload" in url:
                return FakeResp(json_data={"code": 200, "data": {"downloadUrl": "https://cdn.example/ref.png"}})
            if "createTask" in url:
                return FakeResp(json_data={"code": 200, "data": {"taskId": "task_401"}})
            raise AssertionError(f"Unexpected POST {url}")

        def get(self, url, **kwargs):
            nonlocal poll_count
            poll_count += 1
            return FakeResp(status_code=401, text="Unauthorized")

    monkeypatch.setattr(kie_service, "get_kie_api_key", lambda: "secret-kie-key")
    monkeypatch.setattr(kie_service.httpx, "Client", FakeClient)

    b64_in = base64.b64encode(_make_png_bytes((1, 2, 3))).decode("ascii")
    with pytest.raises(kie_service.KieServiceError, match="HTTP 401"):
        kie_service.generate_image_with_kie(
            prompt="try on",
            images=[{"role": "person", "filename": "p.png", "mime_type": "image/png", "b64": b64_in}],
            poll_interval_sec=0.0,
            max_wait_sec=5.0,
        )
    assert poll_count == 1


def test_apimart_service_async_task_poll_and_download(monkeypatch: pytest.MonkeyPatch):
    from app import apimart_service

    png_bytes = _make_png_bytes((15, 25, 35))
    calls: list[tuple[str, str]] = []

    class FakeResp:
        def __init__(self, status_code=200, json_data=None, content=b"", headers=None, text=""):
            self.status_code = status_code
            self._json = json_data or {}
            self.content = content
            self.text = text or str(self._json)
            self.headers = headers or {}

        def json(self):
            return self._json

        def raise_for_status(self):
            if self.status_code >= 400:
                raise RuntimeError(f"HTTP {self.status_code}")

    class FakeClient:
        def __init__(self, *args, **kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def post(self, url, **kwargs):
            calls.append(("POST", url))
            assert url.endswith("/images/generations")
            payload = kwargs["json"]
            assert payload["model"] == "seedream-5-0-flash"
            assert payload["resolution"] == "1K"
            assert len(payload["image_urls"]) == 2
            assert payload["image_urls"][0].startswith("data:image/png;base64,")
            return FakeResp(json_data={"code": 200, "data": [{"task_id": "task_apm_1"}]})

        def get(self, url, **kwargs):
            calls.append(("GET", url))
            if "/tasks/task_apm_1" in url:
                return FakeResp(
                    json_data={
                        "data": {
                            "status": "completed",
                            "result": {"images": [{"url": ["https://cdn.apimart.example/out.png"]}]},
                        }
                    }
                )
            if url == "https://cdn.apimart.example/out.png":
                return FakeResp(content=png_bytes, headers={"content-type": "image/png"})
            raise AssertionError(f"Unexpected GET {url}")

    monkeypatch.setattr(apimart_service, "get_apimart_api_key", lambda: "secret-apm-key")
    monkeypatch.setattr(apimart_service, "get_apimart_base_url", lambda: "https://api.apimart.ai/v1")
    monkeypatch.setattr(apimart_service.httpx, "Client", FakeClient)

    b64_in = base64.b64encode(png_bytes).decode("ascii")
    imgs = [
        {"role": "person", "filename": "p.png", "mime_type": "image/png", "b64": b64_in},
        {"role": "garment", "filename": "g.png", "mime_type": "image/png", "b64": b64_in},
    ]
    out_b64, mime, params = apimart_service.generate_image_with_apimart(
        prompt="try on",
        images=imgs,
        model="seedream-5-0-flash",
        poll_interval_sec=0.0,
    )
    assert mime == "image/png"
    assert base64.b64decode(out_b64) == png_bytes
    assert params["provider"] == "apimart"
    assert params["task_id"] == "task_apm_1"
    assert params["reference_image_count"] == 2
    assert [c[0] for c in calls] == ["POST", "GET", "GET"]


def test_apimart_service_sync_b64_and_401_fast_fail(monkeypatch: pytest.MonkeyPatch):
    from app import apimart_service

    png_bytes = _make_png_bytes((40, 50, 60))
    b64_in = base64.b64encode(png_bytes).decode("ascii")

    # 1. 同步 b64_json 回應不觸發輪詢
    class FakeSyncClient:
        def __init__(self, *args, **kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def post(self, url, **kwargs):
            return type(
                "R",
                (),
                {
                    "status_code": 200,
                    "text": "",
                    "json": lambda self: {"data": [{"b64_json": b64_in}]},
                },
            )()

        def get(self, url, **kwargs):
            raise AssertionError("Sync path should not poll GET")

    monkeypatch.setattr(apimart_service, "get_apimart_api_key", lambda: "secret-apm-key")
    monkeypatch.setattr(apimart_service.httpx, "Client", FakeSyncClient)

    out_b64, mime, params = apimart_service.generate_image_with_apimart(
        prompt="sync tryon",
        images=[{"role": "person", "filename": "p.png", "mime_type": "image/png", "b64": b64_in}],
    )
    assert out_b64 == b64_in
    assert mime == "image/png"
    assert params["task_id"] is None

    # 2. 輪詢 HTTP 401 立即中止
    poll_count = 0

    class Fake401Client:
        def __init__(self, *args, **kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def post(self, url, **kwargs):
            return type(
                "R",
                (),
                {
                    "status_code": 200,
                    "text": "",
                    "json": lambda self: {"data": {"task_id": "task_401"}},
                },
            )()

        def get(self, url, **kwargs):
            nonlocal poll_count
            poll_count += 1
            return type("R", (), {"status_code": 401, "text": "Unauthorized", "json": lambda self: {}})()

    monkeypatch.setattr(apimart_service.httpx, "Client", Fake401Client)
    with pytest.raises(apimart_service.ApimartServiceError, match="HTTP 401"):
        apimart_service.generate_image_with_apimart(
            prompt="fail fast",
            images=[{"role": "person", "filename": "p.png", "mime_type": "image/png", "b64": b64_in}],
            poll_interval_sec=0.0,
            max_wait_sec=5.0,
        )
    assert poll_count == 1


def test_config_apimart_provider_routing(monkeypatch: pytest.MonkeyPatch):
    from app import apimart_service, config

    monkeypatch.setenv("STYLESYNC_IMAGE_PROVIDER", "apimart")
    monkeypatch.setenv("STYLESYNC_TEXT_PROVIDER", "kie")
    monkeypatch.setenv("APIMART_API_KEY", "apm-test-key")
    monkeypatch.setenv("KIE_API_KEY", "kie-test-key")
    assert config.get_image_provider() == "apimart"
    assert config.has_api_key() is True

    monkeypatch.setenv("APIMART_API_KEY", "your_apimart_api_key_here")
    assert config.has_api_key() is False

    monkeypatch.setenv("APIMART_API_KEY", "apm-test-key")
    called: dict[str, object] = {}

    def fake_apm(**kwargs):
        called.update(kwargs)
        return "b64", "image/png", {"provider": "apimart"}

    monkeypatch.setattr(apimart_service, "generate_image_with_apimart", fake_apm)
    out_b64, mime, params = gemini_service.generate_image_with_references(
        prompt="hello",
        images=[],
        model="seedream-5-0-flash",
    )
    assert (out_b64, mime, params) == ("b64", "image/png", {"provider": "apimart"})
    assert called["model"] == "seedream-5-0-flash"

