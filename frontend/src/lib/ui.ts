import { useEffect, useRef, useState } from "react";
import type { FeatureType, GenerationRecord } from "./api";

export const FEATURE_LABEL: Record<FeatureType, string> = {
  tryon: "試穿",
  style_makeover: "造型",
  analyze: "穿搭建議",
  battle: "穿搭比較",
};

export function formatTime(iso: string): string {
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  return d.toLocaleString("zh-TW", { hour12: false, year: "numeric", month: "2-digit", day: "2-digit", hour: "2-digit", minute: "2-digit" });
}

/** 分析與對決紀錄沒有輸出圖，退回第一張輸入圖。 */
export function recordImage(r: GenerationRecord): string | null {
  return r.output_image_url ?? r.input_images[0]?.url ?? null;
}

export function errorMessage(e: unknown): string {
  return e instanceof Error ? e.message : String(e);
}

export function fileName(r: GenerationRecord): string {
  const url = r.output_image_url ?? r.input_images[0]?.url ?? "";
  const match = /\.(png|jpe?g|webp)(?:$|\?)/i.exec(url);
  const ext = match ? `.${match[1].toLowerCase() === "jpeg" ? "jpg" : match[1].toLowerCase()}` : ".png";
  return `drape_${r.feature}_${r.id.slice(0, 8)}${ext}`;
}

/** 後端輸入圖角色（person／garment／outfit／battle_N）轉成介面用中文。 */
export function roleLabel(role: string): string {
  if (role === "person") return "人物照";
  if (role === "garment") return "服裝照";
  if (role === "outfit") return "穿搭照";
  const m = /^battle_(\d+)$/.exec(role);
  return m ? `穿搭 #${m[1]}` : role;
}

export function useObjectUrl(file: File | null): string | null {
  const [url, setUrl] = useState<string | null>(null);
  useEffect(() => {
    if (!file) {
      setUrl(null);
      return;
    }
    const u = URL.createObjectURL(file);
    setUrl(u);
    return () => URL.revokeObjectURL(u);
  }, [file]);
  return url;
}

export function useElapsed(running: boolean): number {
  const [sec, setSec] = useState(0);
  useEffect(() => {
    if (!running) return;
    setSec(0);
    const start = Date.now();
    const t = window.setInterval(() => setSec(Math.floor((Date.now() - start) / 1000)), 250);
    return () => window.clearInterval(t);
  }, [running]);
  return sec;
}

export function imageFromClipboard(data: DataTransfer | null): File | null {
  if (!data) return null;
  for (const item of Array.from(data.items)) {
    if (item.kind === "file" && item.type.startsWith("image/")) {
      const f = item.getAsFile();
      if (f) return new File([f], f.name || `clipboard_${Date.now()}.png`, { type: f.type });
    }
  }
  return null;
}

/**
 * 工作區層級的貼上：焦點不在上傳框或文字欄位時，把剪貼簿圖片交給 onFile（通常填入第一個空格）。
 * 上傳框自己處理貼上時會 preventDefault，這裡便略過。
 */
export function useWorkspacePaste(active: boolean, onFile: (f: File) => void) {
  useEffect(() => {
    if (!active) return;
    const handler = (e: ClipboardEvent) => {
      if (e.defaultPrevented) return;
      const t = e.target as HTMLElement | null;
      if (t && (t.tagName === "INPUT" || t.tagName === "TEXTAREA" || t.isContentEditable)) return;
      const f = imageFromClipboard(e.clipboardData);
      if (f) {
        e.preventDefault();
        onFile(f);
      }
    };
    window.addEventListener("paste", handler);
    return () => window.removeEventListener("paste", handler);
  }, [active, onFile]);
}

export const btnPrimary =
  "inline-flex items-center justify-center gap-2 bg-charcoal text-ivory px-5 h-11 text-sm tracking-wide rounded-[2px] hover:bg-black disabled:opacity-40 disabled:cursor-not-allowed transition-colors";
/** key 變成有值時，若目標不在畫面上半部就捲過去（避開固定導覽列）；focus 為真時把焦點移入，讓螢幕閱讀器讀到結果。 */
export function useReveal<T extends HTMLElement>(key: unknown, focus = false) {
  const ref = useRef<T>(null);
  useEffect(() => {
    const el = ref.current;
    if (!key || !el) return;
    const top = el.getBoundingClientRect().top;
    const header = document.querySelector("header")?.getBoundingClientRect().bottom ?? 0;
    if (top < header || top > window.innerHeight * 0.5) {
      const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
      window.scrollTo({ top: window.scrollY + top - header - 16, behavior: reduce ? "auto" : "smooth" });
    }
    if (focus) el.focus({ preventScroll: true });
  }, [key, focus]);
  return ref;
}

// 在共用按鈕字串後覆寫同一屬性時要加 ! 後綴（如 h-9!），否則 Tailwind v4 依屬性排序而非原始碼順序，覆寫會失效。
export const btnGhost =
  "inline-flex items-center justify-center gap-1.5 border border-hairline px-3 h-9 text-[13px] text-charcoal rounded-[2px] hover:border-charcoal disabled:opacity-40 disabled:cursor-not-allowed transition-colors bg-ivory";
export const inputBase =
  "w-full border border-hairline bg-ivory px-3 py-2 text-sm rounded-[2px] focus:outline-none focus:border-charcoal placeholder:text-ash";
