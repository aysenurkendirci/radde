"""T05: kimlik doğrulama ve roller."""

import os

import jwt
import pytest


def test_giris_token_ve_rol_doner(api):
    r = api.c.post("/auth/giris", json={"kullanici": "satici1", "parola": os.environ["SATICI1_PAROLA"]})
    assert r.status_code == 200
    govde = r.json()
    assert govde["rol"] == "satici" and govde["kullanici_id"] == 3
    yuk = jwt.decode(govde["token"], options={"verify_signature": False})
    assert yuk["sub"] == "3" and yuk["rol"] == "satici"


@pytest.mark.parametrize(
    "govde",
    [
        {"kullanici": "musteri1", "parola": "yanlis"},
        {"kullanici": "olmayan", "parola": "herhangi-bir-parola"},
    ],
)
def test_yanlis_bilgiyle_giris_401(api, govde):
    assert api.c.post("/auth/giris", json=govde).status_code == 401


@pytest.mark.parametrize("baslik", [None, "Bearer bozuk.token.degeri", "Basic bXVzdGVyaTE6eA=="])
def test_tokensiz_ya_da_gecersiz_token_401(api, baslik):
    basliklar = {"Authorization": baslik} if baslik else {}
    assert api.c.get("/siparisler", headers=basliklar).status_code == 401


def test_baska_anahtarla_imzali_token_401(api):
    sahte = jwt.encode({"sub": "5", "rol": "admin"}, "baska-bir-anahtar-0123456789-abcdef", algorithm="HS256")
    r = api.c.get("/admin/kullanicilar", headers={"Authorization": f"Bearer {sahte}"})
    assert r.status_code == 401


def test_silinen_kullanicinin_tokeni_401(api):
    api.token("musteri2")
    api.ok("admin1", "DELETE", "/admin/kullanicilar/2")
    assert api.istek("musteri2", "GET", "/siparisler").status_code == 401


def test_yetki_tokendaki_degil_guncel_rolle_verilir(api):
    api.token("satici2")
    api.ok("admin1", "PATCH", "/admin/kullanicilar/4/rol", json={"rol": "musteri"})
    assert api.istek("satici2", "POST", "/urunler", json={"ad": "x", "fiyat": 1}).status_code == 403


def test_herkese_acik_uclar_token_istemez(api):
    assert api.c.get("/saglik").json() == {"durum": "ok"}
    assert len(api.c.get("/urunler").json()) == 2
    assert api.c.get("/urunler/1").json()["satici_id"] == 3
