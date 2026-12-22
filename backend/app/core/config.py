from functools import cached_property

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Uygulama ayarları. Değerler ortam değişkenlerinden veya backend/.env dosyasından okunur."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # AI katmanı isteğe bağlıdır: anahtar yoksa analiz yine eksiksiz çalışır,
    # yalnızca yapay zekâ yorumları rapora eklenmez.
    GEMINI_API_KEY: str | None = None
    GEMINI_MODEL: str = "gemini-3.6-flash"
    AI_TIMEOUT_SECONDS: int = 90

    DATABASE_URL: str = "sqlite:///./codeatlas.db"

    # Virgülle ayrılmış izinli frontend adresleri
    ALLOWED_ORIGINS: str = "http://localhost:3000,http://127.0.0.1:3000"
    # İsteğe bağlı: Vercel önizleme adresleri gibi değişen adresler için, ör. https://codeatlas-.*\.vercel\.app
    ALLOWED_ORIGIN_REGEX: str | None = None

    # Klonlama ve tarama sınırları (kötüye kullanıma ve kaynak tükenmesine karşı)
    ALLOWED_GIT_HOSTS: str = "github.com,gitlab.com,bitbucket.org"
    CLONE_TIMEOUT_SECONDS: int = 120
    MAX_REPO_SIZE_MB: int = 400
    MAX_FILES: int = 6000
    MAX_FILE_SIZE_KB: int = 1024
    MAX_CONCURRENT_ANALYSES: int = 2
    # Aynı IP adresinden saatte en fazla kaç analiz başlatılabilir (0 = sınırsız)
    RATE_LIMIT_PER_HOUR: int = 20
    # Raporlar bu kadar gün sonra veritabanından silinir (0 = hiç silme)
    REPORT_RETENTION_DAYS: int = 30

    # Bağımlılık zafiyet sorgusu (OSV.dev)
    OSV_ENABLED: bool = True
    OSV_TIMEOUT_SECONDS: int = 15

    @cached_property
    def allowed_origins(self) -> list[str]:
        return [o.strip() for o in self.ALLOWED_ORIGINS.split(",") if o.strip()]

    @cached_property
    def allowed_git_hosts(self) -> set[str]:
        return {h.strip().lower() for h in self.ALLOWED_GIT_HOSTS.split(",") if h.strip()}


settings = Settings()
