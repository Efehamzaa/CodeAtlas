"""Depoyu tek geçişte dolaşıp analiz motorlarının ortak kullandığı dosya listesini üretir."""

import os
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath

from app.core.config import settings

IGNORE_DIRS = {
    ".git", ".hg", ".svn", ".venv", "venv", "env", "__pycache__", "node_modules", "bower_components",
    ".idea", ".vscode", "dist", "build", ".next", ".nuxt", "out", "coverage", ".pytest_cache",
    ".mypy_cache", ".tox", "target", "vendor", ".gradle", ".terraform", "site-packages", ".turbo",
    ".cache", ".parcel-cache", "Pods",
}

LANGUAGES: dict[str, str] = {
    ".py": "Python", ".pyi": "Python", ".ipynb": "Jupyter",
    ".js": "JavaScript", ".mjs": "JavaScript", ".cjs": "JavaScript", ".jsx": "JavaScript",
    ".ts": "TypeScript", ".tsx": "TypeScript", ".mts": "TypeScript", ".cts": "TypeScript",
    ".java": "Java", ".kt": "Kotlin", ".kts": "Kotlin", ".scala": "Scala",
    ".go": "Go", ".rs": "Rust", ".rb": "Ruby", ".php": "PHP",
    ".cs": "C#", ".fs": "F#", ".vb": "Visual Basic",
    ".c": "C", ".h": "C", ".cpp": "C++", ".cc": "C++", ".hpp": "C++", ".cxx": "C++",
    ".swift": "Swift", ".m": "Objective-C", ".dart": "Dart", ".lua": "Lua", ".r": "R",
    ".sh": "Shell", ".bash": "Shell", ".zsh": "Shell", ".ps1": "PowerShell",
    ".sql": "SQL", ".html": "HTML", ".htm": "HTML", ".css": "CSS", ".scss": "SCSS", ".sass": "SCSS",
    ".less": "CSS", ".vue": "Vue", ".svelte": "Svelte",
    ".json": "JSON", ".yml": "YAML", ".yaml": "YAML", ".toml": "TOML", ".ini": "INI", ".cfg": "INI",
    ".xml": "XML", ".md": "Markdown", ".mdx": "Markdown", ".rst": "reStructuredText", ".txt": "Text",
    ".tf": "Terraform", ".proto": "Protobuf", ".graphql": "GraphQL", ".gql": "GraphQL",
}

SPECIAL_FILENAMES: dict[str, str] = {
    "dockerfile": "Docker", "makefile": "Makefile", "procfile": "Procfile", "jenkinsfile": "Groovy",
    "gemfile": "Ruby", "rakefile": "Ruby", "vagrantfile": "Ruby",
}

# Satır sayısı ve dil dağılımı için "gerçek kod" sayılan diller
CODE_LANGUAGES = {
    "Python", "JavaScript", "TypeScript", "Java", "Kotlin", "Scala", "Go", "Rust", "Ruby", "PHP",
    "C#", "F#", "Visual Basic", "C", "C++", "Swift", "Objective-C", "Dart", "Lua", "R", "Shell",
    "PowerShell", "SQL", "HTML", "CSS", "SCSS", "Vue", "Svelte", "Jupyter", "Terraform", "Docker",
    "Groovy", "Makefile", "GraphQL", "Protobuf",
}

BINARY_EXTENSIONS = {
    ".png", ".jpg", ".jpeg", ".gif", ".bmp", ".ico", ".webp", ".avif", ".tif", ".tiff", ".psd",
    ".mp3", ".mp4", ".wav", ".ogg", ".webm", ".mov", ".avi", ".flac",
    ".zip", ".gz", ".tgz", ".bz2", ".xz", ".7z", ".rar", ".tar", ".jar", ".war",
    ".exe", ".dll", ".so", ".dylib", ".bin", ".o", ".a", ".class", ".pyc", ".pyd", ".wasm",
    ".woff", ".woff2", ".ttf", ".otf", ".eot", ".pdf", ".doc", ".docx", ".xls", ".xlsx", ".ppt", ".pptx",
    ".db", ".sqlite", ".sqlite3", ".parquet", ".pkl", ".npy", ".npz", ".h5", ".onnx", ".pt", ".ckpt",
}

