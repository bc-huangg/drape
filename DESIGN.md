---
name: DRAPE
description: Virtual Fitting Studio — 先試穿，再決定。
colors:
  ivory: "#F7F5F0"
  stone-warm: "#EDEAE3"
  charcoal: "#171717"
  ash: "#6B6760"
  hairline: "#DCD7CE"
  terracotta: "#9E4F38"
typography:
  wordmark:
    fontFamily: "Cormorant Garamond, Noto Serif TC, Georgia, serif"
    fontSize: "26px"
    fontWeight: 600
    lineHeight: 1
    letterSpacing: "0.28em"
  display:
    fontFamily: "Cormorant Garamond, Noto Serif TC, Georgia, serif"
    fontSize: "3.25rem"
    fontWeight: 500
    lineHeight: 1.1
    fontFeature: "lnum"
  headline:
    fontFamily: "Cormorant Garamond, Noto Serif TC, Georgia, serif"
    fontSize: "2.5rem"
    fontWeight: 500
    lineHeight: 1.25
    fontFeature: "lnum"
  body:
    fontFamily: "Noto Sans TC, -apple-system, sans-serif"
    fontSize: "14px"
    fontWeight: 400
    lineHeight: 1.625
  label:
    fontFamily: "Noto Sans TC, -apple-system, sans-serif"
    fontSize: "12px"
    fontWeight: 400
    letterSpacing: "0.04em"
  caption-latin:
    fontFamily: "Noto Sans TC, -apple-system, sans-serif"
    fontSize: "10px"
    fontWeight: 400
    letterSpacing: "0.18em"
rounded:
  none: "0px"
  hairline: "2px"
spacing:
  xs: "8px"
  sm: "12px"
  md: "24px"
  lg: "48px"
components:
  button-primary:
    backgroundColor: "{colors.charcoal}"
    textColor: "{colors.ivory}"
    rounded: "{rounded.hairline}"
    height: "44px"
    padding: "0 20px"
  button-ghost:
    backgroundColor: "{colors.ivory}"
    textColor: "{colors.charcoal}"
    rounded: "{rounded.hairline}"
    height: "36px"
    padding: "0 12px"
  tab-active:
    textColor: "{colors.charcoal}"
    height: "64px"
  badge-winner:
    backgroundColor: "{colors.terracotta}"
    textColor: "{colors.ivory}"
    padding: "4px 8px"
---

# DRAPE Design System

## Overview

**Creative North Star：The Fitting Room Lookbook。** DRAPE 是一間安靜的試衣間，而不是一個 AI 工具面板：米白紙感底、炭黑字、細線隔間，像翻開一本精品型錄。使用者的照片與試穿結果永遠是主角，介面退到後面。

情緒關鍵字：Fashion Editorial、Quiet Luxury、Contemporary Minimalism、Swiss Editorial Layout。品牌個性精緻、自然、克制、成熟。

本系統是對既有 Fashion Editorial 介面的精修，不是重新設計；色彩、字體與五個工作區流程皆延續原有實作（`frontend/src/index.css`、`lovable.md`）。

## Colors

- **ivory `#F7F5F0`**：全站底色，紙感。
- **stone-warm `#EDEAE3`**：圖片底、上傳框、Prompt 區塊等次級面。
- **charcoal `#171717`**：主要文字、主按鈕、作用中頁籤與選取狀態（反白）。
- **ash `#6B6760`**：次要文字、欄位標籤。對 ivory 對比約 5.2:1，**不得再降低透明度**用在小字或 placeholder。
- **hairline `#DCD7CE`**：1px 隔線與邊框。
- **terracotta `#9E4F38`**：唯一強調色，只用於滑桿手把、推薦徽章、錯誤、步驟編號、Prompt 差異底色（10% 透明度）與 favicon 細線。整頁陶土色面積應極少。

不使用漸層（生成中的掃描線動畫除外）、霓虹、紫藍色。

## Typography

- **品牌字標 `.wordmark`**：Cormorant Garamond 600、全大寫 `DRAPE`、字距 0.28em，右側負 margin 補回尾端字距；Header 26px（手機 22px）、頁尾 14px。旁邊可接 Cormorant 斜體 `Virtual Fitting Studio`。
- **標題 `.font-editorial`**：Cormorant Garamond（英數）＋ Noto Serif TC（中文），強制 `lining-nums`（Cormorant 預設舊式數字會讓 V3、9/10 像下標）。
- **頁首 `PageHeader`**：只有中文標題與一句說明，不加英文副標，也不在標題上方放小標。英文只出現在品牌字標 `DRAPE Virtual Fitting Studio`。
- **文案語氣**：像成熟商業網站，短而直接。按鈕用動詞（`開始試穿`、`套用風格`、`開始比較`），空狀態一句話，錯誤訊息只說發生什麼與怎麼做。不用「・」串接標籤、不加（選填）括號、不寫「看看…的樣子」「最容易…」這類引導句，也不在介面顯示模型名稱與耗時（實驗室除外）。
- **內文**：Noto Sans TC 14px、行高 1.625，說明文字寬度上限約 60ch。
- **欄位標籤 `.eyebrow`**：12px、ash、字距 0.04em，中文不加寬字距。
- **純英文註記 `.caption-latin`**：10px 大寫、字距 0.18em，只用在 `BEFORE 原圖`／`AFTER 結果` 這類圖片角標。

