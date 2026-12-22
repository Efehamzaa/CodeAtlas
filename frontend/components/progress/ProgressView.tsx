"use client";

import { Check, Loader2 } from "lucide-react";
import Link from "next/link";
import { Brand } from "@/components/Brand";
import type { JobStatus } from "@/lib/types";

const FALLBACK_STEPS = [
  { id: "clone", label: "Depo indiriliyor" },
  { id: "scan", label: "Dosyalar taranıyor" },
  { id: "discovery", label: "Teknolojiler ve bağımlılıklar belirleniyor" },
  { id: "parse", label: "Kod yapısı çözümleniyor" },
  { id: "security", label: "Güvenlik kuralları çalıştırılıyor" },
  { id: "dependencies", label: "Bağımlılık zafiyetleri sorgulanıyor" },
  { id: "architecture", label: "Mimari diyagramlar oluşturuluyor" },
  { id: "ai", label: "Açıklamalar hazırlanıyor" },
];

const HINTS: Record<string, string> = {
  clone: "Kodun yalnızca son hâli indiriliyor; geçmiş commit'ler alınmıyor.",
  scan: "node_modules, build ve venv gibi üretilmiş klasörler atlanıyor.",
  discovery: "requirements.txt, pyproject.toml ve package.json okunuyor.",
  parse: "Python dosyaları sözdizimi ağacıyla, JavaScript/TypeScript dosyaları import ifadeleriyle çözümleniyor.",
  security: "47 kural: sızmış anahtarlar, güvensiz fonksiyonlar, hassas dosyalar.",
  dependencies: "Paket sürümleri OSV.dev açık zafiyet veritabanında aranıyor.",
  architecture: "Import ilişkilerinden katman, klasör ve dosya diyagramları çiziliyor.",
  ai: "Doğrulanmış veriler sade bir dille özetleniyor.",
};

export function ProgressView({ job, error }: { job: JobStatus | null; error: string | null }) {
  const steps = job?.steps?.length ? job.steps : FALLBACK_STEPS;
  const currentIdx = job?.step ? steps.findIndex((s) => s.id === job.step) : -1;
  const repo = job?.repository;

  return (
    <div className="min-h-screen">
      <header className="mx-auto flex max-w-6xl items-center px-6 py-6">
        <Brand />
      </header>
      <main className="mx-auto max-w-2xl px-6 pb-24 pt-10 md:pt-20">
        {error ? (
          <div role="alert">
            <h1 className="text-3xl font-bold tracking-tight">Analiz tamamlanamadı</h1>
            <p className="mt-3 leading-relaxed text-ink-muted">{error}</p>
            <Link
              href="/"
              className="mt-8 inline-flex rounded-xl bg-shoal px-5 py-2.5 font-semibold text-deep transition-colors hover:bg-[#9be3cc]"
            >
              Başka bir depo dene
            </Link>
          </div>
        ) : (
          <>
            <p className="text-sm text-ink-muted">{job?.status === "queued" ? "Sırada bekliyor" : "Harita çıkarılıyor"}</p>
            <h1 className="mt-1 break-words font-display text-4xl font-bold tracking-tight md:text-5xl">
              {repo ? (
                <>
                  <span className="text-ink-muted">{repo.owner}/</span>
                  {repo.name}
                </>
              ) : (
                "Hazırlanıyor"
              )}
            </h1>

            <div className="mt-8 h-1 overflow-hidden rounded-full bg-line" role="progressbar" aria-valuenow={job?.progress ?? 0} aria-valuemin={0} aria-valuemax={100}>
              <div className="h-full rounded-full bg-shoal transition-[width] duration-700 ease-out" style={{ width: `${Math.max(job?.progress ?? 0, 3)}%` }} />
            </div>

            <ol className="mt-10 space-y-1" aria-live="polite">
              {steps.map((s, i) => {
                const done = i < currentIdx;
                const active = i === currentIdx;
                return (
                  <li key={s.id} className={`flex gap-4 rounded-xl px-3 py-3 transition-colors ${active ? "bg-surface" : ""}`}>
                    <span
                      className={`mt-0.5 flex h-6 w-6 shrink-0 items-center justify-center rounded-full border text-xs tabular-nums ${
                        done ? "border-shoal bg-shoal text-deep" : active ? "border-shoal text-shoal" : "border-line text-ink-faint"
                      }`}
                      aria-hidden
                    >
                      {done ? <Check size={14} strokeWidth={3} /> : active ? <Loader2 size={14} className="animate-spin" /> : i + 1}
                    </span>
                    <span>
                      <span className={`block ${done ? "text-ink-muted" : active ? "font-medium text-ink" : "text-ink-faint"}`}>{s.label}</span>
                      {active && HINTS[s.id] && <span className="mt-0.5 block text-sm text-ink-muted">{HINTS[s.id]}</span>}
                    </span>
                  </li>
                );
              })}
            </ol>
            <p className="mt-8 text-sm text-ink-faint">Büyük depolarda bu işlem birkaç dakika sürebilir. Sayfayı kapatsanız da analiz devam eder.</p>
          </>
        )}
      </main>
    </div>
  );
}
