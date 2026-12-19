import { useCallback, useEffect, useState } from "react";
import { api, type GenerationRecord, type HealthResponse, type MetaResponse } from "./lib/api";
import { errorMessage } from "./lib/ui";
import { ErrorBox } from "./components/ResultStage";
import TryOn from "./workspaces/TryOn";
import StyleStudio from "./workspaces/StyleStudio";
import Battle from "./workspaces/Battle";
import Gallery from "./workspaces/Gallery";
import Lab from "./workspaces/Lab";

type Tab = "tryon" | "studio" | "battle" | "gallery" | "lab";
const TABS: [Tab, string][] = [
  ["tryon", "試穿"],
  ["studio", "造型"],
  ["battle", "穿搭比較"],
  ["gallery", "紀錄"],
  ["lab", "實驗室"],
];

export default function App() {
  const [tab, setTab] = useState<Tab>("tryon");
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [healthError, setHealthError] = useState(false);
  const [meta, setMeta] = useState<MetaResponse | null>(null);
  const [metaError, setMetaError] = useState<string | null>(null);
  const [battlePrefill, setBattlePrefill] = useState<GenerationRecord[] | null>(null);

  const loadMeta = useCallback(() => {
    setMetaError(null);
    api.meta().then(setMeta).catch((e) => setMetaError(errorMessage(e)));
  }, []);

  useEffect(() => {
    loadMeta();
  }, [loadMeta]);

  // 切換頁籤時更新連線狀態與紀錄筆數，避免生成後頂欄仍顯示舊數字
  useEffect(() => {
    api
      .health()
      .then((h) => {
        setHealth(h);
        setHealthError(false);
      })
      .catch(() => setHealthError(true));
  }, [tab]);

  useEffect(() => {
    // 手機寬度下頁籤可橫向捲動，確保作用中頁籤在可視範圍
    document.querySelector('nav [aria-current="page"]')?.scrollIntoView({ block: "nearest", inline: "nearest" });
  }, [tab]);

  const needsMeta = (content: (m: MetaResponse) => React.ReactNode) =>
    meta ? content(meta) : metaError ? <ErrorBox title="載入失敗" message={`無法連線（${metaError}），請確認服務已啟動。`} onRetry={loadMeta} /> : <p className="text-sm text-ash">載入中…</p>;

  return (
    <div className="min-h-screen overflow-x-hidden">
      <header className="sticky top-0 z-30 border-b border-hairline bg-ivory">
        <div className="mx-auto flex max-w-[1440px] flex-wrap items-center gap-x-6 px-4 sm:px-8 lg:h-16 lg:flex-nowrap">
          <button
            onClick={() => setTab("tryon")}
            className="flex h-14 shrink-0 items-center lg:h-16"
            aria-label="DRAPE 首頁"
          >
            <span className="flex items-baseline gap-3">
              <span className="wordmark text-[22px] sm:text-[26px]">DRAPE</span>
              <span className="hidden font-editorial text-[13px] italic text-ash sm:inline">Virtual Fitting Studio</span>
            </span>
          </button>
          <nav
            className="order-last -mx-4 flex w-[calc(100%+2rem)] overflow-x-auto border-t border-hairline px-1 [scrollbar-width:none] sm:-mx-8 sm:w-[calc(100%+4rem)] sm:px-5 lg:order-none lg:mx-0 lg:w-auto lg:min-w-0 lg:flex-1 lg:justify-center lg:border-t-0 lg:px-0"
            aria-label="主要工作區"
          >
            {TABS.map(([t, l]) => (
              <button
                key={t}
                onClick={() => setTab(t)}
                aria-current={tab === t ? "page" : undefined}
                className={`h-12 shrink-0 border-b-2 px-3 text-sm transition-colors sm:px-4 lg:h-16 ${tab === t ? "border-charcoal text-charcoal" : "border-transparent text-ash hover:text-charcoal"}`}
              >
                {l}
              </button>
            ))}
          </nav>
          {healthError && (
            <div className="ml-auto flex shrink-0 items-center gap-2 text-[11px] text-terracotta">
              <span className="h-1.5 w-1.5 rounded-full bg-terracotta" />
              離線
            </div>
          )}
        </div>
        {health && !health.api_key_configured && (
          <div className="border-t border-hairline bg-terracotta/10 px-4 py-2 text-center text-xs text-terracotta sm:px-8">
            尚未設定 API 金鑰，目前只能瀏覽既有紀錄。請在 <code>backend/.env</code> 設定 <code>APIMART_API_KEY</code>、<code>KIE_API_KEY</code> 或 <code>GEMINI_API_KEY</code> 後重新啟動。
          </div>
        )}
        {healthError && (
          <div className="border-t border-hairline bg-terracotta/10 px-4 py-2 text-center text-xs text-terracotta sm:px-8">
            目前無法連線到服務，請確認後端已在 127.0.0.1:8000 啟動。
          </div>
        )}
      </header>

      <main className="mx-auto max-w-[1440px] px-4 py-8 sm:px-8 sm:py-12">
        {/* 所有工作區保持掛載，切換頁籤時不遺失上傳與生成狀態 */}
        <div hidden={tab !== "tryon"} className="tab-fade">{needsMeta((m) => <TryOn meta={m} active={tab === "tryon"} onExplore={() => setTab("studio")} />)}</div>
        <div hidden={tab !== "studio"} className="tab-fade">{needsMeta((m) => <StyleStudio meta={m} active={tab === "studio"} />)}</div>
        <div hidden={tab !== "battle"} className="tab-fade">{needsMeta((m) => <Battle meta={m} active={tab === "battle"} prefill={battlePrefill} />)}</div>
        <div hidden={tab !== "gallery"} className="tab-fade">
          <Gallery
            active={tab === "gallery"}
            onSendToBattle={(rs) => {
              setBattlePrefill(rs);
              setTab("battle");
            }}
          />
        </div>
        <div hidden={tab !== "lab"} className="tab-fade">
          <Lab active={tab === "lab"} />
        </div>
      </main>

      <footer className="border-t border-hairline">
        <div className="mx-auto flex max-w-[1440px] flex-wrap items-baseline justify-between gap-x-8 gap-y-2 px-4 py-6 text-xs text-ash sm:px-8">
          <div className="flex items-baseline gap-3">
            <span className="wordmark text-sm text-charcoal">DRAPE</span>
            <span>先試穿，再決定。</span>
          </div>
          <p>照片與紀錄只保存在這台電腦。</p>
        </div>
      </footer>
    </div>
  );
}
