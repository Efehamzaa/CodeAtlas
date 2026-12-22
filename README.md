# CodeAtlas

> Yabancı bir depoyu haritaya dök.

CodeAtlas bir GitHub/GitLab/Bitbucket deposunu indirip statik olarak analiz eder ve yeni başlayan birinin bile anlayabileceği bir rapor üretir:

- **Güvenlik riski skoru (0–100):** sızmış anahtarlar, güvensiz kod kalıpları (Python AST, JS/TS), Dockerfile ve `.env` sorunları, OSV.dev üzerinden zafiyetli bağımlılıklar. Skor deterministiktir; her bulgunun skora katkısı ve nasıl düzeltileceği gösterilir.
- **Mimari diyagramları:** açılır klasör ağacı, katmanlar, dosya bağımlılıkları ve klasör ilişkileri; giriş noktaları, API endpoint'leri, döngüsel bağımlılıklar.
- **Başlangıç rehberi:** hangi dosyadan okumaya başlanacağı, projenin nasıl çalıştırılacağı, geçen kavramlar.
- **İsteğe bağlı AI açıklamaları (Gemini):** yalnızca doğrulanmış bulguları sade dille açıklar, skoru değiştirmez.

## Kurulum

Gereksinimler: Python 3.12+, Node.js 20+, Git.

```bash
# Backend
cd backend
python -m venv venv
venv\Scripts\activate          # macOS/Linux: source venv/bin/activate
pip install -r requirements.txt
copy .env.example .env         # macOS/Linux: cp .env.example .env
uvicorn app.main:app --reload  # http://127.0.0.1:8000/docs

# Frontend (ayrı terminal)
cd frontend
npm install
npm run dev                    # http://localhost:3000
```

Frontend farklı bir API adresi kullanacaksa `NEXT_PUBLIC_API_URL` ortam değişkenini ayarlayın.

## Yayına alma (Render)

Repodaki `render.yaml` iki servis tanımlar: Docker ile çalışan API (`codeatlas-api`) ve uyku moduna girmeyen statik arayüz (`codeatlas-web`). Render'da **New → Blueprint** ile repoyu seçin, ardından API servisinde `GEMINI_API_KEY`, `ALLOWED_ORIGINS` ve gerekirse `ALLOWED_ORIGIN_REGEX` değerlerini girin. Arayüz statik olarak dışa aktarıldığı için (`next build` → `frontend/out`) herhangi bir statik barındırmada da çalışır.

## Testler

```bash
cd backend && python -m pytest -q
cd frontend && npx tsc --noEmit && npx eslint .
```

## Gizlilik ve güvenlik

- Sunucu "tüm analizler" listesi sunmaz. Her kullanıcının geçmişi yalnızca kendi tarayıcısında (localStorage) tutulur. Rapor bağlantıları tahmin edilemeyen 128 bitlik kimlikler kullanır.
- Yalnızca `https` ve izinli Git sunucuları kabul edilir. Klonlama sığdır (`--depth 1`), sembolik bağlantılar ve `file://` protokolü kapalıdır, boyut ve süre sınırı vardır.
- IP başına saatlik analiz sınırı (`RATE_LIMIT_PER_HOUR`) ve eşzamanlı analiz sınırı vardır. Raporlar `REPORT_RETENTION_DAYS` gün sonra silinir.
- Bulunan gizli anahtarlar raporda maskelenir.

## Mimari

| Katman | Teknoloji |
|---|---|
| Frontend | Next.js 16, React 19, Tailwind CSS v4, React Flow, Framer Motion, Zustand |
| Backend | FastAPI, SQLAlchemy + SQLite, Alembic, arka plan iş kuyruğu |
| Analiz | Python `ast`, regex tabanlı JS/TS çözümleyici, OSV.dev, Tarjan döngü tespiti |
| AI | Google Gemini (isteğe bağlı) |