# Bu dosyalar okunur ama güvenlik desen taramasında gürültü ürettiği için atlanır
LOCK_FILES = {
    "package-lock.json", "yarn.lock", "pnpm-lock.yaml", "poetry.lock", "pipfile.lock", "cargo.lock",
    "composer.lock", "gemfile.lock", "go.sum", "uv.lock", "bun.lockb",
}


@dataclass
class SourceFile:
    path: str  # depo köküne göre, "/" ayraçlı
    abs_path: str
    size: int
    language: str | None
    extension: str
    is_binary: bool
    content: str | None = None
    lines: int = 0
    is_test: bool = False
    minified: bool = False

    @property
    def name(self) -> str:
        return PurePosixPath(self.path).name

    @property
    def is_code(self) -> bool:
        return self.language in CODE_LANGUAGES


@dataclass
class ScanResult:
    files: list[SourceFile] = field(default_factory=list)
    skipped_large: int = 0
    skipped_symlinks: int = 0
    truncated: bool = False

    def by_path(self) -> dict[str, SourceFile]:
        return {f.path: f for f in self.files}


def detect_language(name: str) -> str | None:
    lower = name.lower()
    if lower in SPECIAL_FILENAMES:
        return SPECIAL_FILENAMES[lower]
    if lower.startswith("dockerfile"):
        return "Docker"
    return LANGUAGES.get(Path(lower).suffix)


def is_test_path(path: str) -> bool:
    p = path.lower()
    parts = p.split("/")
    name = parts[-1]
    if any(seg in {"test", "tests", "__tests__", "spec", "specs", "testing", "fixtures", "e2e"} for seg in parts[:-1]):
        return True
    return (
        name.startswith("test_")
        or name.endswith("_test.py")
        or ".test." in name
        or ".spec." in name
        or name.endswith("_test.go")
        or name == "conftest.py"
    )


def _decode(raw: bytes) -> str | None:
    if b"\x00" in raw[:8000]:
        return None
    if raw.startswith(b"\xef\xbb\xbf"):
        return raw[3:].decode("utf-8", errors="replace")
    if raw.startswith((b"\xff\xfe", b"\xfe\xff")):
        return raw.decode("utf-16", errors="replace")
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError:
        return raw.decode("latin-1", errors="replace")


def scan_repository(root: str) -> ScanResult:
    result = ScanResult()
    max_bytes = settings.MAX_FILE_SIZE_KB * 1024
    root_path = os.path.realpath(root)

    for current, dirs, files in os.walk(root_path, followlinks=False):
        # Gizli/üretilmiş klasörleri ve sembolik linkleri atla; sıralama çıktıyı deterministik yapar
        dirs[:] = sorted(
            d for d in dirs
            if d not in IGNORE_DIRS and not d.endswith(".egg-info") and not os.path.islink(os.path.join(current, d))
        )
        for name in sorted(files):
            abs_path = os.path.join(current, name)
            if os.path.islink(abs_path):
                # Depodaki bir link sunucudaki başka bir dosyayı (ör. /etc/passwd) gösterebilir: asla takip etme
                result.skipped_symlinks += 1
                continue
            if len(result.files) >= settings.MAX_FILES:
                result.truncated = True
                return result

            rel = os.path.relpath(abs_path, root_path).replace(os.sep, "/")
            ext = Path(name).suffix.lower()
            try:
                size = os.path.getsize(abs_path)
            except OSError:
                continue

            sf = SourceFile(
                path=rel,
                abs_path=abs_path,
                size=size,
                language=detect_language(name),
                extension=ext,
                is_binary=ext in BINARY_EXTENSIONS,
                is_test=is_test_path(rel),
            )

            if not sf.is_binary:
                if size > max_bytes:
                    result.skipped_large += 1
                else:
                    try:
                        with open(abs_path, "rb") as fh:
                            text = _decode(fh.read())
                    except OSError:
                        text = None
                    if text is None:
                        sf.is_binary = True
                    else:
                        sf.content = text
                        sf.lines = text.count("\n") + (1 if text and not text.endswith("\n") else 0)
                        longest = max((len(line) for line in text.splitlines()[:50]), default=0)
                        sf.minified = longest > 1000 or ".min." in name.lower()
            result.files.append(sf)
    return result
