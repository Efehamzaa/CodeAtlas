"""Python kodunu AST (soyut sözdizimi ağacı) üzerinden inceleyerek güvensiz kalıpları bulur.

Regex yerine AST kullanmak; yorum satırlarını, metin içindeki kelimeleri ve benzer adlı
değişkenleri yanlışlıkla işaretlemeyi önler.
"""

import ast
import re

from app.services.scanner import SourceFile

from .findings import Finding, clip

SQL_KEYWORDS = re.compile(r"(?i)\b(select|insert\s+into|update|delete\s+from|drop\s+table|create\s+table|alter\s+table)\b")
ROUTE_METHODS = {"get", "post", "put", "patch", "delete", "route", "api_route"}
AUTH_HINTS = ("user", "auth", "token", "current", "principal", "account", "session", "login", "permission", "security", "credential", "api_key", "apikey")


def _dotted(node: ast.AST) -> str:
    """ast.Attribute zincirini 'os.path.join' biçiminde metne çevirir."""
    parts = []
    while isinstance(node, ast.Attribute):
        parts.append(node.attr)
        node = node.value
    if isinstance(node, ast.Name):
        parts.append(node.id)
    return ".".join(reversed(parts))


def _kw(call: ast.Call, name: str) -> ast.expr | None:
    for kw in call.keywords:
        if kw.arg == name:
            return kw.value
    return None


def _is_true(node: ast.expr | None) -> bool:
    return isinstance(node, ast.Constant) and node.value is True


def _is_false(node: ast.expr | None) -> bool:
    return isinstance(node, ast.Constant) and node.value is False


def _is_dynamic_string(node: ast.expr) -> bool:
    """f-string, % biçimlendirme, + birleştirme veya .format() ile kurulmuş metin mi?"""
    if isinstance(node, ast.JoinedStr):
        return any(isinstance(v, ast.FormattedValue) for v in node.values)
    if isinstance(node, ast.BinOp) and isinstance(node.op, (ast.Add, ast.Mod)):
        return True
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "format":
        return True
    return False


def _string_text(node: ast.expr) -> str:
    """Dinamik bir metnin sabit parçalarını birleştirir (SQL anahtar kelimesi aramak için)."""
    out = []
    for child in ast.walk(node):
        if isinstance(child, ast.Constant) and isinstance(child.value, str):
            out.append(child.value)
    return " ".join(out)


