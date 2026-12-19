import { Download } from "lucide-react";
import Modal from "./Modal";

interface Props {
  src: string;
  title: string;
  info?: string[];
  downloadName?: string;
  onClose: () => void;
}

export default function LightboxModal({ src, title, info = [], downloadName, onClose }: Props) {
  return (
    <Modal title={title} onClose={onClose} size="full" dark>
      <div className="flex h-full flex-col">
        <div className="flex-1 min-h-0 flex items-center justify-center p-4">
          <img src={src} alt={title} className="max-h-full max-w-full object-contain" />
        </div>
        <div className="flex flex-wrap items-center justify-between gap-3 border-t border-white/15 px-4 py-3 text-xs text-ivory/70">
          <div className="flex flex-wrap gap-x-4 gap-y-1">
            {info.map((t) => (
              <span key={t}>{t}</span>
            ))}
          </div>
          <a
            href={src}
            download={downloadName ?? true}
            className="inline-flex items-center gap-1.5 border border-white/30 px-3 h-9 text-[13px] text-ivory hover:border-ivory"
          >
            <Download size={15} strokeWidth={1.5} /> 下載圖片
          </a>
        </div>
      </div>
    </Modal>
  );
}
