"use client";

import { BookOpen, ExternalLink, Layers, LayoutDashboard, Package, Plus, ShieldAlert } from "lucide-react";
import Link from "next/link";
import { useEffect } from "react";
import { Brand } from "@/components/Brand";
import { riskColor } from "@/lib/meta";
import type { Report } from "@/lib/types";
import { type TabId, useReportStore } from "@/store/useReportStore";
import { ArchitectureTab } from "./ArchitectureTab";
import { DependenciesTab } from "./DependenciesTab";
import { FileDrawer } from "./FileDrawer";
import { GuideTab } from "./GuideTab";
import { OverviewTab } from "./OverviewTab";
import { SecurityTab } from "./SecurityTab";

const TABS: { id: TabId; label: string; icon: typeof LayoutDashboard }[] = [
  { id: "overview", label: "Genel bakış", icon: LayoutDashboard },
  { id: "guide", label: "Başlangıç rehberi", icon: BookOpen },
  { id: "architecture", label: "Mimari", icon: Layers },
  { id: "security", label: "Güvenlik", icon: ShieldAlert },
  { id: "dependencies", label: "Bağımlılıklar", icon: Package },
];

export function ReportView({ report }: { report: Report }) {
  const { tab, setTab, reset } = useReportStore();
  const risk = report.security.risk;
  const vulnDeps = report.dependencies.filter((d) => d.vulnerabilities > 0).length;

  useEffect(() => {
    reset();
    const initial = new URLSearchParams(window.location.search).get("tab") as TabId | null;
    if (initial && TABS.some((t) => t.id === initial)) useReportStore.setState({ tab: initial });
    document.title = `${report.repository.full_name}: CodeAtlas`;
  }, [report.id, report.repository.full_name, reset]);

  const badge = (id: TabId) => {
    if (id === "security") return <span className="ml-auto font-display text-sm font-bold tabular-nums" style={{ color: riskColor(risk.score) }}>{risk.score}</span>;
    if (id === "dependencies" && vulnDeps > 0) return <span className="ml-auto text-xs font-semibold tabular-nums text-sev-high">{vulnDeps}</span>;
    return null;
  };

  return (
    <div className="min-h-screen">
      <header className="sticky top-0 z-30 border-b border-line bg-chart/90 backdrop-blur">
        <div className="mx-auto flex max-w-[1400px] items-center gap-4 px-4 py-3 md:px-6">
          <Brand />
          <div className="mx-2 hidden h-6 w-px bg-line md:block" aria-hidden />
          <div className="min-w-0 flex-1">
            <p className="truncate font-medium">
              <span className="text-ink-muted">{report.repository.owner}/</span>
              {report.repository.name}
            </p>
            {report.repository.commit && (
              <p className="truncate font-mono text-2xs text-ink-faint" title="Analiz edilen commit">
                {report.repository.commit.slice(0, 10)}
              </p>
            )}
          </div>
          <a
            href={report.repository.url}
            target="_blank"
            rel="noreferrer"
            className="hidden items-center gap-1.5 rounded-lg px-3 py-2 text-sm text-ink-muted transition-colors hover:bg-surface hover:text-ink sm:inline-flex"
          >
            <ExternalLink size={15} /> Depoyu aç
          </a>
          <Link
            href="/"
            className="inline-flex items-center gap-1.5 rounded-lg border border-line px-3 py-2 text-sm font-medium transition-colors hover:border-line-strong hover:bg-surface"
          >
            <Plus size={15} /> Yeni analiz
          </Link>
        </div>
        <nav className="scroll-thin flex gap-1 overflow-x-auto px-4 pb-2 lg:hidden" aria-label="Rapor bölümleri">
          {TABS.map((t) => (
            <button
              key={t.id}
              onClick={() => setTab(t.id)}
              aria-current={tab === t.id ? "page" : undefined}
              className={`flex shrink-0 items-center gap-2 rounded-lg px-3 py-1.5 text-sm ${tab === t.id ? "bg-surface-2 text-ink" : "text-ink-muted"}`}
            >
              <t.icon size={15} /> {t.label}
            </button>
          ))}
        </nav>
      </header>

      <div className="mx-auto flex max-w-[1400px] gap-8 px-4 md:px-6">
        <aside className="sticky top-[73px] hidden h-[calc(100vh-73px)] w-56 shrink-0 flex-col py-8 lg:flex">
          <nav aria-label="Rapor bölümleri" className="space-y-0.5">
            {TABS.map((t) => (
              <button
                key={t.id}
                onClick={() => setTab(t.id)}
                aria-current={tab === t.id ? "page" : undefined}
                className={`flex w-full items-center gap-3 rounded-lg px-3 py-2 text-left text-sm transition-colors ${
                  tab === t.id ? "bg-surface-2 font-medium text-ink" : "text-ink-muted hover:bg-surface hover:text-ink"
                }`}
              >
                <t.icon size={16} className={tab === t.id ? "text-shoal" : ""} />
                {t.label}
                {badge(t.id)}
              </button>
            ))}
          </nav>
          <div className="mt-auto space-y-1 border-t border-line pt-4 text-xs text-ink-faint">
            <p>{new Date(report.created_at).toLocaleString("tr-TR", { dateStyle: "medium", timeStyle: "short" })}</p>
            <p>{report.duration_seconds} saniyede analiz edildi</p>
          </div>
        </aside>

        <main className="min-w-0 flex-1 py-8">
          {tab === "overview" && <OverviewTab report={report} />}
          {tab === "guide" && <GuideTab report={report} />}
          {tab === "architecture" && <ArchitectureTab report={report} />}
          {tab === "security" && <SecurityTab report={report} />}
          {tab === "dependencies" && <DependenciesTab report={report} />}
        </main>
      </div>
      <FileDrawer report={report} />
    </div>
  );
}
