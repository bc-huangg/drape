import { useEffect, type ReactNode } from "react";
import { X } from "lucide-react";

interface Props {
  title?: string;
  onClose: () => void;
  children: ReactNode;
  /** full：全螢幕；dialog：小型確認視窗 */
  size?: "full" | "dialog" | "large";
  dark?: boolean;
}

export default function Modal({ title, onClose, children, size = "large", dark = false }: Props) {
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", onKey);
    const prev = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    return () => {
      window.removeEventListener("keydown", onKey);
      document.body.style.overflow = prev;
    };
  }, [onClose]);

  const box =
    size === "full"
      ? "w-full h-full"
      : size === "dialog"
        ? "w-full max-w-md"
        : "w-full max-w-6xl max-h-[92vh]";

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-charcoal/80 p-0 sm:p-4"
      onMouseDown={(e) => e.target === e.currentTarget && onClose()}
      role="dialog"
      aria-modal="true"
      aria-label={title}
    >
      <div className={`${box} flex flex-col overflow-hidden ${dark ? "bg-charcoal text-ivory" : "bg-ivory border border-hairline"}`}>
        <div className={`flex items-center justify-between h-12 px-4 shrink-0 border-b ${dark ? "border-white/15" : "border-hairline"}`}>
          <span className="text-sm tracking-wide truncate">{title}</span>
          <button onClick={onClose} className="p-2 -mr-2 opacity-70 hover:opacity-100" aria-label="關閉">
            <X size={18} strokeWidth={1.5} />
          </button>
        </div>
        <div className="flex-1 overflow-auto min-h-0">{children}</div>
      </div>
    </div>
  );
}
