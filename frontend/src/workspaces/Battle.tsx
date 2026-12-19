import { useCallback, useEffect, useState } from "react";
import { Award, History, Info, X } from "lucide-react";
import { api, type GenerationRecord, type MetaResponse, type OutfitBattleResult } from "../lib/api";
import { btnGhost, btnPrimary, errorMessage, FEATURE_LABEL, formatTime, inputBase, useElapsed, useObjectUrl, useReveal, useWorkspacePaste } from "../lib/ui";
import ImageDropzone from "../components/ImageDropzone";
import Modal from "../components/Modal";
import { ErrorBox, GeneratingState } from "../components/ResultStage";
import PageHeader from "../components/PageHeader";

type Candidate = { key: string; file: File } | { key: string; record: GenerationRecord };
const MAX = 3;

export const isBattleEligible = (r: GenerationRecord) =>
  (r.feature === "tryon" || r.feature === "style_makeover") && r.status === "success" && !!r.output_image_url;

function CandidateThumb({ c, index, onRemove }: { c: Candidate; index: number; onRemove: () => void }) {
  const fileUrl = useObjectUrl("file" in c ? c.file : null);
  const src = "file" in c ? fileUrl : c.record.output_image_url;
  return (
    <div className="relative aspect-[3/4] bg-stone-warm border border-hairline">
      {src && <img src={src} alt={`穿搭 ${index + 1}`} className="absolute inset-0 h-full w-full object-contain" />}
      <span className="absolute left-0 top-0 bg-charcoal px-2 py-1 text-[11px] text-ivory">#{index + 1}</span>
      <span className="absolute bottom-0 left-0 bg-ivory/90 px-2 py-1 text-[10px] text-ash">{"file" in c ? "上傳" : "紀錄"}</span>
      <button onClick={onRemove} className="absolute right-1.5 top-1.5 flex h-8 w-8 items-center justify-center bg-ivory/90 hover:bg-ivory" aria-label={`移除穿搭 ${index + 1}`}>
        <X size={14} strokeWidth={1.5} />
      </button>
    </div>
  );
}

