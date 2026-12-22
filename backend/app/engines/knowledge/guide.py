"""Analiz verisinden yeni başlayanlar için bir "bu depoyu nasıl anlarım?" rehberi üretir.

Buradaki her cümle doğrulanmış verilere dayanır (dosya adları, bağımlılıklar, import grafiği);
yapay zekâ kullanılmaz.
"""

import posixpath
import re
from pathlib import PurePosixPath

from app.engines.discovery.manifests import is_auxiliary_path
from app.services.scanner import SourceFile

LAYER_READING_ORDER = ["config", "data", "service", "api", "ui", "util"]
LAYER_REASON = {
    "config": "Uygulamanın ayarlarını ve ortam değişkenlerini nereden okuduğunu gösterir.",
    "data": "Uygulamanın hangi verileri sakladığını ve bu verinin biçimini gösterir.",
    "service": "Uygulamanın asıl işini yapan mantık burada.",
    "api": "Dış dünyadan gelen isteklerin nereden girdiğini gösterir.",
    "ui": "Kullanıcının gördüğü ekranların nasıl kurulduğunu gösterir.",
    "util": "Birçok dosyanın ortak kullandığı yardımcı kod.",
}

CONCEPTS = {
    "endpoint": ("Endpoint", "Bir API'nin dışarıya açık adresi. Örneğin GET /users, kullanıcı listesini döndüren endpoint'tir."),
    "orm": ("ORM", "Veritabanı tablolarını koddaki sınıflara eşleyen araç. SQL yazmadan kayıt eklemeyi ve sorgulamayı sağlar."),
    "migration": ("Migration", "Veritabanı şemasındaki değişikliklerin (yeni tablo, yeni sütun) sırayla uygulanan kayıtları."),
    "component": ("Bileşen (component)", "Arayüzün yeniden kullanılabilir parçası; örneğin bir buton veya bir kart."),
    "state": ("State (durum)", "Arayüzün o anki verisi. Değiştiğinde ekran kendini günceller."),
    "dependency": ("Bağımlılık", "Projenin kullandığı, başkaları tarafından yazılmış hazır kütüphane."),
    "env": ("Ortam değişkeni", "Kodun dışında tutulan ayar (ör. API anahtarı). Böylece gizli bilgiler koda yazılmaz."),
    "container": ("Konteyner", "Uygulamayı ve ihtiyaç duyduğu her şeyi bir paket hâline getirip her bilgisayarda aynı şekilde çalıştırma yöntemi."),
    "ci": ("CI/CD", "Her değişiklikte testleri ve dağıtımı otomatik çalıştıran süreç."),
    "import": ("Import", "Bir dosyanın başka bir dosyadaki kodu kullanmak için onu içeri alması. Diyagramdaki oklar bunu gösterir."),
}


def _readme(files: list[SourceFile]) -> SourceFile | None:
    candidates = [f for f in files if PurePosixPath(f.path).stem.lower() == "readme" and f.content]
    return min(candidates, key=lambda f: f.path.count("/")) if candidates else None


