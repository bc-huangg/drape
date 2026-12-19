from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class PromptTemplate:
    version: str
    label: str
    description: str
    template: str


# Prompt Engineering 三組對照實驗版本（V1 / V2 / V3）
TRYON_PROMPT_VERSIONS: dict[str, PromptTemplate] = {
    "V1": PromptTemplate(
        version="V1",
        label="V1 基礎版本",
        description="僅要求模型將第二張圖的服裝穿到第一張圖的人物身上，作為基準對照組。",
        template=(
            "Image 1 is a photo of a person. Image 2 is a clothing item. "
            "Please dress the person in Image 1 with the clothing from Image 2 and generate a realistic photo."
        ),
    ),
    "V2": PromptTemplate(
        version="V2",
        label="V2 人物一致性版本",
        description="明確約束保留人物五官、髮型、姿勢、身形比例與原始背景，避免人物走樣。",
        template=(
            "You are a virtual try-on assistant. Image 1 is the target person, and Image 2 is the reference garment.\n"
            "Generate a photorealistic virtual try-on image where the person from Image 1 is wearing the garment from Image 2.\n"
            "Identity and Scene Preservation Rules:\n"
            "1. Strictly preserve the person's exact face, facial expression, hairstyle, skin tone, body proportions, and pose from Image 1.\n"
            "2. Keep the original background, camera angle, framing, and non-replaced items (such as shoes, bags, or accessories not conflicting with the garment) unchanged.\n"
            "3. Replace only the relevant clothing region cleanly so the garment fits the person's posture naturally."
        ),
    ),
    "V3": PromptTemplate(
        version="V3",
        label="V3 精細控制版本",
        description="完整約束人物一致性、服裝版型/材質/圖案/Logo 還原、自然光影皺褶與遮擋關係，並禁止非必要修改。",
        template=(
            "You are a high-precision fashion editorial virtual try-on engine.\n"
            "Input reference:\n"
            "- Image 1: Target person photo (identity, pose, lighting, and environment anchor).\n"
            "- Image 2: Reference garment photo (design, silhouette, color, fabric, and print anchor).\n\n"
            "Task: Dress the person in Image 1 with the exact garment from Image 2.\n\n"
            "Strict Constraints:\n"
            "1. Person Consistency: Preserve the exact face, identity, hair strands, expression, body shape, hand posture, and stance of Image 1 with zero beautification or face alteration.\n"
            "2. Garment Fidelity: Faithfully retain the garment's exact silhouette, neckline, sleeve length, cut, color shade, fabric texture, stitching, patterns, and logos/text from Image 2.\n"
            "3. Physics, Lighting & Occlusion: Adapt natural fabric drape, gravity folds, and subtle creases to the person's posture. Match ambient lighting, color temperature, and cast shadows to Image 1. Respect natural occlusions (hair, arms, hands, or bags in front of the torso must remain in front of the garment).\n"
            "4. Background & Minimal Edit: Keep the entire background, floor, framing, and unedited clothing parts from Image 1 untouched. Do not add extra accessories, props, or watermarks."
        ),
    ),
}


STYLE_PRESETS: list[dict[str, str]] = [
    {
        "id": "japanese_casual",
        "name": "日系休閒",
        "subtitle": "寬鬆層次、自然大地色與舒適棉麻質感",
        "prompt_cue": "Japanese casual style (日系休閒): relaxed silhouette, breathable cotton/linen layering, earthy neutral tones (ecru, olive, navy, warm beige), effortless clean everyday vibe.",
    },
    {
        "id": "korean_minimal",
        "name": "韓系簡約",
        "subtitle": "俐落剪裁、柔和低飽和色調與修長比例",
        "prompt_cue": "Korean minimalist chic style (韓系簡約): clean tailored lines, soft desaturated palette (ivory, warm grey, charcoal, taupe), subtly structured outerwear and balanced proportions.",
    },
    {
        "id": "american_street",
        "name": "美式街頭",
        "subtitle": "寬版廓形、丹寧工裝與街頭潮流層次",
        "prompt_cue": "American streetwear style (美式街頭): oversized fit, washed denim or heavyweight cotton jersey, varsity/workwear jacket layering, confident urban street attitude.",
    },
    {
        "id": "old_money",
        "name": "老錢風 Old Money",
        "subtitle": "低調奢華、精紡針織與經典中性色",
        "prompt_cue": "Old Money quiet luxury style (老錢風): fine cashmere/merino knitwear, crisp tailored trousers or pleated skirt, classic cream, camel, espresso, and navy palette, refined timeless elegance without loud logos.",
    },
    {
        "id": "business_formal",
        "name": "商務正式",
        "subtitle": "合身西裝剪裁、俐落襯衫與專業氣場",
        "prompt_cue": "Modern business formal style (商務正式): sharp structured blazer, crisp dress shirt or refined blouse, tailored trousers, polished charcoal/navy/white palette suitable for interviews and executive meetings.",
    },
    {
        "id": "outdoor_techwear",
        "name": "戶外機能",
        "subtitle": "防風防潑水外層、立體口袋與山系機能美學",
        "prompt_cue": "Outdoor urban techwear / gorpcore style (戶外機能): technical shell jacket, articulated utility pockets, matte weatherproof fabrics, muted sage, slate grey, and matte black tones.",
    },
    {
        "id": "minimal_luxury",
        "name": "極簡質感",
        "subtitle": "建築感輪廓、純色高質感布料與留白美學",
        "prompt_cue": "Architectural minimalist luxury style (極簡質感): sculptural clean-cut garments, monochrome or tonal charcoal/chalk/stone palette, focus on refined drape and fabric quality.",
    },
    {
        "id": "retro_y2k",
        "name": "復古 Y2K",
        "subtitle": "千禧年剪裁比例、金屬細節與復古街頭元素",
        "prompt_cue": "Retro Y2K fashion style (復古 Y2K): early-2000s proportions, baby tee or cropped layered top, low-to-mid rise wide-leg denim or cargo pants, subtle metallic accents and nostalgic urban flair.",
    },
]

