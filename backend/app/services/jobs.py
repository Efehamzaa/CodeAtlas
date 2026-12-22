"""Analizleri arka planda çalıştıran basit iş yöneticisi.

Analiz büyük depolarda dakikalar sürebilir; HTTP isteğini bu süre boyunca açık tutmak yerine
iş hemen bir kimlikle kabul edilir ve frontend ilerlemeyi bu kimlikle sorgular.
"""

import logging
import threading
import uuid
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone

from sqlalchemy import delete


from app.core.config import settings
from app.core.database import SessionLocal
from app.models.report import AnalysisReport
from app.services.orchestrator import STEPS, run_analysis
from app.services.repository_service import RepoRef, RepositoryError

log = logging.getLogger(__name__)

STEP_IDS = [s[0] for s in STEPS]


@dataclass
class Job:
    id: str
    ref: RepoRef
    status: str = "queued"  # queued | running | completed | failed
    step: str | None = None
    error: str | None = None
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))

    def to_dict(self) -> dict:
        idx = STEP_IDS.index(self.step) if self.step in STEP_IDS else -1
        if self.status == "completed":
            pct = 100
        elif idx < 0:
            pct = 0
        else:
            pct = round(100 * idx / len(STEP_IDS))
        return {
            "id": self.id,
            "status": self.status,
            "step": self.step,
            "progress": pct,
            "steps": [{"id": sid, "label": label} for sid, label in STEPS],
            "error": self.error,
            "repository": {"url": self.ref.web_url, "owner": self.ref.owner, "name": self.ref.name},
        }


class JobManager:
    def __init__(self):
        self._jobs: dict[str, Job] = {}
        self._lock = threading.Lock()
        self._pool = ThreadPoolExecutor(max_workers=settings.MAX_CONCURRENT_ANALYSES, thread_name_prefix="analysis")

    def submit(self, ref: RepoRef) -> Job:
        job = Job(id=uuid.uuid4().hex, ref=ref)
        with self._lock:
            self._jobs[job.id] = job
            self._trim()
        self._pool.submit(self._run, job)
        return job

    def get(self, job_id: str) -> Job | None:
        with self._lock:
            return self._jobs.get(job_id)

    def _trim(self, keep: int = 200):
        if len(self._jobs) > keep:
            finished = sorted((j for j in self._jobs.values() if j.status in ("completed", "failed")), key=lambda j: j.created_at)
            for j in finished[: len(self._jobs) - keep]:
                self._jobs.pop(j.id, None)

    def _run(self, job: Job):
        job.status = "running"

        def progress(step: str):
            job.step = step

        try:
            report = run_analysis(job.id, job.ref, progress)
            save_report(report)
            job.status = "completed"
        except RepositoryError as exc:
            job.status, job.error = "failed", str(exc)
        except Exception:
            log.exception("Analiz başarısız: %s", job.ref.web_url)
            job.status, job.error = "failed", "Analiz sırasında beklenmeyen bir hata oluştu. Lütfen tekrar deneyin."


def save_report(report: dict) -> None:
    risk = report["security"]["risk"]
    with SessionLocal() as db:
        db.add(AnalysisReport(
            id=report["id"],
            repo_url=report["repository"]["url"],
            repo_name=report["repository"]["name"],
            owner=report["repository"]["owner"],
            risk_score=risk["score"],
            risk_level=risk["level"],
            finding_count=len(report["security"]["findings"]),
            report=report,
        ))
        db.commit()


def purge_old_reports() -> int:
    """Saklama süresi dolmuş raporları siler; silinen kayıt sayısını döner."""
    days = settings.REPORT_RETENTION_DAYS
    if days <= 0:
        return 0
    cutoff = datetime.now(timezone.utc) - timedelta(days=days)
    with SessionLocal() as db:
        result = db.execute(delete(AnalysisReport).where(AnalysisReport.created_at < cutoff))
        db.commit()
        return result.rowcount or 0


def load_report(report_id: str) -> dict | None:
    with SessionLocal() as db:
        row = db.get(AnalysisReport, report_id)
        return row.report if row else None


jobs = JobManager()
