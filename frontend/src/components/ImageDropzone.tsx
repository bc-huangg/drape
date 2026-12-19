import { useRef, useState } from "react";
import { ImagePlus, X } from "lucide-react";
import { imageFromClipboard, useObjectUrl } from "../lib/ui";

interface Props {
  label: string;
  hint?: string;
  file: File | null;
  onChange: (file: File | null) => void;
  className?: string;
}

export default function ImageDropzone({ label, hint, file, onChange, className = "aspect-[3/4]" }: Props) {
  const inputRef = useRef<HTMLInputElement>(null);
  const [dragging, setDragging] = useState(false);
  const preview = useObjectUrl(file);

  const accept = (f: File | undefined | null) => {
    if (f && f.type.startsWith("image/")) onChange(f);
  };

  return (
    <div
      tabIndex={0}
      role="button"
      aria-label={`${label}：點擊選擇檔案、拖曳圖片，或聚焦後按 Ctrl+V 貼上`}
      onClick={() => inputRef.current?.click()}
      onKeyDown={(e) => {
        if (e.key === "Enter" || e.key === " ") {
          e.preventDefault();
          inputRef.current?.click();
        }
      }}
      onPaste={(e) => {
        const f = imageFromClipboard(e.clipboardData);
        if (f) {
          e.preventDefault();
          onChange(f);
        }
      }}
      onDragOver={(e) => {
        e.preventDefault();
        setDragging(true);
      }}
      onDragLeave={() => setDragging(false)}
      onDrop={(e) => {
        e.preventDefault();
        setDragging(false);
        accept(e.dataTransfer.files[0]);
      }}
      className={`group relative w-full ${className} cursor-pointer overflow-hidden rounded-[2px] border transition-colors focus:outline-none focus-visible:border-charcoal focus:border-charcoal ${
        dragging ? "border-terracotta bg-stone-warm" : file ? "border-hairline bg-stone-warm" : "border-dashed border-hairline bg-stone-warm/60 hover:border-ash"
      }`}
    >
      <input
        ref={inputRef}
        type="file"
        accept="image/*"
        className="hidden"
        onChange={(e) => {
          accept(e.target.files?.[0]);
          e.target.value = "";
        }}
      />
      {preview ? (
        <>
          <img src={preview} alt={label} className="absolute inset-0 h-full w-full object-contain" />
          <div className="absolute left-0 top-0 bg-ivory/90 px-2 py-1 text-[11px] tracking-wide">{label}</div>
          <button
            type="button"
            onClick={(e) => {
              e.stopPropagation();
              onChange(null);
            }}
            className="absolute right-1.5 top-1.5 flex h-8 w-8 items-center justify-center bg-ivory/90 hover:bg-ivory"
            aria-label={`清除${label}`}
          >
            <X size={14} strokeWidth={1.5} />
          </button>
        </>
      ) : (
        <div className="absolute inset-0 flex flex-col items-center justify-center gap-2 p-4 text-center">
          <ImagePlus size={24} strokeWidth={1.25} className="text-ash" />
          <div className="mt-1 text-sm">{label}</div>
          {hint && <div className="text-xs text-ash leading-relaxed">{hint}</div>}
        </div>
      )}
    </div>
  );
}
