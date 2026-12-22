"""Tek tek kaynak dosyalarından yapısal bilgi (import, sınıf, fonksiyon, endpoint) çıkarır."""

import ast
import re
from dataclasses import asdict, dataclass, field

from app.services.scanner import SourceFile

MAX_SYMBOLS = 60


@dataclass
class ImportRef:
    module: str  # yazıldığı gibi: "app.services.x", "./utils", "react"
    line: int
    level: int = 0  # Python göreli import seviyesi (from .. import x -> 2)
    names: list[str] = field(default_factory=list)


@dataclass
class Symbol:
    name: str
    kind: str  # class | function | component | method
    line: int
    detail: str | None = None  # imza, üst sınıflar, dokümantasyonun ilk satırı


@dataclass
class Route:
    method: str
    path: str
    handler: str
    line: int
    file: str = ""


@dataclass
class FileInfo:
    path: str
    language: str
    lines: int
    docstring: str | None = None
    imports: list[ImportRef] = field(default_factory=list)
    symbols: list[Symbol] = field(default_factory=list)
    routes: list[Route] = field(default_factory=list)
    entry_signals: list[str] = field(default_factory=list)
    parse_error: bool = False

    def to_dict(self) -> dict:
        d = asdict(self)
        d["imports"] = [i.module if not i.level else "." * i.level + i.module for i in self.imports][:MAX_SYMBOLS]
        d["symbols"] = d["symbols"][:MAX_SYMBOLS]
        return d


# --------------------------------------------------------------------------- Python

def _first_line(doc: str | None) -> str | None:
    if not doc:
        return None
    for line in doc.strip().splitlines():
        line = line.strip()
        if line:
            return line[:200]
    return None


def _unparse(node) -> str:
    try:
        return ast.unparse(node)
    except Exception:
        return "?"


def parse_python(f: SourceFile) -> tuple[FileInfo, ast.AST | None]:
    info = FileInfo(f.path, "Python", f.lines)
    try:
        tree = ast.parse(f.content or "")
    except (SyntaxError, ValueError):
        info.parse_error = True
        return info, None

    info.docstring = _first_line(ast.get_docstring(tree))

    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                info.imports.append(ImportRef(alias.name, node.lineno))
        elif isinstance(node, ast.ImportFrom):
            info.imports.append(ImportRef(node.module or "", node.lineno, node.level, [a.name for a in node.names]))

    for node in tree.body:
        if isinstance(node, ast.ClassDef):
            bases = ", ".join(_unparse(b) for b in node.bases)
            methods = [n.name for n in node.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))]
            detail = _first_line(ast.get_docstring(node)) or (f"Miras: {bases}" if bases else None)
            info.symbols.append(Symbol(node.name, "class", node.lineno, detail))
            for m in methods[:12]:
                if not m.startswith("__") or m == "__init__":
                    info.symbols.append(Symbol(f"{node.name}.{m}", "method", next(
                        n.lineno for n in node.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name == m)))
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            args = ", ".join(a.arg for a in node.args.args)
            prefix = "async " if isinstance(node, ast.AsyncFunctionDef) else ""
            detail = _first_line(ast.get_docstring(node)) or f"{prefix}def {node.name}({args})"
            info.symbols.append(Symbol(node.name, "function", node.lineno, detail))
            _python_routes(node, info)
        elif isinstance(node, ast.If) and _is_main_guard(node):
            info.entry_signals.append("if __name__ == \"__main__\" bloğu var")
        elif isinstance(node, ast.Assign) and isinstance(node.value, ast.Call):
            callee = _unparse(node.value.func)
            if callee in {"FastAPI", "fastapi.FastAPI"}:
                info.entry_signals.append("FastAPI uygulaması burada oluşturuluyor")
            elif callee in {"Flask", "flask.Flask"}:
                info.entry_signals.append("Flask uygulaması burada oluşturuluyor")
            elif callee in {"get_asgi_application", "get_wsgi_application"}:
                info.entry_signals.append("Django sunucu giriş noktası")
    # Sınıf içindeki endpoint'ler (ör. Django REST ViewSet'leri burada sayılmaz; FastAPI sınıf tabanlı router'lar nadir)
    return info, tree


