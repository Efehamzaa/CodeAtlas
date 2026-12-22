"""Dosyalar arası import ilişkilerinden mimari görünümler üretir:
dosya grafiği, klasör grafiği, katman diyagramı, klasör ağacı, giriş noktaları ve döngüsel bağımlılıklar.
"""

import posixpath
from collections import Counter, defaultdict
from pathlib import PurePosixPath

from app.services.scanner import SourceFile

from .code_parsers import FileInfo

JS_EXTS = [".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs", ".mts", ".cts", ".vue", ".svelte"]
MAX_GRAPH_NODES = 140
MAX_FOLDER_NODES = 36

# Katmanlar: (kimlik, ad, açıklama, yol parçası ipuçları)
LAYERS = [
    ("entry", "Giriş noktası", "Uygulamanın başladığı dosyalar. Okumaya buradan başlayın.", ()),
    ("ui", "Arayüz", "Kullanıcının gördüğü ekranlar, bileşenler ve arayüz durumu.",
     ("components", "component", "pages", "views", "screens", "layouts", "layout", "ui", "widgets", "hooks", "store", "stores", "styles", "templates", "public", "static", "app")),
    ("api", "API ve yönlendirme", "Dışarıdan gelen istekleri karşılayan endpoint'ler ve yönlendiriciler.",
     ("api", "apis", "routes", "router", "routers", "controllers", "controller", "endpoints", "handlers", "resolvers", "graphql", "urls", "middleware", "middlewares")),
    ("service", "İş mantığı", "Uygulamanın asıl işini yapan servisler ve motorlar.",
     ("services", "service", "usecases", "use_cases", "domain", "engines", "engine", "core", "logic", "jobs", "tasks", "workers", "features", "modules", "lib", "src", "internal", "pkg")),
    ("data", "Veri katmanı", "Veritabanı modelleri, şemalar ve veri erişimi.",
     ("models", "model", "schemas", "schema", "entities", "entity", "db", "database", "repositories", "repository", "migrations", "alembic", "prisma", "dto", "dao", "types")),
    ("config", "Yapılandırma", "Ayarlar, ortam değişkenleri ve altyapı dosyaları.",
     ("config", "configs", "settings", "conf", "env", "docker", "deploy", "infra", ".github", "scripts", "bin")),
    ("util", "Yardımcılar", "Birçok yerde kullanılan küçük yardımcı fonksiyonlar.",
     ("utils", "util", "helpers", "helper", "common", "shared", "tools", "constants")),
    ("test", "Testler", "Kodun doğru çalıştığını kontrol eden testler.", ()),
    ("other", "Diğer", "Belirli bir katmana atanamayan dosyalar.", ()),
]
LAYER_IDS = [lv[0] for lv in LAYERS]
LAYER_META = {lv[0]: {"id": lv[0], "label": lv[1], "description": lv[2]} for lv in LAYERS}

ENTRY_NAMES = {
    "main.py": "Python uygulamalarında genelde başlangıç dosyası",
    "app.py": "Python web uygulamalarında genelde başlangıç dosyası",
    "manage.py": "Django projesinin komut satırı giriş noktası",
    "wsgi.py": "Sunucunun uygulamayı yüklediği dosya",
    "asgi.py": "Sunucunun uygulamayı yüklediği dosya",
    "__main__.py": "python -m ile çalıştırıldığında başlayan dosya",
    "server.js": "Node.js sunucusunun başlangıç dosyası",
    "server.ts": "Node.js sunucusunun başlangıç dosyası",
    "index.js": "JavaScript projelerinde genelde başlangıç dosyası",
    "index.ts": "TypeScript projelerinde genelde başlangıç dosyası",
    "main.ts": "Uygulamanın başlangıç dosyası",
    "main.tsx": "React uygulamasının başlangıç dosyası",
    "main.jsx": "React uygulamasının başlangıç dosyası",
    "index.tsx": "React uygulamasının başlangıç dosyası",
    "index.jsx": "React uygulamasının başlangıç dosyası",
    "layout.tsx": "Next.js'te tüm sayfaları saran kök düzen",
    "layout.jsx": "Next.js'te tüm sayfaları saran kök düzen",
    "page.tsx": "Next.js'te bir sayfa",
    "main.go": "Go programının başlangıç dosyası",
}


