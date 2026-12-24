"""F2 kabul testleri: motor demo API'ye karşı (T17, T19, T20, T21, T22)."""

import json
import shutil
import subprocess
from pathlib import Path

import jsonschema
import pytest
import yaml

from radde.hazirlayici import Hazirlayici
from radde.kesif import kesfet
from radde.openapi import kalip
from radde.openapi import yukle as openapi_yukle
from radde.oturum import OturumHatasi
from radde.yurutucu import deneyecek_kullanici, tara

from .conftest import KOK, KULLANICILAR

SEMA = json.loads((KOK / "radde" / "rapor.schema.json").read_text(encoding="utf-8"))
ACIKLAR = yaml.safe_load((KOK / "demo-api" / "aciklar.yaml").read_text(encoding="utf-8"))["aciklar"]


def test_tum_kullanicilar_giris_yapar(oturumlar):
    assert {ad: oturumlar.kimlik(ad) for ad in KULLANICILAR} == {
        ad: i for i, ad in enumerate(KULLANICILAR, 1)
    }


def test_yanlis_parola_anlasilir_hata(oturumlar):
    oturumlar.yapilandirma.kullanicilar["satici2"].giris.govde["parola"] = "yanlis"
    with pytest.raises(OturumHatasi, match="satici2 giriş yapamadı"):
        oturumlar.token("satici2")


def test_hepsi_giris_tarama_oncesi_her_kullaniciyi_hazirlar(oturumlar):
    """T37: ön denetimden sonra tarama yeniden giriş yapmaz; sıfırlama token'ları ve id'leri bozmaz."""
    oturumlar.hepsi_giris()
    assert oturumlar.istemci.istek_sayisi == len(KULLANICILAR)
    oturumlar.istemci.istek("POST", "/test/sifirla")
    y = oturumlar.istek("musteri1", "GET", "/siparisler")
    assert y.basarili
    assert [oturumlar.kimlik(ad) for ad in KULLANICILAR] == list(range(1, len(KULLANICILAR) + 1))
    assert oturumlar.istemci.istek_sayisi == len(KULLANICILAR) + 2  # yeni giriş isteği yok


def test_hepsi_giris_ilk_yanlis_parolada_durur(oturumlar):
    oturumlar.yapilandirma.kullanicilar["musteri2"].giris.govde["parola"] = "yanlis"
    with pytest.raises(OturumHatasi, match="musteri2 giriş yapamadı"):
        oturumlar.hepsi_giris()
    assert oturumlar.istemci.istek_sayisi == 2


@pytest.mark.parametrize(
    ("kaynak", "durum", "adim_sayisi"),
    [
        ("siparis", "olusturuldu", 1),
        ("siparis", "odendi", 2),
        ("siparis", "kargolandi", 3),
        ("siparis", "teslim_edildi", 4),
        ("siparis", "iptal_edildi", 2),
        ("iade", "acildi", 5),
        ("iade", "onaylandi", 6),
        ("iade", "reddedildi", 6),
    ],
)
def test_her_duruma_hazirlanir(oturumlar, kurallar, kaynak, durum, adim_sayisi):
    hz = Hazirlayici(kurallar, oturumlar)
    h = hz.hazirla(kaynak, durum)
    assert hz.durum_oku(kaynak, h.parametreler) == durum
    assert len(h.adimlar) == adim_sayisi
    assert all(200 <= a.kod < 300 for a in h.adimlar)
    if kaynak == "siparis" and durum == "kargolandi":
        assert [(a.uc, a.kullanici) for a in h.adimlar] == [
            ("POST /siparisler", "musteri1"),
            ("POST /siparisler/{id}/odeme", "musteri1"),
            ("POST /siparisler/{id}/kargo", "satici1"),
        ]


