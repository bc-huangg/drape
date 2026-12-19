import { useState } from "react";
import { api, type GenerationRecord, type MetaResponse } from "../lib/api";
import { btnPrimary, errorMessage, inputBase, useWorkspacePaste } from "../lib/ui";
import ImageDropzone from "../components/ImageDropzone";
import ResultStage, { EmptySteps } from "../components/ResultStage";
import PageHeader from "../components/PageHeader";

export default function StyleStudio({ meta, active }: { meta: MetaResponse; active: boolean }) {
  const [person, setPerson] = useState<File | null>(null);
  const [styleId, setStyleId] = useState<string | null>(meta.style_presets[0]?.id ?? null);
  const [customRequest, setCustomRequest] = useState("");
  const [tag, setTag] = useState("");
  const [record, setRecord] = useState<GenerationRecord | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useWorkspacePaste(active, setPerson);

  const canSubmit = !!person && (!!styleId || !!customRequest.trim()) && !loading;

  const submit = async () => {
    if (!person) return;
    setLoading(true);
    setError(null);
    try {
      setRecord(
        await api.styleMakeover({
          personImage: person,
          styleId: styleId ?? undefined,
          customRequest: customRequest.trim() || undefined,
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
      <section className="min-w-0 space-y-6 lg:space-y-5">
        <PageHeader title="造型">選一種風格，或直接描述你想要的穿搭。</PageHeader>

        <ImageDropzone label="人物照" hint="半身或全身照" file={person} onChange={setPerson} className="aspect-[4/3] sm:aspect-auto sm:h-72 lg:h-[clamp(8rem,calc(100svh-38rem),16rem)]" />

        <div>
          <div className="eyebrow mb-2">風格</div>
          <div className="grid grid-cols-2 border-l border-t border-hairline sm:grid-cols-4">
            {meta.style_presets.map((p) => {
              const on = styleId === p.id;
              return (
                <button
                  key={p.id}
                  onClick={() => setStyleId(on ? null : p.id)}
                  aria-pressed={on}
                  title={p.subtitle}
                  className={`border-b border-r border-hairline p-3 text-left transition-colors lg:px-3 lg:py-2.5 ${on ? "bg-charcoal text-ivory" : "hover:bg-stone-warm"}`}
                >
                  <div className="text-sm">{p.name}</div>
                  <div className={`mt-1 text-[11px] leading-snug sm:hidden ${on ? "text-ivory/70" : "text-ash"}`}>{p.subtitle}</div>
                </button>
              );
            })}
          </div>
          {/* 平板以上格子只放風格名稱，所選風格的說明改在下方一行顯示 */}
          <p className="mt-2 hidden text-xs leading-relaxed text-ash sm:block">
            {(() => {
              const p = meta.style_presets.find((x) => x.id === styleId);
              return p ? `${p.name}｜${p.subtitle}` : "未選擇風格";
            })()}
          </p>
        </div>

        <div className="grid gap-3 sm:grid-cols-[1fr_9rem]">
        <label className="block">
          <span className="eyebrow">描述你想要的穿搭</span>
          <textarea
            className={`${inputBase} mt-1.5 h-24 lg:h-16`}
            value={customRequest}
            onChange={(e) => setCustomRequest(e.target.value)}
            placeholder="例：秋天去京都的咖啡廳，大地色層次穿搭"
          />
        </label>
        <label className="block">
          <span className="eyebrow">實驗標籤</span>
          <input className={`${inputBase} mt-1.5`} value={tag} onChange={(e) => setTag(e.target.value)} placeholder="例：秋季-A" />
        </label>
        </div>

        <button className={`${btnPrimary} w-full`} onClick={submit} disabled={!canSubmit}>
          {loading ? "套用中…" : "套用風格"}
        </button>
        {!person ? <p className="text-xs text-ash">請上傳人物照。</p> : !styleId && !customRequest.trim() ? <p className="text-xs text-ash">請選擇風格或輸入描述。</p> : null}
      </section>

      <section className="min-w-0">
        <ResultStage
          record={record}
          loading={loading}
          loadingLabel="套用風格中"
          error={error}
          onRetry={submit}
          onRecordChange={setRecord}
          empty={
            <EmptySteps title="造型結果" text="選好照片與風格後，結果會顯示在這裡。" />
          }
        />
      </section>
    </div>
  );
}
