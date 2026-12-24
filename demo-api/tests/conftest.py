"""Ortak test düzeni: bellekte SQLite, test parolaları, her test başında sıfırlama."""

from __future__ import annotations

import os

# Uygulama içe aktarılmadan önce: testler gerçek .env'e ihtiyaç duymaz.
# Varsayılan: bellekte SQLite. Ortak PostgreSQL'e karşı denemek için RADDE_TEST_DB_URL verilir
# (CI bunu yapar); testler yalnızca kendi şemasını (varsayılan "test") silip kurar.
os.environ["RADDE_DB_URL"] = os.environ.get("RADDE_TEST_DB_URL", "sqlite://")
os.environ["RADDE_DB_SEMA"] = os.environ.get("RADDE_TEST_DB_SEMA", "test")
os.environ["RADDE_DEMO"] = "1"
os.environ.setdefault("RADDE_JWT_ANAHTARI", "yalnizca-testlerde-kullanilan-imza-anahtari-0123")
for _ad in ("musteri1", "musteri2", "satici1", "satici2", "admin1", "admin2"):
    os.environ.setdefault(f"{_ad.upper()}_PAROLA", f"{_ad}-test")

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.db import sifirla  # noqa: E402
from app.main import app  # noqa: E402

URUN_SATICISI = {1: "satici1", 2: "satici2"}


class Api:
    """Kullanıcı adıyla istek atan küçük yardımcı; token'ları önbellekte tutar."""

    def __init__(self, istemci: TestClient):
        self.c = istemci
        self._tokenlar: dict[str, str] = {}

    def token(self, ad: str) -> str:
        if ad not in self._tokenlar:
            r = self.c.post(
                "/auth/giris", json={"kullanici": ad, "parola": os.environ[f"{ad.upper()}_PAROLA"]}
            )
            assert r.status_code == 200, r.text
            self._tokenlar[ad] = r.json()["token"]
        return self._tokenlar[ad]

    def istek(self, ad: str | None, metot: str, yol: str, **kw):
        basliklar = {"Authorization": f"Bearer {self.token(ad)}"} if ad else {}
        return self.c.request(metot, yol, headers=basliklar, **kw)

    def ok(self, ad: str | None, metot: str, yol: str, **kw):
        r = self.istek(ad, metot, yol, **kw)
        assert 200 <= r.status_code < 300, f"{metot} {yol} ({ad}): {r.status_code} {r.text}"
        return r.json() if r.content else None

    # ---- Hazırlık: kaynakları düzeltilmiş sürümde de geçerli adımlarla istenen duruma getirir ----

    def siparis(self, durum: str = "olusturuldu", musteri: str = "musteri1", urun: int = 1) -> int:
        sid = self.ok(musteri, "POST", "/siparisler", json={"urun_id": urun})["id"]
        yol = {
            "olusturuldu": [],
            "odendi": [(musteri, "odeme")],
            "kargolandi": [(musteri, "odeme"), (URUN_SATICISI[urun], "kargo")],
            "teslim_edildi": [(musteri, "odeme"), (URUN_SATICISI[urun], "kargo"), ("admin1", "teslim")],
            "iptal_edildi": [(musteri, "iptal")],
        }[durum]
        for kim, islem in yol:
            self.ok(kim, "POST", f"/siparisler/{sid}/{islem}")
        assert self.ok("admin1", "GET", f"/siparisler/{sid}")["durum"] == durum
        return sid

    def iade(self, durum: str = "acildi", musteri: str = "musteri1") -> int:
        sid = self.siparis("teslim_edildi", musteri)
        iid = self.ok(musteri, "POST", f"/siparisler/{sid}/iade")["id"]
        if durum == "onaylandi":
            self.ok("satici1", "POST", f"/iadeler/{iid}/onay")
        elif durum == "reddedildi":
            self.ok("satici1", "POST", f"/iadeler/{iid}/red")
        return iid


@pytest.fixture(scope="session")
def istemci():
    with TestClient(app) as c:
        yield c


@pytest.fixture(autouse=True)
def temiz(monkeypatch):
    monkeypatch.setenv("RADDE_DEMO_MOD", "duzeltilmis")
    monkeypatch.delenv("RADDE_DEMO_ACIKLAR", raising=False)
    sifirla()


@pytest.fixture
def api(istemci) -> Api:
    return Api(istemci)