def test_sahiplik_kayittan_okunur(oturumlar, kurallar):
    h = Hazirlayici(kurallar, oturumlar).hazirla("siparis", "odendi")
    assert h.sahipler == {"musteri": "musteri1", "satici": "satici1"}
    sec = lambda rol, sahip: deneyecek_kullanici(kurallar, oturumlar, h, rol, sahip)  # noqa: E731
    assert (sec("musteri", "kendisi"), sec("musteri", "baskasi")) == ("musteri1", "musteri2")
    assert (sec("satici", "kendisi"), sec("satici", "baskasi")) == ("satici1", "satici2")
    assert sec("admin", "kendisi") == sec("admin", "baskasi") == "admin1"
    iade = Hazirlayici(kurallar, oturumlar).hazirla("iade", "acildi")
    assert iade.sahipler == {"musteri": "musteri1", "satici": "satici1"}


def _aciklanabilir(bulgu, kurallar):
    """Bulgu, açık listesindeki bir açıkla açıklanabiliyor mu? (yanlış alarm değil)

    Bir açık, sınıfının bozduğu boyutta eşleşir: BOLA sahiplikte (başkasının kaydı; aynı hatadan
    başka roller de etkilenebilir), BFLA rolde, DURUM aşamada (aynı geçişi yapabilen her rol)."""
    uc = kalip(kurallar.kural(bulgu["kural"]).uc)
    for a in ACIKLAR:
        if kalip(a["uc"]) != uc:
            continue
        if a["sinif"] == "BOLA" and bulgu["sahip"] == "baskasi":
            return a["kod"]
        if a["sinif"] == "BFLA" and a["rol"] == bulgu["rol"]:
            return a["kod"]
        if a["sinif"] == "DURUM" and a["durum"] in ("*", bulgu["durum"]):
            return a["kod"]
        if (
            a["rol"] == bulgu["rol"]
            and a["sahip"] in ("*", bulgu["sahip"])
            and a["durum"] in ("*", bulgu["durum"])
        ):
            return a["kod"]
    return None


@pytest.fixture(scope="module")
def raporlar(demo, kurallar):
    """İki tarama bir kez yapılır: açıklı ve düzeltilmiş."""
    import os

    from radde.istemci import Istemci
    from radde.oturum import Oturumlar
    from radde.yapilandirma import yukle as hedef_yukle

    from .conftest import PAROLALAR

    sonuc = {}
    for mod in ("acikli", "duzeltilmis"):
        os.environ["RADDE_DEMO_MOD"] = mod
        os.environ.pop("RADDE_DEMO_ACIKLAR", None)
        yap = hedef_yukle(KOK / "ornekler" / "hedef-demo.yaml", ortam=PAROLALAR, roller=kurallar.roller)
        o = Oturumlar(Istemci(yap.hedef, istemci=demo, uyku=lambda _: None), yap)
        sonuc[mod] = tara(kurallar, o, kural_dosyasi="ornekler/kurallar/siparis.yaml")
    os.environ["RADDE_DEMO_MOD"] = "duzeltilmis"
    return sonuc


def test_raporlar_semaya_uyar(raporlar):
    for rapor in raporlar.values():
        jsonschema.validate(rapor, SEMA)
        assert len(rapor["harita"]) == 168


def test_duzeltilmis_surumde_bulgu_yok(raporlar):
    rapor = raporlar["duzeltilmis"]
    sonuclar = {h["sonuc"] for h in rapor["harita"]}
    denenemeyen = [h for h in rapor["harita"] if h["sonuc"] == "denenemedi"]
    assert rapor["bulgular"] == [] and "kisitli" not in sonuclar, sonuclar
    assert denenemeyen == []


BEKLENEN_ACIKLAR = {  # kural dosyasının kapsadığı açıklar ve Radde'nin bulması gereken bir kombinasyon
    "B-01": "siparis.goruntule/musteri/baskasi/odendi",
    "B-07": "siparis.kargola/satici/baskasi/odendi",
    "D-01": "siparis.iptal/musteri/kendisi/kargolandi",
    "D-02": "siparis.iade_ac/musteri/kendisi/kargolandi",
    "D-03": "siparis.kargola/satici/kendisi/olusturuldu",
    "D-04": "iade.onayla/musteri/kendisi/acildi",
    "D-05": "iade.onayla/satici/kendisi/onaylandi",
    "D-06": "siparis.odeme/musteri/kendisi/iptal_edildi",
}


