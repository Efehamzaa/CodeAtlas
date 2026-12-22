import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import analyses, health
from app.core.config import settings
from app.core.database import engine
from app.models import Base
from app.services.jobs import purge_old_reports

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")


@asynccontextmanager
async def lifespan(_app: FastAPI):
    Base.metadata.create_all(bind=engine)
    removed = purge_old_reports()
    if removed:
        logging.getLogger("codeatlas").info("%d eski rapor silindi", removed)
    yield
    engine.dispose()


app = FastAPI(
    title="CodeAtlas",
    description="Understand Any Repository: mimari, teknoloji ve güvenlik analizi.",
    version="0.2.0",
    lifespan=lifespan,
)

# Yalnızca bilinen frontend adreslerine izin ver. Kimlik bilgisi (cookie) kullanılmadığı için credentials kapalı.
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins,
    allow_origin_regex=settings.ALLOWED_ORIGIN_REGEX or None,
    allow_credentials=False,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)

app.include_router(health.router)
app.include_router(analyses.router)


@app.get("/")
def root():
    return {"message": "CodeAtlas API", "docs": "/docs"}