def _is_main_guard(node: ast.If) -> bool:
    t = node.test
    return (
        isinstance(t, ast.Compare)
        and isinstance(t.left, ast.Name) and t.left.id == "__name__"
        and any(isinstance(c, ast.Constant) and c.value == "__main__" for c in t.comparators)
    )


_HTTP = {"get", "post", "put", "patch", "delete", "head", "options"}


def _python_routes(node: ast.FunctionDef | ast.AsyncFunctionDef, info: FileInfo):
    for dec in node.decorator_list:
        if not (isinstance(dec, ast.Call) and isinstance(dec.func, ast.Attribute)):
            continue
        attr = dec.func.attr
        path = dec.args[0].value if dec.args and isinstance(dec.args[0], ast.Constant) and isinstance(dec.args[0].value, str) else None
        if path is None:
            continue
        if attr in _HTTP:
            info.routes.append(Route(attr.upper(), path, node.name, node.lineno, info.path))
        elif attr in {"route", "api_route"}:
            methods = None
            for kw in dec.keywords:
                if kw.arg == "methods" and isinstance(kw.value, (ast.List, ast.Tuple)):
                    methods = [e.value for e in kw.value.elts if isinstance(e, ast.Constant)]
            for m in methods or ["GET"]:
                info.routes.append(Route(str(m).upper(), path, node.name, node.lineno, info.path))


def python_router_prefixes(tree: ast.AST) -> list[str]:
    """APIRouter(prefix="/x") tanımlarındaki önekleri döner."""
    out = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and _unparse(node.func).endswith(("APIRouter", "Blueprint")):
            for kw in node.keywords:
                if kw.arg in {"prefix", "url_prefix"} and isinstance(kw.value, ast.Constant) and isinstance(kw.value.value, str):
                    out.append(kw.value.value)
    return out


# --------------------------------------------------------------------------- JavaScript / TypeScript

_JS_IMPORT = re.compile(
    r"""(?:^|[\s;])(?:import\s+(?:type\s+)?(?:[\w*{}\s,$]+?\s+from\s+)?|export\s+(?:type\s+)?[\w*{}\s,$]+?\s+from\s+)['"]([^'"\n]+)['"]"""
)
_JS_REQUIRE = re.compile(r"""\b(?:require|import)\s*\(\s*['"]([^'"\n]+)['"]\s*\)""")
_JS_FUNC = re.compile(r"^\s*export\s+(default\s+)?(?:async\s+)?function\s*\*?\s*([A-Za-z_$][\w$]*)\s*\(", re.M)
_JS_CONST = re.compile(r"^\s*export\s+(?:const|let|var)\s+([A-Za-z_$][\w$]*)\s*(?::[^=]+)?=\s*(async\s*)?(\(|function|[A-Za-z_$][\w$]*\s*=>)?", re.M)
_JS_CLASS = re.compile(r"^\s*(?:export\s+(?:default\s+)?)?(?:abstract\s+)?class\s+([A-Za-z_$][\w$]*)(?:\s+extends\s+([\w$.]+))?", re.M)
_JS_INTERFACE = re.compile(r"^\s*export\s+(?:interface|type)\s+([A-Za-z_$][\w$]*)", re.M)
_JS_ROUTE = re.compile(r"""\b(?:app|router|server|api|route[rs]?)\.(get|post|put|patch|delete|all)\s*\(\s*['"`]([^'"`]+)['"`]""", re.I)
_JS_DOC = re.compile(r"^\s*/\*\*?\s*\n?\s*\*?\s*([^\n*][^\n]*)")
_NEXT_HANDLER = re.compile(r"^\s*export\s+(?:async\s+)?(?:function|const)\s+(GET|POST|PUT|PATCH|DELETE|HEAD|OPTIONS)\b", re.M)


