"""Motor ile demo API'nin entegrasyon testleri.

Demo API ağ olmadan, uygulamanın içinden (TestClient) çalıştırılır; motorun istemcisi bu
TestClient'ı kullanır. Bellekte SQLite ile çalışır. demo-api bağımlılıkları yoksa atlanır.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("sqlalchemy")

KOK = Path(__file__).resolve().parents[2]
KULLANICILAR = ("musteri1", "musteri2", "satici1", "satici2", "admin1", "admin2")
PAROLALAR = {f"{ad.upper()}_PAROLA": f"{ad}-entegrasyon" for ad in KULLANICILAR}

os.environ["RADDE_DB_URL"] = "sqlite://"
os.environ["RADDE_DEMO"] = "1"
os.environ.setdefault("RADDE_JWT_ANAHTARI", "entegrasyon-testi-imza-anahtari-0123456789")
os.environ.update(PAROLALAR)
sys.path.insert(0, str(KOK / "demo-api"))

from app.db import sifirla  # noqa: E402
from app.main import app  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from radde.istemci import Istemci  # noqa: E402
from radde.kural import yukle  # noqa: E402
from radde.oturum import Oturumlar  # noqa: E402
from radde.yapilandirma import yukle as hedef_yukle  # noqa: E402

KURAL_DOSYASI = KOK / "ornekler" / "kurallar" / "siparis.yaml"


@pytest.fixture(scope="session")
def demo():
    with TestClient(app, base_url="http://localhost:8000") as c:
        yield c


@pytest.fixture(scope="session")
def kurallar():
    return yukle(KURAL_DOSYASI)


@pytest.fixture
def mod(monkeypatch):
    def ayarla(deger: str):
        monkeypatch.setenv("RADDE_DEMO_MOD", deger)

    monkeypatch.delenv("RADDE_DEMO_ACIKLAR", raising=False)
    ayarla("duzeltilmis")
    return ayarla


@pytest.fixture
def oturumlar(demo, kurallar, mod):
    sifirla()
    yapilandirma = hedef_yukle(KOK / "ornekler" / "hedef-demo.yaml", ortam=PAROLALAR, roller=kurallar.roller)
    istemci = Istemci(yapilandirma.hedef, istemci=demo, uyku=lambda _: None)
    return Oturumlar(istemci, yapilandirma)
