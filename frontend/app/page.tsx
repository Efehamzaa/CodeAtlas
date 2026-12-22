"use client";

import { ArrowRight, Loader2, X } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { Brand } from "@/components/Brand";
import { ContourField } from "@/components/home/ContourField";
import { errorMessage, startAnalysis, wakeApi } from "@/lib/api";
import { clearHistory, forgetReport, readHistory } from "@/lib/history";
import { riskColor, timeAgo } from "@/lib/meta";
import type { RecentAnalysis } from "@/lib/types";

const EXAMPLES = [
  "https://github.com/fastapi/full-stack-fastapi-template",
  "https://github.com/pallets/flask",
  "https://github.com/expressjs/express",
];

const OFFERS = [
  {
    title: "Mimarisi diyagram olarak",
    text: "Klasör ağacı, katmanlar ve hangi dosyanın hangisini kullandığı tıklanabilir diyagramlarda.",
  },
  {
    title: "Güvenlik riski skor olarak",
    text: "Sızmış anahtarlar, güvensiz kod ve zafiyetli paketler; her birinin skora katkısı ve nasıl düzeltileceği.",
  },
  {
    title: "Okuma rehberi adım adım",
    text: "Hangi dosyadan başlanacağı, projenin nasıl çalıştırılacağı ve geçen kavramların sade açıklaması.",
  },
];

