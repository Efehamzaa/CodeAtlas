"use client";

import { ChevronRight, Search, Sparkles } from "lucide-react";
import { useMemo, useState } from "react";
import { EmptyState, SectionTitle, SeverityBadge } from "@/components/ui/primitives";
import { SEVERITY, SEVERITY_LIST, riskColor } from "@/lib/meta";
import type { FindingCategory, Report, Severity } from "@/lib/types";
import { useReportStore } from "@/store/useReportStore";
import { FindingCard } from "./FindingCard";
import { RiskDial } from "./RiskDial";

const DEP_STATUS: Record<string, string> = {
  ok: "Bağımlılıklar OSV.dev zafiyet veritabanında kontrol edildi.",
  partial: "Çok sayıda kayıt bulunduğu için zafiyet ayrıntılarının bir kısmı getirildi.",
  failed: "OSV.dev'e ulaşılamadığı için bağımlılık zafiyetleri kontrol edilemedi; skor bu kısmı içermiyor.",
  skipped: "Bağımlılık zafiyet kontrolü kapalı.",
};

export function SecurityTab({ report }: { report: Report }) {
  const { risk, findings, scan } = report.security;
  const { findingFocus, focusFinding } = useReportStore();
  const [sev, setSev] = useState<Severity | "all">("all");
  const [cat, setCat] = useState<FindingCategory | "all">("all");
  const [hideTests, setHideTests] = useState(false);
  const [query, setQuery] = useState("");
  const [openId, setOpenId] = useState<string | null>(findingFocus);

  const active = findingFocus ?? openId;
  const maxPoints = Math.max(...risk.breakdown.map((b) => b.points), 1);

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    return findings.filter(
      (f) =>
        (sev === "all" || f.severity === sev) &&
        (cat === "all" || f.category === cat) &&
        (!hideTests || !f.in_test) &&
        (!q || f.title.toLowerCase().includes(q) || f.file_path.toLowerCase().includes(q) || f.rule_id.toLowerCase().includes(q)),
    );
  }, [findings, sev, cat, hideTests, query]);

  const toggle = (id: string) => {
    focusFinding(null);
    setOpenId(active === id ? null : id);
  };

  const jumpTo = (id: string) => {
    setSev("all");
    setCat("all");
    setHideTests(false);
    setQuery("");
    focusFinding(null);
    setOpenId(id);
  };

  return (
    <div className="space-y-12">
      <section className="grid gap-8 xl:grid-cols-[auto_1fr]">
        <div className="flex flex-col items-center gap-4 sm:flex-row xl:flex-col xl:items-start">
          <RiskDial score={risk.score} label={risk.label} seed={report.repository.full_name} size={200} />
        </div>
        <div className="min-w-0">
          <h1 className="text-3xl font-bold tracking-tight">Güvenlik raporu</h1>
          <p className="mt-3 max-w-[70ch] leading-relaxed text-ink-muted">{risk.summary}</p>
          {risk.floor_reason && <p className="mt-2 text-sm text-ink-faint">{risk.floor_reason}</p>}

          <h2 className="mb-3 mt-8 text-sm font-semibold">Skor nereden geliyor?</h2>
          <ul className="space-y-3">
            {risk.breakdown.map((b) => (
              <li key={b.category}>
                <button
                  type="button"
                  disabled={b.count === 0}
                  onClick={() => setCat(cat === b.category ? "all" : b.category)}
                  className="group grid w-full grid-cols-[minmax(0,13rem)_1fr_4.5rem] items-center gap-4 text-left disabled:cursor-default"
                  aria-pressed={cat === b.category}
                >
                  <span className={`truncate text-sm ${b.count ? "" : "text-ink-faint"} ${cat === b.category ? "font-semibold text-shoal" : ""}`}>
                    {b.label}
                    <span className="ml-1.5 text-ink-faint">({b.count})</span>
                  </span>
                  <span className="h-2 overflow-hidden rounded-full bg-line">
                    <span
                      className="block h-full rounded-full transition-[width] duration-700"
                      style={{ width: `${(b.points / maxPoints) * 100}%`, background: riskColor(risk.score) }}
                    />
                  </span>
                  <span className="text-right text-sm tabular-nums text-ink-muted">{b.points.toLocaleString("tr-TR")} puan</span>
                </button>
              </li>
            ))}
          </ul>
        </div>
      </section>

      <section className="grid gap-6 lg:grid-cols-2">
        <div className="panel p-6">
          <h2 className="text-base font-semibold">Önce bunları düzeltin</h2>
          <p className="mt-1 text-sm text-ink-muted">Skoru en çok yükselten bulgular. Bunları düzeltmek riski en hızlı düşürür.</p>
          {risk.top_drivers.length ? (
            <ol className="mt-4 divide-y divide-line">
              {risk.top_drivers.map((d) => (
                <li key={d.id}>
                  <button onClick={() => jumpTo(d.id)} className="group flex w-full items-center gap-3 py-3 text-left">
                    <SeverityBadge severity={d.severity} />
                    <span className="min-w-0 flex-1">
                      <span className="block truncate text-sm font-medium">{d.title}</span>
                      <span className="block truncate font-mono text-xs text-ink-faint">
                        {d.file_path}
                        {d.line ? `:${d.line}` : ""}
                      </span>
                    </span>
                    <span className="text-sm tabular-nums text-ink-muted">+{d.points.toLocaleString("tr-TR")}</span>
                    <ChevronRight size={16} className="text-ink-faint group-hover:text-ink" />
                  </button>
                </li>
              ))}
            </ol>
          ) : (
            <p className="mt-4 text-sm text-ink-muted">Skoru yükselten bir bulgu yok.</p>
          )}
        </div>

        <div className="panel p-6">
          {report.ai.available && report.ai.security_advice ? (
            <>
              <h2 className="flex items-center gap-2 text-base font-semibold">
                <Sparkles size={16} className="text-shoal" /> Ne anlama geliyor?
              </h2>
              <p className="mt-3 text-sm leading-relaxed text-ink-muted">{report.ai.security_advice}</p>
            </>
          ) : (
            <>
              <h2 className="text-base font-semibold">Ne tarandı?</h2>
              <p className="mt-3 text-sm leading-relaxed text-ink-muted">
                {scan.files_scanned} dosya {scan.rules} kurala göre tarandı ve {scan.dependencies_checked} bağımlılık sürümü kontrol edildi.
              </p>
            </>
          )}
          <details className="group mt-5 border-t border-line pt-4">
            <summary className="flex cursor-pointer list-none items-center gap-1.5 text-sm font-medium text-shoal">
              <ChevronRight size={15} className="transition-transform group-open:rotate-90" /> Bu skor nasıl hesaplandı?
            </summary>
            <ul className="mt-3 list-disc space-y-1.5 pl-5 text-sm leading-relaxed text-ink-muted">
              {risk.methodology.map((m) => (
                <li key={m}>{m}</li>
              ))}
              <li>{DEP_STATUS[scan.dependency_check]}</li>
              <li>Skor yapay zekâ kullanılmadan, kurallarla hesaplanır: aynı depo her zaman aynı skoru alır.</li>
            </ul>
          </details>
        </div>
      </section>

      <section aria-labelledby="findings-title">
        <SectionTitle
          title={`Bulgular (${findings.length})`}
          description="Bir bulguya tıklayarak neden riskli olduğunu, sade açıklamasını ve nasıl düzeltileceğini görün."
        />
        <div className="mb-4 flex flex-col gap-3 lg:flex-row lg:items-center">
          <div className="flex flex-wrap gap-1.5" role="group" aria-label="Ciddiyete göre filtrele">
            <FilterChip active={sev === "all"} onClick={() => setSev("all")}>
              Tümü <span className="tabular-nums text-ink-faint">{findings.length}</span>
            </FilterChip>
            {SEVERITY_LIST.filter((s) => risk.counts[s] > 0).map((s) => (
              <FilterChip key={s} active={sev === s} onClick={() => setSev(sev === s ? "all" : s)}>
                <span className="h-1.5 w-1.5 rounded-full" style={{ background: SEVERITY[s].color }} aria-hidden />
                {SEVERITY[s].label} <span className="tabular-nums text-ink-faint">{risk.counts[s]}</span>
              </FilterChip>
            ))}
          </div>
          <div className="flex flex-1 flex-wrap items-center gap-3 lg:justify-end">
            <label className="flex items-center gap-2 text-sm text-ink-muted">
              <input type="checkbox" checked={hideTests} onChange={(e) => setHideTests(e.target.checked)} className="accent-[var(--color-shoal)]" />
              Test ve geliştirme bulgularını gizle
            </label>
            <div className="relative">
              <Search size={15} className="pointer-events-none absolute left-2.5 top-1/2 -translate-y-1/2 text-ink-faint" />
              <input
                type="search"
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                placeholder="Dosya veya kural ara"
                aria-label="Bulgularda ara"
                className="w-56 rounded-lg border border-line bg-deep py-1.5 pl-8 pr-3 text-sm outline-none placeholder:text-ink-faint focus:border-shoal"
              />
            </div>
          </div>
        </div>

        {filtered.length ? (
          <ul className="space-y-2">
            {filtered.map((f) => (
              <FindingCard key={f.id} finding={f} report={report} open={active === f.id} onToggle={() => toggle(f.id)} />
            ))}
          </ul>
        ) : findings.length ? (
          <EmptyState title="Bu filtrelere uyan bulgu yok">Filtreleri değiştirin veya aramayı temizleyin.</EmptyState>
        ) : (
          <EmptyState title="Güvenlik bulgusu yok">
            Kurallarımız bilinen bir sorun bulmadı. Bu, kodun hatasız olduğu anlamına gelmez; manuel inceleme ve testler yine önemlidir.
          </EmptyState>
        )}
      </section>
    </div>
  );
}

function FilterChip({ active, onClick, children }: { active: boolean; onClick: () => void; children: React.ReactNode }) {
  return (
    <button
      type="button"
      onClick={onClick}
      aria-pressed={active}
      className={`inline-flex items-center gap-1.5 rounded-lg border px-2.5 py-1 text-sm transition-colors ${
        active ? "border-line-strong bg-surface-2 text-ink" : "border-line text-ink-muted hover:text-ink"
      }`}
    >
      {children}
    </button>
  );
}
