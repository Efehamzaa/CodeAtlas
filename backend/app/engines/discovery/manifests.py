"""Bağımlılık dosyalarını (requirements.txt, pyproject.toml, package.json, Pipfile...) ayrıştırır."""

import json
import re
from dataclasses import asdict, dataclass

try:
    import tomllib  # Python 3.11+
except ImportError:  # pragma: no cover
    import toml as tomllib  # type: ignore

from app.services.scanner import SourceFile


@dataclass
class Dependency:
    name: str
    ecosystem: str  # "PyPI" | "npm" (OSV ekosistem adlarıyla aynı)
    version: str | None  # kesin sürüm biliniyorsa
    spec: str | None  # dosyada yazan ifade, ör. ">=2.0" veya "^18.2.0"
    source_file: str
    is_dev: bool = False
    exact: bool = False  # sürüm kilit dosyasından veya '==' ile kesin olarak biliniyor mu
    auxiliary: bool = False  # örnek/doküman/test klasöründeki bir manifestten geliyor

    def key(self) -> tuple[str, str]:
        return (self.ecosystem, normalize_name(self.name, self.ecosystem))

    def to_dict(self) -> dict:
        return asdict(self)


_REQ_LINE = re.compile(
    r"^(?P<name>[A-Za-z0-9][A-Za-z0-9._-]*)\s*(?:\[[^\]]*\])?\s*(?P<spec>(?:[=<>!~]=?|===)\s*[^;#\s]+(?:\s*,\s*[=<>!~]=?\s*[^;#\s,]+)*)?"
)
_PEP508 = re.compile(r"^\s*(?P<name>[A-Za-z0-9][A-Za-z0-9._-]*)\s*(?:\[[^\]]*\])?\s*(?:\(?\s*(?P<spec>[^;]*?)\s*\)?)?\s*(?:;.*)?$")
_EXACT = re.compile(r"^\s*===?\s*([0-9][0-9A-Za-z.\-+]*)\s*$")
_NPM_BASE = re.compile(r"^[\^~=v]*\s*([0-9]+(?:\.[0-9]+){0,2}(?:-[0-9A-Za-z.\-]+)?)$")


def normalize_name(name: str, ecosystem: str) -> str:
    if ecosystem == "PyPI":
        return re.sub(r"[-_.]+", "-", name).lower()
    return name.lower()


def _exact_pypi(spec: str | None) -> str | None:
    if not spec:
        return None
    m = _EXACT.match(spec)
    return m.group(1) if m else None


def npm_base_version(spec: str | None) -> str | None:
    """'^18.2.0' gibi bir aralıktan en düşük karşılanan sürümü çıkarır."""
    if not spec:
        return None
    m = _NPM_BASE.match(spec.strip())
    if not m:
        return None
    version = m.group(1)
    while version.count(".") < 2 and "-" not in version:
        version += ".0"
    return version


def parse_requirements(content: str, source: str, is_dev: bool = False) -> list[Dependency]:
    deps = []
    for raw in content.splitlines():
        line = raw.split(" #", 1)[0].strip()
        if not line or line.startswith(("#", "-", "git+", "http:", "https:", ".")):
            continue
        m = _REQ_LINE.match(line)
        if not m:
            continue
        spec = (m.group("spec") or "").replace(" ", "") or None
        deps.append(Dependency(m.group("name"), "PyPI", _exact_pypi(spec), spec, source, is_dev))
    return deps


def parse_pyproject(content: str, source: str) -> list[Dependency]:
    try:
        data = tomllib.loads(content)
    except Exception:
        return []
    deps: list[Dependency] = []

    def add_pep508(items, dev=False):
        for item in items or []:
            if not isinstance(item, str):
                continue
            m = _PEP508.match(item)
            if m:
                spec = (m.group("spec") or "").replace(" ", "") or None
                deps.append(Dependency(m.group("name"), "PyPI", _exact_pypi(spec), spec, source, dev))

    project = data.get("project", {})
    add_pep508(project.get("dependencies"))
    for group in (project.get("optional-dependencies") or {}).values():
        add_pep508(group, dev=True)
    for group in (data.get("dependency-groups") or {}).values():
        add_pep508(group, dev=True)

    poetry = data.get("tool", {}).get("poetry", {})
    sections = [(poetry.get("dependencies", {}), False), (poetry.get("dev-dependencies", {}), True)]
    for group in (poetry.get("group") or {}).values():
        sections.append((group.get("dependencies", {}), True))
    for table, dev in sections:
        for name, info in (table or {}).items():
            if name.lower() == "python":
                continue
            spec = info if isinstance(info, str) else (info.get("version") if isinstance(info, dict) else None)
            exact = spec if spec and re.match(r"^[0-9][0-9A-Za-z.\-+]*$", spec) else _exact_pypi(spec)
            deps.append(Dependency(name, "PyPI", exact, spec, source, dev))
    return deps