export default function Home() {
  const router = useRouter();
  const [url, setUrl] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [recent, setRecent] = useState<RecentAnalysis[] | null>(null);

  useEffect(() => {
    // localStorage yalnızca tarayıcıda okunabilir; ilk çizimden sonra yüklenir
    // eslint-disable-next-line react-hooks/set-state-in-effect
    setRecent(readHistory());
    wakeApi();
  }, []);

  async function submit(value = url) {
    if (!value.trim() || busy) return;
    setBusy(true);
    setError(null);
    try {
      const job = await startAnalysis(value.trim());
      router.push(`/analysis/?id=${job.id}`);
    } catch (err) {
      setError(errorMessage(err));
      setBusy(false);
    }
  }

  return (
    <div className="relative min-h-screen overflow-hidden">
      <ContourField className="pointer-events-none absolute -right-40 -top-24 h-[760px] w-[1100px] max-w-none opacity-80 md:right-[-8rem]" />

      <header className="relative mx-auto flex max-w-6xl items-center justify-between px-6 py-6">
        <Brand />
        <a
          href={`${process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8000"}/docs`}
          className="text-sm text-ink-muted transition-colors hover:text-ink"
          target="_blank"
          rel="noreferrer"
        >
          API belgeleri
        </a>
      </header>

      <main className="relative mx-auto max-w-6xl px-6 pb-24">
        <section className="pt-16 md:pt-28">
          <h1 className="max-w-3xl text-5xl font-bold leading-[0.95] tracking-[-0.035em] md:text-7xl lg:text-[5.5rem]">
            Yabancı bir depoyu
            <br />
            haritaya dök.
          </h1>
          <p className="mt-6 max-w-xl text-lg leading-relaxed text-ink-muted">
            GitHub adresini yapıştırın. CodeAtlas kodu indirip okur; nasıl kurulduğunu, nereden okumaya başlamanız gerektiğini ve ne kadar
            güvenli olduğunu gösterir.
          </p>

          <form
            className="mt-10 max-w-2xl"
            onSubmit={(e) => {
              e.preventDefault();
              submit();
            }}
          >
            <label htmlFor="repo" className="mb-2 block text-sm font-medium text-ink-muted">
              Depo adresi
            </label>
            <div className="flex flex-col gap-2 rounded-2xl border border-line-strong bg-deep/80 p-2 backdrop-blur transition-colors focus-within:border-shoal sm:flex-row">
              <input
                id="repo"
                type="text"
                inputMode="url"
                autoComplete="off"
                spellCheck={false}
                placeholder="https://github.com/kullanici/depo"
                value={url}
                onChange={(e) => setUrl(e.target.value)}
                disabled={busy}
                aria-invalid={!!error}
                aria-describedby={error ? "repo-error" : "repo-hint"}
                className="min-w-0 flex-1 bg-transparent px-3 py-3 font-mono text-[0.95rem] text-ink outline-none placeholder:text-ink-faint focus-visible:outline-none disabled:opacity-60"
              />
              <button
                type="submit"
                disabled={busy || !url.trim()}
                className="inline-flex items-center justify-center gap-2 rounded-xl bg-shoal px-6 py-3 font-semibold text-deep transition-colors hover:bg-[#9be3cc] disabled:cursor-not-allowed disabled:opacity-50"
              >
                {busy ? <Loader2 size={18} className="animate-spin" /> : null}
                {busy ? "Başlatılıyor" : "Haritayı çıkar"}
              </button>
            </div>
            {error ? (
              <p id="repo-error" role="alert" className="mt-3 text-sm text-sev-critical">
                {error}
              </p>
            ) : (
              <div id="repo-hint" className="mt-3 flex flex-wrap items-center gap-2 text-sm text-ink-faint">
                <span>Denemek için:</span>
                {EXAMPLES.map((ex) => (
                  <button
                    key={ex}
                    type="button"
                    onClick={() => {
                      setUrl(ex);
                      submit(ex);
                    }}
                    className="rounded-md border border-line px-2 py-0.5 font-mono text-xs text-ink-muted transition-colors hover:border-line-strong hover:text-ink"
                  >
                    {ex.replace("https://github.com/", "")}
                  </button>
                ))}
              </div>
            )}
          </form>
        </section>

        <section className="mt-24 grid gap-8 border-t border-line pt-10 md:grid-cols-3" aria-label="Rapor içeriği">
          {OFFERS.map((o) => (
            <div key={o.title}>
              <h2 className="text-lg font-semibold tracking-tight">{o.title}</h2>
              <p className="mt-2 text-sm leading-relaxed text-ink-muted">{o.text}</p>
            </div>
          ))}
        </section>

        {recent && recent.length > 0 && (
          <section className="mt-20" aria-labelledby="recent-title">
            <div className="flex flex-wrap items-baseline justify-between gap-x-6 gap-y-1">
              <h2 id="recent-title" className="text-lg font-semibold tracking-tight">
                Analizlerin
              </h2>
              <button
                type="button"
                onClick={() => {
                  clearHistory();
                  setRecent([]);
                }}
                className="text-sm text-ink-muted underline-offset-4 hover:text-ink hover:underline"
              >
                Geçmişi temizle
              </button>
            </div>
            <p className="mt-1 text-sm text-ink-faint">Bu liste yalnızca bu tarayıcıda tutulur, başka kimse göremez.</p>
            <ul className="mt-4 divide-y divide-line border-y border-line">
              {recent.map((r) => (
                <li key={r.id} className="group flex items-center gap-2 transition-colors hover:bg-surface/60">
                  <Link href={`/analysis/?id=${r.id}`} className="flex min-w-0 flex-1 items-center gap-4 px-1 py-3.5">
                    <span
                      className="w-12 text-right font-display text-2xl font-bold tabular-nums"
                      style={{ color: riskColor(r.risk_score) }}
                      aria-label={`Risk skoru ${r.risk_score}`}
                    >
                      {r.risk_score}
                    </span>
                    <span className="min-w-0 flex-1">
                      <span className="block truncate font-medium">
                        <span className="text-ink-muted">{r.owner}/</span>
                        {r.name}
                      </span>
                      <span className="block text-xs text-ink-faint">
                        {r.finding_count} bulgu, {timeAgo(r.created_at)}
                      </span>
                    </span>
                    <ArrowRight size={16} className="text-ink-faint transition-transform group-hover:translate-x-0.5 group-hover:text-ink" />
                  </Link>
                  <button
                    type="button"
                    onClick={() => setRecent(forgetReport(r.id))}
                    aria-label={`${r.owner}/${r.name} analizini listeden kaldır`}
                    title="Listeden kaldır"
                    className="mr-1 rounded-md p-2 text-ink-faint hover:bg-surface-2 hover:text-ink focus-visible:text-ink"
                  >
                    <X size={15} />
                  </button>
                </li>
              ))}
            </ul>
          </section>
        )}
      </main>
    </div>
  );
}
