"use client";

import { Search } from "lucide-react";
import { useMemo, useState } from "react";
import { EmptyState, SeverityBadge } from "@/components/ui/primitives";
import type { Report } from "@/lib/types";
import { useReportStore } from "@/store/useReportStore";

export function DependenciesTab({ report }: { report: Report }) {
  const focusFinding = useReportStore((s) => s.focusFinding);
  const [onlyVuln, setOnlyVuln] = useState(false);
  const [showDev, setShowDev] = useState(true);
  const [query, setQuery] = useState("");
  const deps = report.dependencies;
  const vulnCount = deps.filter((d) => d.vulnerabilities > 0).length;
  const check = report.security.scan.dependency_check;

  const rows = useMemo(() => {
    const q = query.trim().toLowerCase();
    return deps
      .filter((d) => (!onlyVuln || d.vulnerabilities > 0) && (showDev || !d.is_dev) && (!q || d.name.toLowerCase().includes(q)))
      .sort((a, b) => b.vulnerabilities - a.vulnerabilities || a.name.localeCompare(b.name));
  }, [deps, onlyVuln, showDev, query]);

  const findingFor = (name: string, eco: string) =>
    report.security.findings.find((f) => f.package && f.package.name.toLowerCase() === name.toLowerCase() && f.package.ecosystem === eco);

  return (
    <div className="space-y-8">
      <section>
        <h1 className="text-3xl font-bold tracking-tight">Bağımlılıklar</h1>
        <p className="mt-2 max-w-[70ch] leading-relaxed text-ink-muted">
          Projenin kullandığı hazır kütüphaneler. Her biri OSV.dev açık zafiyet veritabanında kontrol edildi.{" "}
          {check === "failed" && <span className="text-sev-medium">Bu analizde OSV.dev&apos;e ulaşılamadı; zafiyet bilgisi eksik olabilir.</span>}
        </p>
        <dl className="mt-5 flex flex-wrap gap-x-8 gap-y-2">
          <div>
            <dd className="font-display text-2xl font-semibold tabular-nums">{deps.length}</dd>
            <dt className="text-sm text-ink-muted">bağımlılık</dt>
          </div>
          <div>
            <dd className="font-display text-2xl font-semibold tabular-nums" style={{ color: vulnCount ? "var(--color-sev-high)" : undefined }}>
              {vulnCount}
            </dd>
            <dt className="text-sm text-ink-muted">zafiyetli paket</dt>
          </div>
          <div>
            <dd className="font-display text-2xl font-semibold tabular-nums">{deps.filter((d) => d.is_dev).length}</dd>
            <dt className="text-sm text-ink-muted">yalnızca geliştirmede</dt>
          </div>
        </dl>
      </section>

      <div className="flex flex-wrap items-center gap-4">
        <label className="flex items-center gap-2 text-sm text-ink-muted">
          <input type="checkbox" checked={onlyVuln} onChange={(e) => setOnlyVuln(e.target.checked)} className="accent-[var(--color-shoal)]" />
          Yalnızca zafiyetli olanlar
        </label>
        <label className="flex items-center gap-2 text-sm text-ink-muted">
          <input type="checkbox" checked={showDev} onChange={(e) => setShowDev(e.target.checked)} className="accent-[var(--color-shoal)]" />
          Geliştirme bağımlılıklarını göster
        </label>
        <div className="relative ml-auto">
          <Search size={15} className="pointer-events-none absolute left-2.5 top-1/2 -translate-y-1/2 text-ink-faint" />
          <input
            type="search"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Paket ara"
            aria-label="Paket ara"
            className="w-52 rounded-lg border border-line bg-deep py-1.5 pl-8 pr-3 text-sm outline-none placeholder:text-ink-faint focus:border-shoal"
          />
        </div>
      </div>

      {rows.length ? (
        <div className="overflow-x-auto rounded-xl border border-line">
          <table className="w-full min-w-[720px] text-sm">
            <thead className="bg-surface text-left text-xs text-ink-faint">
              <tr>
                <th className="px-4 py-2.5 font-medium">Paket</th>
                <th className="px-4 py-2.5 font-medium">Sürüm</th>
                <th className="px-4 py-2.5 font-medium">Ekosistem</th>
                <th className="px-4 py-2.5 font-medium">Tanımlandığı dosya</th>
                <th className="px-4 py-2.5 font-medium">Durum</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-line">
              {rows.map((d) => {
                const f = d.vulnerabilities ? findingFor(d.name, d.ecosystem) : undefined;
                return (
                  <tr key={`${d.ecosystem}-${d.name}`} className="hover:bg-surface/50">
                    <td className="px-4 py-2.5">
                      <span className="font-mono">{d.name}</span>
                      {d.auxiliary ? (
                        <span className="ml-2 rounded bg-line px-1.5 py-px text-2xs text-ink-muted" title="Örnek, doküman veya test klasöründeki bir dosyada tanımlı">örnek/test</span>
                      ) : d.is_dev ? (
                        <span className="ml-2 rounded bg-line px-1.5 py-px text-2xs text-ink-muted">geliştirme</span>
                      ) : null}
                    </td>
                    <td className="px-4 py-2.5 font-mono text-xs text-ink-muted" title={d.exact ? "Kesin sürüm" : `Tanım: ${d.spec ?? "belirtilmemiş"}`}>
                      {d.version ?? d.spec ?? "belirtilmemiş"}
                      {!d.exact && d.version && <span className="ml-1 text-ink-faint">(tahmini)</span>}
                    </td>
                    <td className="px-4 py-2.5 text-ink-muted">{d.ecosystem === "PyPI" ? "Python (PyPI)" : "JavaScript (npm)"}</td>
                    <td className="max-w-[16rem] truncate px-4 py-2.5 font-mono text-xs text-ink-faint">{d.source_file}</td>
                    <td className="px-4 py-2.5">
                      {d.vulnerabilities > 0 && d.max_severity ? (
                        <button onClick={() => f && focusFinding(f.id)} className="inline-flex items-center gap-2 hover:underline" title="Güvenlik bulgusunu aç">
                          <SeverityBadge severity={d.max_severity} />
                          <span className="text-xs text-ink-muted">{d.vulnerabilities} zafiyet</span>
                        </button>
                      ) : d.version ? (
                        <span className="text-xs text-shoal">Bilinen zafiyet yok</span>
                      ) : (
                        <span className="text-xs text-ink-faint" title="Sürüm belirtilmediği için kontrol edilemedi">Sürüm yok, kontrol edilemedi</span>
                      )}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      ) : deps.length ? (
        <EmptyState title="Bu filtrelere uyan paket yok" />
      ) : (
        <EmptyState title="Bağımlılık dosyası bulunamadı">requirements.txt, pyproject.toml, Pipfile ve package.json dosyaları okunur.</EmptyState>
      )}
    </div>
  );
}
