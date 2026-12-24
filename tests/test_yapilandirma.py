"""T15: hedef yapılandırması ve test kullanıcı profilleri."""

import copy
from pathlib import Path

import pytest

from radde.yapilandirma import YapilandirmaHatasi, ayristir, izinli_mi, yukle

ORNEK = Path(__file__).resolve().parents[1] / "ornekler" / "hedef-demo.yaml"
ORTAM = {
    f"{ad.upper()}_PAROLA": f"p-{ad}"
    for ad in ("musteri1", "musteri2", "satici1", "satici2", "admin1", "admin2")
}


def temel():
    return {
        "hedef": {
            "adres": "http://localhost:8000",
            "openapi": "/openapi.json",
            "izinli_hostlar": ["localhost"],
        },
        "kullanicilar": {
            ad: {
                "rol": "musteri",
                "giris": {"uc": "POST /auth/giris", "govde": {"kullanici": ad}, "token": "$.token"},
            }
            for ad in ("m1", "m2")
        },
    }


def test_ornek_dosya_gecerli_ve_parolalar_ortamdan():
    y = yukle(ORNEK, ortam=ORTAM, roller=["musteri", "satici", "admin"])
    assert y.hedef.izinli_hostlar == ("localhost", "127.0.0.1", "demo-api")
    assert y.hedef.sifirla == "POST /test/sifirla"
    assert y.openapi_adresi == "http://localhost:8000/openapi.json"
    assert y.kullanicilar["satici2"].giris.govde == {"kullanici": "satici2", "parola": "p-satici2"}
    assert [k.ad for k in y.rolun_kullanicilari("admin")] == ["admin1", "admin2"]


def test_ornek_dosyada_acik_parola_yok():
    metin = ORNEK.read_text(encoding="utf-8")
    assert metin.count("${") == 6 and "p-" not in metin


def test_eksik_ortam_degiskeni_adiyla_bildirilir():
    with pytest.raises(YapilandirmaHatasi, match="ADMIN2_PAROLA"):
        yukle(ORNEK, ortam={k: v for k, v in ORTAM.items() if k != "ADMIN2_PAROLA"})


def _bozuk(yol, deger):
    veri = copy.deepcopy(temel())
    hedef = veri
    *ust, son = yol
    for parca in ust:
        hedef = hedef[parca]
    if deger is None:
        del hedef[son]
    else:
        hedef[son] = deger
    return veri


@pytest.mark.parametrize(
    ("yol", "deger", "mesaj"),
    [
        (("hedef", "izinli_hostlar"), [], "boş olamaz"),
        (("hedef", "izinli_hostlar"), None, "boş olamaz"),
        (("hedef", "adres"), "http://ornek.com", "izinli hostlar arasında değil"),
        (("hedef", "adres"), "ftp://localhost", "http"),
        (("hedef", "openapi"), "https://baska.site/openapi.json", "openapi izinli"),
        (("hedef", "saniyede_istek"), 0, "saniyede_istek"),
        (("hedef", "saniyede_istek"), True, "saniyede_istek"),
        (("hedef", "sifirla"), "sifirla", "METOT /yol"),
        (("kullanicilar", "m2"), None, "en az iki"),
        (("kullanicilar", "m1", "giris", "token"), "token", "JSON yolu"),
        (("kullanicilar", "m1", "giris", "uc"), "/auth/giris", "METOT /yol"),
        (("kullanicilar", "m1", "rol"), None, "rol zorunlu"),
        (("kullanicilar",), {}, "boş olmayan"),
        (("hedef",), None, "'hedef' bölümü eksik"),
    ],
)
def test_gecersiz_yapilandirma(yol, deger, mesaj):
    with pytest.raises(YapilandirmaHatasi, match=mesaj):
        ayristir(_bozuk(yol, deger), ortam={})


def test_kural_rollerinin_her_biri_icin_iki_kullanici():
    assert ayristir(temel(), ortam={}, roller=["musteri"])
    with pytest.raises(YapilandirmaHatasi, match="'admin' rolü için en az iki"):
        ayristir(temel(), ortam={}, roller=["musteri", "admin"])
    with pytest.raises(YapilandirmaHatasi, match="tanımsız rol"):
        ayristir(temel(), ortam={}, roller=["admin"])


@pytest.mark.parametrize(
    ("adres", "beklenen"),
    [
        ("http://localhost:8000/siparisler", True),
        ("http://LOCALHOST:8000/", True),
        ("http://localhost.ornek.com/", False),
        ("http://ornek.com/?localhost", False),
    ],
)
def test_izinli_mi(adres, beklenen):
    assert izinli_mi(adres, ["localhost"]) is beklenen
