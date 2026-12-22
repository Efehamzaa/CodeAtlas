"use client";

import { RefreshCcw } from "lucide-react";
import { useState } from "react";
import { FileGraph, FolderGraph, LayerDiagram } from "@/components/diagrams/GraphDiagrams";
import { TreeDiagram } from "@/components/diagrams/TreeDiagram";
import { EmptyState, LayerTag, SectionTitle } from "@/components/ui/primitives";
import { LAYER } from "@/lib/meta";
import type { LayerId, Report } from "@/lib/types";
import { FileLink } from "./FileLink";

type View = "tree" | "layers" | "files" | "folders";

const VIEWS: { id: View; label: string; how: string }[] = [
  {
    id: "tree",
    label: "Klasör ağacı",
    how: "Projenin klasör yapısı soldan sağa açılır. Renkli dosya simgeleri dosyanın hangi katmana ait olduğunu, ▲ işareti o dosyada güvenlik bulgusu olduğunu gösterir.",
  },
  {
    id: "layers",
    label: "Katmanlar",
    how: "Dosyalar görevlerine göre katmanlara ayrıldı. Ok, bir katmanın diğerini kullandığını gösterir; üzerindeki sayı kaç import ilişkisi olduğunu söyler. Kalın ok daha sıkı bağlantı demektir.",
  },
  {
    id: "files",
    label: "Dosya bağımlılıkları",
    how: "Her kutu bir dosya, her ok bir import. A'dan B'ye ok varsa A dosyası B'deki kodu kullanıyor demektir. Bir dosyanın üzerine gelin: bağlı olduğu dosyalar vurgulanır. Çerçevesi parlayanlar giriş noktalarıdır.",
  },
  {
    id: "folders",
    label: "Klasör ilişkileri",
    how: "Dosya grafiğinin klasörlere göre özetlenmiş hâli. Büyük projelerde hangi bölümün hangisine dayandığını görmenin en hızlı yolu.",
  },
];

const METHOD_COLOR: Record<string, string> = {
  GET: "var(--color-layer-api)",
  POST: "var(--color-shoal)",
  PUT: "var(--color-sev-medium)",
  PATCH: "var(--color-sev-medium)",
  DELETE: "var(--color-sev-critical)",
  PAGE: "var(--color-layer-ui)",
  API: "var(--color-layer-api)",
};