def readme_excerpt(f: SourceFile | None, limit: int = 1400) -> str | None:
    if not f or not f.content:
        return None
    text = f.content
    text = re.sub(r"<!--.*?-->", "", text, flags=re.S)
    text = re.sub(r"```.*?```", "", text, flags=re.S)  # kod blokları alıntıda okunmuyor
    text = re.sub(r"\[!\[[^\]]*\]\([^)]*\)\]\([^)]*\)", "", text)  # bağlantılı rozetler
    text = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", text)  # görseller
    text = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", text)  # [metin](url) -> metin
    text = re.sub(r"<[^>]+>", "", text)
    text = re.sub(r"^\s{0,3}#{1,6}\s*", "", text, flags=re.M)  # başlık işaretleri
    text = re.sub(r"(\*\*|__)(.+?)\1", r"\2", text)
    text = re.sub(r"^\s*[-*+]\s+", "• ", text, flags=re.M)
    text = re.sub(r"`([^`]+)`", r"\1", text)
    text = "\n".join(line.rstrip() for line in text.splitlines() if line.strip() not in {"[]", "•"})
    text = re.sub(r"\n{3,}", "\n\n", text).strip()
    if len(text) > limit:
        cut = text[:limit]
        text = cut[: cut.rfind("\n")] if "\n" in cut[limit // 2:] else cut
        text = text.rstrip() + "\n\n…"
    return text or None


def detect_project_type(languages: list[dict], tech_names: set[str], routes: list[dict], files: list[SourceFile]) -> tuple[str, str]:
    backend = tech_names & {"FastAPI", "Flask", "Django", "Express", "Fastify", "NestJS", "Koa", "Django REST Framework"}
    frontend = tech_names & {"Next.js", "React", "Vue", "Nuxt", "Svelte", "Angular"}
    if backend and frontend:
        return "fullstack", f"Tam yığın web uygulaması: {', '.join(sorted(backend))} ile yazılmış bir sunucu ve {', '.join(sorted(frontend))} ile yazılmış bir arayüz."
    if backend:
        return "backend", f"{', '.join(sorted(backend))} ile yazılmış bir sunucu/API uygulaması."
    if frontend:
        return "frontend", f"{', '.join(sorted(frontend))} ile yazılmış bir web arayüzü."
    if any(f.language == "Jupyter" for f in files) or tech_names & {"pandas", "NumPy", "PyTorch", "TensorFlow", "scikit-learn"}:
        return "data", "Veri analizi veya makine öğrenmesi projesi."
    top = languages[0]["name"] if languages else "bilinmeyen bir dil"
    if any(PurePosixPath(f.path).name in {"setup.py", "pyproject.toml"} for f in files) and not routes:
        return "library", f"{top} ile yazılmış bir kütüphane veya komut satırı aracı."
    return "other", f"Ağırlıklı olarak {top} ile yazılmış bir proje."


def run_steps(files: list[SourceFile], package_jsons: dict[str, dict], arch_files: dict[str, dict], tech_names: set[str]) -> list[dict]:
    steps: list[dict] = []
    names = {f.path for f in files}
    by_name = {}
    for f in files:
        by_name.setdefault(PurePosixPath(f.path).name.lower(), []).append(f.path)

    def where(path: str) -> str | None:
        d = posixpath.dirname(path)
        return d or None

    if by_name.get("docker-compose.yml") or by_name.get("docker-compose.yaml") or by_name.get("compose.yaml") or by_name.get("compose.yml"):
        path = (by_name.get("docker-compose.yml") or by_name.get("docker-compose.yaml") or by_name.get("compose.yaml") or by_name.get("compose.yml"))[0]
        steps.append({"title": "Hepsini Docker ile başlatın", "command": "docker compose up --build", "cwd": where(path),
                      "note": "Docker kuruluysa en kolay yol budur; tüm servisler birlikte başlar."})

    env_examples = [p for p in names if PurePosixPath(p).name.lower() in {".env.example", ".env.sample", ".env.template"}]
    for p in sorted(env_examples)[:2]:
        d = where(p)
        steps.append({"title": "Ortam değişkenlerini hazırlayın", "command": f"cp {PurePosixPath(p).name} .env", "cwd": d,
                      "note": ".env dosyasını açıp gerekli anahtarları kendi değerlerinizle doldurun."})

    # Python
    py_manifests = sorted(
        (p for p in by_name.get("requirements.txt", []) + by_name.get("pyproject.toml", []) + by_name.get("pipfile", []) if not is_auxiliary_path(p)),
        key=lambda p: p.count("/"),
    )
    if py_manifests:
        def signal(word: str) -> str | None:
            return next((p for p, info in sorted(arch_files.items(), key=lambda x: (x[0].count("/"), x[0]))
                         if not is_auxiliary_path(p) and info.get("layer") != "test"
                         and any(word in s for s in info.get("entry_signals", []))), None)

        app_file = signal("FastAPI")
        flask_file = signal("Flask")
        manage = (by_name.get("manage.py") or [None])[0]
        main_file = signal("__main__")
        target = app_file or manage or flask_file or main_file

        # Hedef dosyayı içeren en derin manifest klasörü projenin Python kökü kabul edilir
        def contains(m: str) -> bool:
            d = where(m)
            return target is not None and (d is None or target.startswith(d + "/"))
        holders = [m for m in py_manifests if contains(m)]
        m = max(holders, key=lambda p: p.count("/")) if holders else py_manifests[0]
        d = where(m)
        prefix = (d + "/") if d else ""
        name = PurePosixPath(m).name.lower()

        def rel(path: str) -> str:
            return path[len(prefix):] if prefix and path.startswith(prefix) else path

        if f"{prefix}uv.lock" in names or "uv.lock" in names:
            steps.append({"title": "Python bağımlılıklarını kurun", "command": "uv sync", "cwd": d,
                          "note": "Bu proje uv paket yöneticisini kullanıyor; uv sync sanal ortamı da kendisi oluşturur."})
            runner = "uv run "
        else:
            steps.append({"title": "Python sanal ortamı oluşturun", "command": "python -m venv venv", "cwd": d,
                          "note": "Projenin kütüphanelerini bilgisayarınızdaki diğer projelerden ayırır. Etkinleştirmek için: Windows'ta venv\\Scripts\\activate, macOS/Linux'ta source venv/bin/activate."})
            content = next((f.content for f in files if f.path == m), "") or ""
            if name == "requirements.txt":
                cmd = "pip install -r requirements.txt"
            elif name == "pipfile":
                cmd = "pipenv install"
            elif "[tool.poetry]" in content:
                cmd = "poetry install"
            else:
                cmd = "pip install -e ."
            steps.append({"title": "Python bağımlılıklarını kurun", "command": cmd, "cwd": d, "note": None})
            runner = ""

        if app_file:
            module = rel(app_file)[:-3].replace("/", ".")
            steps.append({"title": "API sunucusunu başlatın", "command": f"{runner}uvicorn {module}:app --reload", "cwd": d,
                          "note": "Sunucu açılınca tarayıcıda /docs adresine giderek tüm endpoint'leri deneyebilirsiniz."})
        elif manage:
            steps.append({"title": "Veritabanını hazırlayın", "command": f"{runner}python manage.py migrate", "cwd": where(manage), "note": None})
            steps.append({"title": "Django sunucusunu başlatın", "command": f"{runner}python manage.py runserver", "cwd": where(manage), "note": None})
        elif flask_file or main_file:
            steps.append({"title": "Uygulamayı çalıştırın", "command": f"{runner}python {rel(flask_file or main_file)}", "cwd": d, "note": None})

    # Node.js
    for pj_path, data in sorted(((k, v) for k, v in package_jsons.items() if not is_auxiliary_path(k)), key=lambda x: x[0].count("/"))[:2]:
        d = where(pj_path)
        scripts = data.get("scripts") or {}
        if not isinstance(scripts, dict):
            scripts = {}
        lock_dir = (d + "/") if d else ""
        manager = "pnpm" if f"{lock_dir}pnpm-lock.yaml" in names else ("yarn" if f"{lock_dir}yarn.lock" in names else "npm")
        steps.append({"title": f"JavaScript bağımlılıklarını kurun{' (' + d + ')' if d else ''}", "command": f"{manager} install", "cwd": d,
                      "note": "package.json'daki tüm paketleri node_modules klasörüne indirir."})
        for script in ("dev", "start", "serve"):
            if script in scripts:
                run = f"{manager} run {script}" if manager != "yarn" else f"yarn {script}"
                steps.append({"title": "Geliştirme sunucusunu başlatın" if script == "dev" else "Uygulamayı başlatın",
                              "command": run, "cwd": d, "note": f"Çalışan komut: {str(scripts[script])[:120]}"})
                break
        if "test" in scripts and "no test specified" not in str(scripts["test"]):
            steps.append({"title": "Testleri çalıştırın", "command": f"{manager} test", "cwd": d, "note": None})

    if any(p.endswith(".py") and (PurePosixPath(p).name.startswith("test_") or "/tests/" in f"/{p}") for p in names) and "pytest" in {t.lower() for t in tech_names}:
        steps.append({"title": "Python testlerini çalıştırın", "command": "pytest", "cwd": where(py_manifests[0]) if py_manifests else None, "note": None})

    if by_name.get("makefile") and not steps:
        steps.append({"title": "Makefile hedeflerini inceleyin", "command": "make", "cwd": where(by_name["makefile"][0]),
                      "note": "Projede bir Makefile var; yaygın komutlar orada tanımlı olabilir."})
    return steps


def reading_order(files: list[SourceFile], arch: dict, deps_files: list[str]) -> list[dict]:
    order: list[dict] = []
    used = set()

    def add(path: str, reason: str, kind: str):
        if path and path not in used:
            used.add(path)
            order.append({"path": path, "reason": reason, "kind": kind})

    readme = _readme(files)
    if readme:
        add(readme.path, "Projenin ne yaptığını ve nasıl kurulduğunu yazarının ağzından öğrenin.", "doc")
    for manifest in sorted((p for p in set(deps_files) if not is_auxiliary_path(p)), key=lambda p: (p.count("/"), p))[:2]:
        add(manifest, "Projenin hangi hazır kütüphanelere dayandığını görün; bu, kodun ne tür işler yaptığına dair ilk ipucudur.", "manifest")
    for e in arch["entry_points"][:3]:
        add(e["path"], f"Giriş noktası: {e['reason']}. Uygulama buradan başlar ve diğer parçaları buradan çağırır.", "entry")

    layer_of = arch["_layer_of"]
    in_deg = arch["_in_degree"]
    for layer in LAYER_READING_ORDER:
        members = sorted((p for p, lv in layer_of.items() if lv == layer), key=lambda p: (-in_deg.get(p, 0), p.count("/"), p))
        for p in members[:2 if layer in ("service", "api", "data") else 1]:
            used_by = in_deg.get(p, 0)
            extra = f" {used_by} dosya bu dosyayı kullanıyor." if used_by >= 2 else ""
            add(p, LAYER_REASON[layer] + extra, layer)
        if len(order) >= 11:
            break
    return order[:11]


def build_guide(
    files: list[SourceFile],
    languages: list[dict],
    technologies: list[dict],
    arch: dict,
    package_jsons: dict[str, dict],
    deps_files: list[str],
    stats: dict,
) -> dict:
    tech_names = {t["name"] for t in technologies}
    # Örnek, doküman ve test klasörlerindeki adresler projenin kendisini tanımlamaz
    main_routes = [r for r in arch["routes"] if not is_auxiliary_path(r["file"])]
    ptype, ptype_text = detect_project_type(languages, tech_names, main_routes, files)

    lang_text = ", ".join(f"{l['name']} (%{l['percent']:.0f})" for l in languages[:3]) or "tespit edilemeyen diller"
    parts = [
        f"{ptype_text}",
        f"Kodun büyük kısmı {lang_text} ile yazılmış; toplam {stats['code_files']} kod dosyası ve yaklaşık {stats['code_lines']:,} satır kod var.".replace(f"{stats['code_lines']:,}", f"{stats['code_lines']:,}".replace(",", ".")),
    ]
    api_routes = [r for r in main_routes if r["method"] not in ("PAGE",)]
    pages = [r for r in main_routes if r["method"] == "PAGE"]
    if api_routes:
        parts.append(f"Dışarıya {len(api_routes)} API endpoint'i açıyor.")
    if pages:
        parts.append(f"Arayüzde {len(pages)} sayfa tanımlı.")
    if arch["entry_points"]:
        parts.append(f"Okumaya {arch['entry_points'][0]['path']} dosyasından başlayabilirsiniz.")

    concepts = []
    keys = ["import", "dependency"]
    if api_routes:
        keys.append("endpoint")
    if any(t["category"] == "database" for t in technologies):
        keys += ["orm", "migration"] if "Alembic" in tech_names or "Prisma" in tech_names else ["orm"]
    if tech_names & {"React", "Next.js", "Vue", "Svelte", "Angular", "Nuxt"}:
        keys += ["component", "state"]
    if any(PurePosixPath(f.path).name.lower().startswith(".env") for f in files):
        keys.append("env")
    if tech_names & {"Docker", "Docker Compose"}:
        keys.append("container")
    if tech_names & {"GitHub Actions", "GitLab CI"}:
        keys.append("ci")
    for k in dict.fromkeys(keys):
        term, desc = CONCEPTS[k]
        concepts.append({"term": term, "description": desc})

    readme = _readme(files)
    return {
        "project_type": ptype,
        "summary": " ".join(parts),
        "readme_excerpt": readme_excerpt(readme),
        "readme_path": readme.path if readme else None,
        "reading_order": reading_order(files, arch, deps_files),
        "run_steps": run_steps(files, package_jsons, arch["files"], tech_names),
        "concepts": concepts,
    }