## Layout

- 內容最大寬 1440px，左右內距 16px（手機）／32px（≥640px）。
- **試衣間與造型工作室**：桌機雙欄 `minmax(0,34rem) | var(--stage-w)`，兩欄並排置中、欄距 4rem（空白留在外側，不留在兩欄之間）。`--stage-w = clamp(22rem, (100svh − 15rem) × 3/4, 40rem)`，讓 3:4 結果圖與工具列在 1536×730（1080p、125% 縮放）到 1920×945 都不需捲動；上傳框高度同樣隨視窗高度收斂，主按鈕留在首屏。
- **導覽**：桌機單行 64px（字標｜置中頁籤｜連線狀態）；手機兩列（字標＋狀態／可橫向捲動的頁籤列）。
- **穿搭對決**：整頁 `max-w-5xl` 置中；「從生成歷史挑選」是與上傳框同尺寸的格子；評測圖高度 `min(48vh, 480px)`。
- **生成實驗室對照**：白底、三欄等寬、依標籤 V1 → V2 → V3 排序，右上角 DRAPE 字標，適合直接截圖放入報告。
- 間距：群組內 8–12px，區塊之間 24px，頁面上下 32–48px。

## Elevation & Depth

完全扁平，不用陰影與玻璃擬態。層次只靠 ivory／stone-warm 的色面差、1px hairline 與 charcoal 反白。Modal 以 80% charcoal 遮罩區隔。

## Shapes

直角為主，按鈕與輸入框最多 `2px` 微圓角；唯一的圓形是對比滑桿手把（terracotta、40px）與狀態圓點。不使用大圓角卡片、單側色條。

## Components

- **主按鈕**：charcoal 實底、44px 高、文字 `開始試穿`／`套用風格`／`開始比較`；停用時 40% 透明並禁止重複送出。
- **次按鈕**：ivory 底、hairline 邊、36px 高、Lucide 細線圖示（strokeWidth 1.5）＋動詞文字（放大檢視、下載圖片、收藏、重新生成）。重要的次要動作（`查看穿搭分析`）獨立成一整列、charcoal 邊框。
- **上傳框 `ImageDropzone`**：stone-warm 虛線框、4:5（試衣間）／4:3（造型工作室）；支援點擊、拖曳、Ctrl+V，右上角 32px 清除鈕。
- **對比滑桿 `CompareSlider`**：BEFORE／AFTER 角標、1px 白色分隔線、terracotta 圓形手把，支援拖曳與方向鍵。
- **生成中**：stone-warm 3:4 框＋掃描線動畫（尊重 prefers-reduced-motion）＋秒數，不顯示估計剩餘時間。
- **空結果區**：底部一行淡化大字 `DRAPE`（Cormorant、charcoal 6% 透明度、字級隨容器寬度 `19cqw`），純裝飾、`aria-hidden`。
- **動態**：結果圖由上往下揭開 0.9s（`.reveal-wipe`，綁紀錄 id，切換檢視模式不重播）；穿搭建議卡片依序上浮 80ms 間隔（`.reveal-stagger`）；切換頁籤淡入 0.35s（`.tab-fade`）。系統開啟「減少動態」時全部停用。
- **最近試穿 `RecentStrip`**：試穿頁底部橫向列，最多 12 筆成功結果、3:4 縮圖；滑鼠可拖曳捲動、觸控原生捲動，點選載回結果舞台，目前顯示的那張加 charcoal 框；沒有紀錄時整列不顯示。
- **錯誤**：terracotta 細框＋10% 底色、明確標題（生成失敗／載入失敗／操作失敗）、`重試`。
- **聲明**：試穿結果下方一行「試穿畫面由 AI 合成，實際版型與材質請以商品為準。」；穿搭建議與穿搭比較底部各一行主觀建議聲明（優先顯示模型回傳的聲明文字）。
- **Favicon**：`frontend/public/favicon.svg`，ivory 底 charcoal 襯線 D、底部 terracotta 細線。

## Do's and Don'ts

**Do**
- 讓照片與結果圖成為畫面最大的元素，用 `object-contain` 不裁切。
- 文案用自然的台灣繁體中文，按鈕寫出動作（開始試穿、查看穿搭分析、儲存備註）。
- 保留 AI 主觀建議聲明、本機儲存與試穿限制的說明。

**Don't**
- 不在標題上方放英文小標，不用 AI 星星／魔法棒圖示、Emoji 當圖示。
- 不用「一鍵」「解鎖」「賦能」「探索無限可能」類行銷語。
- 不虛構使用者數、評價、準確率或尚未實作的功能（例如衣櫥）。
- 不用漸層、陰影、玻璃擬態、大圓角卡片堆疊或單側色條。