def classify_layer(path: str, is_test: bool, is_entry: bool) -> str:
    if is_test:
        return "test"
    if is_entry:
        return "entry"
    parts = [p.lower() for p in PurePosixPath(path).parts[:-1]]
    name = PurePosixPath(path).stem.lower()
    # Dosya adı da güçlü bir ipucudur (config.py, models.py, routes.ts...)
    for layer_id, _label, _desc, hints in LAYERS:
        if name in hints or name.rstrip("s") in hints:
            if layer_id not in ("ui", "service"):  # "app", "lib", "src" gibi genel adları dosya adında sayma
                return layer_id
    # En derindeki klasör en belirleyicidir
    for part in reversed(parts):
        for layer_id, _label, _desc, hints in LAYERS:
            if part in hints and part not in ("src", "app", "lib"):
                return layer_id
    for part in reversed(parts):
        for layer_id, _label, _desc, hints in LAYERS:
            if part in hints:
                return layer_id
    return "other"


UI_EXTS = {".tsx", ".jsx", ".vue", ".svelte", ".css", ".scss", ".html"}


def classify(path: str, is_test: bool, is_entry: bool) -> str:
    layer = classify_layer(path, is_test, is_entry)
    # Arayüz dosyaları (ör. frontend/src/routes/*.tsx) "routes" klasöründe olsa da birer sayfadır
    if PurePosixPath(path).suffix in UI_EXTS and layer in {"api", "service", "other"}:
        return "ui"
    return layer


# --------------------------------------------------------------------------- import çözümleme

class Resolver:
    def __init__(self, code_paths: list[str], all_paths: set[str]):
        self.all_paths = all_paths
        self.py_index: dict[str, list[str]] = defaultdict(list)
        for p in code_paths:
            if not p.endswith(".py"):
                continue
            mod = p[:-3]
            if mod.endswith("/__init__"):
                mod = mod[: -len("/__init__")]
            parts = mod.split("/")
            for i in range(len(parts)):
                self.py_index[".".join(parts[i:])].append(p)
        self.alias_roots = sorted({
            posixpath.dirname(p) for p in all_paths
            if PurePosixPath(p).name in {"tsconfig.json", "jsconfig.json", "package.json"}
        }, key=len, reverse=True)

    @staticmethod
    def _closest(importer: str, candidates: list[str]) -> str:
        def common(c: str) -> int:
            return len(posixpath.commonprefix([importer, c]))
        return max(candidates, key=lambda c: (common(c), -len(c)))

    def python(self, importer: str, module: str, level: int, names: list[str]) -> list[str]:
        if level:
            base = posixpath.dirname(importer).split("/") if posixpath.dirname(importer) else []
            if level > 1:
                base = base[: len(base) - (level - 1)] if level - 1 <= len(base) else []
            full_parts = base + (module.split(".") if module else [])
            out = []
            for name in names or [""]:
                cands = (["/".join(full_parts + [name])] if name else []) + (["/".join(full_parts)] if full_parts else [])
                for cand in cands:
                    hit = next((p for p in (cand + ".py", cand + "/__init__.py") if p in self.all_paths and p != importer), None)
                    if hit:
                        out.append(hit)
                        break
            return out
        out = []
        for name in names or [""]:
            for key in ((f"{module}.{name}" if name else None), module):
                if key and key in self.py_index:
                    hit = self._closest(importer, self.py_index[key])
                    if hit != importer:
                        out.append(hit)
                    break
        return out

    def _try_js(self, base: str) -> str | None:
        base = posixpath.normpath(base)
        if base in self.all_paths and PurePosixPath(base).suffix:
            return base
        for ext in JS_EXTS:
            if base + ext in self.all_paths:
                return base + ext
        for ext in JS_EXTS:
            cand = f"{base}/index{ext}"
            if cand in self.all_paths:
                return cand
        # TypeScript'te "./x.js" yazılıp x.ts kastedilebilir
        stem, ext = posixpath.splitext(base)
        if ext in {".js", ".jsx", ".mjs"}:
            for e in (".ts", ".tsx", ".mts"):
                if stem + e in self.all_paths:
                    return stem + e
        return None

    def javascript(self, importer: str, spec: str) -> str | None:
        if spec.startswith("."):
            return self._try_js(posixpath.join(posixpath.dirname(importer), spec))
        if spec.startswith(("@/", "~/", "#/")):
            rest = spec[2:]
            roots = [r for r in self.alias_roots if importer.startswith(r + "/") or r == ""]
            for root in roots or self.alias_roots:
                for base in (posixpath.join(root, rest), posixpath.join(root, "src", rest)):
                    hit = self._try_js(base)
                    if hit:
                        return hit
        if spec.startswith("/"):
            return self._try_js(spec.lstrip("/"))
        return None