def parse_pipfile(content: str, source: str) -> list[Dependency]:
    try:
        data = tomllib.loads(content)
    except Exception:
        return []
    deps = []
    for section, dev in (("packages", False), ("dev-packages", True)):
        for name, info in (data.get(section) or {}).items():
            spec = info if isinstance(info, str) else (info.get("version") if isinstance(info, dict) else None)
            spec = None if spec == "*" else spec
            deps.append(Dependency(name, "PyPI", _exact_pypi(spec), spec, source, dev))
    return deps


def parse_package_json(content: str, source: str) -> tuple[list[Dependency], dict]:
    try:
        data = json.loads(content)
    except (json.JSONDecodeError, ValueError):
        return [], {}
    if not isinstance(data, dict):
        return [], {}
    deps = []
    for section, dev in (("dependencies", False), ("devDependencies", True), ("peerDependencies", False)):
        table = data.get(section) or {}
        if not isinstance(table, dict):
            continue
        for name, spec in table.items():
            spec = spec if isinstance(spec, str) else None
            deps.append(Dependency(name, "npm", None, spec, source, dev))
    return deps, data


def apply_package_lock(deps: list[Dependency], lock_content: str, manifest_dir: str) -> None:
    """package-lock.json varsa doğrudan bağımlılıkların gerçek kurulu sürümlerini kullan."""
    try:
        lock = json.loads(lock_content)
    except (json.JSONDecodeError, ValueError):
        return
    packages = lock.get("packages") or {}
    legacy = lock.get("dependencies") or {}
    for dep in deps:
        if dep.ecosystem != "npm" or not dep.source_file.startswith(manifest_dir):
            continue
        entry = packages.get(f"node_modules/{dep.name}") or legacy.get(dep.name)
        if isinstance(entry, dict) and isinstance(entry.get("version"), str):
            dep.version = entry["version"]


AUX_DIRS = {"example", "examples", "sample", "samples", "demo", "demos", "docs", "doc", "test", "tests", "fixtures", "benchmarks", "playground"}


def is_auxiliary_path(path: str) -> bool:
    return any(part.lower() in AUX_DIRS for part in path.split("/")[:-1])


def collect_dependencies(files: list[SourceFile]) -> tuple[list[Dependency], dict[str, dict]]:
    """Tüm manifestleri okur. Bağımlılık listesini ve package.json içeriklerini (yol -> veri) döner."""
    deps: list[Dependency] = []
    package_jsons: dict[str, dict] = {}
    locks: dict[str, str] = {}

    for f in files:
        if f.content is None or "/node_modules/" in f"/{f.path}":
            continue
        name = f.name.lower()
        directory = f.path[: -len(f.name)]
        if re.match(r"^requirements([-_.][\w.-]*)?\.(txt|in)$", name):
            deps += parse_requirements(f.content, f.path, is_dev=any(k in name for k in ("dev", "test", "lint", "doc")))
        elif name == "pyproject.toml":
            deps += parse_pyproject(f.content, f.path)
        elif name == "pipfile":
            deps += parse_pipfile(f.content, f.path)
        elif name == "package.json":
            parsed, data = parse_package_json(f.content, f.path)
            deps += parsed
            if data:
                package_jsons[f.path] = data
        elif name == "package-lock.json":
            locks[directory] = f.content

    for directory, content in locks.items():
        apply_package_lock(deps, content, directory)
    for dep in deps:
        if is_auxiliary_path(dep.source_file):
            dep.auxiliary = True
            dep.is_dev = True  # risk skorunda üretim bağımlılığı kadar ağır sayılmaz
        dep.exact = dep.version is not None
        if dep.ecosystem == "npm" and not dep.version:
            # Aralıktan tahmin edilen en düşük sürüm: zafiyet eşleşmesi "olası" kabul edilir
            dep.version = npm_base_version(dep.spec)

    # Aynı paket birden çok dosyada geçiyorsa ilkini tut (kesin sürümü olanı tercih et)
    unique: dict[tuple[str, str], Dependency] = {}
    for dep in deps:
        existing = unique.get(dep.key())
        if existing is None or (existing.auxiliary and not dep.auxiliary) or (
            existing.auxiliary == dep.auxiliary and not existing.version and dep.version
        ):
            unique[dep.key()] = dep
    return list(unique.values()), package_jsons