STYLE_PRESET_MAP = {item["id"]: item for item in STYLE_PRESETS}

BATTLE_OCCASIONS: list[str] = [
    "約會",
    "求職面試",
    "朋友聚餐",
    "出國旅遊",
    "日常通勤",
]


def build_tryon_prompt(prompt_version: str = "V3", custom_prompt: str = "", user_note: str = "") -> tuple[str, str]:
    """回傳 (實際版本標記, 完整送出的 Prompt)。"""
    ver = (prompt_version or "V3").strip().upper()
    if ver == "CUSTOM" and custom_prompt.strip():
        full = custom_prompt.strip()
        if user_note.strip():
            full += f"\n\nAdditional user preference: {user_note.strip()}"
        return "custom", full

    tpl = TRYON_PROMPT_VERSIONS.get(ver, TRYON_PROMPT_VERSIONS["V3"])
    full = tpl.template
    if user_note.strip():
        full += f"\n\nAdditional user requirement: {user_note.strip()}"
    return tpl.version, full


def build_style_makeover_prompt(style_id: str | None = None, custom_request: str = "") -> tuple[str, str]:
    """回傳 (使用者需求摘要, 完整送出的 Prompt)。"""
    preset = STYLE_PRESET_MAP.get((style_id or "").strip())
    parts: list[str] = []
    summary_parts: list[str] = []

    if preset:
        parts.append(f"Target Style Direction: {preset['prompt_cue']}")
        summary_parts.append(preset["name"])
    if custom_request.strip():
        parts.append(f"Specific User Request: {custom_request.strip()}")
        summary_parts.append(custom_request.strip())

    if not parts:
        preset = STYLE_PRESET_MAP["korean_minimal"]
        parts.append(f"Target Style Direction: {preset['prompt_cue']}")
        summary_parts.append(preset["name"])

    directive = "\n".join(parts)
    full_prompt = (
        "You are a fashion editorial personal stylist and virtual makeover artist.\n"
        "Image 1 is the target person. Restyle their outfit completely according to the target style direction below, "
        "producing a natural, photorealistic fashion lookbook photograph.\n\n"
        f"{directive}\n\n"
        "Strict Preservation Rules:\n"
        "1. Strictly preserve the person's exact face, identity, hairstyle, skin tone, body proportions, and pose from Image 1.\n"
        "2. Keep the original background and natural lighting direction consistent with Image 1.\n"
        "3. Ensure realistic fabric drape, shadows, folds, and cohesive footwear/layering if visible.\n"
        "4. Do not add watermarks, text overlays, or distort hands/face."
    )
    return " / ".join(summary_parts), full_prompt


def build_analysis_prompt(context_note: str = "") -> str:
    extra = f"\n使用者補充情境：{context_note.strip()}" if context_note.strip() else ""
    return (
        "你是一位專業、語氣溫暖且具體的台灣時尚造型顧問。請仔細觀察這張穿搭照片，"
        "針對整體風格、色彩搭配、適合場合、穿搭亮點、可改善建議，以及鞋子與配件搭配建議，輸出結構化 JSON。\n"
        "要求：\n"
        "1. 全程使用繁體中文（台灣慣用語）。\n"
        "2. 觀察必須緊扣圖片中實際可見的服裝版型、顏色與比例，不得憑空捏造圖片中沒有的單品。\n"
        "3. subjective_note 必須明確提醒此分析為 AI 主觀建議，僅供搭配參考。"
        f"{extra}"
    )


def build_battle_prompt(occasion: str, count: int) -> str:
    return (
        f"你是一位專業、客觀敘述細節但明確標示自身為主觀建議的台灣時尚穿搭評審。\n"
        f"使用者提供了 {count} 套穿搭照片（依序為穿搭 1 到穿搭 {count}），並指定場合為：「{occasion}」。\n"
        "請針對每一套穿搭分析其場合適合度、視覺協調性、風格特色、優點與相對弱點，"
        "最後選出最適合此場合的一套推薦穿搭並說明具體理由。\n"
        "要求：\n"
        "1. 全程使用繁體中文（台灣慣用語）。\n"
        "2. outfit_index 必須從 1 開始依序對應輸入圖片順序，winner_index 必須介於 1 到 "
        f"{count} 之間。\n"
        "3. 評分（1-10）與推薦結論必須在 subjective_disclaimer 明確聲明為 AI 主觀參考建議，非客觀時尚標準。"
    )
