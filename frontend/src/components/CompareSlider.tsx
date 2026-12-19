import { useRef, useState } from "react";
import { ChevronsLeftRight } from "lucide-react";

interface Props {
  before: string;
  after: string;
  beforeLabel?: string;
  afterLabel?: string;
}

export default function CompareSlider({ before, after, beforeLabel = "原圖", afterLabel = "試穿" }: Props) {
  const ref = useRef<HTMLDivElement>(null);
  const [pos, setPos] = useState(50);
  const dragging = useRef(false);

  const update = (clientX: number) => {
    const box = ref.current?.getBoundingClientRect();
    if (!box) return;
    setPos(Math.min(100, Math.max(0, ((clientX - box.left) / box.width) * 100)));
  };

  return (
    <div
      ref={ref}
      className="relative aspect-[3/4] w-full select-none overflow-hidden bg-stone-warm touch-none cursor-ew-resize"
      onPointerDown={(e) => {
        dragging.current = true;
        e.currentTarget.setPointerCapture(e.pointerId);
        update(e.clientX);
      }}
      onPointerMove={(e) => dragging.current && update(e.clientX)}
      onPointerUp={() => (dragging.current = false)}
      onPointerCancel={() => (dragging.current = false)}
    >
      <img src={before} alt="原始照片" className="absolute inset-0 h-full w-full object-contain pointer-events-none" draggable={false} />
      <img
        src={after}
        alt="試穿結果"
        className="absolute inset-0 h-full w-full object-contain pointer-events-none bg-stone-warm"
        style={{ clipPath: `inset(0 0 0 ${pos}%)` }}
        draggable={false}
      />
      <span className="absolute left-3 top-3 bg-ivory/90 px-2 py-1 text-[10px] tracking-[0.18em]">{beforeLabel}</span>
      <span className="absolute right-3 top-3 bg-charcoal/85 px-2 py-1 text-[10px] tracking-[0.18em] text-ivory">{afterLabel}</span>
      <div className="absolute inset-y-0 w-px bg-white shadow-[0_0_0_0.5px_rgba(0,0,0,0.15)]" style={{ left: `${pos}%` }} />
      <div
        role="slider"
        tabIndex={0}
        aria-label="前後對比位置"
        aria-valuemin={0}
        aria-valuemax={100}
        aria-valuenow={Math.round(pos)}
        onKeyDown={(e) => {
          if (e.key === "ArrowLeft") setPos((p) => Math.max(0, p - 2));
          if (e.key === "ArrowRight") setPos((p) => Math.min(100, p + 2));
        }}
        className="absolute top-1/2 flex h-10 w-10 -translate-x-1/2 -translate-y-1/2 items-center justify-center rounded-full bg-terracotta text-ivory focus:outline-none focus-visible:ring-2 focus-visible:ring-white"
        style={{ left: `${pos}%` }}
      >
        <ChevronsLeftRight size={18} strokeWidth={1.5} />
      </div>
    </div>
  );
}
