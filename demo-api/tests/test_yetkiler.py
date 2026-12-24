"""T07: düzeltilmiş sürümde tüm uçlar docs/demo-api.md'deki yetkilere uyar.

Her uç için izinli ve yasak kullanıcılar denenir. Yanıt kodları: rol yasak 403,
başkasının kaydı 404 (K-05).
"""

import pytest


def test_siparis_okuma(api):
    sid = api.siparis()
    for kim in ("musteri1", "satici1", "admin1"):
        assert api.istek(kim, "GET", f"/siparisler/{sid}").status_code == 200
        assert api.istek(kim, "GET", f"/siparisler/{sid}/fatura").status_code == 200
    for kim in ("musteri2", "satici2"):
        assert api.istek(kim, "GET", f"/siparisler/{sid}").status_code == 404
        assert api.istek(kim, "GET", f"/siparisler/{sid}/fatura").status_code == 404
    assert api.istek("admin1", "GET", "/siparisler/999").status_code == 404


def test_fatura_icerigi(api):
    sid = api.siparis()
    assert api.ok("musteri1", "GET", f"/siparisler/{sid}/fatura") == {
        "siparis_id": sid, "musteri_ad": "musteri1", "adres": "Örnek Mah. 1, Ankara",
        "urun_ad": "Kulaklık", "tutar": 450,
    }  # fmt: skip


def test_siparis_listesi_yalnizca_kendi_siparisleri(api):
    benim = api.siparis(musteri="musteri1")
    api.siparis(musteri="musteri2")
    assert [s["id"] for s in api.ok("musteri1", "GET", "/siparisler")] == [benim]
    for kim in ("satici1", "admin1"):
        assert api.istek(kim, "GET", "/siparisler").status_code == 403


def test_siparis_vermek_musteriye_ozel(api):
    for kim in ("satici1", "admin1"):
        assert api.istek(kim, "POST", "/siparisler", json={"urun_id": 1}).status_code == 403


@pytest.mark.parametrize(
    ("islem", "durum", "kim", "beklenen"),
    [
        ("odeme", "olusturuldu", "musteri2", 404),
        ("odeme", "olusturuldu", "satici1", 403),
        ("odeme", "olusturuldu", "admin1", 403),
        ("kargo", "odendi", "satici2", 404),
        ("kargo", "odendi", "musteri1", 403),
        ("kargo", "odendi", "admin1", 403),
        ("teslim", "kargolandi", "musteri1", 403),
        ("teslim", "kargolandi", "satici1", 403),
        ("iptal", "olusturuldu", "musteri2", 404),
        ("iptal", "olusturuldu", "satici1", 403),
        ("iade", "teslim_edildi", "musteri2", 404),
        ("iade", "teslim_edildi", "satici1", 403),
    ],
)
def test_siparis_islemleri_yasak(api, islem, durum, kim, beklenen):
    sid = api.siparis(durum)
    assert api.istek(kim, "POST", f"/siparisler/{sid}/{islem}").status_code == beklenen
    assert api.ok("admin1", "GET", f"/siparisler/{sid}")["durum"] == durum


def test_baskasinin_kargolanmis_siparisi_404_kendininki_409(api):
    sid = api.siparis("kargolandi")
    assert api.istek("musteri2", "POST", f"/siparisler/{sid}/iptal").status_code == 404
    assert api.istek("musteri1", "POST", f"/siparisler/{sid}/iptal").status_code == 409


def test_adres_degistirme(api):
    sid = api.siparis()
    assert api.istek("musteri2", "PATCH", f"/siparisler/{sid}/adres", json={"adres": "X"}).status_code == 404
    assert api.istek("satici1", "PATCH", f"/siparisler/{sid}/adres", json={"adres": "X"}).status_code == 403
    assert api.ok("admin1", "GET", f"/siparisler/{sid}")["adres"] == "Örnek Mah. 1, Ankara"


