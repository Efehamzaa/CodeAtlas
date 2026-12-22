import axios, { AxiosError } from "axios";
import type { JobStatus } from "./types";

const client = axios.create({
  baseURL: process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8000",
  timeout: 20000,
});

export function errorMessage(err: unknown): string {
  if (err instanceof AxiosError) {
    const detail = err.response?.data?.detail;
    if (detail && typeof detail === "object" && "message" in detail) return String(detail.message);
    if (typeof detail === "string") return detail;
    if (!err.response)
      return "Analiz sunucusuna ulaşılamadı. Sunucu uykudan uyanıyor olabilir; birkaç saniye sonra tekrar deneyin.";
  }
  return "Beklenmeyen bir hata oluştu.";
}

/** Ücretsiz barındırmada uyuyan API'yi kullanıcı adres yazarken uyandırır. Hata önemsizdir. */
export function wakeApi(): void {
  client.get("/health/", { timeout: 90000 }).catch(() => {});
}

export async function startAnalysis(url: string): Promise<JobStatus> {
  // Soğuk başlangıçta ilk istek uzun sürebilir
  const { data } = await client.post<JobStatus>("/api/analyses", { url }, { timeout: 90000 });
  return data;
}

export async function getAnalysis(id: string): Promise<JobStatus> {
  const { data } = await client.get<JobStatus>(`/api/analyses/${id}`);
  return data;
}
