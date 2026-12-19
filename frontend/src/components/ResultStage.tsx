import { useEffect, useState, type ReactNode } from "react";
import { Download, Heart, Maximize2, RefreshCw, ScanSearch, AlertCircle } from "lucide-react";
import { api, type GenerationRecord, type OutfitAnalysisResult } from "../lib/api";
import { btnGhost, errorMessage, fileName, formatTime, FEATURE_LABEL, useElapsed, useReveal } from "../lib/ui";
import CompareSlider from "./CompareSlider";
import LightboxModal from "./LightboxModal";
import AnalysisPanel from "./AnalysisPanel";

/** 結果舞台寬度隨視窗高度收斂，讓整張 3:4 結果圖與工具列不用捲動就能看完；桌機版由父層格線的 --stage-w 欄寬決定 */
export const STAGE_WIDTH = "mx-auto w-full max-w-[calc((100svh-15rem)*0.75)] min-w-0 lg:max-w-none";

export function GeneratingState({ label, seconds }: { label: string; seconds: number }) {
  return (
    <div className="relative aspect-[3/4] w-full overflow-hidden bg-stone-warm" role="status" aria-live="polite">
      <div className="scanline absolute inset-x-0 top-0 h-full bg-gradient-to-b from-transparent via-white/50 to-transparent" />
      <div className="absolute inset-0 flex flex-col items-center justify-center gap-2 px-6 text-center">
        <div className="font-editorial text-2xl">{label}</div>
        <div className="text-xs text-ash tabular-nums">{seconds} 秒</div>
      </div>
    </div>
  );
}

export function ErrorBox({ message, onRetry, title = "發生錯誤" }: { message: string; onRetry?: () => void; title?: string }) {
  return (
    <div className="flex items-start gap-3 border border-terracotta/40 bg-terracotta/5 p-4 text-sm" role="alert">
      <AlertCircle size={16} strokeWidth={1.5} className="mt-0.5 shrink-0 text-terracotta" />
      <div className="flex-1 min-w-0">
        <div className="text-terracotta">{title}</div>
        <div className="mt-1 break-words text-ash">{message}</div>
      </div>
      {onRetry && (
        <button onClick={onRetry} className={btnGhost}>
          <RefreshCw size={14} strokeWidth={1.5} /> 重試
        </button>
      )}
    </div>
  );
}

type View = "slider" | "side" | "single";

interface Props {
  record: GenerationRecord | null;
  loading: boolean;
  loadingLabel: string;
  error: string | null;
  onRetry: () => void;
  onRecordChange: (r: GenerationRecord) => void;
  empty: ReactNode;
}