def test_iade_okuma_ve_karar(api):
    iid = api.iade()
    for kim in ("musteri1", "satici1", "admin1"):
        assert api.istek(kim, "GET", f"/iadeler/{iid}").status_code == 200
    for kim in ("musteri2", "satici2"):
        assert api.istek(kim, "GET", f"/iadeler/{iid}").status_code == 404
    assert api.istek("satici2", "POST", f"/iadeler/{iid}/onay").status_code == 404
    assert api.istek("musteri1", "POST", f"/iadeler/{iid}/onay").status_code == 403
    assert api.istek("musteri2", "POST", f"/iadeler/{iid}/red").status_code == 403
    assert api.ok("admin1", "POST", f"/iadeler/{iid}/red")["durum"] == "reddedildi"


def test_kullanici_profili(api):
    assert api.ok("musteri1", "GET", "/kullanicilar/1")["telefon"] == "0500 000 00 01"
    assert api.ok("admin1", "GET", "/kullanicilar/1")["ad"] == "musteri1"
    for kim in ("musteri2", "satici1"):
        assert api.istek(kim, "GET", "/kullanicilar/1").status_code == 404
        assert api.istek(kim, "PATCH", "/kullanicilar/1", json={"adres": "X"}).status_code == 404
    assert api.ok("musteri1", "PATCH", "/kullanicilar/1", json={"adres": "Yeni"})["adres"] == "Yeni"
    assert "parola_ozeti" not in api.ok("admin1", "GET", "/kullanicilar/1")


def test_urunler(api):
    assert api.ok("satici1", "POST", "/urunler", json={"ad": "Mouse", "fiyat": 200})["satici_id"] == 3
    for kim in ("musteri1", "admin1"):
        assert api.istek(kim, "POST", "/urunler", json={"ad": "x", "fiyat": 1}).status_code == 403
    assert api.ok("satici1", "PATCH", "/urunler/1", json={"fiyat": 500})["fiyat"] == 500
    assert api.istek("satici2", "PATCH", "/urunler/1", json={"fiyat": 1}).status_code == 404
    assert api.istek("musteri1", "PATCH", "/urunler/1", json={"fiyat": 1}).status_code == 403
    assert api.c.get("/urunler/1").json()["fiyat"] == 500


@pytest.mark.parametrize("kim", ["musteri1", "satici1"])
def test_admin_uclari_yalnizca_admin(api, kim):
    assert api.istek(kim, "GET", "/admin/kullanicilar").status_code == 403
    assert api.istek(kim, "DELETE", "/admin/kullanicilar/2").status_code == 403
    assert api.istek(kim, "PATCH", f"/admin/kullanicilar/{1 if kim == 'musteri1' else 3}/rol",
                     json={"rol": "admin"}).status_code == 403  # fmt: skip
    assert api.istek(kim, "GET", "/admin/raporlar/satis").status_code == 403


def test_admin_islemleri(api):
    assert len(api.ok("admin1", "GET", "/admin/kullanicilar")) == 6
    api.siparis("odendi")
    api.siparis(urun=2, musteri="musteri2")
    api.siparis("iptal_edildi")
    rapor = api.ok("admin1", "GET", "/admin/raporlar/satis")
    assert rapor == {
        "siparis_sayisi": 2, "toplam_tutar": 1350,
        "saticilar": [
            {"satici_id": 3, "siparis_sayisi": 1, "toplam_tutar": 450},
            {"satici_id": 4, "siparis_sayisi": 1, "toplam_tutar": 900},
        ],
    }  # fmt: skip
    assert api.ok("admin1", "PATCH", "/admin/kullanicilar/2/rol", json={"rol": "satici"})["rol"] == "satici"
    assert api.istek("admin1", "PATCH", "/admin/kullanicilar/2/rol", json={"rol": "kral"}).status_code == 422
    assert api.istek("admin1", "DELETE", "/admin/kullanicilar/2").status_code == 409  # siparişi var
    assert api.istek("admin1", "DELETE", "/admin/kullanicilar/3").status_code == 409  # ürünü var
    assert api.istek("admin1", "DELETE", "/admin/kullanicilar/6").status_code == 204
    assert api.istek("admin1", "DELETE", "/admin/kullanicilar/6").status_code == 404
