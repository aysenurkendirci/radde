"""Uygulama girişi: ``uvicorn app.main:app``."""

from contextlib import asynccontextmanager

from fastapi import FastAPI
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import aciklar
from app.db import motor, sifirla, tablolari_olustur
from app.models import Kullanici
from app.routers import admin, auth, iadeler, kullanicilar, siparisler, test, urunler
from app.semalar import Saglik


@asynccontextmanager
async def yasam_dongusu(_: FastAPI):
    aciklar.mod()  # geçersiz RADDE_DEMO_MOD ile hiç açılmasın
    aciklar.secili_aciklar()
    tablolari_olustur()
    with Session(motor()) as s:
        bos = s.scalar(select(Kullanici.id).limit(1)) is None
    if bos:
        sifirla()
    yield


app = FastAPI(
    title="Radde demo API",
    version="0.1.0",
    description="Bilerek açık bırakılmış e-ticaret API'si. Yalnızca yerelde çalıştırılır.",
    lifespan=yasam_dongusu,
)


@app.get("/saglik", response_model=Saglik, tags=["saglik"])
def saglik():
    return Saglik(durum="ok")


for r in (auth, kullanicilar, urunler, siparisler, iadeler, admin, test):
    app.include_router(r.router)
