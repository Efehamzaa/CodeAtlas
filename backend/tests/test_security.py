from app.engines.security.findings import Finding
from app.engines.security.generic_sast import scan_dockerfile, scan_javascript, scan_sensitive_file
from app.engines.security.python_sast import scan_python
from app.engines.security.risk import compute_risk
from app.engines.security.dependencies import cvss3_score, fixed_version
from app.engines.security.secrets import scan_secrets

from .conftest import make_file


def rules(findings):
    return sorted(f.rule_id for f in findings)


# ---------------------------------------------------------------- gizli bilgiler

def test_detects_real_key_formats_and_masks_value():
    key = "AKIA" + "Q" * 16
    f = make_file("app/settings.py", f'AWS_KEY = "{key}"\n')
    found = scan_secrets(f)
    assert rules(found) == ["SECRET-AWS-ACCESS-KEY"]
    assert key not in found[0].snippet, "gizli değer raporda açık görünmemeli"


def test_detects_db_url_with_password():
    f = make_file("cfg.py", 'URL = "postgresql://admin:Sup3rS3cretPw@db:5432/app"\n')
    assert rules(scan_secrets(f)) == ["SECRET-DB-URL"]


def test_ignores_placeholders_and_env_lookups():
    f = make_file("cfg.py", '''
        API_KEY = os.environ["API_KEY"]
        password = "changeme"
        SECRET_KEY = "your-secret-key-here"
        token_url = "https://example.com/oauth/token"
        DB = "postgresql://user:password@localhost/db"
    ''')
    assert scan_secrets(f) == []


def test_generic_high_entropy_secret():
    f = make_file("src/client.js", 'const apiKey = "q8Zr2LmX9vTw4KpB7nYs";\n')
    assert rules(scan_secrets(f)) == ["SECRET-GENERIC"]


def test_private_key_detected():
    f = make_file("deploy/key.txt", "-----BEGIN RSA PRIVATE KEY-----\nMIIE...\n")
    assert "SECRET-PRIVATE-KEY" in rules(scan_secrets(f))


# ---------------------------------------------------------------- Python AST

def test_python_rules():
    f = make_file("svc.py", '''
        import os, subprocess, pickle, yaml, hashlib, requests

        def run(cmd, data, user_input):
            eval(user_input)
            os.system(cmd)
            subprocess.run(cmd, shell=True)
            pickle.loads(data)
            yaml.load(data)
            hashlib.md5(data)
            requests.get("https://x", verify=False)
            cursor.execute("SELECT * FROM t WHERE id = %s" % user_input)
            cursor.execute("SELECT * FROM t WHERE id = %s", (user_input,))
            yaml.load(data, Loader=yaml.SafeLoader)
            eval("1 + 1")
    ''')
    assert rules(scan_python(f)) == sorted([
        "PY-EVAL", "PY-OS-COMMAND", "PY-SUBPROCESS-SHELL", "PY-PICKLE", "PY-YAML-LOAD",
        "PY-WEAK-HASH", "PY-TLS-VERIFY-OFF", "PY-SQL-INJECTION",
    ])


def test_sql_built_in_variable_is_flagged():
    f = make_file("repo.py", '''
        def find(name):
            q = f"SELECT * FROM users WHERE name = '{name}'"
            return db.execute(q)
    ''')
    assert rules(scan_python(f)) == ["PY-SQL-INJECTION"]


def test_cors_wildcard_with_credentials_is_high():
    f = make_file("main.py", 'app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_credentials=True)\n')
    found = scan_python(f)
    assert rules(found) == ["PY-CORS-WILDCARD"]
    assert found[0].effective_severity == "high"


def test_bola_only_without_auth_dependency():
    f = make_file("api.py", '''
        @router.get("/orders/{order_id}")
        def get_order(order_id: int):
            ...

        @router.get("/items/{item_id}")
        def get_item(item_id: int, user = Depends(get_current_user)):
            ...
    ''')
    found = scan_python(f)
    assert rules(found) == ["PY-BOLA"]
    assert found[0].confidence == "low"


def test_syntax_error_does_not_crash():
    assert scan_python(make_file("bad.py", "def (:\n")) == []


# ---------------------------------------------------------------- JS / Docker / dosyalar