export function ArchitectureTab({ report }: { report: Report }) {
  const arch = report.architecture;
  const [view, setViewState] = useState<View>(() => {
    const v = typeof window !== "undefined" ? new URLSearchParams(window.location.search).get("view") : null;
    return VIEWS.some((x) => x.id === v) ? (v as View) : "tree";
  });
  const setView = (v: View) => {
    setViewState(v);
    const url = new URL(window.location.href);
    url.searchParams.set("view", v);
    window.history.replaceState(null, "", url);
  };
  const [showTests, setShowTests] = useState(false);
  const current = VIEWS.find((v) => v.id === view)!;
  const hasGraph = arch.file_graph.edges.length > 0;
  const usedLayers = arch.layers.map((l) => l.id as LayerId);

  return (
    <div className="space-y-12">
      <section>
        <h1 className="text-3xl font-bold tracking-tight">Mimari</h1>
        <p className="mt-2 max-w-[70ch] leading-relaxed text-ink-muted">
          Kodun nasıl organize edildiğini dört farklı açıdan görün. Diyagramlarda yakınlaştırıp sürükleyebilir, bir dosyaya tıklayarak ayrıntılarını
          açabilirsiniz.
        </p>

        <div className="mt-6 flex flex-wrap gap-1 rounded-xl border border-line bg-deep p-1" role="tablist" aria-label="Diyagram türü">
          {VIEWS.map((v) => (
            <button
              key={v.id}
              role="tab"
              aria-selected={view === v.id}
              onClick={() => setView(v.id)}
              className={`rounded-lg px-3.5 py-1.5 text-sm transition-colors ${view === v.id ? "bg-surface-2 font-medium text-ink" : "text-ink-muted hover:text-ink"}`}
            >
              {v.label}
            </button>
          ))}
        </div>
        <div className="mt-3 flex flex-wrap items-start gap-x-6 gap-y-2">
          <p className="max-w-[80ch] flex-1 text-sm leading-relaxed text-ink-muted">
            <span className="font-medium text-ink">Nasıl okunur? </span>
            {current.how}
          </p>
          {view === "layers" && (
            <label className="flex items-center gap-2 text-sm text-ink-muted">
              <input type="checkbox" checked={showTests} onChange={(e) => setShowTests(e.target.checked)} className="accent-[var(--color-shoal)]" />
              Testleri göster
            </label>
          )}
        </div>

        <div className="mt-4" role="tabpanel">
          {view === "tree" && <TreeDiagram tree={arch.tree} />}
          {view !== "tree" && !hasGraph ? (
            <EmptyState title="Dosyalar arası import ilişkisi bulunamadı">
              Bu diyagram şimdilik Python, JavaScript ve TypeScript importlarını çözümleyebiliyor. Klasör ağacı görünümü tüm diller için çalışır.
            </EmptyState>
          ) : (
            <>
              {view === "layers" && <LayerDiagram arch={arch} showTests={showTests} />}
              {view === "files" && <FileGraph arch={arch} />}
              {view === "folders" && <FolderGraph arch={arch} />}
            </>
          )}
        </div>

        <ul className="mt-4 flex flex-wrap gap-x-5 gap-y-2" aria-label="Katman renkleri">
          {usedLayers.map((l) => (
            <li key={l}>
              <LayerTag layer={l} />
            </li>
          ))}
        </ul>
      </section>

      <section className="grid gap-6 lg:grid-cols-2">
        <div className="panel p-6">
          <h2 className="text-base font-semibold">Giriş noktaları</h2>
          <p className="mt-1 text-sm text-ink-muted">Uygulamanın çalışmaya başladığı dosyalar. Kodu okumaya buradan başlayın.</p>
          {arch.entry_points.length ? (
            <ul className="mt-4 space-y-3">
              {arch.entry_points.slice(0, 8).map((e) => (
                <li key={e.path}>
                  <FileLink path={e.path} />
                  <p className="text-sm text-ink-muted">{e.reason}</p>
                </li>
              ))}
            </ul>
          ) : (
            <p className="mt-4 text-sm text-ink-muted">Belirgin bir giriş noktası bulunamadı.</p>
          )}
        </div>

        <div className="panel p-6">
          <h2 className="text-base font-semibold">En çok kullanılan dosyalar</h2>
          <p className="mt-1 text-sm text-ink-muted">Birçok dosyanın dayandığı merkezi parçalar. Bunları değiştirmek projenin geniş bir kısmını etkiler.</p>
          {arch.hubs.length ? (
            <ul className="mt-4 divide-y divide-line">
              {arch.hubs.map((h) => (
                <li key={h.path} className="flex items-center gap-3 py-2.5">
                  <span className="h-2 w-2 shrink-0 rounded-[3px]" style={{ background: LAYER[h.layer].color }} title={LAYER[h.layer].label} />
                  <span className="min-w-0 flex-1">
                    <FileLink path={h.path} />
                  </span>
                  <span className="shrink-0 text-sm tabular-nums text-ink-muted">{h.used_by} dosya kullanıyor</span>
                </li>
              ))}
            </ul>
          ) : (
            <p className="mt-4 text-sm text-ink-muted">Öne çıkan merkezi bir dosya yok.</p>
          )}
        </div>
      </section>

      {arch.cycles.length > 0 && (
        <section className="rounded-xl border border-sev-medium/40 bg-sev-medium/5 p-6">
          <h2 className="flex items-center gap-2 text-base font-semibold">
            <RefreshCcw size={16} className="text-sev-medium" /> Döngüsel bağımlılıklar ({arch.cycles.length})
          </h2>
          <p className="mt-1 max-w-[75ch] text-sm leading-relaxed text-ink-muted">
            Bu dosyalar birbirini karşılıklı import ediyor: A, B&apos;yi kullanıyor ve B de A&apos;yı. Bu durum kodu anlamayı ve test etmeyi zorlaştırır,
            bazen de başlatma hatalarına yol açar. Ortak kodu ayrı bir dosyaya taşımak genellikle çözümdür.
          </p>
          <ul className="mt-4 space-y-2">
            {arch.cycles.map((c, i) => (
              <li key={i} className="flex flex-wrap items-center gap-x-2 gap-y-1 text-sm">
                {c.map((p, j) => (
                  <span key={p} className="inline-flex items-center gap-2">
                    <FileLink path={p} full={false} />
                    {j < c.length - 1 && <span className="text-ink-faint">⇄</span>}
                  </span>
                ))}
              </li>
            ))}
          </ul>
        </section>
      )}

      <section aria-labelledby="routes-title">
        <SectionTitle
          title={`Endpoint'ler ve sayfalar (${arch.routes.length})`}
          description="Uygulamanın dışarıya açtığı adresler. Bir API'ye gelen istek önce bu fonksiyonlara ulaşır."
        />
        {arch.routes.length ? (
          <div className="overflow-x-auto rounded-xl border border-line">
            <table className="w-full min-w-[640px] text-sm">
              <thead className="bg-surface text-left text-xs text-ink-faint">
                <tr>
                  <th className="px-4 py-2.5 font-medium">Yöntem</th>
                  <th className="px-4 py-2.5 font-medium">Adres</th>
                  <th className="px-4 py-2.5 font-medium">Fonksiyon</th>
                  <th className="px-4 py-2.5 font-medium">Dosya</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-line">
                {arch.routes.slice(0, 200).map((r, i) => (
                  <tr key={`${r.method}-${r.path}-${i}`} className="hover:bg-surface/50">
                    <td className="px-4 py-2">
                      <span className="font-mono text-xs font-semibold" style={{ color: METHOD_COLOR[r.method] ?? "var(--color-ink-muted)" }}>
                        {r.method === "PAGE" ? "SAYFA" : r.method}
                      </span>
                    </td>
                    <td className="px-4 py-2 font-mono text-[0.8125rem]">{r.path}</td>
                    <td className="px-4 py-2 font-mono text-xs text-ink-muted">{r.handler}</td>
                    <td className="max-w-[18rem] px-4 py-2">
                      <FileLink path={r.file} line={r.line > 1 ? r.line : null} full={false} />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          <EmptyState title="Endpoint bulunamadı">
            FastAPI, Flask, Express ve Next.js tanımları otomatik bulunur. Bu proje bir kütüphane veya farklı bir çatı kullanıyor olabilir.
          </EmptyState>
        )}
      </section>
    </div>
  );
}
