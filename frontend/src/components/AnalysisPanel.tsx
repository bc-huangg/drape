import { Info } from "lucide-react";
import type { OutfitAnalysisResult } from "../lib/api";

function List({ title, items }: { title: string; items: string[] }) {
  if (!items.length) return null;
  return (
    <div className="border-t border-hairline pt-4">
      <div className="eyebrow mb-2">{title}</div>
      <ul className="space-y-1.5 text-sm leading-relaxed">
        {items.map((t, i) => (
          <li key={i} className="flex gap-2">
            <span className="mt-[0.7em] h-px w-3 shrink-0 bg-ash" aria-hidden="true" />
            <span>{t}</span>
          </li>
        ))}
      </ul>
    </div>
  );
}

export default function AnalysisPanel({ result }: { result: OutfitAnalysisResult }) {
  return (
    <section className="reveal-stagger border border-hairline bg-ivory p-5 sm:p-6 space-y-5">
      <div>
        <h3 className="font-editorial text-2xl leading-snug">
          穿搭建議
        </h3>
        <p className="mt-3 text-base leading-relaxed">{result.overall_style}</p>
      </div>
      <div className="border-t border-hairline pt-4">
        <div className="eyebrow mb-2">配色</div>
        <p className="text-sm leading-relaxed">{result.color_harmony}</p>
      </div>
      {result.suitable_occasions.length > 0 && (
        <div className="border-t border-hairline pt-4">
          <div className="eyebrow mb-2">適合場合</div>
          <div className="flex flex-wrap gap-2">
            {result.suitable_occasions.map((o) => (
              <span key={o} className="border border-hairline px-2.5 py-1 text-xs">
                {o}
              </span>
            ))}
          </div>
        </div>
      )}
      <div className="grid gap-5 sm:grid-cols-2">
        <List title="優點" items={result.highlights} />
        <List title="可以調整" items={result.improvements} />
      </div>
      <List title="鞋款與配件" items={result.shoes_and_accessories} />
      <p className="flex gap-2 border-t border-hairline pt-4 text-xs leading-relaxed text-ash">
        <Info size={14} strokeWidth={1.5} className="mt-0.5 shrink-0" />
        <span>{result.subjective_note || "以上建議由 AI 依照片判斷，僅供參考。"}</span>
      </p>
    </section>
  );
}
