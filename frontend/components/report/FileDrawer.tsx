"use client";

import { AnimatePresence, motion } from "framer-motion";
import { ArrowDownLeft, ArrowUpRight, Box, Braces, ExternalLink, FunctionSquare, Puzzle, Type, X } from "lucide-react";
import { useEffect, useRef } from "react";
import { LayerTag, SeverityBadge } from "@/components/ui/primitives";
import { basename, dirname, fmt, githubFileUrl } from "@/lib/meta";
import type { Report, Symbol } from "@/lib/types";
import { useReportStore } from "@/store/useReportStore";
import { FileLink } from "./FileLink";

const KIND: Record<Symbol["kind"], { label: string; icon: typeof Box }> = {
  class: { label: "sınıf", icon: Box },
  function: { label: "fonksiyon", icon: FunctionSquare },
  method: { label: "metot", icon: Braces },
  component: { label: "bileşen", icon: Puzzle },
  type: { label: "tip", icon: Type },
  constant: { label: "sabit", icon: Braces },
};

export function FileDrawer({ report }: { report: Report }) {
  const { selectedFile: path, openFile, focusFinding } = useReportStore();
  const closeRef = useRef<HTMLButtonElement>(null);

  useEffect(() => {
    if (!path) return;
    closeRef.current?.focus();
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && openFile(null);
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [path, openFile]);

  const info = path ? report.architecture.files[path] : undefined;
  const findings = path ? report.security.findings.filter((f) => f.file_path === path) : [];
  const gh = path ? githubFileUrl(report.repository.url, path, null, report.repository.commit) : null;
  const externals = (info?.imports_external ?? info?.imports.filter((i) => !i.startsWith(".") && !i.startsWith("@/")) ?? []).slice(0, 18);
  const symbols = info?.symbols.filter((s) => s.kind !== "method") ?? [];

  return (
    <AnimatePresence>
      {path && (
        <>
          <motion.div
            className="fixed inset-0 z-40 bg-deep/60"
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            onClick={() => openFile(null)}
            aria-hidden
          />
          <motion.aside
            role="dialog"
            aria-modal="true"
            aria-label={`${basename(path)} dosyasının ayrıntıları`}
            className="scroll-thin fixed inset-y-0 right-0 z-50 w-full max-w-xl overflow-y-auto border-l border-line bg-chart shadow-2xl"
            initial={{ x: "100%" }}
            animate={{ x: 0 }}
            exit={{ x: "100%" }}
            transition={{ type: "spring", stiffness: 380, damping: 38 }}
          >
            <div className="sticky top-0 z-10 flex items-start gap-3 border-b border-line bg-chart/95 px-6 py-4 backdrop-blur">
              <div className="min-w-0 flex-1">
                <p className="truncate font-mono text-xs text-ink-faint">{dirname(path) || "proje kökü"}</p>
                <h2 className="truncate font-mono text-lg font-medium">{basename(path)}</h2>
              </div>
              {gh && (
                <a href={gh} target="_blank" rel="noreferrer" className="inline-flex items-center gap-1 rounded-lg px-2 py-1.5 text-sm text-ink-muted hover:bg-surface hover:text-ink">
                  GitHub <ExternalLink size={13} />
                </a>
              )}
              <button ref={closeRef} onClick={() => openFile(null)} className="rounded-lg p-1.5 text-ink-muted hover:bg-surface hover:text-ink" aria-label="Paneli kapat">
                <X size={18} />
              </button>
            </div>

            <div className="space-y-8 px-6 py-6">
              {info ? (
                <>
                  <div className="flex flex-wrap items-center gap-x-5 gap-y-2 text-sm text-ink-muted">
                    <LayerTag layer={info.layer} />
                    <span>{info.language}</span>
                    <span className="tabular-nums">{fmt(info.lines)} satır</span>
                  </div>

                  <div>
                    <h3 className="text-sm font-semibold">Bu dosya ne yapıyor?</h3>
                    <p className="mt-1.5 text-sm leading-relaxed text-ink-muted">
                      {info.docstring ?? describe(info.layer, symbols, info.routes.length, info.imported_by.length)}
                    </p>
                    {info.entry_signals.length > 0 && (
                      <p className="mt-2 text-sm text-layer-entry">Giriş noktası: {info.entry_signals.join(", ")}.</p>
                    )}
                    {info.parse_error && <p className="mt-2 text-sm text-sev-medium">Bu dosyada sözdizimi hatası var; yapısı çıkarılamadı.</p>}
                  </div>

                  {info.routes.length > 0 && (
                    <div>
                      <h3 className="text-sm font-semibold">Tanımladığı adresler</h3>
                      <ul className="mt-2 space-y-1 font-mono text-[0.8125rem]">
                        {info.routes.map((r, i) => (
                          <li key={i}>
                            <span className="mr-2 text-xs font-semibold text-layer-api">{r.method === "PAGE" ? "SAYFA" : r.method}</span>
                            {r.path}
                            <span className="ml-2 text-xs text-ink-faint">{r.handler}()</span>
                          </li>
                        ))}
                      </ul>
                    </div>
                  )}

                  {symbols.length > 0 && (
                    <div>
                      <h3 className="text-sm font-semibold">İçindekiler ({symbols.length})</h3>
                      <ul className="mt-2 divide-y divide-line rounded-lg border border-line">
                        {symbols.slice(0, 40).map((s) => {
                          const K = KIND[s.kind] ?? KIND.function;
                          return (
                            <li key={`${s.name}-${s.line}`} className="flex items-start gap-2.5 px-3 py-2">
                              <K.icon size={14} className="mt-0.5 shrink-0 text-ink-faint" aria-hidden />
                              <span className="min-w-0 flex-1">
                                <span className="font-mono text-[0.8125rem]">{s.name}</span>
                                <span className="ml-2 text-xs text-ink-faint">{K.label}</span>
                                {s.detail && <span className="block truncate text-xs text-ink-muted">{s.detail}</span>}
                              </span>
                              <span className="font-mono text-2xs text-ink-faint">:{s.line}</span>
                            </li>
                          );
                        })}
                      </ul>
                    </div>
                  )}

                  <div className="grid gap-6 sm:grid-cols-2">
                    <Relations title="Kullandığı dosyalar" icon={<ArrowUpRight size={14} />} items={info.imports_local} empty="Projedeki başka bir dosyayı import etmiyor." />
                    <Relations title="Onu kullanan dosyalar" icon={<ArrowDownLeft size={14} />} items={info.imported_by} empty="Hiçbir dosya bunu import etmiyor." />
                  </div>

                  {externals.length > 0 && (
                    <div>
                      <h3 className="text-sm font-semibold">Dış kütüphaneler</h3>
                      <div className="mt-2 flex flex-wrap gap-1.5">
                        {externals.map((e) => (
                          <span key={e} className="rounded-md bg-surface px-2 py-0.5 font-mono text-xs text-ink-muted">
                            {e}
                          </span>
                        ))}
                      </div>
                    </div>
                  )}
                </>
              ) : (
                <p className="text-sm text-ink-muted">Bu bir kod dosyası değil veya yapısı çözümlenemeyen bir dilde; içeriğini GitHub üzerinden görüntüleyebilirsiniz.</p>
              )}

              <div>
                <h3 className="text-sm font-semibold">Güvenlik bulguları ({findings.length})</h3>
                {findings.length ? (
                  <ul className="mt-2 space-y-1.5">
                    {findings.map((f) => (
                      <li key={f.id}>
                        <button
                          onClick={() => {
                            openFile(null);
                            focusFinding(f.id);
                          }}
                          className="flex w-full items-center gap-3 rounded-lg border border-line px-3 py-2 text-left hover:border-line-strong hover:bg-surface"
                        >
                          <SeverityBadge severity={f.severity} />
                          <span className="min-w-0 flex-1 truncate text-sm">{f.title}</span>
                          {f.line && <span className="font-mono text-xs text-ink-faint">:{f.line}</span>}
                        </button>
                      </li>
                    ))}
                  </ul>
                ) : (
                  <p className="mt-1.5 text-sm text-ink-muted">Bu dosyada bulgu yok.</p>
                )}
              </div>
            </div>
          </motion.aside>
        </>
      )}
    </AnimatePresence>
  );
}

function Relations({ title, icon, items, empty }: { title: string; icon: React.ReactNode; items: string[]; empty: string }) {
  return (
    <div className="min-w-0">
      <h3 className="flex items-center gap-1.5 text-sm font-semibold">
        <span className="text-ink-faint">{icon}</span>
        {title} ({items.length})
      </h3>
      {items.length ? (
        <ul className="mt-2 space-y-1">
          {items.slice(0, 25).map((p) => (
            <li key={p} className="truncate">
              <FileLink path={p} />
            </li>
          ))}
        </ul>
      ) : (
        <p className="mt-1.5 text-sm text-ink-muted">{empty}</p>
      )}
    </div>
  );
}

function describe(layer: string, symbols: Symbol[], routes: number, usedBy: number): string {
  const parts: string[] = [];
  const classes = symbols.filter((s) => s.kind === "class").length;
  const funcs = symbols.filter((s) => s.kind === "function").length;
  const comps = symbols.filter((s) => s.kind === "component").length;
  const counts = [classes && `${classes} sınıf`, funcs && `${funcs} fonksiyon`, comps && `${comps} arayüz bileşeni`].filter(Boolean);
  const layerText: Record<string, string> = {
    entry: "Uygulamanın başlangıç noktalarından biri.",
    ui: "Kullanıcının gördüğü arayüzün bir parçası.",
    api: "Dışarıdan gelen istekleri karşılayan bir dosya.",
    service: "Uygulamanın iş mantığını içeren bir dosya.",
    data: "Veri modellerini veya veritabanı erişimini tanımlıyor.",
    config: "Ayarları ve yapılandırmayı içeriyor.",
    util: "Başka dosyaların kullandığı yardımcı kod.",
    test: "Kodun doğru çalıştığını kontrol eden bir test dosyası.",
    other: "Belirli bir katmana atanamadı.",
  };
  parts.push(layerText[layer] ?? "");
  if (counts.length) parts.push(`İçinde ${counts.join(", ")} tanımlı.`);
  if (routes) parts.push(`${routes} adres (endpoint/sayfa) tanımlıyor.`);
  if (usedBy) parts.push(`Projede ${usedBy} dosya tarafından kullanılıyor.`);
  return parts.join(" ");
}
