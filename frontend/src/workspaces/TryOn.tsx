import { useCallback, useState } from "react";
import { ArrowRight, ChevronDown } from "lucide-react";
import { api, type GenerationRecord, type MetaResponse } from "../lib/api";
import { btnPrimary, errorMessage, inputBase, useWorkspacePaste } from "../lib/ui";
import ImageDropzone from "../components/ImageDropzone";
import ResultStage, { EmptySteps } from "../components/ResultStage";
import RecentStrip from "../components/RecentStrip";

type Version = "V1" | "V2" | "V3" | "custom";
const toVersion = (v: string): Version => (v === "V1" || v === "V2" || v === "V3" ? v : "custom");

export default function TryOn({ meta, active, onExplore }: { meta: MetaResponse; active: boolean; onExplore: () => void }) {
  const [person, setPerson] = useState<File | null>(null);
  const [garment, setGarment] = useState<File | null>(null);
  const [version, setVersion] = useState<Version>(() => {
    const vs = meta.tryon_prompt_versions.map((v) => v.version);
    return vs.includes("V3") ? "V3" : toVersion(vs[0] ?? "custom");
  });
  const [customPrompt, setCustomPrompt] = useState("");
  const [showPrompt, setShowPrompt] = useState(false);
  const [showExtra, setShowExtra] = useState(false);
  const [showAdvanced, setShowAdvanced] = useState(false);
  const [userNote, setUserNote] = useState("");
  const [tag, setTag] = useState("");
  const [record, setRecord] = useState<GenerationRecord | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useWorkspacePaste(
    active,
    useCallback((f: File) => (person ? setGarment(f) : setPerson(f)), [person]),
  );

  const selected = meta.tryon_prompt_versions.find((v) => v.version === version);
  const customEmpty = version === "custom" && !customPrompt.trim();
  const canSubmit = !!person && !!garment && !customEmpty && !loading;

  const pickVersion = (v: Version) => {
    // 切到自訂時以目前模板為起點，避免送出空白 Prompt（後端會靜默退回 V3）
    if (v === "custom" && !customPrompt.trim() && selected) setCustomPrompt(selected.template);
    setVersion(v);
    if (v === "custom") setShowPrompt(true);
  };

  const submit = async () => {
    if (!person || !garment || customEmpty) return;
    setLoading(true);
    setError(null);
    try {
      setRecord(
        await api.tryOn({
          personImage: person,
          garmentImage: garment,
          promptVersion: version,
          customPrompt: version === "custom" ? customPrompt : undefined,
          userNote: userNote.trim() || undefined,
          experimentTag: tag.trim() || undefined,
        }),
      );
    } catch (e) {
      setError(errorMessage(e));
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="grid gap-8 lg:grid-cols-[minmax(0,34rem)_var(--stage-w)] lg:justify-center lg:gap-x-16">
      <section className="min-w-0 space-y-6">
        <header>
          <h1 className="font-editorial text-[2.5rem] leading-[1.1] sm:text-[3.25rem]">先試穿，再決定。</h1>
          <p className="mt-3 text-sm leading-relaxed text-ash">
            上傳你的照片和一件衣服，預覽上身效果。
            <button onClick={onExplore} className="ml-2 inline-flex items-center gap-1 text-charcoal underline decoration-hairline underline-offset-4 hover:decoration-charcoal">
              探索造型 <ArrowRight size={13} strokeWidth={1.5} />
            </button>
          </p>
        </header>

        <div className="grid grid-cols-2 gap-3">
          <ImageDropzone label="人物照" hint="半身或全身照" file={person} onChange={setPerson} className="aspect-[4/5] lg:aspect-auto lg:h-[clamp(13rem,calc(100svh-28rem),22rem)]" />
          <ImageDropzone label="服裝照" hint="商品圖或網購截圖" file={garment} onChange={setGarment} className="aspect-[4/5] lg:aspect-auto lg:h-[clamp(13rem,calc(100svh-28rem),22rem)]" />
        </div>

        <div className="border-y border-hairline divide-y divide-hairline">
          <div>
            <button className="flex min-h-10 w-full items-center justify-between gap-3 py-2 text-left text-xs text-ash hover:text-charcoal" onClick={() => setShowExtra((s) => !s)} aria-expanded={showExtra}>
              <span>穿法備註{userNote ? <span className="ml-2 text-charcoal">已填寫</span> : null}</span>
              <ChevronDown size={14} strokeWidth={1.5} className={showExtra ? "rotate-180" : ""} />
            </button>
            {showExtra && (
              <div className="pb-4">
                <input className={inputBase} value={userNote} onChange={(e) => setUserNote(e.target.value)} placeholder="例：袖子捲起、紮進褲頭" aria-label="穿法備註" />
              </div>
            )}
          </div>
          <div>
            <button className="flex min-h-10 w-full items-center justify-between gap-3 py-2 text-left text-xs text-ash hover:text-charcoal" onClick={() => setShowAdvanced((s) => !s)} aria-expanded={showAdvanced}>
              <span>進階設定</span>
              <span className="flex items-center gap-2">
                <span className="text-charcoal">{version === "custom" ? "自訂" : version}</span>
                <ChevronDown size={14} strokeWidth={1.5} className={showAdvanced ? "rotate-180" : ""} />
              </span>
            </button>
            {showAdvanced && (
              <div className="space-y-4 pb-4">
                <div>
                  <div className="eyebrow mb-2">Prompt 版本</div>
          <div className="grid grid-cols-4 border border-hairline">
            {[...meta.tryon_prompt_versions.map((v) => toVersion(v.version)), "custom" as Version]
              .filter((v, i, arr) => arr.indexOf(v) === i)
              .map((v) => (
                <button
                  key={v}
                  onClick={() => pickVersion(v)}
                  aria-pressed={version === v}
                  className={`h-10 text-sm border-r border-hairline last:border-r-0 ${version === v ? "bg-charcoal text-ivory" : "hover:bg-stone-warm"}`}
                >
                  {v === "custom" ? "自訂" : v}
                </button>
              ))}
          </div>
          <p className="mt-2 text-xs leading-relaxed text-ash">
            {version === "custom" ? "自行輸入完整 Prompt。" : `${selected?.label ?? version}｜${selected?.description ?? ""}`}
          </p>
          {version === "custom" ? (
            <textarea
              className={`${inputBase} mt-2 h-48 font-mono text-xs leading-relaxed`}
              value={customPrompt}
              onChange={(e) => setCustomPrompt(e.target.value)}
              placeholder="請輸入完整 Prompt"
              aria-label="自訂 Prompt"
            />
          ) : (
            selected && (
              <div className="mt-2 border-t border-hairline">
                <button
                  className="flex min-h-10 w-full items-center justify-between py-2 text-xs text-ash hover:text-charcoal"
                  onClick={() => setShowPrompt((s) => !s)}
                  aria-expanded={showPrompt}
                >
                  檢視完整 Prompt
                  <ChevronDown size={14} strokeWidth={1.5} className={showPrompt ? "rotate-180" : ""} />
                </button>
                {showPrompt && (
                  <pre className="max-h-56 overflow-auto whitespace-pre-wrap break-words bg-stone-warm p-3 text-[11px] leading-relaxed">
                    {selected.template}
                  </pre>
                )}
              </div>
            )
          )}
                </div>
                <label className="block">
                  <span className="eyebrow">實驗標籤</span>
                  <input className={`${inputBase} mt-1.5`} value={tag} onChange={(e) => setTag(e.target.value)} placeholder={version} />
                </label>
              </div>
            )}
          </div>
        </div>

        <button className={`${btnPrimary} w-full`} onClick={submit} disabled={!canSubmit}>
          {loading ? "試穿中…" : "開始試穿"}
        </button>
        {!person || !garment ? <p className="text-xs text-ash">請上傳人物照與服裝照。</p> : customEmpty ? <p className="text-xs text-terracotta">請在進階設定輸入自訂 Prompt。</p> : null}
      </section>

      <section className="min-w-0">
        <ResultStage
          record={record}
          loading={loading}
          loadingLabel="試穿中"
          error={error}
          onRetry={submit}
          onRecordChange={setRecord}
          empty={
            <EmptySteps title="試穿結果" text="上傳照片後，結果會顯示在這裡。" />
          }
        />
      </section>

      <div className="min-w-0 lg:col-span-2">
        <RecentStrip
          feature="tryon"
          title="最近試穿"
          active={active}
          refreshKey={record?.id}
          currentId={record?.id}
          onPick={(r) => {
            setError(null);
            setRecord(r);
          }}
        />
      </div>
    </div>
  );
}
