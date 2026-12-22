import type { LayerId, Risk, Severity } from "./types";

export const SEVERITY: Record<Severity, { label: string; color: string; order: number }> = {
  critical: { label: "Kritik", color: "var(--color-sev-critical)", order: 0 },
  high: { label: "Yüksek", color: "var(--color-sev-high)", order: 1 },
  medium: { label: "Orta", color: "var(--color-sev-medium)", order: 2 },
  low: { label: "Düşük", color: "var(--color-sev-low)", order: 3 },
  info: { label: "Bilgi", color: "var(--color-sev-info)", order: 4 },
};
export const SEVERITY_LIST: Severity[] = ["critical", "high", "medium", "low", "info"];

export const RISK_LEVEL: Record<Risk["level"], { color: string }> = {
  critical: { color: "var(--color-sev-critical)" },
  high: { color: "var(--color-sev-high)" },
  medium: { color: "var(--color-sev-medium)" },
  low: { color: "var(--color-shoal)" },
};

export const LAYER: Record<LayerId, { label: string; color: string }> = {
  entry: { label: "Giriş noktası", color: "var(--color-layer-entry)" },
  ui: { label: "Arayüz", color: "var(--color-layer-ui)" },
  api: { label: "API ve yönlendirme", color: "var(--color-layer-api)" },
  service: { label: "İş mantığı", color: "var(--color-layer-service)" },
  data: { label: "Veri katmanı", color: "var(--color-layer-data)" },
  config: { label: "Yapılandırma", color: "var(--color-layer-config)" },
  util: { label: "Yardımcılar", color: "var(--color-layer-util)" },
  test: { label: "Testler", color: "var(--color-layer-test)" },
  other: { label: "Diğer", color: "var(--color-layer-other)" },
};

export const CONFIDENCE_LABEL = { high: "Kesin", medium: "Olası", low: "Şüpheli" } as const;

export function fmt(n: number): string {
  return n.toLocaleString("tr-TR");
}

export function basename(path: string): string {
  return path.split("/").pop() || path;
}

export function dirname(path: string): string {
  const i = path.lastIndexOf("/");
  return i > 0 ? path.slice(0, i) : "";
}

export function riskColor(score: number): string {
  if (score >= 70) return RISK_LEVEL.critical.color;
  if (score >= 45) return RISK_LEVEL.high.color;
  if (score >= 20) return RISK_LEVEL.medium.color;
  return RISK_LEVEL.low.color;
}

export function timeAgo(iso: string | null): string {
  if (!iso) return "";
  const diff = (Date.now() - new Date(iso).getTime()) / 1000;
  if (diff < 60) return "az önce";
  if (diff < 3600) return `${Math.floor(diff / 60)} dk önce`;
  if (diff < 86400) return `${Math.floor(diff / 3600)} saat önce`;
  return `${Math.floor(diff / 86400)} gün önce`;
}

export function githubFileUrl(repoUrl: string, path: string, line?: number | null, commit?: string | null): string | null {
  if (!repoUrl.includes("github.com")) return null;
  const ref = commit || "HEAD";
  return `${repoUrl}/blob/${ref}/${path}${line ? `#L${line}` : ""}`;
}
