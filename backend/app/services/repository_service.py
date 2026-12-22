"""Uzak depoyu güvenli şekilde geçici bir klasöre klonlar."""

import os
import re
import shutil
import stat
import subprocess
import tempfile
from dataclasses import dataclass
from urllib.parse import urlsplit

from app.core.config import settings

_SEGMENT = re.compile(r"^[A-Za-z0-9_.-]{1,100}$")


class RepositoryError(ValueError):
    """Kullanıcının düzeltebileceği hatalar (geçersiz URL, erişilemeyen depo vb.)."""


@dataclass(frozen=True)
class RepoRef:
    url: str  # normalize edilmiş, klonlamada kullanılan adres
    host: str
    owner: str
    name: str

    @property
    def web_url(self) -> str:
        return f"https://{self.host}/{self.owner}/{self.name}"


def parse_repo_url(raw: str) -> RepoRef:
    """Yalnızca izinli barındırıcılardaki herkese açık HTTPS depo adreslerini kabul eder.

    file://, ssh://, yerel yollar veya iç ağ adresleri reddedilir; aksi halde sunucudaki
    dosyalar "depo" diye klonlanıp okunabilirdi.
    """
    value = (raw or "").strip()
    if not value:
        raise RepositoryError("Bir depo adresi girin.")
    if "://" not in value:
        value = "https://" + value
    parsed = urlsplit(value)
    host = (parsed.hostname or "").lower()
    if host.startswith("www."):
        host = host[4:]
    if parsed.scheme != "https":
        raise RepositoryError("Yalnızca https:// ile başlayan adresler desteklenir.")
    if host not in settings.allowed_git_hosts:
        allowed = ", ".join(sorted(settings.allowed_git_hosts))
        raise RepositoryError(f"Desteklenen adresler: {allowed}.")
    if parsed.username or parsed.password or parsed.port:
        raise RepositoryError("Adres kullanıcı adı, parola veya port içeremez.")

    parts = [p for p in parsed.path.split("/") if p]
    if len(parts) < 2:
        raise RepositoryError("Adres kullanıcı ve depo adını içermeli, örneğin https://github.com/kullanici/depo")
    owner, name = parts[0], parts[1]
    if name.endswith(".git"):
        name = name[:-4]
    if not (_SEGMENT.match(owner) and _SEGMENT.match(name)) or owner.startswith("-") or name.startswith("-"):
        raise RepositoryError("Depo adresinde geçersiz karakterler var.")
    return RepoRef(url=f"https://{host}/{owner}/{name}.git", host=host, owner=owner, name=name)


def _dir_size(path: str) -> int:
    total = 0
    for current, _dirs, files in os.walk(path):
        for f in files:
            fp = os.path.join(current, f)
            if not os.path.islink(fp):
                try:
                    total += os.path.getsize(fp)
                except OSError:
                    pass
    return total


def clone_repository(ref: RepoRef) -> tuple[str, str | None]:
    """Depoyu sığ (depth=1) klonlar. Geçici klasör yolunu ve son commit kimliğini döner."""
    temp_dir = tempfile.mkdtemp(prefix="codeatlas_")
    target = os.path.join(temp_dir, "repo")
    env = {
        **os.environ,
        "GIT_TERMINAL_PROMPT": "0",  # özel depolarda parola sormak yerine hemen hata ver
        "GIT_LFS_SKIP_SMUDGE": "1",
        "GIT_ASKPASS": "echo",
    }
    cmd = [
        "git",
        "-c", "core.symlinks=false",
        "-c", "protocol.file.allow=never",
        "clone", "--depth", "1", "--single-branch", "--no-tags", "--quiet",
        "--", ref.url, target,
    ]
    try:
        proc = subprocess.run(
            cmd, env=env, capture_output=True, text=True, timeout=settings.CLONE_TIMEOUT_SECONDS
        )
    except subprocess.TimeoutExpired:
        cleanup(temp_dir)
        raise RepositoryError("Depo zamanında indirilemedi; depo çok büyük veya bağlantı yavaş olabilir.")
    except FileNotFoundError:
        cleanup(temp_dir)
        raise RuntimeError("Sunucuda git kurulu değil.")

    if proc.returncode != 0:
        cleanup(temp_dir)
        err = (proc.stderr or "").lower()
        if "not found" in err or "authentication" in err or "could not read username" in err:
            raise RepositoryError("Depo bulunamadı veya herkese açık değil. Adresi ve depo görünürlüğünü kontrol edin.")
        raise RepositoryError("Depo klonlanamadı. Adresi kontrol edip tekrar deneyin.")

    if _dir_size(target) > settings.MAX_REPO_SIZE_MB * 1024 * 1024:
        cleanup(temp_dir)
        raise RepositoryError(f"Depo {settings.MAX_REPO_SIZE_MB} MB sınırından büyük.")

    commit = None
    try:
        rev = subprocess.run(
            ["git", "-C", target, "rev-parse", "HEAD"], capture_output=True, text=True, timeout=10
        )
        if rev.returncode == 0:
            commit = rev.stdout.strip()[:40] or None
    except (subprocess.SubprocessError, OSError):
        pass
    return target, commit


def _on_rm_error(func, path, _exc):
    # Windows'ta .git içindeki salt-okunur dosyalar silinmez; izni açıp tekrar dene
    try:
        os.chmod(path, stat.S_IWRITE)
        func(path)
    except OSError:
        pass


def cleanup(path: str | None) -> None:
    if not path:
        return
    root = path
    # clone_repository ".../codeatlas_xxx/repo" döndürür; üst geçici klasörü de sil
    parent = os.path.dirname(path)
    if os.path.basename(path) == "repo" and os.path.basename(parent).startswith("codeatlas_"):
        root = parent
    if os.path.exists(root):
        shutil.rmtree(root, onexc=_on_rm_error)