def _line_of(content: str, index: int) -> int:
    return content.count("\n", 0, index) + 1


def parse_javascript(f: SourceFile) -> FileInfo:
    content = f.content or ""
    info = FileInfo(f.path, f.language or "JavaScript", f.lines)
    if f.minified:
        return info
    doc = _JS_DOC.match(content)
    if doc and content.lstrip().startswith("/*"):
        info.docstring = doc.group(1).strip()[:200]

    seen = set()
    for pattern in (_JS_IMPORT, _JS_REQUIRE):
        for m in pattern.finditer(content):
            mod = m.group(1)
            if mod not in seen:
                seen.add(mod)
                info.imports.append(ImportRef(mod, _line_of(content, m.start(1))))

    is_component_file = f.extension in {".jsx", ".tsx"}
    for m in _JS_FUNC.finditer(content):
        name = m.group(2)
        kind = "component" if is_component_file and name[:1].isupper() else "function"
        info.symbols.append(Symbol(name, kind, _line_of(content, m.start()), "varsayılan dışa aktarım" if m.group(1) else None))
    for m in _JS_CONST.finditer(content):
        name = m.group(1)
        is_fn = bool(m.group(3) or m.group(2))
        kind = "component" if is_component_file and name[:1].isupper() and is_fn else ("function" if is_fn else "constant")
        if kind != "constant" or name.startswith("use"):
            info.symbols.append(Symbol(name, kind, _line_of(content, m.start())))
    for m in _JS_CLASS.finditer(content):
        info.symbols.append(Symbol(m.group(1), "class", _line_of(content, m.start()), f"Miras: {m.group(2)}" if m.group(2) else None))
    for m in _JS_INTERFACE.finditer(content):
        info.symbols.append(Symbol(m.group(1), "type", _line_of(content, m.start())))
    info.symbols.sort(key=lambda s: s.line)

    for m in _JS_ROUTE.finditer(content):
        info.routes.append(Route(m.group(1).upper(), m.group(2), "(anonim)", _line_of(content, m.start()), f.path))

    # Next.js App Router: app/**/page.tsx bir sayfa, app/**/route.ts bir API endpoint'idir
    p = f.path
    parts = p.split("/")
    if "app" in parts and parts[-1].split(".")[0] in {"page", "route"} and f.extension in {".js", ".jsx", ".ts", ".tsx"}:
        idx = len(parts) - 1 - parts[::-1].index("app")
        segs = [s for s in parts[idx + 1:-1] if not (s.startswith("(") and s.endswith(")")) and not s.startswith("@")]
        url = "/" + "/".join(segs)
        if parts[-1].startswith("page."):
            info.routes.append(Route("PAGE", url, "sayfa bileşeni", 1, p))
        else:
            for m in _NEXT_HANDLER.finditer(content):
                info.routes.append(Route(m.group(1), url, m.group(1), _line_of(content, m.start()), p))
    elif "pages" in parts and f.extension in {".js", ".jsx", ".ts", ".tsx"} and not parts[-1].startswith("_"):
        idx = len(parts) - 1 - parts[::-1].index("pages")
        segs = parts[idx + 1:]
        segs[-1] = segs[-1].rsplit(".", 1)[0]
        if segs[-1] == "index":
            segs = segs[:-1]
        url = "/" + "/".join(segs)
        info.routes.append(Route("API" if segs[:1] == ["api"] else "PAGE", url, "sayfa", 1, p))

    if re.search(r"\b(?:express|fastify|Koa)\s*\(\s*\)", content) and re.search(r"\.listen\s*\(", content):
        info.entry_signals.append("Sunucu burada başlatılıyor (listen)")
    if re.search(r"createRoot\s*\(|ReactDOM\.render\s*\(", content):
        info.entry_signals.append("React uygulaması burada sayfaya bağlanıyor")
    if re.search(r"createApp\s*\(", content) and ".mount(" in content:
        info.entry_signals.append("Vue uygulaması burada başlatılıyor")
    return info
