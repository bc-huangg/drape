import { useCallback, useEffect, useState } from "react";
import { Check, Columns3, Copy, FileJson, FileText, ShieldCheck, Trash2 } from "lucide-react";
import { api, type FeatureType, type GenerationRecord } from "../lib/api";
import { btnGhost, btnPrimary, errorMessage, FEATURE_LABEL, formatTime, inputBase, roleLabel } from "../lib/ui";
import LabCompareModal from "../components/LabCompareModal";
import Modal from "../components/Modal";
import { ErrorBox } from "../components/ResultStage";
import PageHeader from "../components/PageHeader";

const TAGS = ["V1", "V2", "V3"];
const selectCls = "h-9 border border-hairline bg-ivory px-2 text-sm rounded-[2px] focus:outline-none focus:border-charcoal";

function LabRow({ record, selected, onToggle, onChange }: { record: GenerationRecord; selected: boolean; onToggle: () => void; onChange: (r: GenerationRecord) => void }) {
  const [expanded, setExpanded] = useState(false);
  const [outputExpanded, setOutputExpanded] = useState(false);
  const [copied, setCopied] = useState(false);
  const [customTag, setCustomTag] = useState("");
  const [notes, setNotes] = useState(record.reflection_notes);
  const [saveState, setSaveState] = useState<"idle" | "saving" | "saved" | "error">("idle");
  const [err, setErr] = useState<string | null>(null);

  useEffect(() => setNotes(record.reflection_notes), [record.reflection_notes]);

  const patch = async (body: Parameters<typeof api.updateRecord>[1]) => {
    setErr(null);
    try {
      onChange(await api.updateRecord(record.id, body));
      return true;
    } catch (e) {
      setErr(errorMessage(e));
      return false;
    }
  };

  const saveNotes = async () => {
    if (notes === record.reflection_notes) return;
    setSaveState("saving");
    setSaveState((await patch({ reflection_notes: notes })) ? "saved" : "error");
  };

  const copy = async () => {
    try {
      await navigator.clipboard.writeText(record.full_prompt);
      setCopied(true);
      window.setTimeout(() => setCopied(false), 1500);
    } catch (e) {
      setErr(`複製失敗：${errorMessage(e)}`);
    }
  };

  const ok = record.status === "success";
  return (
    <article className={`border bg-ivory ${selected ? "border-terracotta" : "border-hairline"}`}>
      <div className="flex flex-wrap items-center gap-x-4 gap-y-2 border-b border-hairline px-4 py-3 text-xs">
        <label className="flex cursor-pointer items-center gap-2">
          <input type="checkbox" checked={selected} onChange={onToggle} className="h-4 w-4 accent-[#9E4F38]" aria-label="勾選以並排對照" />
          <span className="font-editorial text-xl leading-none">{record.experiment_tag || "未標記"}</span>
        </label>
        <span>{FEATURE_LABEL[record.feature]}</span>
        <span className="text-ash break-all">{record.model_name}</span>
        <span className={ok ? "text-ash" : "text-terracotta"}>{ok ? "成功" : "失敗"}</span>
        <span className="tabular-nums text-ash">{record.duration_ms.toLocaleString()} ms</span>
        <span className="ml-auto text-ash">{formatTime(record.created_at)}</span>
      </div>

      <div className="grid gap-5 p-4 md:grid-cols-[auto_1fr]">
        <div className="flex gap-2">
          {record.input_images.map((img) => (
            <figure key={img.url} className="w-16 sm:w-20">
              <img src={img.url} alt={`輸入：${roleLabel(img.role)}`} className="aspect-[3/4] w-full bg-stone-warm object-contain" loading="lazy" />
              <figcaption className="mt-1 truncate text-[11px] text-ash">{roleLabel(img.role)}</figcaption>
            </figure>
          ))}
          {record.output_image_url && (
            <figure className="w-16 sm:w-20">
              <img src={record.output_image_url} alt="結果" className="aspect-[3/4] w-full bg-stone-warm object-contain" loading="lazy" />
              <figcaption className="mt-1 text-[11px] text-terracotta">結果</figcaption>
            </figure>
          )}
        </div>

        <div className="min-w-0 space-y-4">
          <div className="text-sm">
            <span className="eyebrow mr-2">需求</span>
            {record.user_request || "—"}
          </div>
          {record.error_message && <p className="text-xs text-terracotta break-words">錯誤：{record.error_message}</p>}

          <div className="flex flex-wrap items-center gap-2">
            <span className="eyebrow mr-1">實驗標籤</span>
            {TAGS.map((t) => (
              <button
                key={t}
                onClick={() => patch({ experiment_tag: t })}
                aria-pressed={record.experiment_tag === t}
                className={`h-8 w-10 border text-xs rounded-[2px] ${record.experiment_tag === t ? "border-charcoal bg-charcoal text-ivory" : "border-hairline hover:border-charcoal"}`}
              >
                {t}
              </button>
            ))}
            <form
              className="flex"
              onSubmit={(e) => {
                e.preventDefault();
                if (customTag.trim()) patch({ experiment_tag: customTag.trim() }).then((ok) => ok && setCustomTag(""));
              }}
            >
              <input className={`${inputBase} h-8 w-28 py-0 text-xs`} value={customTag} onChange={(e) => setCustomTag(e.target.value)} placeholder="自訂標籤" aria-label="自訂實驗標籤" />
              <button className="h-8 whitespace-nowrap border border-l-0 border-hairline px-2.5 text-xs hover:border-charcoal disabled:text-ash" disabled={!customTag.trim()}>
                套用
              </button>
            </form>
          </div>

          <div>
            <div className="mb-1 flex items-center justify-between">
              <span className="eyebrow">Prompt</span>
              <div className="flex gap-3 text-xs">
                <button className="py-2 text-ash hover:text-charcoal" onClick={() => setExpanded((x) => !x)} aria-expanded={expanded}>
                  {expanded ? "收合" : "展開"}
                </button>
                <button className="inline-flex items-center gap-1 py-2 text-ash hover:text-charcoal" onClick={copy}>
                  {copied ? <Check size={12} strokeWidth={1.5} /> : <Copy size={12} strokeWidth={1.5} />} {copied ? "已複製" : "複製"}
                </button>
              </div>
            </div>
            <pre className={`whitespace-pre-wrap break-words bg-stone-warm p-3 text-[12px] leading-relaxed ${expanded ? "" : "line-clamp-3"}`}>{record.full_prompt}</pre>
          </div>

          {(record.output_json || record.output_text) && (
            <div>
              <div className="mb-1 flex items-center justify-between">
                <span className="eyebrow">AI 輸出結果</span>
                <button className="py-2 text-xs text-ash hover:text-charcoal" onClick={() => setOutputExpanded((x) => !x)} aria-expanded={outputExpanded}>
                  {outputExpanded ? "收合" : "展開"}
                </button>
              </div>
              <pre className={`whitespace-pre-wrap break-words bg-stone-warm p-3 text-[12px] leading-relaxed ${outputExpanded ? "max-h-96 overflow-auto" : "line-clamp-3"}`}>
                {record.output_json ? JSON.stringify(record.output_json, null, 2) : record.output_text}
              </pre>
            </div>
          )}

          <div>
            <div className="mb-1 flex items-center justify-between">
              <span className="eyebrow">觀察筆記</span>
              <span className="text-[11px] text-ash" aria-live="polite">
                {saveState === "saving" ? "儲存中…" : saveState === "saved" ? "已儲存" : saveState === "error" ? "儲存失敗" : ""}
              </span>
            </div>
            <textarea
              className={`${inputBase} h-20 text-sm`}
              value={notes}
              onChange={(e) => {
                setNotes(e.target.value);
                setSaveState("idle");
              }}
              onBlur={saveNotes}
              placeholder="例：人物一致性、衣服還原度、背景、瑕疵。離開欄位時自動儲存。"
            />
            <div className="mt-1 flex justify-end">
              <button className={btnGhost + " h-8!"} onClick={saveNotes} disabled={notes === record.reflection_notes}>
                儲存
              </button>
            </div>
          </div>
          {err && <p className="text-xs text-terracotta">{err}</p>}
        </div>
      </div>
    </article>
  );
}