class _Visitor(ast.NodeVisitor):
    def __init__(self, f: SourceFile, lines: list[str]):
        self.f = f
        self.lines = lines
        self.findings: list[Finding] = []
        self.dynamic_sql_vars: dict[str, int] = {}  # değişken adı -> atandığı satır

    def add(self, rule_id: str, node: ast.AST, detail: str | None = None, confidence: str = "high", severity: str | None = None):
        lineno = getattr(node, "lineno", None)
        snippet = clip(self.lines[lineno - 1]) if lineno and lineno <= len(self.lines) else None
        self.findings.append(Finding(
            rule_id, self.f.path, lineno, snippet, detail=detail, confidence=confidence,
            severity=severity, in_test=self.f.is_test,
        ))

    # --- Atamalar -----------------------------------------------------------
    def visit_Assign(self, node: ast.Assign):
        for target in node.targets:
            name = target.id if isinstance(target, ast.Name) else (target.attr if isinstance(target, ast.Attribute) else None)
            if not name:
                continue
            if name == "DEBUG" and _is_true(node.value):
                self.add("PY-DEBUG-ENABLED", node)
            if _is_dynamic_string(node.value) and SQL_KEYWORDS.search(_string_text(node.value)):
                self.dynamic_sql_vars[name] = node.lineno
        self.generic_visit(node)

    # --- Fonksiyon çağrıları -----------------------------------------------
    def visit_Call(self, node: ast.Call):
        name = _dotted(node.func) if isinstance(node.func, (ast.Attribute, ast.Name)) else ""
        short = name.rsplit(".", 1)[-1]

        if name in {"eval", "exec", "builtins.eval", "builtins.exec"}:
            # eval("1+1") gibi tamamen sabit argümanlar zararsızdır
            arg = node.args[0] if node.args else None
            if not (isinstance(arg, ast.Constant)):
                # exec(compile(kaynak, dosya, "exec")) genellikle bir yapılandırma/eklenti dosyasını bilerek
                # çalıştırma kalıbıdır (ör. Flask config.from_pyfile). Risklidir ama kullanıcı girdisi olma ihtimali düşüktür.
                if isinstance(arg, ast.Call) and _dotted(arg.func) == "compile":
                    self.add("PY-EVAL", node, confidence="medium",
                             detail=f"Çağrı: {short}(compile(...)). Büyük olasılıkla bir dosya bilerek çalıştırılıyor; "
                                    "o dosyanın içeriğini kimin kontrol ettiğini doğrulayın.")
                else:
                    self.add("PY-EVAL", node, detail=f"Çağrı: {short}().")
        elif name in {"os.system", "os.popen", "os.popen2", "os.popen3", "commands.getoutput", "os.spawnl", "os.spawnlp"}:
            self.add("PY-OS-COMMAND", node, detail=f"Çağrı: {name}().")
        elif name.startswith("subprocess.") and _is_true(_kw(node, "shell")):
            self.add("PY-SUBPROCESS-SHELL", node, detail=f"Çağrı: {name}(…, shell=True).")
        elif name in {"pickle.load", "pickle.loads", "cPickle.load", "cPickle.loads", "marshal.load", "marshal.loads", "dill.load", "dill.loads", "joblib.load", "pandas.read_pickle", "pd.read_pickle"}:
            self.add("PY-PICKLE", node, detail=f"Çağrı: {name}().", confidence="medium" if name.startswith(("joblib", "pd", "pandas")) else "high")
        elif name in {"yaml.load", "yaml.load_all"}:
            loader = _kw(node, "Loader") or (node.args[1] if len(node.args) > 1 else None)
            loader_name = _dotted(loader) if loader is not None else ""
            if not loader_name.endswith(("SafeLoader", "CSafeLoader", "BaseLoader")):
                self.add("PY-YAML-LOAD", node)
        elif name in {"hashlib.md5", "hashlib.sha1"} or (name == "hashlib.new" and node.args and isinstance(node.args[0], ast.Constant) and str(node.args[0].value).lower() in {"md5", "sha1"}):
            if not _is_false(_kw(node, "usedforsecurity")):
                self.add("PY-WEAK-HASH", node, detail=f"Çağrı: {name}().")
        elif name in {"tempfile.mktemp"}:
            self.add("PY-TEMPFILE", node)
        elif short in {"execute", "executemany", "executescript", "raw", "text"} and node.args:
            arg = node.args[0]
            if _is_dynamic_string(arg) and SQL_KEYWORDS.search(_string_text(arg)):
                self.add("PY-SQL-INJECTION", node, detail=f"Çağrı: {short}().")
            elif isinstance(arg, ast.Name) and arg.id in self.dynamic_sql_vars:
                self.add("PY-SQL-INJECTION", node, detail=f"'{arg.id}' değişkeni {self.dynamic_sql_vars[arg.id]}. satırda dinamik olarak oluşturulmuş.", confidence="medium")
        elif short in {"decode"} and name.split(".")[0] in {"jwt", "jose"}:
            opts = _kw(node, "options")
            disabled = _is_false(_kw(node, "verify"))
            if isinstance(opts, ast.Dict):
                for k, v in zip(opts.keys, opts.values):
                    if isinstance(k, ast.Constant) and k.value == "verify_signature" and _is_false(v):
                        disabled = True
            if disabled:
                self.add("PY-JWT-NO-VERIFY", node)

        # Anahtar kelime argümanlarına bakan kurallar
        verify = _kw(node, "verify")
        if _is_false(verify) and short in {"get", "post", "put", "patch", "delete", "head", "options", "request", "send", "Client", "AsyncClient", "stream", "urlopen"}:
            self.add("PY-TLS-VERIFY-OFF", node, detail=f"Çağrı: {name}(…, verify=False).")
        if short == "run" and _is_true(_kw(node, "debug")):
            self.add("PY-DEBUG-ENABLED", node, detail="app.run(debug=True)")
        host = _kw(node, "host")
        if short in {"run", "serve"} and isinstance(host, ast.Constant) and host.value == "0.0.0.0":
            self.add("PY-BIND-ALL", node)
        if short == "add_middleware" or short == "CORS":
            origins = _kw(node, "allow_origins") or _kw(node, "origins")
            if isinstance(origins, (ast.List, ast.Tuple)) and any(isinstance(e, ast.Constant) and e.value == "*" for e in origins.elts):
                creds = _is_true(_kw(node, "allow_credentials")) or _is_true(_kw(node, "supports_credentials"))
                self.add("PY-CORS-WILDCARD", node, severity="high" if creds else None,
                         detail="Kimlik bilgilerine (allow_credentials) de izin verildiği için risk daha yüksek." if creds else None)
            elif isinstance(origins, ast.Constant) and origins.value == "*":
                self.add("PY-CORS-WILDCARD", node)

        self.generic_visit(node)

    # --- Endpoint'ler (BOLA sezgisi) -----------------------------------------
    def _check_route(self, node: ast.FunctionDef | ast.AsyncFunctionDef):
        route_path = None
        for dec in node.decorator_list:
            if isinstance(dec, ast.Call) and isinstance(dec.func, ast.Attribute) and dec.func.attr in ROUTE_METHODS:
                if dec.args and isinstance(dec.args[0], ast.Constant) and isinstance(dec.args[0].value, str):
                    route_path = dec.args[0].value
                # Yönlendirici seviyesinde dependencies=[Depends(auth)] tanımlıysa güvenli say
                if _kw(dec, "dependencies") is not None:
                    return
        if not route_path:
            return
        params = re.findall(r"[{<](?:\w+:)?(\w+)[}>]", route_path)
        id_params = [p for p in params if p.lower() == "id" or p.lower().endswith("_id") or p.lower().endswith("id")]
        if not id_params:
            return
        all_args = node.args.args + node.args.kwonlyargs
        defaults = node.args.defaults + [d for d in node.args.kw_defaults if d is not None]
        # Yol parametrelerinin kendisi (ör. user_id) yetki kontrolü sayılmaz
        has_auth = any(any(h in a.arg.lower() for h in AUTH_HINTS) for a in all_args if a.arg not in params)
        for d in defaults:
            if isinstance(d, ast.Call) and _dotted(d.func).endswith(("Depends", "Security")):
                inner = d.args[0] if d.args else None
                inner_name = _dotted(inner) if inner is not None else ""
                if any(h in inner_name.lower() for h in AUTH_HINTS):
                    has_auth = True
        for dec in node.decorator_list:
            dec_name = _dotted(dec.func if isinstance(dec, ast.Call) else dec).lower()
            if any(h in dec_name for h in ("login_required", "auth", "permission", "jwt_required", "requires")):
                has_auth = True
        if not has_auth:
            self.add("PY-BOLA", node, detail=f"Endpoint: {route_path} → {node.name}()", confidence="low")

    def visit_FunctionDef(self, node):
        self._check_route(node)
        self.generic_visit(node)

    def visit_AsyncFunctionDef(self, node):
        self._check_route(node)
        self.generic_visit(node)


def scan_python(f: SourceFile, tree: ast.AST | None = None) -> list[Finding]:
    if f.content is None:
        return []
    if tree is None:
        try:
            tree = ast.parse(f.content)
        except (SyntaxError, ValueError):
            return []
    visitor = _Visitor(f, f.content.splitlines())
    visitor.visit(tree)
    return visitor.findings