def external_package(spec: str) -> str | None:
    if spec.startswith((".", "/", "@/", "~/", "#/")) or ":" in spec:
        return None
    parts = spec.split("/")
    return "/".join(parts[:2]) if spec.startswith("@") else parts[0]


# --------------------------------------------------------------------------- yardımcı analizler

def find_cycles(nodes: list[str], adj: dict[str, set[str]], limit: int = 8) -> list[list[str]]:
    """Tarjan algoritmasıyla güçlü bağlı bileşenleri bulur; 2+ dosyalık her bileşen bir döngüdür."""
    index = {}
    low = {}
    stack: list[str] = []
    on_stack = set()
    result: list[list[str]] = []
    counter = [0]

    def strongconnect(v: str):
        # Özyineleme yerine açık yığın: büyük depolarda Python özyineleme sınırına takılmamak için
        work = [(v, iter(sorted(adj.get(v, ()))))]
        index[v] = low[v] = counter[0]
        counter[0] += 1
        stack.append(v)
        on_stack.add(v)
        while work:
            node, it = work[-1]
            advanced = False
            for w in it:
                if w not in index:
                    index[w] = low[w] = counter[0]
                    counter[0] += 1
                    stack.append(w)
                    on_stack.add(w)
                    work.append((w, iter(sorted(adj.get(w, ())))))
                    advanced = True
                    break
                elif w in on_stack:
                    low[node] = min(low[node], index[w])
            if advanced:
                continue
            work.pop()
            if work:
                parent = work[-1][0]
                low[parent] = min(low[parent], low[node])
            if low[node] == index[node]:
                comp = []
                while True:
                    w = stack.pop()
                    on_stack.discard(w)
                    comp.append(w)
                    if w == node:
                        break
                if len(comp) > 1:
                    result.append(sorted(comp))

    for n in nodes:
        if n not in index:
            strongconnect(n)
    result.sort(key=len)
    return result[:limit]


def build_tree(files: list[SourceFile], layer_of: dict[str, str], finding_counts: dict[str, dict]) -> dict:
    root = {"name": "/", "path": "", "type": "dir", "children": {}, "files": 0, "lines": 0}
    for f in files:
        parts = f.path.split("/")
        node = root
        node["files"] += 1
        node["lines"] += f.lines
        for i, part in enumerate(parts[:-1]):
            child = node["children"].get(part)
            if child is None:
                child = {"name": part, "path": "/".join(parts[: i + 1]), "type": "dir", "children": {}, "files": 0, "lines": 0}
                node["children"][part] = child
            child["files"] += 1
            child["lines"] += f.lines
            node = child
        fc = finding_counts.get(f.path, {})
        node["children"][parts[-1]] = {
            "name": parts[-1], "path": f.path, "type": "file", "language": f.language,
            "lines": f.lines, "layer": layer_of.get(f.path), "findings": fc.get("count", 0),
            "max_severity": fc.get("max"),
        }

    def finalize(node: dict) -> dict:
        if node["type"] == "file":
            return node
        children = [finalize(c) for c in node["children"].values()]
        children.sort(key=lambda c: (c["type"] != "dir", c["name"].lower()))
        node["children"] = children
        node["findings"] = sum(c.get("findings", 0) for c in children)
        return node

    return finalize(root)


