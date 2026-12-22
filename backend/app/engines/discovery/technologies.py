"""Bilinen teknolojiler ve yeni başlayanlar için kısa açıklamaları.

Tespit yalnızca kanıta dayanır: bir bağımlılık adı ya da depoda bulunan bir dosya.
"""

from dataclasses import asdict, dataclass

from app.engines.discovery.manifests import Dependency, is_auxiliary_path, normalize_name
from app.services.scanner import SourceFile

# kategori kimliği -> görünen ad
CATEGORIES = {
    "framework": "Web çatısı",
    "frontend": "Arayüz",
    "database": "Veri katmanı",
    "auth": "Kimlik ve güvenlik",
    "testing": "Test",
    "ai": "Yapay zekâ ve veri",
    "tooling": "Geliştirme aracı",
    "infra": "Altyapı ve dağıtım",
    "http": "Ağ ve entegrasyon",
    "language": "Dil",
}

# (ekosistem, paket adı) -> (görünen ad, kategori, açıklama)
PACKAGES: dict[tuple[str, str], tuple[str, str, str]] = {
    # Python web
    ("PyPI", "fastapi"): ("FastAPI", "framework", "Python ile hızlı REST API yazmak için kullanılan modern bir web çatısı. Endpoint'ler fonksiyonların üstündeki @app.get / @router.post gibi dekoratörlerle tanımlanır."),
    ("PyPI", "flask"): ("Flask", "framework", "Küçük ve esnek bir Python web çatısı. Sayfalar ve API'ler @app.route dekoratörüyle tanımlanır."),
    ("PyPI", "django"): ("Django", "framework", "Yönetim paneli, ORM ve kimlik doğrulama gibi pek çok parçayı hazır getiren kapsamlı bir Python web çatısı."),
    ("PyPI", "starlette"): ("Starlette", "framework", "FastAPI'nin üzerine kurulduğu hafif asenkron web araç takımı."),
    ("PyPI", "djangorestframework"): ("Django REST Framework", "framework", "Django ile REST API yazmayı kolaylaştıran eklenti."),
    ("PyPI", "uvicorn"): ("Uvicorn", "infra", "FastAPI gibi asenkron Python uygulamalarını çalıştıran web sunucusu."),
    ("PyPI", "gunicorn"): ("Gunicorn", "infra", "Python web uygulamalarını üretim ortamında çalıştıran sunucu."),
    ("PyPI", "pydantic"): ("Pydantic", "tooling", "Gelen veriyi tiplere göre doğrulayan kütüphane. API'ye gelen JSON'un beklenen biçimde olup olmadığını kontrol eder."),
    ("PyPI", "celery"): ("Celery", "infra", "Uzun süren işleri arka planda kuyrukla çalıştıran görev sistemi."),
    # Python veri
    ("PyPI", "sqlalchemy"): ("SQLAlchemy", "database", "Python sınıflarını veritabanı tablolarına eşleyen ORM. SQL yazmadan kayıt ekleyip sorgulamayı sağlar."),
    ("PyPI", "alembic"): ("Alembic", "database", "Veritabanı şemasındaki değişiklikleri sürümleyen migration aracı."),
    ("PyPI", "psycopg2"): ("PostgreSQL sürücüsü", "database", "Python'dan PostgreSQL veritabanına bağlanmayı sağlar."),
    ("PyPI", "psycopg2-binary"): ("PostgreSQL sürücüsü", "database", "Python'dan PostgreSQL veritabanına bağlanmayı sağlar."),
    ("PyPI", "psycopg"): ("PostgreSQL sürücüsü", "database", "Python'dan PostgreSQL veritabanına bağlanmayı sağlar."),
    ("PyPI", "asyncpg"): ("asyncpg", "database", "PostgreSQL için asenkron Python sürücüsü."),
    ("PyPI", "aiosqlite"): ("aiosqlite", "database", "SQLite veritabanına asenkron erişim sağlar."),
    ("PyPI", "pymongo"): ("MongoDB sürücüsü", "database", "Python'dan MongoDB belge veritabanına bağlanmayı sağlar."),
    ("PyPI", "motor"): ("Motor", "database", "MongoDB için asenkron Python sürücüsü."),
    ("PyPI", "redis"): ("Redis", "database", "Bellek içi hızlı anahtar-değer deposu; önbellek ve kuyruk için kullanılır."),
    ("PyPI", "pymysql"): ("MySQL sürücüsü", "database", "Python'dan MySQL veritabanına bağlanmayı sağlar."),
    # Python güvenlik
    ("PyPI", "python-jose"): ("python-jose", "auth", "JWT erişim anahtarlarını üretip doğrular."),
    ("PyPI", "pyjwt"): ("PyJWT", "auth", "JWT erişim anahtarlarını üretip doğrular."),
    ("PyPI", "passlib"): ("Passlib", "auth", "Parolaları güvenli şekilde hash'ler."),
    ("PyPI", "bcrypt"): ("bcrypt", "auth", "Parolaları yavaş ve güvenli bir algoritmayla hash'ler."),
    ("PyPI", "cryptography"): ("cryptography", "auth", "Şifreleme ve imzalama için temel kriptografi kütüphanesi."),
    ("PyPI", "authlib"): ("Authlib", "auth", "OAuth ve OpenID Connect ile giriş akışları kurar."),
    # Python test
    ("PyPI", "pytest"): ("pytest", "testing", "Python'un en yaygın test çatısı. test_ ile başlayan fonksiyonları bulup çalıştırır."),
    ("PyPI", "coverage"): ("coverage", "testing", "Testlerin kodun ne kadarını çalıştırdığını ölçer."),
    # Python AI/veri
    ("PyPI", "numpy"): ("NumPy", "ai", "Sayısal hesaplama ve çok boyutlu diziler için temel kütüphane."),
    ("PyPI", "pandas"): ("pandas", "ai", "Tablo biçimindeki veriyi okuma, temizleme ve analiz etme kütüphanesi."),
    ("PyPI", "scikit-learn"): ("scikit-learn", "ai", "Klasik makine öğrenmesi algoritmaları kütüphanesi."),
    ("PyPI", "torch"): ("PyTorch", "ai", "Derin öğrenme modelleri eğitmek için kullanılan çatı."),
    ("PyPI", "tensorflow"): ("TensorFlow", "ai", "Derin öğrenme modelleri eğitmek için kullanılan çatı."),
    ("PyPI", "transformers"): ("Transformers", "ai", "Hazır dil ve görüntü modellerini kullanmayı sağlayan kütüphane."),
    ("PyPI", "openai"): ("OpenAI SDK", "ai", "OpenAI modellerine API üzerinden istek atmayı sağlar."),
    ("PyPI", "anthropic"): ("Anthropic SDK", "ai", "Claude modellerine API üzerinden istek atmayı sağlar."),
    ("PyPI", "google-genai"): ("Google GenAI SDK", "ai", "Gemini modellerine API üzerinden istek atmayı sağlar."),
    ("PyPI", "langchain"): ("LangChain", "ai", "Dil modellerini araçlar ve veri kaynaklarıyla birleştiren çatı."),
    ("PyPI", "matplotlib"): ("Matplotlib", "ai", "Python ile grafik çizme kütüphanesi."),
    # Python ağ
    ("PyPI", "requests"): ("Requests", "http", "Başka servislere HTTP isteği atmak için kullanılan kütüphane."),
    ("PyPI", "httpx"): ("HTTPX", "http", "Senkron ve asenkron HTTP istemcisi."),
    ("PyPI", "aiohttp"): ("aiohttp", "http", "Asenkron HTTP istemcisi ve sunucusu."),
    ("PyPI", "gitpython"): ("GitPython", "tooling", "Python içinden git komutlarını çalıştırmayı sağlar."),
    # JS çatıları
    ("npm", "next"): ("Next.js", "frontend", "React tabanlı web çatısı. app/ veya pages/ klasöründeki her dosya bir sayfaya (URL'ye) karşılık gelir."),
    ("npm", "react"): ("React", "frontend", "Arayüzü yeniden kullanılabilir bileşenlerle kurmayı sağlayan kütüphane."),
    ("npm", "vue"): ("Vue", "frontend", "Bileşen tabanlı, öğrenmesi kolay arayüz çatısı."),
    ("npm", "nuxt"): ("Nuxt", "frontend", "Vue tabanlı tam yığın web çatısı."),
    ("npm", "svelte"): ("Svelte", "frontend", "Derleme aşamasında optimize edilen arayüz çatısı."),
    ("npm", "@angular/core"): ("Angular", "frontend", "Google'ın kapsamlı arayüz çatısı."),
    ("npm", "express"): ("Express", "framework", "Node.js için minimal web sunucusu çatısı. Endpoint'ler app.get('/yol', ...) şeklinde tanımlanır."),
    ("npm", "fastify"): ("Fastify", "framework", "Node.js için hızlı web sunucusu çatısı."),
    ("npm", "@nestjs/core"): ("NestJS", "framework", "Node.js için modüler, katmanlı sunucu çatısı."),
    ("npm", "koa"): ("Koa", "framework", "Express ekibinin hafif Node.js web çatısı."),
    ("npm", "vite"): ("Vite", "tooling", "Geliştirme sunucusu ve derleme aracı."),
    ("npm", "typescript"): ("TypeScript", "language", "JavaScript'e tip sistemi ekleyen dil; hataları kod çalışmadan yakalar."),
    ("npm", "tailwindcss"): ("Tailwind CSS", "frontend", "Stilleri sınıf adlarıyla doğrudan HTML'e yazmayı sağlayan CSS çatısı."),
    ("npm", "zustand"): ("Zustand", "frontend", "React için küçük ve basit global durum (state) yönetimi."),
    ("npm", "redux"): ("Redux", "frontend", "Uygulama durumunu tek bir merkezde yöneten kütüphane."),
    ("npm", "@reduxjs/toolkit"): ("Redux Toolkit", "frontend", "Redux'u daha az kodla kullanmayı sağlar."),
    ("npm", "@tanstack/react-query"): ("TanStack Query", "frontend", "Sunucudan veri çekme, önbellekleme ve yenilemeyi yönetir."),
    ("npm", "axios"): ("Axios", "http", "Tarayıcıdan veya Node.js'ten HTTP isteği atmak için kullanılan kütüphane."),
    ("npm", "framer-motion"): ("Framer Motion", "frontend", "React bileşenlerine animasyon eklemeyi sağlar."),
    ("npm", "prisma"): ("Prisma", "database", "Tip güvenli veritabanı ORM'i ve migration aracı."),
    ("npm", "@prisma/client"): ("Prisma", "database", "Tip güvenli veritabanı ORM'i ve migration aracı."),
    ("npm", "mongoose"): ("Mongoose", "database", "MongoDB için şema tabanlı modelleme kütüphanesi."),
    ("npm", "typeorm"): ("TypeORM", "database", "TypeScript için ORM."),
    ("npm", "sequelize"): ("Sequelize", "database", "Node.js için SQL ORM'i."),
    ("npm", "drizzle-orm"): ("Drizzle ORM", "database", "TypeScript için hafif SQL ORM'i."),
    ("npm", "pg"): ("PostgreSQL sürücüsü", "database", "Node.js'ten PostgreSQL'e bağlanmayı sağlar."),
    ("npm", "mysql2"): ("MySQL sürücüsü", "database", "Node.js'ten MySQL'e bağlanmayı sağlar."),
    ("npm", "redis"): ("Redis", "database", "Bellek içi hızlı anahtar-değer deposu; önbellek ve kuyruk için kullanılır."),
    ("npm", "ioredis"): ("Redis", "database", "Bellek içi hızlı anahtar-değer deposu; önbellek ve kuyruk için kullanılır."),
    ("npm", "jsonwebtoken"): ("jsonwebtoken", "auth", "JWT erişim anahtarlarını üretip doğrular."),
    ("npm", "bcrypt"): ("bcrypt", "auth", "Parolaları güvenli şekilde hash'ler."),
    ("npm", "bcryptjs"): ("bcrypt", "auth", "Parolaları güvenli şekilde hash'ler."),
    ("npm", "next-auth"): ("NextAuth.js", "auth", "Next.js uygulamalarına giriş/kimlik doğrulama ekler."),
    ("npm", "passport"): ("Passport", "auth", "Node.js için kimlik doğrulama ara katmanı."),
    ("npm", "helmet"): ("Helmet", "auth", "Express uygulamalarına güvenlik başlıkları ekler."),
    ("npm", "jest"): ("Jest", "testing", "JavaScript test çatısı."),
    ("npm", "vitest"): ("Vitest", "testing", "Vite ile çalışan hızlı test çatısı."),
    ("npm", "@playwright/test"): ("Playwright", "testing", "Tarayıcıda uçtan uca test çalıştırır."),
    ("npm", "cypress"): ("Cypress", "testing", "Tarayıcıda uçtan uca test çalıştırır."),
    ("npm", "eslint"): ("ESLint", "tooling", "Kod stilini ve olası hataları denetleyen araç."),
    ("npm", "openai"): ("OpenAI SDK", "ai", "OpenAI modellerine API üzerinden istek atmayı sağlar."),
    ("npm", "@anthropic-ai/sdk"): ("Anthropic SDK", "ai", "Claude modellerine API üzerinden istek atmayı sağlar."),
    ("npm", "socket.io"): ("Socket.IO", "http", "Tarayıcı ile sunucu arasında gerçek zamanlı iletişim sağlar."),
}

