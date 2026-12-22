"use client";

import { Sparkles, Terminal } from "lucide-react";
import { CopyButton, SectionTitle } from "@/components/ui/primitives";
import type { Report } from "@/lib/types";
import { FileLink } from "./FileLink";

export function GuideTab({ report }: { report: Report }) {
  const { guide, ai } = report;

  return (
    <div className="space-y-14">
      <section>
        <h1 className="text-3xl font-bold tracking-tight">Başlangıç rehberi</h1>
        <p className="mt-3 max-w-[70ch] leading-relaxed text-ink-muted">{guide.summary}</p>
      </section>

      <section aria-labelledby="order-title">
        <SectionTitle
          title="Okuma sırası"
          description="Bir projeyi baştan sona okumak yerine bu sırayı izleyin. Her adım bir öncekinin üzerine kurulur. Dosyaya tıklayınca içinde ne olduğunu görürsünüz."
        />
        <ol className="relative space-y-0">
          {guide.reading_order.map((r, i) => (
            <li key={r.path} className="relative flex gap-5 pb-7 last:pb-0">
              {i < guide.reading_order.length - 1 && <span className="absolute left-[15px] top-8 h-[calc(100%-2rem)] w-px bg-line" aria-hidden />}
              <span className="relative z-10 flex h-8 w-8 shrink-0 items-center justify-center rounded-full border border-line-strong bg-chart font-display text-sm font-semibold tabular-nums">
                {i + 1}
              </span>
              <div className="min-w-0 pt-1">
                <FileLink path={r.path} />
                <p className="mt-1 max-w-[65ch] text-sm leading-relaxed text-ink-muted">{r.reason}</p>
              </div>
            </li>
          ))}
        </ol>
      </section>

      {guide.run_steps.length > 0 && (
        <section aria-labelledby="run-title">
          <SectionTitle
            title="Bilgisayarınızda çalıştırın"
            description="Komutları sırayla terminalde çalıştırın. Klasör belirtilmişse önce cd ile o klasöre geçin."
          />
          <ol className="space-y-3">
            {guide.run_steps.map((s, i) => {
              const full = s.cwd ? `cd ${s.cwd} && ${s.command}` : s.command;
              return (
                <li key={`${s.command}-${i}`} className="panel overflow-hidden">
                  <div className="flex items-center gap-3 px-4 pt-3">
                    <span className="font-display text-sm font-semibold tabular-nums text-ink-faint">{i + 1}</span>
                    <span className="flex-1 text-sm font-medium">{s.title}</span>
                    <CopyButton text={full} />
                  </div>
                  <div className="mx-4 my-3 flex items-center gap-2 overflow-x-auto rounded-lg bg-deep px-3 py-2 font-mono text-[0.8125rem]">
                    <Terminal size={14} className="shrink-0 text-ink-faint" aria-hidden />
                    {s.cwd && <span className="shrink-0 text-ink-faint">{s.cwd} $</span>}
                    <code className="whitespace-nowrap text-shoal">{s.command}</code>
                  </div>
                  {s.note && <p className="px-4 pb-3 text-xs leading-relaxed text-ink-muted">{s.note}</p>}
                </li>
              );
            })}
          </ol>
        </section>
      )}

      {ai.available && (ai.first_tasks?.length || ai.how_it_works) && (
        <section className="panel p-6" aria-labelledby="ai-title">
          <h2 id="ai-title" className="flex items-center gap-2 text-lg font-semibold">
            <Sparkles size={17} className="text-shoal" /> İlk görevler
          </h2>
          {ai.first_tasks && (
            <ul className="mt-4 list-disc space-y-2 pl-5 text-sm leading-relaxed text-ink-muted marker:text-ink-faint">
              {ai.first_tasks.map((t) => (
                <li key={t}>{t}</li>
              ))}
            </ul>
          )}
          <p className="mt-5 text-xs text-ink-faint">Yapay zekâ tarafından analiz verilerinden üretildi.</p>
        </section>
      )}

      {guide.concepts.length > 0 && (
        <section aria-labelledby="concepts-title">
          <SectionTitle title="Bu projede geçen kavramlar" description="Raporda ve kodda sık karşılaşacağınız terimlerin kısa açıklamaları." />
          <dl className="grid gap-x-10 gap-y-5 md:grid-cols-2">
            {guide.concepts.map((c) => (
              <div key={c.term} className="border-t border-line pt-3">
                <dt className="font-medium">{c.term}</dt>
                <dd className="mt-1 text-sm leading-relaxed text-ink-muted">{c.description}</dd>
              </div>
            ))}
          </dl>
        </section>
      )}

      {guide.readme_excerpt && (
        <section aria-labelledby="readme-title">
          <SectionTitle
            title="README'den"
            description="Depo sahibinin projeyi anlattığı dosyanın başı."
            action={guide.readme_path ? <FileLink path={guide.readme_path} /> : undefined}
          />
          <div className="code-block max-h-[28rem] overflow-y-auto whitespace-pre-wrap px-5 py-4 font-sans text-sm leading-relaxed text-ink-muted scroll-thin">
            {guide.readme_excerpt}
          </div>
        </section>
      )}
    </div>
  );
}
