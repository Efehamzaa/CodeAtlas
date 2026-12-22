"use client";

import { AnimatePresence, motion } from "framer-motion";
import { ChevronDown, ExternalLink, Lightbulb, Wrench } from "lucide-react";
import { useEffect, useRef } from "react";
import { SeverityBadge } from "@/components/ui/primitives";
import { CONFIDENCE_LABEL, githubFileUrl } from "@/lib/meta";
import type { Finding, Report } from "@/lib/types";
import { FileLink } from "./FileLink";

export function FindingCard({
  finding: f,
  report,
  open,
  onToggle,
}: {
  finding: Finding;
  report: Report;
  open: boolean;
  onToggle: () => void;
}) {
  const ref = useRef<HTMLLIElement>(null);
  const gh = githubFileUrl(report.repository.url, f.file_path, f.line, report.repository.commit);

  useEffect(() => {
    if (open) ref.current?.scrollIntoView({ block: "nearest", behavior: "smooth" });
  }, [open]);

  return (
    <li ref={ref} id={`finding-${f.id}`} className={`rounded-xl border transition-colors ${open ? "border-line-strong bg-surface" : "border-line bg-surface/50 hover:bg-surface"}`}>
      <button
        type="button"
        onClick={onToggle}
        aria-expanded={open}
        className="flex w-full items-start gap-3 px-4 py-3.5 text-left"
      >
        <SeverityBadge severity={f.severity} className="mt-0.5 w-[4.75rem] shrink-0 justify-start" />
        <span className="min-w-0 flex-1">
          <span className="block font-medium leading-snug">{f.title}</span>
          <span className="mt-1 flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-ink-faint">
            <span className="truncate font-mono">
              {f.file_path}
              {f.line ? `:${f.line}` : ""}
            </span>
            {f.in_test && <span className="rounded bg-line px-1.5 py-px text-ink-muted">{f.package ? "geliştirme bağımlılığı" : "test dosyası"}</span>}
            {f.confidence !== "high" && <span>{CONFIDENCE_LABEL[f.confidence]} tespit</span>}
          </span>
        </span>
        {f.score_impact > 0 && (
          <span className="shrink-0 text-right text-xs tabular-nums text-ink-muted" title="Bu bulgunun risk skoruna katkısı">
            +{f.score_impact.toLocaleString("tr-TR")}
            <span className="block text-2xs text-ink-faint">puan</span>
          </span>
        )}
        <ChevronDown size={18} className={`mt-0.5 shrink-0 text-ink-faint transition-transform ${open ? "rotate-180" : ""}`} aria-hidden />
      </button>

      <AnimatePresence initial={false}>
        {open && (
          <motion.div
            initial={{ height: 0, opacity: 0 }}
            animate={{ height: "auto", opacity: 1 }}
            exit={{ height: 0, opacity: 0 }}
            transition={{ duration: 0.22, ease: [0.22, 1, 0.36, 1] }}
            className="overflow-hidden"
          >
            <div className="space-y-5 border-t border-line px-4 pb-5 pt-4 md:pl-[6.5rem]">
              <p className="max-w-[72ch] text-sm leading-relaxed">{f.description}</p>

              {f.snippet && (
                <div className="code-block overflow-x-auto">
                  <div className="flex items-center justify-between border-b border-line px-3 py-1.5 text-xs text-ink-faint">
                    <FileLink path={f.file_path} line={f.line} />
                    {gh && (
                      <a href={gh} target="_blank" rel="noreferrer" className="inline-flex items-center gap-1 hover:text-ink">
                        GitHub&apos;da aç <ExternalLink size={12} />
                      </a>
                    )}
                  </div>
                  <pre className="flex px-3 py-2.5">
                    {f.line && <span className="mr-4 select-none text-ink-faint">{f.line}</span>}
                    <code className="whitespace-pre text-ink">{f.snippet}</code>
                  </pre>
                </div>
              )}
              {!f.snippet && !f.package && (
                <p className="text-sm">
                  Dosya: <FileLink path={f.file_path} />
                </p>
              )}

              <div className="rounded-lg border-l-2 border-sev-medium bg-deep/60 px-4 py-3">
                <p className="flex items-center gap-2 text-sm font-semibold">
                  <Lightbulb size={15} className="text-sev-medium" /> Basitçe anlatmak gerekirse
                </p>
                <p className="mt-1.5 max-w-[72ch] text-sm leading-relaxed text-ink-muted">{f.beginner_explanation}</p>
              </div>

              <div className="rounded-lg border-l-2 border-shoal bg-deep/60 px-4 py-3">
                <p className="flex items-center gap-2 text-sm font-semibold">
                  <Wrench size={15} className="text-shoal" /> Nasıl düzeltilir?
                </p>
                <p className="mt-1.5 max-w-[72ch] text-sm leading-relaxed text-ink-muted">{f.recommendation}</p>
              </div>

              {f.package && f.package.advisories.length > 0 && (
                <div>
                  <p className="mb-2 text-sm font-semibold">Kayıtlı zafiyetler</p>
                  <ul className="divide-y divide-line rounded-lg border border-line">
                    {f.package.advisories.map((a) => (
                      <li key={a.id} className="flex flex-wrap items-start gap-3 px-3 py-2.5 text-sm">
                        <SeverityBadge severity={a.severity} />
                        <a href={`https://osv.dev/vulnerability/${a.id}`} target="_blank" rel="noreferrer" className="font-mono text-xs text-ink hover:text-shoal">
                          {a.cve || a.id}
                        </a>
                        <span className="min-w-0 flex-1 text-ink-muted">{a.summary || "Açıklama yok."}</span>
                        {a.fixed && <span className="text-xs text-ink-faint">{a.fixed} sürümünde düzeltildi</span>}
                      </li>
                    ))}
                  </ul>
                </div>
              )}

              {(f.cwe || f.references.length > 0) && (
                <div className="flex flex-wrap gap-x-4 gap-y-1 text-xs text-ink-faint">
                  {f.cwe && (
                    <a
                      href={`https://cwe.mitre.org/data/definitions/${f.cwe.replace("CWE-", "")}.html`}
                      target="_blank"
                      rel="noreferrer"
                      className="hover:text-ink"
                      title="Common Weakness Enumeration: zafiyet türünün standart kimliği"
                    >
                      {f.cwe}
                    </a>
                  )}
                  {f.references.map((r) => (
                    <a key={r} href={r} target="_blank" rel="noreferrer" className="max-w-xs truncate hover:text-ink">
                      {r.replace(/^https?:\/\//, "")}
                    </a>
                  ))}
                </div>
              )}
            </div>
          </motion.div>
        )}
      </AnimatePresence>
    </li>
  );
}