export default function Lab({ active }: { active: boolean }) {
  const [feature, setFeature] = useState<FeatureType | "">("");
  const [tag, setTag] = useState("");
  const [status, setStatus] = useState<"success" | "error" | "">("");
  const [records, setRecords] = useState<GenerationRecord[] | null>(null);
  const [knownTags, setKnownTags] = useState<string[]>([...TAGS, "custom"]);
  const [error, setError] = useState<string | null>(null);
  const [selected, setSelected] = useState<string[]>([]);
  const [compare, setCompare] = useState(false);
  const [confirmClear, setConfirmClear] = useState(false);
  const [clearing, setClearing] = useState(false);

  const load = useCallback(async () => {
    setError(null);
    try {
      const rs = await api.listRecords({ feature: feature || undefined, experimentTag: tag || undefined, status: status || undefined });
      setRecords(rs);
      setKnownTags((prev) => {
        const merged = new Set(prev);
        for (const r of rs) {
          if (r.experiment_tag?.trim()) merged.add(r.experiment_tag.trim());
        }
        return Array.from(merged);
      });
      setSelected((s) => s.filter((id) => rs.some((r) => r.id === id)));
    } catch (e) {
      setError(errorMessage(e));
    }
  }, [feature, tag, status]);

  useEffect(() => {
    if (active) load();
  }, [active, load]);

  const toggle = (id: string) => setSelected((s) => (s.includes(id) ? s.filter((x) => x !== id) : s.length < 3 ? [...s, id] : s));
  const selectedRecords = (records ?? []).filter((r) => selected.includes(r.id));

  const clearAll = async () => {
    setClearing(true);
    try {
      await api.clearAllRecords();
      setSelected([]);
      setConfirmClear(false);
      await load();
    } catch (e) {
      setError(errorMessage(e));
    } finally {
      setClearing(false);
    }
  };

  return (
    <div className="space-y-6">
      <PageHeader title="實驗室">每次生成的 Prompt、模型與耗時都記錄在這裡。勾選 2 至 3 筆可並排對照。</PageHeader>

      <div className="flex flex-wrap items-center gap-2 border-y border-hairline py-3">
        <select className={selectCls} value={feature} onChange={(e) => setFeature(e.target.value as FeatureType | "")} aria-label="篩選功能">
          <option value="">全部功能</option>
          {(Object.keys(FEATURE_LABEL) as FeatureType[]).map((f) => (
            <option key={f} value={f}>
              {FEATURE_LABEL[f]}
            </option>
          ))}
        </select>
        <select className={selectCls} value={tag} onChange={(e) => setTag(e.target.value)} aria-label="篩選實驗標籤">
          <option value="">全部標籤</option>
          {knownTags.map((t) => (
            <option key={t} value={t}>
              {t === "custom" ? "自訂" : t}
            </option>
          ))}
        </select>
        <select className={selectCls} value={status} onChange={(e) => setStatus(e.target.value as "success" | "error" | "")} aria-label="篩選狀態">
          <option value="">全部狀態</option>
          <option value="success">成功</option>
          <option value="error">失敗</option>
        </select>
        <div className="ml-auto flex flex-wrap gap-2">
          <button className={btnPrimary + " h-9!"} disabled={selected.length < 2} onClick={() => setCompare(true)}>
            <Columns3 size={14} strokeWidth={1.5} /> 並排對照 {selected.length}/3
          </button>
          <a className={btnGhost} href={api.exportLabUrl("markdown", selected.length ? selected : undefined)} download>
            <FileText size={14} strokeWidth={1.5} /> 匯出 Markdown
          </a>
          <a className={btnGhost} href={api.exportLabUrl("json", selected.length ? selected : undefined)} download>
            <FileJson size={14} strokeWidth={1.5} /> 匯出 JSON
          </a>
          <button className={`${btnGhost} hover:border-terracotta! hover:text-terracotta!`} onClick={() => setConfirmClear(true)} disabled={!records?.length}>
            <Trash2 size={14} strokeWidth={1.5} /> 清除全部
          </button>
        </div>
      </div>

      {error && <ErrorBox message={error} onRetry={load} />}
      {!records && !error && <p className="text-sm text-ash">載入中…</p>}
      {records && records.length === 0 && <p className="py-16 text-center text-sm text-ash">沒有符合條件的紀錄。</p>}

      <div className="space-y-4">
        {records?.map((r) => (
          <LabRow
            key={r.id}
            record={r}
            selected={selected.includes(r.id)}
            onToggle={() => toggle(r.id)}
            onChange={(u) => {
              setRecords((rs) => rs?.map((x) => (x.id === u.id ? u : x)) ?? null);
              if (u.experiment_tag?.trim()) {
                setKnownTags((prev) => (prev.includes(u.experiment_tag.trim()) ? prev : [...prev, u.experiment_tag.trim()]));
              }
            }}
          />
        ))}
      </div>

      <p className="flex items-center gap-2 border-t border-hairline pt-4 text-xs text-ash">
        <ShieldCheck size={14} strokeWidth={1.5} /> 紀錄只存在這台電腦，不包含 API 金鑰。
      </p>

      {compare && selectedRecords.length >= 2 && <LabCompareModal records={selectedRecords} onClose={() => setCompare(false)} />}

      {confirmClear && (
        <Modal title="清除全部紀錄" onClose={() => setConfirmClear(false)} size="dialog">
          <div className="space-y-4 p-5 text-sm">
            <p>將刪除<strong>全部</strong>紀錄，包含目前篩選未顯示的項目，刪除後無法復原。</p>
            <p className="text-xs text-ash">需要保留的話，請先匯出備份。</p>
            <div className="flex justify-end gap-2">
              <button className={btnGhost} onClick={() => setConfirmClear(false)}>
                取消
              </button>
              <button className={`${btnPrimary} h-9! bg-terracotta! hover:bg-terracotta/90!`} onClick={clearAll} disabled={clearing}>
                {clearing ? "刪除中…" : "全部刪除"}
              </button>
            </div>
          </div>
        </Modal>
      )}
    </div>
  );
}
