"""T08: açıklı / düzeltilmiş mod ve demo uçları."""

import json

import pytest

from app import aciklar
from app.main import app


def _kargolanmis_siparisi_iptal(api):
    return api.istek("musteri1", "POST", f"/siparisler/{api.siparis('kargolandi')}/iptal").status_code


def test_mod_degisince_davranis_degisir(api, monkeypatch):
    assert _kargolanmis_siparisi_iptal(api) == 409
    monkeypatch.setenv("RADDE_DEMO_MOD", "acikli")
    assert _kargolanmis_siparisi_iptal(api) == 200
    monkeypatch.setenv("RADDE_DEMO_MOD", "duzeltilmis")
    assert _kargolanmis_siparisi_iptal(api) == 409


def test_varsayilan_mod_duzeltilmis(monkeypatch):
    monkeypatch.delenv("RADDE_DEMO_MOD")
    assert aciklar.mod() == "duzeltilmis"
    assert aciklar.acik_olanlar() == []


def test_secili_aciklar_moddan_once_gelir(monkeypatch):
    monkeypatch.setenv("RADDE_DEMO_MOD", "acikli")
    monkeypatch.setenv("RADDE_DEMO_ACIKLAR", "d-01, B-03")
    assert aciklar.acik_olanlar() == ["B-03", "D-01"]


@pytest.mark.parametrize(("degisken", "deger"), [("RADDE_DEMO_MOD", "yari"), ("RADDE_DEMO_ACIKLAR", "B-99")])
def test_gecersiz_ayar_reddedilir(monkeypatch, degisken, deger):
    monkeypatch.setenv(degisken, deger)
    with pytest.raises(ValueError):
        aciklar.acik("B-01")


def test_bilinmeyen_kod_hata():
    with pytest.raises(ValueError):
        aciklar.acik("X-01")


def test_test_uclari(api, monkeypatch):
    assert api.c.get("/test/aciklar").json() == {"mod": "duzeltilmis", "aciklar": []}
    monkeypatch.setenv("RADDE_DEMO_MOD", "acikli")
    assert len(api.c.get("/test/aciklar").json()["aciklar"]) == 20

    api.siparis()
    assert api.c.post("/test/sifirla").status_code == 200
    assert api.istek("admin1", "GET", "/siparisler/1").status_code == 404  # sıfırlandı

    monkeypatch.delenv("RADDE_DEMO")
    assert api.c.post("/test/sifirla").status_code == 404
    assert api.c.get("/test/aciklar").status_code == 404


def test_openapi_semasi(api):
    sema = api.c.get("/openapi.json").json()
    yollar = sema["paths"]
    assert not any(y.startswith("/test") for y in yollar)
    assert "/siparisler/{id}/iptal" in yollar
    assert sema["components"]["securitySchemes"]["HTTPBearer"]["scheme"] == "bearer"
    assert len([m for y in yollar.values() for m in y]) == 25
    assert app.title == "Radde demo API"


def test_motor_test_verisindeki_sema_guncel(api):
    """Motor testleri tests/veri/demo-api-openapi.json'u kullanır.
    Uçlar değişince güncelle: python demo-api/sema_kaydet.py
    """
    from sema_kaydet import HEDEF

    assert api.c.get("/openapi.json").json() == json.loads(HEDEF.read_text(encoding="utf-8"))


def test_sifirlama_yalnizca_kendi_semasini_siler(api, monkeypatch):
    """Ortak PostgreSQL'de iki kişi aynı anda çalışabilmeli (yalnızca RADDE_TEST_DB_URL ile çalışır)."""
    from sqlalchemy import inspect, text

    from app import db

    if db.sema() is None:
        pytest.skip("SQLite: şema yok")
    baska = db.sema() + "_baska"
    with db.motor().begin() as b:
        b.execute(text(f'DROP SCHEMA IF EXISTS "{baska}" CASCADE'))
        b.execute(text(f'CREATE SCHEMA "{baska}"'))
        b.execute(text(f'CREATE TABLE "{baska}".isaret (id int)'))
        b.execute(text(f'INSERT INTO "{baska}".isaret VALUES (1)'))
    api.siparis()
    db.sifirla()
    with db.motor().begin() as b:
        assert b.execute(text(f'SELECT count(*) FROM "{baska}".isaret')).scalar() == 1
        b.execute(text(f'DROP SCHEMA "{baska}" CASCADE'))
    assert "siparisler" in inspect(db.motor()).get_table_names(schema=db.sema())


@pytest.mark.parametrize(
    ("ortam", "mesaj"),
    [
        ({"RADDE_DB_URL": ""}, "RADDE_DB_URL tanımlı değil"),
        (
            {"RADDE_DB_URL": "postgresql://k:p@yerel/radde", "RADDE_DB_SEMA": ""},
            "RADDE_DB_SEMA tanımlı değil",
        ),
        ({"RADDE_DB_URL": "postgresql://k:p@yerel/radde", "RADDE_DB_SEMA": "Ali; DROP"}, "küçük harf"),
    ],
)
def test_veritabani_ayarlari_denetlenir(monkeypatch, ortam, mesaj):
    from app import db

    for k, v in ortam.items():
        monkeypatch.setenv(k, v)
    with pytest.raises(db.VeritabaniAyarHatasi, match=mesaj):
        db.sema() if ortam.get("RADDE_DB_URL") else db._url()


def test_neon_adresi_psycopg_suruculu_olur(monkeypatch):
    from app import db

    monkeypatch.setenv("RADDE_DB_URL", "postgresql://k:p@ep-x.neon.tech/radde?sslmode=require")
    assert db._url() == "postgresql+psycopg://k:p@ep-x.neon.tech/radde?sslmode=require"


def test_d04_yalnizca_onayda_acik(api, monkeypatch):
    """D-04 belgedeki gibi yalnızca onayı etkiler: açan kişi kendi iadesini reddedemez."""
    monkeypatch.setenv("RADDE_DEMO_MOD", "acikli")
    iid = api.iade()
    assert api.istek("musteri1", "POST", f"/iadeler/{iid}/red").status_code == 403
    assert api.istek("musteri1", "POST", f"/iadeler/{iid}/onay").status_code == 200
