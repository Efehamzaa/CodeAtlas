import re
import threading
import time
from collections import defaultdict, deque

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from app.core.config import settings
from app.services.jobs import jobs, load_report
from app.services.repository_service import RepositoryError, parse_repo_url

router = APIRouter(prefix="/api/analyses", tags=["Analyses"])

_ID = re.compile(r"^[0-9a-f]{32}$")


class AnalysisRequest(BaseModel):
    url: str = Field(..., max_length=300, examples=["https://github.com/tiangolo/fastapi"])


def _error(status: int, code: str, message: str) -> HTTPException:
    return HTTPException(status_code=status, detail={"code": code, "message": message})


class RateLimiter:
    """IP başına kayan pencereli basit sınır. Her analiz bir klon ve bir AI çağrısı demek;
    tek bir istemcinin sunucuyu ve API kotasını tüketmesini engeller."""

    def __init__(self, window_seconds: int = 3600):
        self.window = window_seconds
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def hit(self, key: str, limit: int) -> int | None:
        """İzin verilirse None, verilmezse kaç saniye sonra tekrar denenebileceğini döner."""
        if limit <= 0:
            return None
        now = time.monotonic()
        with self._lock:
            q = self._hits[key]
            while q and now - q[0] > self.window:
                q.popleft()
            if len(q) >= limit:
                return int(self.window - (now - q[0])) + 1
            q.append(now)
            if len(self._hits) > 10_000:  # bellek sınırı: boşalmış kayıtları at
                for k in [k for k, v in self._hits.items() if not v]:
                    del self._hits[k]
            return None


limiter = RateLimiter()


@router.post("", status_code=202)
def start_analysis(body: AnalysisRequest, request: Request):
    """Analizi başlatır ve hemen bir iş kimliği döner. İlerleme GET /api/analyses/{id} ile izlenir.

    Kasıtlı olarak bir "tüm analizler" listesi yoktur: kimin hangi repoyu analiz ettiği
    başkalarına gösterilmez. Geçmiş istemcide (tarayıcıda) tutulur."""
    try:
        ref = parse_repo_url(body.url)
    except RepositoryError as exc:
        raise _error(400, "INVALID_URL", str(exc))
    client = request.client.host if request.client else "unknown"
    retry = limiter.hit(client, settings.RATE_LIMIT_PER_HOUR)
    if retry is not None:
        minutes = max(1, round(retry / 60))
        raise _error(429, "RATE_LIMITED", f"Çok fazla analiz başlattınız. Yaklaşık {minutes} dakika sonra tekrar deneyin.")
    return jobs.submit(ref).to_dict()


@router.get("/{analysis_id}")
def analysis_status(analysis_id: str):
    """İş sürüyorsa ilerlemeyi, tamamlandıysa raporun tamamını döner."""
    if not _ID.match(analysis_id):
        raise _error(404, "NOT_FOUND", "Analiz bulunamadı.")
    job = jobs.get(analysis_id)
    if job and job.status != "completed":
        return job.to_dict()
    report = load_report(analysis_id)
    if report is None:
        raise _error(404, "NOT_FOUND", "Analiz bulunamadı. Sunucu yeniden başlatıldıysa analizi tekrar çalıştırın.")
    return {"id": analysis_id, "status": "completed", "progress": 100, "report": report}
