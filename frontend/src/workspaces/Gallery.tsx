import { useCallback, useEffect, useState } from "react";
import { Check, Columns3, Download, Heart, Maximize2, Swords, Trash2 } from "lucide-react";
import { api, type FeatureType, type GenerationRecord } from "../lib/api";
import { btnGhost, btnPrimary, errorMessage, FEATURE_LABEL, fileName, formatTime, recordImage } from "../lib/ui";
import LightboxModal from "../components/LightboxModal";
import Modal from "../components/Modal";
import { ErrorBox } from "../components/ResultStage";
import PageHeader from "../components/PageHeader";
import { isBattleEligible } from "./Battle";

type Filter = "all" | "favorite" | FeatureType;
const FILTERS: [Filter, string][] = [
  ["all", "全部"],
  ["favorite", "收藏"],
  ["tryon", "試穿"],
  ["style_makeover", "造型"],
  ["analyze", "穿搭建議"],
  ["battle", "穿搭比較"],
];

export default function Gallery({ active, onSendToBattle }: { active: boolean; onSendToBattle: (rs: GenerationRecord[]) => void }) {
  const [filter, setFilter] = useState<Filter>("all");
  const [records, setRecords] = useState<GenerationRecord[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [selectMode, setSelectMode] = useState(false);
  const [selected, setSelected] = useState<string[]>([]);
  const [lightbox, setLightbox] = useState<GenerationRecord | null>(null);
  const [compare, setCompare] = useState(false);

  const load = useCallback(async () => {
    setError(null);
    try {
      setRecords(
        await api.listRecords(
          filter === "all" ? undefined : filter === "favorite" ? { favoriteOnly: true } : { feature: filter },
        ),
      );
    } catch (e) {
      setError(errorMessage(e));
    }
  }, [filter]);

  useEffect(() => {
    if (active) load();
  }, [active, load]);

  const replace = (r: GenerationRecord) => setRecords((rs) => rs?.map((x) => (x.id === r.id ? r : x)) ?? null);

  const toggleFav = async (r: GenerationRecord) => {
    try {
      const u = await api.updateRecord(r.id, { is_favorite: !r.is_favorite });
      if (filter === "favorite" && !u.is_favorite) setRecords((rs) => rs?.filter((x) => x.id !== r.id) ?? null);
      else replace(u);
    } catch (e) {
      setError(errorMessage(e));
    }
  };

  const remove = async (r: GenerationRecord) => {
    if (!window.confirm(`刪除這筆${FEATURE_LABEL[r.feature]}紀錄？刪除後無法復原。`)) return;
    try {
      await api.deleteRecord(r.id);
      setRecords((rs) => rs?.filter((x) => x.id !== r.id) ?? null);
      setSelected((s) => s.filter((id) => id !== r.id));
    } catch (e) {
      setError(errorMessage(e));
    }
  };

  const toggleSelect = (id: string) => setSelected((s) => (s.includes(id) ? s.filter((x) => x !== id) : s.length < 3 ? [...s, id] : s));
  const selectedRecords = (records ?? []).filter((r) => selected.includes(r.id));
  const battleReady = selectedRecords.length >= 2 && selectedRecords.every(isBattleEligible);

  return (
    <div className="space-y-6 pb-24">
      <PageHeader
        title="紀錄"
        action={
        <button
          className={`${btnGhost} ${selectMode ? "border-charcoal! bg-charcoal! text-ivory! hover:bg-black!" : ""}`}
          onClick={() => {
            setSelectMode((m) => !m);
            setSelected([]);
          }}
          aria-pressed={selectMode}
        >
          <Columns3 size={14} strokeWidth={1.5} /> {selectMode ? "完成" : "選取比較"}
        </button>
        }
      />

      <div className="flex gap-0 overflow-x-auto overflow-y-hidden [scrollbar-width:none] border-b border-hairline" role="tablist">
        {FILTERS.map(([f, l]) => (
          <button
            key={f}
            role="tab"
            aria-selected={filter === f}
            onClick={() => setFilter(f)}
            className={`shrink-0 px-4 h-10 text-sm border-b-2 -mb-px ${filter === f ? "border-charcoal" : "border-transparent text-ash hover:text-charcoal"}`}
          >
            {l}
          </button>
        ))}
      </div>

      {error && <ErrorBox message={error} onRetry={load} />}
      {records && records.length === 0 && <p className="py-16 text-center text-sm text-ash">沒有紀錄。</p>}
      {!records && !error && <p className="text-sm text-ash">載入中…</p>}

      <div className="grid grid-cols-2 gap-x-4 gap-y-8 md:grid-cols-3 xl:grid-cols-4">
        {records?.map((r) => {
          const img = recordImage(r);
          const on = selected.includes(r.id);
          return (
            <article key={r.id} className={`group min-w-0 ${on ? "outline outline-1 outline-terracotta outline-offset-4" : ""}`}>
              <div
                className={`relative aspect-[3/4] bg-stone-warm ${selectMode ? "cursor-pointer" : ""}`}
                onClick={() => selectMode && toggleSelect(r.id)}
              >
                {img ? (
                  <img src={img} alt={`${FEATURE_LABEL[r.feature]}結果`} className="absolute inset-0 h-full w-full object-contain" loading="lazy" />
                ) : (
                  <div className="absolute inset-0 flex items-center justify-center p-4 text-center text-xs text-ash">{r.error_message ?? "無圖片"}</div>
                )}
                <span className="absolute left-0 top-0 bg-ivory/90 px-2 py-1 text-[10px] tracking-wide">{FEATURE_LABEL[r.feature]}</span>
                {r.status === "error" && <span className="absolute left-0 bottom-0 bg-terracotta px-2 py-1 text-[10px] text-ivory">失敗</span>}
                {r.is_offline_demo && <span className="absolute right-0 top-0 bg-charcoal px-2 py-1 text-[10px] text-ivory">離線示範</span>}
                {selectMode && (
                  <span className={`absolute bottom-2 right-2 flex h-6 w-6 items-center justify-center border ${on ? "bg-terracotta border-terracotta text-ivory" : "bg-ivory/90 border-hairline"}`}>
                    {on && <Check size={14} strokeWidth={2} />}
                  </span>
                )}
              </div>
              <div className="mt-2 flex items-start justify-between gap-2">
                <div className="min-w-0 text-[11px] leading-relaxed">
                  <div className="truncate">{r.experiment_tag || r.prompt_version || "—"}</div>
                  <div className="text-ash">{formatTime(r.created_at)}</div>
                </div>
                <div className="flex shrink-0">
                  <button onClick={() => toggleFav(r)} className="flex h-9 w-9 items-center justify-center text-ash hover:text-charcoal" aria-label={r.is_favorite ? "取消收藏" : "收藏"} aria-pressed={r.is_favorite}>
                    <Heart size={15} strokeWidth={1.5} className={r.is_favorite ? "fill-terracotta text-terracotta" : ""} />
                  </button>
                  {img && (
                    <>
                      <button onClick={() => setLightbox(r)} className="flex h-9 w-9 items-center justify-center text-ash hover:text-charcoal" aria-label="放大檢視">
                        <Maximize2 size={15} strokeWidth={1.5} />
                      </button>
                      <a href={img} download={fileName(r)} className="flex h-9 w-9 items-center justify-center text-ash hover:text-charcoal" aria-label="下載圖片">
                        <Download size={15} strokeWidth={1.5} />
                      </a>
                    </>
                  )}
                  <button onClick={() => remove(r)} className="flex h-9 w-9 items-center justify-center text-ash hover:text-terracotta" aria-label="刪除">
                    <Trash2 size={15} strokeWidth={1.5} />
                  </button>
                </div>
              </div>
            </article>
          );
        })}
      </div>

      {selectMode && selected.length >= 2 && (
        <div className="fixed inset-x-0 bottom-0 z-40 border-t border-hairline bg-ivory">
          <div className="mx-auto flex max-w-[1440px] flex-wrap items-center justify-between gap-3 px-4 py-3 sm:px-8">
            <span className="text-sm">已選 {selected.length} / 3 張</span>
            <div className="flex gap-2">
              <button className={btnGhost} onClick={() => setCompare(true)}>
                <Columns3 size={14} strokeWidth={1.5} /> 並排比較
              </button>
              <button
                className={btnPrimary + " h-9!"}
                disabled={!battleReady}
                title={battleReady ? undefined : "只能比較成功的試穿或造型結果"}
                onClick={() => onSendToBattle(selectedRecords)}
              >
                <Swords size={14} strokeWidth={1.5} /> 比較穿搭
              </button>
            </div>
          </div>
        </div>
      )}

      {lightbox && recordImage(lightbox) && (
        <LightboxModal
          src={recordImage(lightbox)!}
          title={`${FEATURE_LABEL[lightbox.feature]}・${lightbox.experiment_tag}`}
          info={[formatTime(lightbox.created_at), lightbox.model_name, ...(lightbox.is_offline_demo ? ["離線示範"] : [])]}
          downloadName={fileName(lightbox)}
          onClose={() => setLightbox(null)}
        />
      )}

      {compare && (
        <Modal title="並排比較" onClose={() => setCompare(false)} size="full" dark>
          <div className={`grid h-full gap-4 p-4 ${selectedRecords.length === 3 ? "md:grid-cols-3" : "md:grid-cols-2"}`}>
            {selectedRecords.map((r) => (
              <figure key={r.id} className="flex min-h-0 flex-col">
                <img src={recordImage(r) ?? ""} alt="" className="min-h-[50vh] w-full flex-1 object-contain" />
                <figcaption className="mt-2 text-xs text-ivory/70">
                  {FEATURE_LABEL[r.feature]}・{r.experiment_tag}・{formatTime(r.created_at)}
                  {r.is_offline_demo && "・離線示範"}
                </figcaption>
              </figure>
            ))}
          </div>
        </Modal>
      )}
    </div>
  );
}
