"""Veritabanı bağlantısı ve sıfırlama.

Ekip tek bir ortak PostgreSQL sunucusu kullanır (Neon); herkes kendi şemasında çalışır:

    RADDE_DB_URL=postgresql://kullanici:parola@ep-....neon.tech/radde?sslmode=require
    RADDE_DB_SEMA=yagmur        # aysenur, ortak, ...

``sifirla()`` yalnızca ``RADDE_DB_SEMA`` şemasındaki tabloları silip yeniden kurar; böylece
iki kişi aynı anda tarama yapsa da birbirinin verisini silmez. Şema ayrımı SQLAlchemy'nin
``schema_translate_map`` özelliğiyle yapılır; Neon'un bağlantı havuzunda (pooler) da çalışır.

Testler ``sqlite://`` (bellek) kullanır; SQLite'ta şema yoktur, ``RADDE_DB_SEMA`` yok sayılır.
"""

from __future__ import annotations

import os
import re
from collections.abc import Iterator

from sqlalchemy import Engine, create_engine, text
from sqlalchemy.orm import DeclarativeBase, Session
from sqlalchemy.pool import StaticPool

_SEMA_ADI = re.compile(r"^[a-z_][a-z0-9_]{0,62}$")


class Taban(DeclarativeBase):
    pass


class VeritabaniAyarHatasi(RuntimeError):
    pass


_motor: Engine | None = None


def _url() -> str:
    url = os.environ.get("RADDE_DB_URL", "").strip()
    if not url:
        raise VeritabaniAyarHatasi(
            "RADDE_DB_URL tanımlı değil. Ortak veritabanının adresini .env dosyasına yaz (bkz. .env.example)."
        )
    # Neon/Heroku biçimi -> SQLAlchemy + psycopg 3 sürücüsü
    for onek in ("postgres://", "postgresql://"):
        if url.startswith(onek):
            return "postgresql+psycopg://" + url[len(onek) :]
    return url


def sema() -> str | None:
    """PostgreSQL'de kullanılacak şema; SQLite'ta None."""
    if not _url().startswith("postgresql"):
        return None
    ad = os.environ.get("RADDE_DB_SEMA", "").strip()
    if not ad:
        raise VeritabaniAyarHatasi("RADDE_DB_SEMA tanımlı değil; kendi şemanın adını yaz (ör. yagmur).")
    if not _SEMA_ADI.match(ad):
        raise VeritabaniAyarHatasi(f"RADDE_DB_SEMA küçük harf, rakam ve _ içermeli: {ad}")
    return ad


def motor() -> Engine:
    global _motor
    if _motor is None:
        url = _url()
        secenekler: dict = {"pool_pre_ping": True}
        if url.startswith("sqlite"):
            secenekler = {"connect_args": {"check_same_thread": False}}
            if url in ("sqlite://", "sqlite:///:memory:"):
                secenekler["poolclass"] = StaticPool  # bellekteki veritabanı tek bağlantıda yaşar
        m = create_engine(url, **secenekler)
        ad = sema()
        if ad is not None:
            with m.begin() as b:
                b.execute(text(f'CREATE SCHEMA IF NOT EXISTS "{ad}"'))
            m = m.execution_options(schema_translate_map={None: ad})
        _motor = m
    return _motor


def motoru_kapat() -> None:
    """Bağlantıyı bırakır; sonraki ``motor()`` çağrısı ayarları yeniden okur."""
    global _motor
    if _motor is not None:
        _motor.dispose()
        _motor = None


def oturum() -> Iterator[Session]:
    """FastAPI bağımlılığı: istek başına bir oturum."""
    with Session(motor()) as s:
        yield s


def tablolari_olustur() -> None:
    from app import models  # noqa: F401  (tabloları Taban'a kaydeder)

    Taban.metadata.create_all(motor())


def sifirla() -> None:
    """Kendi şemandaki tabloları silip yeniden oluşturur ve seed verisini yükler."""
    from app import models  # noqa: F401
    from app.seed import seed_yukle

    Taban.metadata.drop_all(motor())
    Taban.metadata.create_all(motor())
    with Session(motor()) as s:
        seed_yukle(s)
        s.commit()