# Dosya kanıtıyla tespit edilen teknolojiler: (eşleşme fonksiyonu, ad, kategori, açıklama)
FILE_SIGNALS = [
    (lambda p, n: n == "dockerfile" or n.startswith("dockerfile."), "Docker", "infra", "Uygulamayı her ortamda aynı şekilde çalışan bir konteynere paketler."),
    (lambda p, n: n in {"docker-compose.yml", "docker-compose.yaml", "compose.yml", "compose.yaml"}, "Docker Compose", "infra", "Birden çok konteyneri (ör. API + veritabanı) tek komutla birlikte başlatır."),
    (lambda p, n: p.startswith(".github/workflows/"), "GitHub Actions", "infra", "Her push'ta test ve dağıtım gibi işleri otomatik çalıştıran CI/CD sistemi."),
    (lambda p, n: n == ".gitlab-ci.yml", "GitLab CI", "infra", "GitLab üzerinde otomatik test ve dağıtım hattı."),
    (lambda p, n: n.endswith(".tf"), "Terraform", "infra", "Bulut altyapısını kodla tanımlar."),
    (lambda p, n: n == "tsconfig.json", "TypeScript", "language", "JavaScript'e tip sistemi ekleyen dil; hataları kod çalışmadan yakalar."),
    (lambda p, n: n == "alembic.ini", "Alembic", "database", "Veritabanı şemasındaki değişiklikleri sürümleyen migration aracı."),
    (lambda p, n: n == "manage.py", "Django", "framework", "Yönetim paneli, ORM ve kimlik doğrulama gibi pek çok parçayı hazır getiren kapsamlı bir Python web çatısı."),
    (lambda p, n: n == "schema.prisma", "Prisma", "database", "Tip güvenli veritabanı ORM'i ve migration aracı."),
    (lambda p, n: n in {"vercel.json"}, "Vercel", "infra", "Frontend uygulamalarını yayına alan barındırma platformu."),
    (lambda p, n: n in {"netlify.toml"}, "Netlify", "infra", "Statik siteleri yayına alan barındırma platformu."),
    (lambda p, n: n == "pom.xml", "Maven", "tooling", "Java projelerinin bağımlılık ve derleme aracı."),
    (lambda p, n: n in {"build.gradle", "build.gradle.kts"}, "Gradle", "tooling", "Java/Kotlin projelerinin derleme aracı."),
    (lambda p, n: n == "go.mod", "Go modülleri", "tooling", "Go projelerinin bağımlılık yönetimi."),
    (lambda p, n: n == "cargo.toml", "Cargo", "tooling", "Rust projelerinin paket ve derleme aracı."),
]


@dataclass
class Technology:
    name: str
    category: str
    category_label: str
    description: str
    evidence: str
    version: str | None = None

    def to_dict(self) -> dict:
        return asdict(self)


def detect_technologies(deps: list[Dependency], files: list[SourceFile]) -> list[Technology]:
    found: dict[str, Technology] = {}

    for dep in deps:
        if dep.auxiliary:
            continue
        meta = PACKAGES.get((dep.ecosystem, normalize_name(dep.name, dep.ecosystem)))
        if meta and meta[0] not in found:
            name, cat, desc = meta
            found[name] = Technology(name, cat, CATEGORIES[cat], desc, f"{dep.source_file} içinde '{dep.name}'", dep.version)

    for f in files:
        if f.is_test or is_auxiliary_path(f.path):
            continue
        lower_path = f.path.lower()
        for match, name, cat, desc in FILE_SIGNALS:
            if name not in found and match(lower_path, f.name.lower()):
                found[name] = Technology(name, cat, CATEGORIES[cat], desc, f"{f.path} dosyası")

    order = list(CATEGORIES)
    return sorted(found.values(), key=lambda t: (order.index(t.category), t.name.lower()))
