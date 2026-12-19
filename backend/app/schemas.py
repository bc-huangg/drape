from __future__ import annotations

from typing import Any, Literal
from pydantic import BaseModel, Field, field_validator


DEFAULT_ANALYSIS_NOTE = "以上穿搭分析為 AI 根據視覺特徵產生的主觀建議，僅供日常搭配參考，並非絕對時尚標準。"
DEFAULT_BATTLE_DISCLAIMER = "本對決評分與推薦結果為 AI 基於視覺與場合語境的主觀參考建議，不代表客觀時尚標準，請依個人舒適度與喜好決定。"


# ---------- Gemini Structured Output Schemas ----------

class OutfitAnalysisResult(BaseModel):
    overall_style: str = Field(description="整體穿搭風格定位（繁體中文，約 15-40 字）")
    color_harmony: str = Field(description="色彩搭配與視覺層次分析（繁體中文，約 40-100 字）")
    suitable_occasions: list[str] = Field(description="適合場合清單（3 到 5 個簡短標籤，繁體中文）")
    highlights: list[str] = Field(description="穿搭亮點（2 到 4 點具體觀察，繁體中文）")
    improvements: list[str] = Field(description="可進一步優化的具體建議（2 到 3 點，繁體中文）")
    shoes_and_accessories: list[str] = Field(description="推薦搭配的鞋款、包款或配件（2 到 4 項，繁體中文）")
    subjective_note: str = Field(
        default=DEFAULT_ANALYSIS_NOTE,
        description="提醒使用者此分析為 AI 主觀建議的簡短說明",
    )

    @field_validator("subjective_note", mode="before")
    @classmethod
    def _ensure_subjective_note(cls, value: Any) -> str:
        if value is None or not str(value).strip():
            return DEFAULT_ANALYSIS_NOTE
        return str(value).strip()


class BattleOutfitEvaluation(BaseModel):
    outfit_index: int = Field(description="穿搭編號，從 1 開始（對應使用者上傳順序）")
    outfit_label: str = Field(description="這套穿搭的簡短稱呼，例如「簡約米白針織套裝」")
    occasion_fit_score: int = Field(ge=1, le=10, description="場合適合度主觀參考分（1-10）")
    visual_harmony_score: int = Field(ge=1, le=10, description="視覺協調性主觀參考分（1-10）")
    style_summary: str = Field(description="風格摘要（繁體中文，約 20-40 字）")
    pros: list[str] = Field(description="優點清單（2 到 3 點）")
    cons: list[str] = Field(description="相對弱點或需注意處（1 到 2 點）")


class OutfitBattleResult(BaseModel):
    occasion: str = Field(description="本次對決指定的場合")
    winner_index: int = Field(description="最推薦的穿搭編號（從 1 開始）")
    winner_reason: str = Field(description="推薦勝出的具體理由（繁體中文，約 60-140 字）")
    evaluations: list[BattleOutfitEvaluation] = Field(description="每一套穿搭的個別評估")
    styling_tip: str = Field(description="給勝出穿搭的臨門一腳小建議（繁體中文，約 30-60 字）")
    subjective_disclaimer: str = Field(
        default=DEFAULT_BATTLE_DISCLAIMER,
        description="AI 主觀建議聲明",
    )

    @field_validator("subjective_disclaimer", mode="before")
    @classmethod
    def _ensure_subjective_disclaimer(cls, value: Any) -> str:
        if value is None or not str(value).strip():
            return DEFAULT_BATTLE_DISCLAIMER
        return str(value).strip()


# ---------- API Response / Request Schemas ----------

class InputImageRef(BaseModel):
    role: str
    url: str
    filename: str


class GenerationRecord(BaseModel):
    id: str
    created_at: str
    feature: Literal["tryon", "style_makeover", "analyze", "battle"]
    model_name: str
    prompt_version: str = ""
    experiment_tag: str = ""
    user_request: str = ""
    full_prompt: str
    model_params: dict[str, Any] = Field(default_factory=dict)
    input_images: list[InputImageRef] = Field(default_factory=list)
    output_image_url: str | None = None
    output_text: str | None = None
    output_json: dict[str, Any] | None = None
    duration_ms: int = 0
    status: Literal["success", "error"]
    error_message: str | None = None
    reflection_notes: str = ""
    is_favorite: bool = False
    is_offline_demo: bool = False


class RecordUpdateRequest(BaseModel):
    is_favorite: bool | None = None
    experiment_tag: str | None = None
    reflection_notes: str | None = None
    is_offline_demo: bool | None = None


class HealthResponse(BaseModel):
    status: str
    api_key_configured: bool
    image_model: str
    text_model: str
    record_count: int