def _entry_rank(path: str, reason: str) -> tuple:
    """Uygulamayı gerçekten başlatan dosyalar önce, yardımcı script'ler sonra gelir."""
    strong = ("FastAPI", "Flask", "Django", "React", "Vue", "Sunucu")
    if any(k in reason for k in strong):
        tier = 0
    elif "package.json" in reason:
        tier = 1
    elif "__main__" in reason:
        tier = 3
    else:
        tier = 2
    parts = path.lower().split("/")
    if any(p in {"scripts", "script", "tools", "bin"} for p in parts[:-1]):
        tier += 3
    if any(p in {"examples", "example", "samples", "sample", "demo", "demos", "docs", "doc", "playground"} for p in parts[:-1]):
        tier += 6
    return (tier, path.count("/"), path)


def _folder_key(path: str, depth: int) -> str:
    parts = path.split("/")[:-1]
    return "/".join(parts[:depth]) or "(kök)"


# --------------------------------------------------------------------------- ana fonksiyon

def build_architecture(
    files: list[SourceFile],
    infos: dict[str, FileInfo],
    package_jsons: dict[str, dict],
    finding_counts: dict[str, dict],
) -> dict:
    all_paths = {f.path for f in files}
    by_path = {f.path: f for f in files}
    code_paths = sorted(infos)
    resolver = Resolver(code_paths, all_paths)

    adj: dict[str, set[str]] = defaultdict(set)
    external_usage: Counter = Counter()
    externals: dict[str, list[str]] = defaultdict(list)
    for path, info in infos.items():
        for imp in info.imports:
            ext = None
            if info.language == "Python":
                targets = resolver.python(path, imp.module, imp.level, imp.names)
                if not targets and not imp.level and imp.module:
                    ext = imp.module.split(".")[0]
            else:
                hit = resolver.javascript(path, imp.module)
                targets = [hit] if hit else []
                if not hit:
                    ext = external_package(imp.module)
            if ext:
                external_usage[ext] += 1
                if ext not in externals[path]:
                    externals[path].append(ext)
            for t in targets:
                if t in infos and t != path:
                    adj[path].add(t)

    in_deg: Counter = Counter()
    reverse: dict[str, set[str]] = defaultdict(set)
    for src, targets in adj.items():
        for t in targets:
            in_deg[t] += 1
            reverse[t].add(src)

    # ---- giriş noktaları
    entries: dict[str, str] = {}
    for path, info in infos.items():
        if info.entry_signals and not by_path[path].is_test:
            entries[path] = info.entry_signals[0]
    for pj_path, data in package_jsons.items():
        base = posixpath.dirname(pj_path)
        for field in ("main", "module"):
            target = data.get(field)
            if isinstance(target, str):
                hit = resolver._try_js(posixpath.join(base, target))
                if hit and hit in infos:
                    entries.setdefault(hit, f"package.json '{field}' alanında tanımlı")
    for path in code_paths:
        name = PurePosixPath(path).name
        depth = path.count("/")
        if name in ENTRY_NAMES and path not in entries and not by_path[path].is_test:
            if name == "page.tsx" and posixpath.dirname(path).split("/")[-1] != "app":
                continue  # yalnızca ana sayfa
            if name.startswith("index.") and depth > 2:
                continue
            if name == "layout.tsx" and posixpath.dirname(path).split("/")[-1] != "app":
                continue
            entries[path] = ENTRY_NAMES[name]

    layer_of = {
        p: classify(p, by_path[p].is_test, p in entries) for p in code_paths
    }

    # ---- dosya grafiği (diyagram için sınırlı)
    degree = {p: in_deg[p] + len(adj.get(p, ())) for p in code_paths}
    connected = [p for p in code_paths if degree[p] > 0 or p in entries]
    truncated = len(connected) > MAX_GRAPH_NODES
    if truncated:
        keep = set(sorted(connected, key=lambda p: (p not in entries, -degree[p]))[:MAX_GRAPH_NODES])
    else:
        keep = set(connected)
    nodes = []
    for p in sorted(keep):
        info = infos[p]
        fc = finding_counts.get(p, {})
        nodes.append({
            "id": p,
            "label": PurePosixPath(p).name,
            "folder": posixpath.dirname(p),
            "layer": layer_of[p],
            "language": info.language,
            "lines": info.lines,
            "in_degree": in_deg[p],
            "out_degree": len(adj.get(p, ())),
            "is_entry": p in entries,
            "findings": fc.get("count", 0),
            "max_severity": fc.get("max"),
            "summary": info.docstring,
        })
    edges = [{"source": s, "target": t} for s in sorted(adj) for t in sorted(adj[s]) if s in keep and t in keep]

    # ---- klasör grafiği: düğüm sayısı sınırı aşılmayacak en derin seviyede grupla
    depth = 1
    for d in range(1, 7):
        if len({_folder_key(p, d) for p in code_paths}) <= MAX_FOLDER_NODES:
            depth = d
        else:
            break
    folder_files: dict[str, list[str]] = defaultdict(list)
    for p in code_paths:
        folder_files[_folder_key(p, depth)].append(p)
    folder_edges: Counter = Counter()
    for s, targets in adj.items():
        for t in targets:
            a, b = _folder_key(s, depth), _folder_key(t, depth)
            if a != b:
                folder_edges[(a, b)] += 1
    folder_nodes = []
    for key, members in sorted(folder_files.items()):
        layer_counts = Counter(layer_of[m] for m in members)
        folder_nodes.append({
            "id": key,
            "label": key.split("/")[-1] if key != "(kök)" else key,
            "path": key,
            "files": len(members),
            "lines": sum(infos[m].lines for m in members),
            "layer": layer_counts.most_common(1)[0][0],
            "findings": sum(finding_counts.get(m, {}).get("count", 0) for m in members),
        })

    # ---- katman diyagramı
    layer_files: dict[str, list[str]] = defaultdict(list)
    for p, lid in layer_of.items():
        layer_files[lid].append(p)
    layer_edges: Counter = Counter()
    for s, targets in adj.items():
        for t in targets:
            if layer_of[s] != layer_of[t]:
                layer_edges[(layer_of[s], layer_of[t])] += 1
    layers = []
    for lid in LAYER_IDS:
        members = layer_files.get(lid)
        if not members:
            continue
        top = sorted(members, key=lambda m: (-in_deg[m], m))[:6]
        layers.append({**LAYER_META[lid], "count": len(members), "lines": sum(infos[m].lines for m in members), "top_files": top})

    # ---- endpoint'ler
    routes = []
    for p in code_paths:
        for r in infos[p].routes:
            routes.append({"method": r.method, "path": r.path, "handler": r.handler, "file": p, "line": r.line})
    routes.sort(key=lambda r: (r["path"], r["method"]))

    hubs = [
        {"path": p, "used_by": in_deg[p], "layer": layer_of[p], "summary": infos[p].docstring}
        for p in sorted(code_paths, key=lambda x: -in_deg[x])[:8] if in_deg[p] >= 2
    ]

    cycles = find_cycles(code_paths, adj)

    return {
        "tree": build_tree(files, layer_of, finding_counts),
        "file_graph": {"nodes": nodes, "edges": edges, "truncated": truncated, "total_nodes": len(connected)},
        "folder_graph": {
            "depth": depth,
            "nodes": folder_nodes,
            "edges": [{"source": a, "target": b, "weight": w} for (a, b), w in sorted(folder_edges.items())],
        },
        "layers": layers,
        "layer_edges": [{"source": a, "target": b, "weight": w} for (a, b), w in sorted(layer_edges.items())],
        "entry_points": [{"path": p, "reason": r} for p, r in sorted(entries.items(), key=lambda x: _entry_rank(*x))],
        "routes": routes,
        "hubs": hubs,
        "cycles": cycles,
        "external_usage": [{"name": n, "count": c} for n, c in external_usage.most_common(25)],
        "files": {p: {**infos[p].to_dict(), "layer": layer_of[p], "imports_local": sorted(adj.get(p, ())),
                      "imported_by": sorted(reverse.get(p, ())),
                      "imports_external": externals.get(p, [])[:30]} for p in code_paths},
        "_layer_of": layer_of,
        "_in_degree": dict(in_deg),
    }
