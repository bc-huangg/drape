import { useEffect, useRef, useState } from "react";
import { api, type FeatureType, type GenerationRecord } from "../lib/api";

interface Props {
  feature: FeatureType;
  title: string;
  /** 只在工作區可見時載入；生成新結果後由 refreshKey 觸發重新整理 */
  active: boolean;
  refreshKey?: string;
  currentId?: string;
  onPick: (r: GenerationRecord) => void;
}

/** 最近生成結果的橫向列：滑鼠可拖曳捲動，觸控用原生捲動，點一下載回結果舞台。 */
export default function RecentStrip({ feature, title, active, refreshKey, currentId, onPick }: Props) {
  const [items, setItems] = useState<GenerationRecord[]>([]);
  const rowRef = useRef<HTMLDivElement>(null);
  const drag = useRef({ x: 0, left: 0, moved: false });

  useEffect(() => {
    if (!active) return;
    api
      .listRecords({ feature, status: "success", limit: 12 })
      .then((rs) => setItems(rs.filter((r) => r.output_image_url)))
      .catch(() => setItems([]));
  }, [feature, active, refreshKey]);

  if (items.length === 0) return null;

  return (
    <section className="border-t border-hairline pt-5">
      <div className="mb-3 flex items-baseline justify-between">
        <h2 className="text-sm">{title}</h2>
        <span className="text-xs text-ash tabular-nums">{items.length} 筆</span>
      </div>
      <div
        ref={rowRef}
        className="flex cursor-grab snap-x gap-3 overflow-x-auto pb-1 [scrollbar-width:none] active:cursor-grabbing"
        onPointerDown={(e) => {
          if (e.pointerType !== "mouse") return;
          drag.current = { x: e.clientX, left: rowRef.current?.scrollLeft ?? 0, moved: false };
        }}
        onPointerMove={(e) => {
          if (e.pointerType !== "mouse" || !(e.buttons & 1) || !rowRef.current) return;
          const dx = e.clientX - drag.current.x;
          if (Math.abs(dx) > 4) drag.current.moved = true;
          rowRef.current.scrollLeft = drag.current.left - dx;
        }}
        onClickCapture={(e) => {
          // 拖曳結束時的 click 不算選取
          if (drag.current.moved) {
            e.preventDefault();
            e.stopPropagation();
            drag.current.moved = false;
          }
        }}
        onDragStart={(e) => e.preventDefault()}
      >
        {items.map((r, i) => (
          <button
            key={r.id}
            onClick={() => onPick(r)}
            aria-pressed={r.id === currentId}
            aria-label={`載入第 ${i + 1} 筆${title}`}
            className={`group relative w-24 shrink-0 snap-start overflow-hidden border bg-stone-warm sm:w-28 ${r.id === currentId ? "border-charcoal" : "border-hairline hover:border-ash"}`}
          >
            <img src={r.output_image_url!} alt="" draggable={false} className="aspect-[3/4] w-full object-cover transition-transform duration-500 group-hover:scale-[1.03]" />
          </button>
        ))}
      </div>
    </section>
  );
}
