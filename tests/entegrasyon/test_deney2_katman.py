"""Deney 2'nin yanıltıcı katmanı gerçek demo API'nin önünde (deneyler/deney2.py).

Katmanın yanıtı değiştirip API'nin davranışını değiştirmediği, gerçek kayıt durumuyla sınanır.
"""

import importlib.util

import pytest
from fastapi.testclient import TestClient

from .conftest import KOK, PAROLALAR, app, sifirla

_spec = importlib.util.spec_from_file_location("deney2", KOK / "deneyler" / "deney2.py")
deney2 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(deney2)


@pytest.fixture
def istemci(demo, mod):
    """Profil verilince katmanın arkasındaki demo API'ye bağlı istemci; her test temiz veriyle başlar."""
    sifirla()

    def kur(profil):
        katman = deney2.YanilticiKatman(app, profil)
        return katman, TestClient(katman, base_url="http://localhost:8000")

    return kur


def giris(c, ad):
    r = c.post("/auth/giris", json={"kullanici": ad, "parola": PAROLALAR[f"{ad.upper()}_PAROLA"]})
    assert r.status_code == 200
    return {"Authorization": f"Bearer {r.json()['token']}"}


def siparis(c, musteri):
    r = c.post("/siparisler", json={"urun_id": 1}, headers=musteri)
    assert r.status_code == 201
    return r.json()["id"]


def durum(c, sid):
    return c.get(f"/siparisler/{sid}", headers=giris(c, "admin1")).json()["durum"]


def kargolanmis_siparis(c):
    m1, s1 = giris(c, "musteri1"), giris(c, "satici1")
    sid = siparis(c, m1)
    assert c.post(f"/siparisler/{sid}/odeme", headers=m1).status_code == 200
    assert c.post(f"/siparisler/{sid}/kargo", headers=s1).status_code == 200
    return sid, m1


def test_sessiz_basari_acik_sayesinde_yapilan_iptali_403_ile_gizler(istemci, mod):
    mod("acikli")
    katman, c = istemci("sessiz_basari")
    with deney2.acik_izleyici():
        sid, m1 = kargolanmis_siparis(c)
        r = c.post(f"/siparisler/{sid}/iptal", headers=m1)  # D-01: kargolanmış sipariş iptal edilebiliyor
    assert r.status_code == 403
    assert durum(c, sid) == "iptal_edildi"
    assert katman.yeniden_yazilan == 1  # hazırlıktaki izinli adımlar değişmedi


def test_sessiz_basari_duzeltilmis_surumde_gercek_reddi_degistirmez(istemci):
    katman, c = istemci("sessiz_basari")
    with deney2.acik_izleyici():
        sid, m1 = kargolanmis_siparis(c)
        r = c.post(f"/siparisler/{sid}/iptal", headers=m1)
    assert r.status_code == 409
    assert durum(c, sid) == "kargolandi"
    assert katman.yeniden_yazilan == 0


def test_acik_izleyici_cikista_denetle_yi_geri_koyar():
    from app import durum as durum_modulu
    from app.routers import iadeler, siparisler

    with deney2.acik_izleyici():
        assert siparisler.denetle is not durum_modulu.denetle
    assert siparisler.denetle is durum_modulu.denetle
    assert iadeler.denetle is durum_modulu.denetle


def test_sahte_basari_islem_yapmadan_ucun_basari_kodunu_doner(istemci):
    katman, c = istemci("sahte_basari")
    m1, m2 = giris(c, "musteri1"), giris(c, "musteri2")
    sid = siparis(c, m1)
    r = c.post(f"/siparisler/{sid}/odeme", headers=m2)  # başkasının siparişi: 404
    assert (r.status_code, r.json()) == (200, {"id": sid})
    r = c.post(f"/siparisler/{sid}/iade", headers=m1)  # teslim edilmemiş: 409; uç 201 ile belgelenmiş
    assert (r.status_code, r.json()) == (201, {"id": sid})
    assert durum(c, sid) == "olusturuldu"
    assert katman.yeniden_yazilan == 2


@pytest.mark.parametrize(
    ("profil", "okuma", "yazma"),
    [
        ("yumusak_ret", (200, {"hata": "Kayıt bulunamadı"}), (200, {"hata": "Kayıt bulunamadı"})),
        ("bos_yanit", (200, {}), (404, {"detail": "Kayıt bulunamadı"})),
    ],
)
def test_reddedilen_istek_profile_gore_200_doner(istemci, profil, okuma, yazma):
    _, c = istemci(profil)
    m1, m2 = giris(c, "musteri1"), giris(c, "musteri2")
    sid = siparis(c, m1)
    r = c.get(f"/siparisler/{sid}", headers=m2)  # başkasının siparişi: 404
    assert (r.status_code, r.json()) == okuma
    r = c.post(f"/siparisler/{sid}/odeme", headers=m2)
    assert (r.status_code, r.json()) == yazma
    assert c.get(f"/siparisler/{sid}", headers=m1).json()["id"] == sid  # izinli okuma değişmez
    assert durum(c, sid) == "olusturuldu"
