import type { RecentAnalysis, Report } from "./types";

/**
 * Analiz geçmişi yalnızca bu tarayıcıda (localStorage) tutulur.
 * Sunucu kimin hangi repoyu analiz ettiğini listelemez; rapor bağlantısını bilen herkes raporu açabilir.
 */
const KEY = "codeatlas.history.v1";
const MAX = 12;

export function readHistory(): RecentAnalysis[] {
  if (typeof window === "undefined") return [];
  try {
    const raw = JSON.parse(window.localStorage.getItem(KEY) ?? "[]");
    return Array.isArray(raw) ? raw.filter((r) => r && typeof r.id === "string") : [];
  } catch {
    return [];
  }
}

function write(items: RecentAnalysis[]) {
  try {
    window.localStorage.setItem(KEY, JSON.stringify(items.slice(0, MAX)));
  } catch {
    // Gizli sekme veya dolu depolama: geçmiş tutulmaz, uygulama çalışmaya devam eder
  }
}

export function rememberReport(report: Report) {
  const entry: RecentAnalysis = {
    id: report.id,
    repo_url: report.repository.url,
    owner: report.repository.owner,
    name: report.repository.name,
    risk_score: report.security.risk.score,
    risk_level: report.security.risk.level,
    finding_count: report.security.findings.length,
    created_at: report.created_at,
  };
  write([entry, ...readHistory().filter((r) => r.id !== entry.id)]);
}

export function forgetReport(id: string): RecentAnalysis[] {
  const next = readHistory().filter((r) => r.id !== id);
  write(next);
  return next;
}

export function clearHistory() {
  try {
    window.localStorage.removeItem(KEY);
  } catch {}
}
