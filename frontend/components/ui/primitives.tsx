"use client";

import { Check, Copy } from "lucide-react";
import { useState } from "react";
import { LAYER, SEVERITY } from "@/lib/meta";
import type { LayerId, Severity } from "@/lib/types";

export function SeverityBadge({ severity, className = "" }: { severity: Severity; className?: string }) {
  const s = SEVERITY[severity];
  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-md px-2 py-0.5 text-xs font-semibold ${className}`}
      style={{ color: s.color, background: `color-mix(in srgb, ${s.color} 13%, transparent)` }}
    >
      <span className="h-1.5 w-1.5 rounded-full" style={{ background: s.color }} aria-hidden />
      {s.label}
    </span>
  );
}

export function LayerTag({ layer }: { layer: LayerId }) {
  const l = LAYER[layer];
  return (
    <span className="inline-flex items-center gap-1.5 text-xs text-ink-muted">
      <span className="h-2 w-2 rounded-[3px]" style={{ background: l.color }} aria-hidden />
      {l.label}
    </span>
  );
}

export function CopyButton({ text, label = "Kopyala" }: { text: string; label?: string }) {
  const [done, setDone] = useState(false);
  return (
    <button
      type="button"
      onClick={async () => {
        try {
          await navigator.clipboard.writeText(text);
          setDone(true);
          setTimeout(() => setDone(false), 1600);
        } catch {
          /* pano izni yoksa sessizce geç */
        }
      }}
      className="inline-flex items-center gap-1 rounded-md px-2 py-1 text-xs text-ink-muted transition-colors hover:bg-line hover:text-ink"
      aria-label={done ? "Kopyalandı" : label}
    >
      {done ? <Check size={14} className="text-shoal" /> : <Copy size={14} />}
      {done ? "Kopyalandı" : label}
    </button>
  );
}

export function SectionTitle({ title, description, action }: { title: string; description?: string; action?: React.ReactNode }) {
  return (
    <div className="mb-4 flex flex-wrap items-end justify-between gap-3">
      <div className="max-w-2xl">
        <h2 className="text-xl font-semibold tracking-tight">{title}</h2>
        {description && <p className="mt-1 text-sm leading-relaxed text-ink-muted">{description}</p>}
      </div>
      {action}
    </div>
  );
}

export function EmptyState({ title, children }: { title: string; children?: React.ReactNode }) {
  return (
    <div className="rounded-xl border border-dashed border-line px-6 py-10 text-center">
      <p className="font-medium">{title}</p>
      {children && <div className="mx-auto mt-1 max-w-md text-sm text-ink-muted">{children}</div>}
    </div>
  );
}