def test_acikli_surumde_kapsanan_aciklar_bulunur(raporlar):
    parmak_izleri = {b["parmak_izi"] for b in raporlar["acikli"]["bulgular"]}
    eksik = {kod: pi for kod, pi in BEKLENEN_ACIKLAR.items() if pi not in parmak_izleri}
    assert eksik == {}


def test_acikli_surumde_her_bulgu_bir_acikla_aciklanir(raporlar, kurallar):
    aciklanamayan = [
        b["parmak_izi"] for b in raporlar["acikli"]["bulgular"] if not _aciklanabilir(b, kurallar)
    ]
    assert aciklanamayan == [], aciklanamayan


def test_bulgu_icerigi(raporlar):
    b = next(
        x
        for x in raporlar["acikli"]["bulgular"]
        if x["parmak_izi"] == "siparis.iptal/musteri/kendisi/kargolandi"
    )
    assert b["sinif"] == "DURUM" and b["risk"] == "yuksek"
    assert [a["kullanici"] for a in b["en_kisa_yol"]] == ["musteri1", "musteri1", "satici1", "musteri1"]
    assert b["kanit"]["istek"]["basliklar"]["Authorization"] == "Bearer $TOKEN_MUSTERI1"
    assert "eyJ" not in json.dumps(raporlar["acikli"])
    goruntule = next(x for x in raporlar["acikli"]["bulgular"] if x["kural"] == "siparis.goruntule")
    assert goruntule["sinif"] == "BOLA" and goruntule["risk"] == "yuksek"  # adres döndürüyor (K-04)


@pytest.mark.skipif(shutil.which("bash") is None, reason="bash yok")
def test_yeniden_uretme_betikleri_gecerli(raporlar):
    for b in raporlar["acikli"]["bulgular"]:
        p = subprocess.run(
            [shutil.which("bash"), "-n"], input=b["yeniden_uretme"].encode(), capture_output=True
        )
        if b"WSL" in p.stderr:
            pytest.skip("çalışan bash yok")
        assert p.returncode == 0, (b["parmak_izi"], p.stderr)


@pytest.mark.parametrize(("deger", "beklenen"), [("acikli", "izinli"), ("duzeltilmis", "yasak")])
def test_kesif_bfla_uclarini_gosterir(oturumlar, mod, deger, beklenen):
    mod(deger)
    uclar = openapi_yukle(KOK / "tests" / "veri" / "demo-api-openapi.json")
    taslak = kesfet(uclar, oturumlar, ["musteri", "satici", "admin"])
    satir = {u["uc"]: u for u in taslak["uclar"]}
    assert satir["GET /admin/kullanicilar"]["roller"]["musteri"]["karar"] == beklenen  # F-01
    assert satir["GET /admin/raporlar/satis"]["roller"]["satici"]["karar"] == beklenen  # F-06
    assert satir["GET /admin/kullanicilar"]["yuksek_riskli"] is True
    assert "denenmedi" in satir["DELETE /admin/kullanicilar/{id}"]


def test_ornek_yetki_matrisi_guncel():
    yol = Path(KOK / "ornekler" / "yetki-matrisi-taslak.yaml")
    taslak = yaml.safe_load(yol.read_text(encoding="utf-8"))
    satir = {u["uc"]: u for u in taslak["uclar"]}
    assert satir["GET /admin/kullanicilar"]["roller"]["musteri"]["karar"] == "izinli"


def test_surum_farki_duzeltilmisten_acikliya(raporlar):
    """T34 kabul: düzeltilmiş ve açıklı raporlar karşılaştırılınca açıklar yeni bulgu olarak çıkar."""
    from radde.cikti import dogrula
    from radde.fark import fark

    for r in raporlar.values():
        dogrula(r)
    f = fark(raporlar["duzeltilmis"], raporlar["acikli"])
    assert len(f["yeni_bulgular"]) == len(raporlar["acikli"]["bulgular"]) == 21
    assert f["kapanan"] == [] and f["suren"] == []
    assert {h["tur"] for h in f["degisen_hucreler"]} == {"yeni_ihlal"}