/** 試衣間與造型工作室共用的右欄展示舞台。 */
export default function ResultStage({ record, loading, loadingLabel, error, onRetry, onRecordChange, empty }: Props) {
  const seconds = useElapsed(loading);
  const [view, setView] = useState<View>("slider");
  const [lightbox, setLightbox] = useState(false);
  const [analysis, setAnalysis] = useState<OutfitAnalysisResult | null>(null);
  const [analyzing, setAnalyzing] = useState(false);
  const [analysisError, setAnalysisError] = useState<string | null>(null);
  const analyzeSeconds = useElapsed(analyzing);

  useEffect(() => {
    setAnalysis(null);
    setAnalysisError(null);
  }, [record?.id]);

  // 手機版舞台在按鈕下方；分析面板在舞台下方：出現時捲到可見處
  const loadRef = useReveal<HTMLDivElement>(loading);
  const resultRef = useReveal<HTMLDivElement>(record?.id);
  const analysisRef = useReveal<HTMLDivElement>(analysis ?? analysisError, true);

  if (loading)
    return (
      <div ref={loadRef} className={STAGE_WIDTH}>
        <GeneratingState label={loadingLabel} seconds={seconds} />
      </div>
    );
  if (error && !record)
    return (
      <div className={`${STAGE_WIDTH} space-y-4`}>
        <ErrorBox message={error} onRetry={onRetry} />
        <p className="text-xs text-ash">照片仍保留，可以直接重試。</p>
      </div>
    );
  if (!record || !record.output_image_url) return <div className={STAGE_WIDTH}>{empty}</div>;

  const after = record.output_image_url;
  const before = record.input_images[0]?.url ?? after;

  const toggleFav = async () => {
    try {
      onRecordChange(await api.updateRecord(record.id, { is_favorite: !record.is_favorite }));
    } catch (e) {
      setAnalysisError(errorMessage(e));
    }
  };

  const runAnalysis = async () => {
    setAnalyzing(true);
    setAnalysisError(null);
    try {
      const r = await api.analyze({ recordId: record.id });
      if (r.output_json) setAnalysis(r.output_json as unknown as OutfitAnalysisResult);
    } catch (e) {
      setAnalysisError(errorMessage(e));
    } finally {
      setAnalyzing(false);
    }
  };

  return (
    <div className="space-y-6">
      <div ref={resultRef} className={`${STAGE_WIDTH} space-y-4`}>
      {error && <ErrorBox message={error} onRetry={onRetry} />}
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex border border-hairline text-[12px]" role="tablist" aria-label="檢視模式">
          {(
            [
              ["slider", "對比"],
              ["side", "並排"],
              ["single", "單張"],
            ] as [View, string][]
          ).map(([v, l]) => (
            <button
              key={v}
              role="tab"
              aria-selected={view === v}
              onClick={() => setView(v)}
              className={`px-3 h-8 ${view === v ? "bg-charcoal text-ivory" : "hover:bg-stone-warm"}`}
            >
              {l}
            </button>
          ))}
        </div>
      </div>

      {/* key 綁紀錄 id：換成新結果時重新播放揭開動畫，切換檢視模式則不重播 */}
      <div key={record.id} className="reveal-wipe">
      {view === "slider" && <CompareSlider before={before} after={after} />}
      {view === "side" && (
        <div className="grid grid-cols-2 gap-2">
          {[
            [before, "原圖"],
            [after, "試穿"],
          ].map(([src, l]) => (
            <figure key={l} className="bg-stone-warm">
              <img src={src} alt={l} className="aspect-[3/4] w-full object-contain" />
              <figcaption className="px-2 py-1.5 text-xs text-ash">{l}</figcaption>
            </figure>
          ))}
        </div>
      )}
      {view === "single" && <img src={after} alt="試穿結果" className="aspect-[3/4] w-full bg-stone-warm object-contain" />}
      </div>

      <div className="flex flex-wrap gap-2">
        <button className={btnGhost} onClick={() => setLightbox(true)}>
          <Maximize2 size={14} strokeWidth={1.5} /> 放大檢視
        </button>
        <a className={btnGhost} href={after} download={fileName(record)}>
          <Download size={14} strokeWidth={1.5} /> 下載圖片
        </a>
        <button className={btnGhost} onClick={toggleFav} aria-pressed={record.is_favorite}>
          <Heart size={14} strokeWidth={1.5} className={record.is_favorite ? "fill-terracotta text-terracotta" : ""} />
          {record.is_favorite ? "已收藏" : "收藏"}
        </button>
        <button className={btnGhost} onClick={onRetry}>
          <RefreshCw size={14} strokeWidth={1.5} /> 再試一次
        </button>
      </div>
      <button className={`${btnGhost} h-10! w-full border-charcoal!`} onClick={runAnalysis} disabled={analyzing}>
        <ScanSearch size={14} strokeWidth={1.5} /> {analyzing ? `分析中… ${analyzeSeconds} 秒` : analysis ? "重新分析" : "穿搭建議"}
      </button>
      <p className="text-xs leading-relaxed text-ash">試穿畫面由 AI 視覺模擬，無法保證實際尺寸與合身度，材質與細節可能存在誤差，請以商品為準。</p>
      </div>
      {(analysis || analysisError) && (
        <div ref={analysisRef} tabIndex={-1} className="outline-none">
          {analysisError && <ErrorBox message={analysisError} />}
          {analysis && <AnalysisPanel result={analysis} />}
        </div>
      )}

      {lightbox && (
        <LightboxModal
          src={after}
          title={`${FEATURE_LABEL[record.feature]}結果`}
          info={[formatTime(record.created_at), record.model_name, record.experiment_tag]}
          downloadName={fileName(record)}
          onClose={() => setLightbox(false)}
        />
      )}
    </div>
  );
}

/** 尚未生成時的舞台：保留與結果圖相同的 3:4 框，生成後畫面不跳動；手機版改為固定高度。 */
export function EmptySteps({ title, text }: { title: string; text: string }) {
  return (
    <div className="relative flex aspect-[4/3] w-full flex-col items-center justify-center gap-2 overflow-hidden [container-type:inline-size] border border-hairline bg-stone-warm/60 p-6 text-center lg:aspect-[3/4]">
      {/* 背景淡化大字：雜誌 lookbook 式的品牌字標，純裝飾 */}
      <span
        aria-hidden="true"
        className="wordmark pointer-events-none absolute inset-x-0 bottom-[-0.12em] select-none text-center font-editorial text-[clamp(3rem,19cqw,9rem)] leading-none text-charcoal/[0.06]"
      >
        DRAPE
      </span>
      <h2 className="relative font-editorial text-2xl">{title}</h2>
      <p className="relative max-w-[22em] text-sm leading-relaxed text-ash [text-wrap:balance]">{text}</p>
    </div>
  );
}
