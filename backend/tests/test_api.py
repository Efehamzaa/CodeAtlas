from fastapi.testclient import TestClient

from app.api import analyses
from app.api.analyses import RateLimiter
from app.main import app


def test_rate_limiter_blocks_after_limit():
    rl = RateLimiter(window_seconds=3600)
    assert rl.hit("1.2.3.4", 2) is None
    assert rl.hit("1.2.3.4", 2) is None
    retry = rl.hit("1.2.3.4", 2)
    assert retry is not None and 0 < retry <= 3601
    # başka bir istemci etkilenmez
    assert rl.hit("5.6.7.8", 2) is None
    # 0 = sınırsız
    assert all(rl.hit("9.9.9.9", 0) is None for _ in range(50))


def test_no_public_listing_of_analyses():
    with TestClient(app) as client:
        res = client.get("/api/analyses")
        assert res.status_code in (404, 405)


def test_invalid_id_and_url():
    with TestClient(app) as client:
        assert client.get("/api/analyses/../../etc").status_code == 404
        assert client.get("/api/analyses/not-a-hex-id").status_code == 404
        res = client.post("/api/analyses", json={"url": "file:///etc/passwd"})
        assert res.status_code == 400 and res.json()["detail"]["code"] == "INVALID_URL"


def test_start_is_rate_limited(monkeypatch):
    submitted = []

    class FakeJob:
        def to_dict(self):
            return {"id": "0" * 32, "status": "queued"}

    monkeypatch.setattr(analyses.jobs, "submit", lambda ref: submitted.append(ref) or FakeJob())
    monkeypatch.setattr(analyses, "limiter", RateLimiter())
    monkeypatch.setattr(analyses.settings, "RATE_LIMIT_PER_HOUR", 2)
    with TestClient(app) as client:
        body = {"url": "https://github.com/pallets/flask"}
        assert client.post("/api/analyses", json=body).status_code == 202
        assert client.post("/api/analyses", json=body).status_code == 202
        res = client.post("/api/analyses", json=body)
        assert res.status_code == 429
        assert res.json()["detail"]["code"] == "RATE_LIMITED"
    assert len(submitted) == 2


def test_purge_old_reports(monkeypatch):
    from datetime import datetime, timedelta, timezone

    from app.core.database import SessionLocal, engine
    from app.models import Base
    from app.models.report import AnalysisReport
    from app.services.jobs import purge_old_reports

    Base.metadata.create_all(bind=engine)
    old_id, new_id = "a" * 32, "b" * 32
    with SessionLocal() as db:
        db.query(AnalysisReport).filter(AnalysisReport.id.in_([old_id, new_id])).delete()
        for rid, age in ((old_id, 40), (new_id, 1)):
            db.add(AnalysisReport(id=rid, repo_url="https://github.com/a/b", repo_name="b", owner="a",
                                  risk_score=0, risk_level="low", finding_count=0, report={},
                                  created_at=datetime.now(timezone.utc) - timedelta(days=age)))
        db.commit()
    monkeypatch.setattr("app.services.jobs.settings.REPORT_RETENTION_DAYS", 30)
    assert purge_old_reports() >= 1
    with SessionLocal() as db:
        assert db.get(AnalysisReport, old_id) is None
        assert db.get(AnalysisReport, new_id) is not None
        db.delete(db.get(AnalysisReport, new_id))
        db.commit()
