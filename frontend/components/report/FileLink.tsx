"use client";

import { basename, dirname } from "@/lib/meta";
import { useReportStore } from "@/store/useReportStore";

/** Dosya yolunu gösterir; tıklanınca dosya ayrıntı panelini açar. */
export function FileLink({ path, line, full = true, className = "" }: { path: string; line?: number | null; full?: boolean; className?: string }) {
  const openFile = useReportStore((s) => s.openFile);
  const dir = dirname(path);
  return (
    <button
      type="button"
      onClick={() => openFile(path)}
      className={`max-w-full truncate text-left font-mono text-[0.8125rem] text-ink underline decoration-line-strong decoration-1 underline-offset-4 transition-colors hover:decoration-shoal ${className}`}
      title={`${path} dosyasının ayrıntılarını aç`}
    >
      {full && dir && <span className="text-ink-faint">{dir}/</span>}
      {basename(path)}
      {line ? <span className="text-ink-faint">:{line}</span> : null}
    </button>
  );
}
