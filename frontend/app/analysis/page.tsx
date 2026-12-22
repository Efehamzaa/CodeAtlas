"use client";

import { useSearchParams } from "next/navigation";
import { Suspense, useEffect, useRef, useState } from "react";
import { ProgressView } from "@/components/progress/ProgressView";
import { ReportView } from "@/components/report/ReportView";
import { errorMessage, getAnalysis } from "@/lib/api";
import { rememberReport } from "@/lib/history";
import type { JobStatus } from "@/lib/types";

// Site statik olarak yayınlandığı için rapor kimliği yol yerine sorgu parametresinde taşınır: /analysis/?id=...
export default function AnalysisPage() {
  return (
    <Suspense fallback={<ProgressView job={null} error={null} />}>
      <AnalysisLoader />
    </Suspense>
  );
}

function AnalysisLoader() {
  const raw = useSearchParams().get("id") ?? "";
  const id = /^[0-9a-f]{32}$/.test(raw) ? raw : "";
  const [job, setJob] = useState<JobStatus | null>(null);
  const [error, setError] = useState<string | null>(null);
  const timer = useRef<ReturnType<typeof setTimeout> | null>(null);

  useEffect(() => {
    if (!id) return;
    let cancelled = false;
    let failures = 0;

    async function poll() {
      try {
        const data = await getAnalysis(id);
        if (cancelled) return;
        failures = 0;
        setJob(data);
        if (data.status === "completed" && data.report) rememberReport(data.report);
        if (data.status === "queued" || data.status === "running") {
          timer.current = setTimeout(poll, 1200);
        }
      } catch (err) {
        if (cancelled) return;
        failures += 1;
        // Geçici ağ kesintilerinde birkaç kez daha dene
        if (failures < 4) {
          timer.current = setTimeout(poll, 2000);
        } else {
          setError(errorMessage(err));
        }
      }
    }
    poll();
    return () => {
      cancelled = true;
      if (timer.current) clearTimeout(timer.current);
    };
  }, [id]);

  if (!id) {
    return <ProgressView job={null} error="Bu rapor bağlantısı geçersiz. Ana sayfadan yeni bir analiz başlatabilirsiniz." />;
  }
  if (job?.status === "completed" && job.report) {
    return <ReportView report={job.report} />;
  }
  return <ProgressView job={job} error={error ?? (job?.status === "failed" ? job.error : null)} />;
}