def test_javascript_rules():
    f = make_file("src/app.js", '''
        const { exec } = require("child_process");
        el.innerHTML = userInput;
        eval(code);
        exec("ls " + dir);
        db.query(`SELECT * FROM users WHERE id = ${id}`);
        localStorage.setItem("authToken", t);
        // eval(commentedOut)
        const m = /a/.exec(s);
    ''')
    assert rules(scan_javascript(f)) == sorted([
        "JS-XSS-HTML", "JS-EVAL", "JS-COMMAND-EXEC", "JS-SQL-INJECTION", "JS-TOKEN-LOCALSTORAGE",
    ])


def test_dockerfile_rules():
    f = make_file("Dockerfile", "FROM python:latest\nRUN pip install x\n")
    assert rules(scan_dockerfile(f)) == ["DOCKER-LATEST", "DOCKER-ROOT"]
    ok = make_file("Dockerfile", "FROM python:3.12-slim\nUSER app\n")
    assert scan_dockerfile(ok) == []


def test_sensitive_files():
    assert rules(scan_sensitive_file(make_file(".env", "A=1"))) == ["FILE-ENV-COMMITTED"]
    assert scan_sensitive_file(make_file(".env.example", "A=")) == []
    assert rules(scan_sensitive_file(make_file("certs/server.key", "x"))) == ["FILE-KEY-COMMITTED"]
    assert scan_sensitive_file(make_file("certs/public.pem", "-----BEGIN CERTIFICATE-----")) == []


# ---------------------------------------------------------------- risk skoru

def F(rule, sev=None, conf="high", test=False):
    return Finding(rule, "x.py", 1, severity=sev, confidence=conf, in_test=test)


def test_no_findings_is_zero():
    risk, _ = compute_risk([])
    assert risk["score"] == 0 and risk["level"] == "low"


def test_confirmed_critical_floor():
    risk, _ = compute_risk([F("SECRET-AWS-ACCESS-KEY")])
    assert risk["score"] >= 50
    assert risk["level"] == "high"


def test_score_is_monotonic_and_bounded():
    prev = -1
    findings = []
    for rule in ["PY-WEAK-HASH", "PY-YAML-LOAD", "PY-EVAL", "PY-SQL-INJECTION", "SECRET-DB-URL", "SECRET-GITHUB-TOKEN", "SECRET-PRIVATE-KEY"]:
        findings.append(F(rule))
        score = compute_risk(findings)[0]["score"]
        assert prev <= score <= 100
        prev = score
    assert prev >= 70


def test_repetition_has_diminishing_returns():
    one = compute_risk([F("PY-WEAK-HASH")])[0]["score"]
    many = compute_risk([F("PY-WEAK-HASH") for _ in range(50)])[0]["score"]
    assert many < 10 and many >= one


def test_test_files_count_less():
    prod = compute_risk([F("PY-EVAL")])[0]["score"]
    test = compute_risk([F("PY-EVAL", test=True)])[0]["score"]
    assert test < prod


def test_breakdown_sums_to_score():
    risk, _ = compute_risk([F("SECRET-DB-URL"), F("PY-EVAL"), F("DEP-VULNERABLE", sev="medium")])
    assert abs(sum(b["points"] for b in risk["breakdown"]) - risk["score"]) < 0.5


# ---------------------------------------------------------------- bağımlılık yardımcıları

def test_cvss_score():
    assert cvss3_score("CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:H/A:H") == 9.8
    assert cvss3_score("CVSS:3.1/AV:N/AC:L/PR:N/UI:R/S:C/C:L/I:L/A:N") == 6.1
    assert cvss3_score("bozuk") is None


def test_fixed_version_picks_lowest_above_current():
    vuln = {"affected": [{"package": {"name": "requests"}, "ranges": [{"events": [
        {"introduced": "0"}, {"fixed": "2.20.0"}, {"introduced": "2.25"}, {"fixed": "2.31.0"}]}]}]}
    assert fixed_version(vuln, "requests", "2.19.0") == "2.20.0"
    assert fixed_version(vuln, "requests", "2.26.0") == "2.31.0"


def test_exec_compile_is_medium_confidence():
    from app.engines.security.python_sast import scan_python

    src = "def load(path):\n    with open(path) as f:\n        exec(compile(f.read(), path, 'exec'), {})\n\ndef bad(x):\n    eval(x)\n"
    found = {f.line: f for f in scan_python(make_file("pkg/config.py", src))}
    assert found[3].rule_id == "PY-EVAL" and found[3].confidence == "medium"
    assert found[6].rule_id == "PY-EVAL" and found[6].confidence == "high"
