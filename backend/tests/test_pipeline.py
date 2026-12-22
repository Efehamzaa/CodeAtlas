import pytest

from app.engines.discovery.manifests import npm_base_version, parse_package_json, parse_pyproject, parse_requirements
from app.services import orchestrator, repository_service
from app.services.repository_service import RepositoryError, parse_repo_url


# ---------------------------------------------------------------- URL doğrulama

@pytest.mark.parametrize("url,expected", [
    ("https://github.com/tiangolo/fastapi", "https://github.com/tiangolo/fastapi.git"),
    ("github.com/vercel/next.js", "https://github.com/vercel/next.js.git"),
    ("https://www.github.com/a/b.git/", "https://github.com/a/b.git"),
    ("https://github.com/a/b/tree/main/src", "https://github.com/a/b.git"),
])
def test_valid_urls(url, expected):
    assert parse_repo_url(url).url == expected


@pytest.mark.parametrize("url", [
    "", "file:///etc/passwd", "/home/user/repo", "ssh://git@github.com/a/b", "http://github.com/a/b",
    "https://localhost/a/b", "https://169.254.169.254/a/b", "https://evil.com/a/b",
    "https://user:pw@github.com/a/b", "https://github.com:8443/a/b", "https://github.com/onlyowner",
    "https://github.com/-u/x", "https://github.com/a/b;rm -rf",
])
def test_rejected_urls(url):
    with pytest.raises(RepositoryError):
        parse_repo_url(url)


# ---------------------------------------------------------------- manifestler

def test_requirements_parsing():
    deps = parse_requirements("Django==4.2.1\nrequests>=2.0  # yorum\n-r base.txt\nuvicorn[standard]==0.30.0\n", "requirements.txt")
    assert [(d.name, d.version) for d in deps] == [("Django", "4.2.1"), ("requests", None), ("uvicorn", "0.30.0")]


def test_pyproject_parsing():
    content = '[project]\ndependencies = ["fastapi==0.110.0", "pydantic>=2"]\n[tool.poetry.dependencies]\npython="^3.11"\nflask="2.0.1"\n'
    names = {(d.name, d.version) for d in parse_pyproject(content, "pyproject.toml")}
    assert names == {("fastapi", "0.110.0"), ("pydantic", None), ("flask", "2.0.1")}


def test_package_json_and_npm_versions():
    deps, _ = parse_package_json('{"dependencies":{"next":"14.0.0"},"devDependencies":{"jest":"^29"}}', "package.json")
    assert [(d.name, d.is_dev) for d in deps] == [("next", False), ("jest", True)]
    assert npm_base_version("^18.2.0") == "18.2.0"
    assert npm_base_version("~4") == "4.0.0"
    assert npm_base_version("latest") is None


# ---------------------------------------------------------------- uçtan uca

def test_full_pipeline_on_sample_repo(sample_repo, monkeypatch):
    monkeypatch.setattr(repository_service, "clone_repository", lambda ref: (str(sample_repo), "abc123"))
    monkeypatch.setattr(repository_service, "cleanup", lambda path: None)
    steps = []
    ref = parse_repo_url("https://github.com/demo/app")
    report = orchestrator.run_analysis("0" * 32, ref, steps.append)

    assert steps == [s for s, _ in orchestrator.STEPS]

    # Güvenlik: beklenen bulgular ve aktif risk skoru
    rule_ids = {f["rule_id"] for f in report["security"]["findings"]}
    assert {"SECRET-DB-URL", "PY-DEBUG-ENABLED", "PY-CORS-WILDCARD", "PY-SQL-INJECTION", "PY-BOLA",
            "JS-XSS-HTML", "FILE-ENV-COMMITTED", "SECRET-OPENAI-KEY", "SECRET-GITHUB-TOKEN"} <= rule_ids
    risk = report["security"]["risk"]
    assert risk["score"] >= 70 and risk["level"] == "critical"
    assert risk["top_drivers"], "skoru belirleyen bulgular listelenmeli"
    token = next(f for f in report["security"]["findings"] if f["rule_id"] == "SECRET-GITHUB-TOKEN")
    assert token["in_test"] is True
    for f in report["security"]["findings"]:
        assert "Sup3rS3cretPw" not in (f["snippet"] or "")

    # Mimari: import grafiği hem Python hem TS için çözümlenmiş olmalı
    edges = {(e["source"], e["target"]) for e in report["architecture"]["file_graph"]["edges"]}
    assert ("backend/app/main.py", "backend/app/api/users.py") in edges
    assert ("backend/app/api/users.py", "backend/app/services/user_service.py") in edges  # göreli import
    assert ("backend/app/services/user_service.py", "backend/app/models/user.py") in edges
    assert ("frontend/app/page.tsx", "frontend/components/Card.tsx") in edges  # @/ takma adı

    files = report["architecture"]["files"]
    assert files["backend/app/main.py"]["layer"] == "entry"
    assert files["backend/app/models/user.py"]["layer"] == "data"
    assert files["backend/app/services/user_service.py"]["layer"] == "service"
    assert files["backend/app/api/users.py"]["layer"] == "api"

    routes = {(r["method"], r["path"]) for r in report["architecture"]["routes"]}
    assert ("GET", "/users/{user_id}") in routes
    assert ("PAGE", "/") in routes

    # Rehber
    guide = report["guide"]
    assert guide["project_type"] == "fullstack"
    assert guide["reading_order"][0]["path"] == "README.md"
    commands = [s["command"] for s in guide["run_steps"]]
    assert "pip install -r requirements.txt" in commands
    assert "uvicorn app.main:app --reload" in commands
    assert "npm run dev" in commands

    techs = {t["name"] for t in report["technologies"]}
    assert {"FastAPI", "Next.js", "React", "SQLAlchemy"} <= techs
    # Örnek klasöründeki Flask uygulaması projenin teknolojisi veya giriş noktası sayılmamalı
    assert "Flask" not in techs
    entries = [e["path"] for e in report["architecture"]["entry_points"]]
    assert entries[0] == "backend/app/main.py"
    assert "backend/tests/test_app.py" not in entries
    assert entries.index("examples/demo/app.py") > entries.index("frontend/app/page.tsx")
    flask_dep = next(d for d in report["dependencies"] if d["name"] == "flask")
    assert flask_dep["auxiliary"] and flask_dep["is_dev"]
    assert "Dışarıya 1 API endpoint'i" in guide["summary"]
    assert report["ai"]["available"] is False
