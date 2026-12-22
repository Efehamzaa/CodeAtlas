"use client";

import { ArrowRight, Sparkles } from "lucide-react";
import { fmt } from "@/lib/meta";
import type { Report } from "@/lib/types";
import { useReportStore } from "@/store/useReportStore";
import { FileLink } from "./FileLink";
import { RiskDial } from "./RiskDial";

export function OverviewTab({ report }: { report: Report }) {
  const setTab = useReportStore((s) => s.setTab);
  const { risk } = report.security;
  const { stats, guide, ai, architecture: arch } = report;
  const apiRoutes = arch.routes.filter((r) => r.method !== "PAGE").length;
  const pages = arch.routes.filter((r) => r.method === "PAGE").length;

  const facts = [
    { value: fmt(stats.code_files), label: "kod dosyası" },
    { value: fmt(stats.code_lines), label: "satır kod" },
    apiRoutes ? { value: fmt(apiRoutes), label: "API endpoint'i" } : pages ? { value: fmt(pages), label: "sayfa" } : null,
    { value: fmt(report.dependencies.length), label: "bağımlılık" },
  ].filter(Boolean) as { value: string; label: string }[];

  const byCategory = report.technologies.reduce<Record<string, typeof report.technologies>>((acc, t) => {
    (acc[t.category_label] ||= []).push(t);
    return acc;
  }, {});

  return (
    <div className="space-y-12">
      <section className="flex flex-col gap-8 md:flex-row md:items-center">
        <RiskDial score={risk.score} label={risk.label} seed={report.repository.full_name} />
        <div className="min-w-0 flex-1">
          <h1 className="text-3xl font-bold tracking-tight md:text-4xl">{report.repository.name}</h1>
          <p className="mt-3 max-w-[68ch] leading-relaxed text-ink-muted">{guide.summary}</p>
          <dl className="mt-6 flex flex-wrap gap-x-8 gap-y-3">
            {facts.map((f) => (
              <div key={f.label}>
                <dt className="sr-only">{f.label}</dt>
                <dd>
                  <span className="font-display text-2xl font-semibold tabular-nums">{f.value}</span>{" "}
                  <span className="text-sm text-ink-muted">{f.label}</span>
                </dd>
              </div>
            ))}
          </dl>
          <div className="mt-6 flex flex-wrap items-center gap-x-4 gap-y-2 rounded-xl border border-line bg-surface px-4 py-3">
            <p className="text-sm">
              <span className="font-semibold">{risk.headline}</span>{" "}
              <span className="text-ink-muted">{Object.values(risk.counts).reduce((a, b) => a + b, 0)} güvenlik bulgusu var.</span>
            </p>
            <button onClick={() => setTab("security")} className="ml-auto inline-flex items-center gap-1 text-sm font-medium text-shoal hover:underline">
              Güvenlik raporu <ArrowRight size={14} />
            </button>
          </div>
        </div>
      </section>

      {stats.languages.length > 0 && (
        <section aria-labelledby="lang-title">
          <h2 id="lang-title" className="mb-3 text-base font-semibold">
            Kullanılan diller
          </h2>
          <div className="flex h-3 overflow-hidden rounded-full bg-line" role="img" aria-label={stats.languages.map((l) => `${l.name} yüzde ${l.percent}`).join(", ")}>
            {stats.languages.map((l) => (
              <div key={l.name} style={{ width: `${l.percent}%`, background: l.color }} title={`${l.name} %${l.percent}`} />
            ))}
          </div>
          <ul className="mt-3 flex flex-wrap gap-x-5 gap-y-1.5 text-sm">
            {stats.languages.slice(0, 8).map((l) => (
              <li key={l.name} className="flex items-center gap-2">
                <span className="h-2.5 w-2.5 rounded-full" style={{ background: l.color }} aria-hidden />
                {l.name}
                <span className="tabular-nums text-ink-faint">%{l.percent.toLocaleString("tr-TR")}</span>
              </li>
            ))}
          </ul>
        </section>
      )}

      <section className="grid gap-6 lg:grid-cols-5">
        <div className="panel p-6 lg:col-span-3">
          {ai.available && ai.overview ? (
            <>
              <h2 className="flex items-center gap-2 text-base font-semibold">
                <Sparkles size={16} className="text-shoal" /> Bu proje ne yapıyor?
              </h2>
              <p className="mt-3 leading-relaxed text-ink-muted">{ai.overview}</p>
              {ai.how_it_works && (
                <>
                  <h3 className="mt-6 text-sm font-semibold">Nasıl çalışıyor?</h3>
                  <p className="mt-2 text-sm leading-relaxed text-ink-muted">{ai.how_it_works}</p>
                </>
              )}
              <p className="mt-5 text-xs text-ink-faint">
                Bu açıklama yapay zekâ tarafından yalnızca analiz verilerinden üretildi. Risk skorunu etkilemez.
              </p>
            </>
          ) : (
            <>
              <h2 className="text-base font-semibold">Projenin hikâyesi</h2>
              {guide.readme_excerpt ? (
                <p className="mt-3 line-clamp-[10] whitespace-pre-line text-sm leading-relaxed text-ink-muted">{guide.readme_excerpt}</p>
              ) : (
                <p className="mt-3 text-sm text-ink-muted">Depoda bir README dosyası yok. Projeyi anlamak için Başlangıç rehberindeki okuma sırasını takip edin.</p>
              )}
              {ai.reason && <p className="mt-5 text-xs text-ink-faint">{ai.reason}</p>}
            </>
          )}
        </div>

        <div className="panel p-6 lg:col-span-2">
          <h2 className="text-base font-semibold">Nereden başlamalıyım?</h2>
          <ol className="mt-4 space-y-4">
            {guide.reading_order.slice(0, 4).map((r, i) => (
              <li key={r.path} className="flex gap-3">
                <span className="mt-0.5 flex h-5 w-5 shrink-0 items-center justify-center rounded-full border border-line-strong text-2xs tabular-nums text-ink-muted">
                  {i + 1}
                </span>
                <div className="min-w-0">
                  <FileLink path={r.path} />
                  <p className="mt-0.5 text-sm leading-snug text-ink-muted">{r.reason}</p>
                </div>
              </li>
            ))}
          </ol>
          <button onClick={() => setTab("guide")} className="mt-5 inline-flex items-center gap-1 text-sm font-medium text-shoal hover:underline">
            Tüm rehber <ArrowRight size={14} />
          </button>
        </div>
      </section>

      {report.technologies.length > 0 && (
        <section aria-labelledby="tech-title">
          <h2 id="tech-title" className="mb-4 text-xl font-semibold tracking-tight">
            Kullanılan teknolojiler
          </h2>
          <div className="grid gap-x-10 gap-y-8 md:grid-cols-2">
            {Object.entries(byCategory).map(([cat, techs]) => (
              <div key={cat}>
                <h3 className="mb-2 text-sm font-medium text-ink-faint">{cat}</h3>
                <ul className="divide-y divide-line border-t border-line">
                  {techs.map((t) => (
                    <li key={t.name} className="py-3">
                      <p className="font-medium">
                        {t.name}
                        {t.version && <span className="ml-2 font-mono text-xs text-ink-faint">{t.version}</span>}
                      </p>
                      <p className="mt-0.5 text-sm leading-relaxed text-ink-muted">{t.description}</p>
                    </li>
                  ))}
                </ul>
              </div>
            ))}
          </div>
        </section>
      )}
    </div>
  );
}
