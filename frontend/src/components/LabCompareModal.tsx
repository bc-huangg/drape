import type { GenerationRecord } from "../lib/api";
import { FEATURE_LABEL, formatTime, recordImage } from "../lib/ui";
import Modal from "./Modal";

/** 前一版沒有的行，視為此版本新增的段落；第一欄是基準，不標示。 */
function promptLines(r: GenerationRecord, prev?: GenerationRecord) {
  const prevSet = prev ? new Set(prev.full_prompt.split("\n").map((l) => l.trim())) : null;
  return r.full_prompt.split("\n").map((line) => ({
    line,
    added: !!prevSet && line.trim() !== "" && !prevSet.has(line.trim()),
  }));
}

const tagOf = (r: GenerationRecord) => r.experiment_tag || r.prompt_version || "";

export default function LabCompareModal({ records: picked, onClose }: { records: GenerationRecord[]; onClose: () => void }) {
  // 依標籤排序（V1 → V2 → V3），報告截圖時版本順序一致
  const records = [...picked].sort((a, b) => tagOf(a).localeCompare(tagOf(b), "zh-TW", { numeric: true }));
  const cols = records.length === 3 ? "lg:grid-cols-3" : "lg:grid-cols-2";
  return (
    <Modal title="Prompt 版本對照" onClose={onClose} size="full">
      <div className="mx-auto max-w-[1440px] bg-white px-6 py-10 sm:px-10">
        <header className="mb-8 flex flex-wrap items-end justify-between gap-4 border-b border-charcoal pb-4">
          <h2 className="font-editorial text-3xl">
            Prompt 版本對照
            <span className="ml-3 text-xl italic text-ash">{records.map((r) => r.experiment_tag || r.prompt_version || "未標記").join(" / ")}</span>
          </h2>
          <div className="flex flex-col items-end gap-1 text-xs text-ash">
            <span className="wordmark text-sm text-charcoal">DRAPE</span>
            <span>
              <span className="bg-terracotta/20 px-1 font-medium text-charcoal">底色</span>標示比前一版新增的段落
            </span>
          </div>
        </header>
        <div className={`grid gap-10 ${cols}`}>
          {records.map((r, idx) => {
            const img = recordImage(r);
            return (
              <article key={r.id} className="min-w-0">
                <div className="flex items-baseline justify-between border-b border-hairline pb-2">
                  <span className="font-editorial text-4xl">{r.experiment_tag || r.prompt_version || "—"}</span>
                  <span className={`text-xs ${r.status === "success" ? "text-ash" : "text-terracotta"}`}>
                    {r.status === "success" ? "成功" : "失敗"}
                  </span>
                </div>
                <div className="mt-4 bg-stone-warm">
                  {img ? (
                    <img src={img} alt={`${r.experiment_tag} 結果`} className="h-[min(44vh,520px)] w-full object-contain" />
                  ) : (
                    <div className="flex h-[min(44vh,520px)] items-center justify-center p-6 text-center text-xs text-ash">
                      {r.error_message ?? "無輸出圖片"}
                    </div>
                  )}
                </div>
                <dl className="mt-4 grid grid-cols-[auto_1fr] gap-x-4 gap-y-1 text-xs">
                  <dt className="text-ash">功能</dt>
                  <dd>{FEATURE_LABEL[r.feature]}</dd>
                  <dt className="text-ash">模型</dt>
                  <dd className="break-all">{r.model_name}</dd>
                  <dt className="text-ash">耗時</dt>
                  <dd className="tabular-nums">{r.duration_ms.toLocaleString()} ms</dd>
                  <dt className="text-ash">時間</dt>
                  <dd>{formatTime(r.created_at)}</dd>
                  <dt className="text-ash">需求</dt>
                  <dd>{r.user_request || "—"}</dd>
                </dl>
                <div className="mt-5">
                  <div className="eyebrow mb-2">完整 Prompt{idx === 0 && records.length > 1 ? "・基準" : ""}</div>
                  <div className="space-y-0.5 text-[11px] leading-relaxed">
                    {promptLines(r, records[idx - 1]).map((p, i) => (
                      <p
                        key={i}
                        className={`whitespace-pre-wrap break-words px-1.5 ${p.added ? "bg-terracotta/20 font-medium text-charcoal" : "text-ash"}`}
                      >
                        {p.line || "\u00a0"}
                      </p>
                    ))}
                  </div>
                </div>
                <div className="mt-5 border-t border-hairline pt-3">
                  <div className="eyebrow mb-2">觀察筆記</div>
                  <p className="whitespace-pre-wrap text-sm leading-relaxed">{r.reflection_notes || "—"}</p>
                </div>
              </article>
            );
          })}
        </div>
      </div>
    </Modal>
  );
}