function HistoryPicker({ initial, limit, onConfirm, onClose }: { initial: string[]; limit: number; onConfirm: (rs: GenerationRecord[]) => void; onClose: () => void }) {
  const [records, setRecords] = useState<GenerationRecord[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [picked, setPicked] = useState<string[]>(initial);

  useEffect(() => {
    api
      .listRecords({ status: "success", limit: 200 })
      .then((rs) => setRecords(rs.filter(isBattleEligible)))
      .catch((e) => setError(errorMessage(e)));
  }, []);

  const toggle = (id: string) =>
    setPicked((p) => (p.includes(id) ? p.filter((x) => x !== id) : p.length < limit ? [...p, id] : p));

  return (
    <Modal title={`從紀錄選擇（最多 ${limit} 套）`} onClose={onClose}>
      <div className="p-4 sm:p-6">
        {error && <ErrorBox message={error} />}
        {!records && !error && <p className="text-sm text-ash">載入中…</p>}
        {records && records.length === 0 && <p className="text-sm text-ash">還沒有可用的試穿或造型結果。</p>}
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-4 lg:grid-cols-6">
          {records?.map((r) => {
            const on = picked.includes(r.id);
            return (
              <button
                key={r.id}
                onClick={() => toggle(r.id)}
                aria-pressed={on}
                className={`text-left border ${on ? "border-terracotta" : "border-hairline hover:border-ash"}`}
              >
                <img src={r.output_image_url!} alt="" className="aspect-[3/4] w-full bg-stone-warm object-contain" />
                <div className="px-2 py-1.5 text-[11px]">
                  <div>{FEATURE_LABEL[r.feature]}・{r.experiment_tag}</div>
                  <div className="text-ash">{formatTime(r.created_at)}</div>
                </div>
              </button>
            );
          })}
        </div>
        <div className="sticky bottom-0 mt-4 flex justify-end gap-2 border-t border-hairline bg-ivory pt-4">
          <button className={btnGhost} onClick={onClose}>取消</button>
          <button className={btnPrimary} onClick={() => onConfirm((records ?? []).filter((r) => picked.includes(r.id)))}>
            加入 {picked.length} 套
          </button>
        </div>
      </div>
    </Modal>
  );
}

function ScoreBar({ label, score }: { label: string; score: number }) {
  return (
    <div>
      <div className="flex justify-between text-xs">
        <span className="text-ash">{label}</span>
        <span className="tabular-nums">{score} / 10</span>
      </div>
      <div className="mt-1 h-[3px] bg-stone-warm">
        <div className="h-full bg-charcoal" style={{ width: `${Math.min(10, Math.max(0, score)) * 10}%` }} />
      </div>
    </div>
  );
}

export default function Battle({ meta, active, prefill }: { meta: MetaResponse; active: boolean; prefill: GenerationRecord[] | null }) {
  const [occasion, setOccasion] = useState(meta.battle_occasions[0] ?? "");
  const [customOccasion, setCustomOccasion] = useState("");
  const [candidates, setCandidates] = useState<Candidate[]>([]);
  const [picker, setPicker] = useState(false);
  const [record, setRecord] = useState<GenerationRecord | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const seconds = useElapsed(loading);

  useEffect(() => {
    if (prefill?.length) setCandidates(prefill.slice(0, MAX).map((r) => ({ key: r.id, record: r })));
  }, [prefill]);

  const addFile = useCallback((f: File) => {
    setCandidates((cs) => (cs.length < MAX ? [...cs, { key: `${Date.now()}_${f.name}`, file: f }] : cs));
  }, []);
  useWorkspacePaste(active, addFile);

  // 後端順序固定為「上傳圖在前、歷史紀錄在後」，畫面編號照同樣順序排列
  const ordered = [...candidates.filter((c) => "file" in c), ...candidates.filter((c) => "record" in c)];
  const files = candidates.flatMap((c) => ("file" in c ? [c.file] : []));
  const recordIds = candidates.flatMap((c) => ("record" in c ? [c.record.id] : []));
  const resolvedOccasion = customOccasion.trim() || occasion;
  const canSubmit = candidates.length >= 2 && candidates.length <= MAX && !!resolvedOccasion && !loading;

  const submit = async () => {
    if (!canSubmit) return;
    setLoading(true);
    setError(null);
    try {
      setRecord(await api.battle({ outfitImages: files, recordIds, occasion: occasion || resolvedOccasion, customOccasion: customOccasion.trim() || undefined }));
    } catch (e) {
      setError(errorMessage(e));
    } finally {
      setLoading(false);
    }
  };

  const result = record?.status === "success" && record.output_json ? (record.output_json as unknown as OutfitBattleResult) : null;
  // 生成中與結果都在按鈕下方、通常已超出畫面：出現時捲過去
  const loadRef = useReveal<HTMLDivElement>(loading);
  const resultRef = useReveal<HTMLElement>(result && !loading ? record?.id : null, true);

  return (
    <div className="mx-auto max-w-5xl space-y-10">
      <section className="space-y-6">
        <PageHeader title="穿搭比較">放入 2 到 3 套穿搭，依場合找出最合適的一套。</PageHeader>

        <div>
          <div className="eyebrow mb-2">場合</div>
          <div className="flex flex-wrap gap-2">
            {meta.battle_occasions.map((o) => (
              <button
                key={o}
                onClick={() => {
                  setOccasion(o);
                  setCustomOccasion("");
                }}
                aria-pressed={!customOccasion.trim() && occasion === o}
                className={`h-9 px-4 text-sm border rounded-[2px] ${!customOccasion.trim() && occasion === o ? "bg-charcoal text-ivory border-charcoal" : "border-hairline hover:border-charcoal"}`}
              >
                {o}
              </button>
            ))}
            <input className={`${inputBase} h-9 w-full sm:w-56 py-0`} value={customOccasion} onChange={(e) => setCustomOccasion(e.target.value)} placeholder="其他場合" aria-label="其他場合" />
          </div>
        </div>

        <div>
          <div className="eyebrow mb-2 tabular-nums">穿搭 {candidates.length} / {MAX}</div>
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
            {ordered.map((c, i) => (
              <CandidateThumb key={c.key} c={c} index={i} onRemove={() => setCandidates((cs) => cs.filter((x) => x.key !== c.key))} />
            ))}
            {candidates.length < MAX && <ImageDropzone label={`穿搭 ${candidates.length + 1}`} hint="上傳照片" file={null} onChange={(f) => f && addFile(f)} />}
            {/* 「從歷史挑選」與上傳框並排成同尺寸的格子，兩種加入方式一眼可見 */}
            {candidates.length < MAX && files.length < MAX && (
              <button
                onClick={() => setPicker(true)}
                className="flex aspect-[3/4] w-full flex-col items-center justify-center gap-3 rounded-[2px] border border-hairline p-4 text-center transition-colors hover:border-charcoal hover:bg-stone-warm/60"
              >
                <History size={26} strokeWidth={1.25} className="text-ash" />
                <span className="text-sm text-charcoal">從紀錄選擇</span>
                <span className="text-xs text-ash">試穿或造型結果</span>
              </button>
            )}
          </div>
        </div>

        <button className={`${btnPrimary} w-full sm:w-auto sm:px-10`} onClick={submit} disabled={!canSubmit}>
          {loading ? "比較中…" : "開始比較"}
        </button>
      </section>

      {loading && (
        <div ref={loadRef} className="max-w-sm">
          <GeneratingState label="比較中" seconds={seconds} />
        </div>
      )}
      {error && <ErrorBox message={error} onRetry={submit} />}

      {result && record && !loading && (
        <section ref={resultRef} tabIndex={-1} className={`outline-none space-y-6 border-t border-charcoal pt-8 ${record.input_images.length === 3 ? "" : "lg:max-w-5xl"}`}>
          <div className="grid gap-4 bg-charcoal p-6 text-ivory sm:grid-cols-[auto_1fr] sm:p-8">
            <Award size={32} strokeWidth={1.25} className="text-terracotta" />
            <div>
              <h2 className="font-editorial text-3xl">
                推薦穿搭 {result.winner_index}
                <span className="ml-3 font-sans text-sm text-ivory/70">{result.occasion}</span>
              </h2>
              <p className="mt-3 text-sm leading-relaxed text-ivory/85">{result.winner_reason}</p>
              {result.styling_tip && (
                <p className="mt-3 border-t border-white/15 pt-3 text-sm leading-relaxed text-ivory/85">
                  <span className="text-ivory/60">搭配建議　</span>
                  {result.styling_tip}
                </p>
              )}
            </div>
          </div>

          <div className={`grid gap-6 ${record.input_images.length === 3 ? "md:grid-cols-3" : "md:grid-cols-2"}`}>
            {record.input_images.map((img, i) => {
              const ev = result.evaluations.find((e) => e.outfit_index === i + 1);
              const win = result.winner_index === i + 1;
              return (
                <article key={`${img.url}-${i}`} className={`border ${win ? "border-terracotta" : "border-hairline"} bg-ivory`}>
                  <div className="relative">
                    <img src={img.url} alt={`穿搭 ${i + 1}`} className="h-[min(48vh,480px)] w-full bg-stone-warm object-contain" />
                    <span className="absolute left-0 top-0 bg-charcoal px-2 py-1 text-[11px] text-ivory">#{i + 1}</span>
                    {win && <span className="absolute right-0 top-0 bg-terracotta px-2 py-1 text-[11px] tracking-wide text-ivory">推薦</span>}
                  </div>
                  {ev ? (
                    <div className="space-y-4 p-4">
                      <div>
                        <h3 className="font-editorial text-xl">{ev.outfit_label}</h3>
                        <p className="mt-1 text-sm leading-relaxed text-ash">{ev.style_summary}</p>
                      </div>
                      <ScoreBar label="場合契合" score={ev.occasion_fit_score} />
                      <ScoreBar label="整體協調" score={ev.visual_harmony_score} />
                      <div className="grid gap-3 border-t border-hairline pt-3 text-sm">
                        <div>
                          <div className="eyebrow mb-1">優點</div>
                          <ul className="space-y-1 leading-relaxed">{ev.pros.map((p, k) => <li key={k}>＋ {p}</li>)}</ul>
                        </div>
                        <div>
                          <div className="eyebrow mb-1">缺點</div>
                          <ul className="space-y-1 leading-relaxed text-ash">{ev.cons.map((p, k) => <li key={k}>－ {p}</li>)}</ul>
                        </div>
                      </div>
                    </div>
                  ) : (
                    <p className="p-4 text-xs text-ash">這套沒有評分結果。</p>
                  )}
                </article>
              );
            })}
          </div>

          <p className="flex gap-2 text-xs leading-relaxed text-ash" role="note">
            <Info size={14} strokeWidth={1.5} className="mt-0.5 shrink-0" />
            {result.subjective_disclaimer || "評分由 AI 依照片判斷，僅供參考，請以自己的喜好與舒適為準。"}
          </p>
        </section>
      )}

      {picker && (
        <HistoryPicker
          initial={recordIds}
          limit={MAX - files.length}
          onClose={() => setPicker(false)}
          onConfirm={(rs) => {
            setCandidates((cs) => [...cs.filter((c) => "file" in c), ...rs.map((r) => ({ key: r.id, record: r }))]);
            setPicker(false);
          }}
        />
      )}
    </div>
  );
}
