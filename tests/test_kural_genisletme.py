"""T18: kural biçimine eklenen alanlar (docs/sozlesmeler.md)."""

import copy
from pathlib import Path

import pytest

from radde.cli import main
from radde.kural import Basari, KuralHatasi, ayristir, eksik_uclar, yukle
from radde.openapi import yukle as openapi_yukle

KOK = Path(__file__).resolve().parents[1]
ORNEK = KOK / "ornekler" / "kurallar" / "siparis.yaml"
DEMO_SEMA = KOK / "tests" / "veri" / "demo-api-openapi.json"


def temel():
    return {
        "roller": ["musteri", "satici", "admin"],
        "kaynaklar": {
            "siparis": {
                "durumlar": ["olusturuldu", "odendi", "kargolandi"],
                "sahipler": {"musteri": "$.musteri_id"},
                "olustur": {
                    "uc": "POST /siparisler",
                    "rol": "musteri",
                    "id": "$.id",
                    "govde": {"urun_id": 1},
                },
                "oku": {"uc": "GET /siparisler/{id}", "rol": "admin", "durum_alani": "$.durum"},
                "gecisler": {
                    "odendi": {
                        "onceki": "olusturuldu",
                        "uc": "POST /siparisler/{id}/odeme",
                        "rol": "musteri",
                    },
                    "kargolandi": {"onceki": "odendi", "uc": "POST /siparisler/{id}/kargo", "rol": "satici"},
                },
            },
            "iade": {
                "durumlar": ["acildi"],
                "olustur": {
                    "uc": "POST /siparisler/{siparis_id}/iade",
                    "rol": "musteri",
                    "id": "$.id",
                    "once": {"kaynak": "siparis", "durum": "kargolandi", "parametre": "siparis_id"},
                },
            },
        },
        "kurallar": [
            {
                "kaynak": "siparis",
                "islem": "iptal",
                "uc": "POST /siparisler/{id}/iptal",
                "basari": {"durum": "iptal_edildi"},
                "risk": "yuksek",
                "izin": {"rol": "musteri", "sahip": "kendisi", "durum": "olusturuldu"},
            }
        ],
    }


def test_ornek_dosya_yeni_alanlarla_okunuyor():
    ks = yukle(ORNEK)
    siparis = ks.tanimlar["siparis"]
    assert siparis.sahipler == {"musteri": "$.musteri_id", "satici": "$.satici_id"}
    assert siparis.olustur.govde == {"urun_id": 1}
    assert siparis.oku.durum_alani == "$.durum"
    assert siparis.gecisler["kargolandi"].rol == "satici"
    assert siparis.gecisler["kargolandi"].sahip == "kendisi"
    iade = ks.tanimlar["iade"]
    assert iade.olustur.once.kaynak == "siparis" and iade.olustur.once.parametre == "siparis_id"
    iptal = ks.kural("siparis.iptal")
    assert iptal.uc == "POST /siparisler/{id}/iptal" and iptal.basari == Basari(durum="iptal_edildi")
    assert ks.kural("siparis.goruntule").basari == Basari(kodlar=(200,))


def test_eski_bicim_hala_gecerli():
    veri = {
        "roller": ["musteri"],
        "kaynaklar": {"siparis": {"durumlar": ["olusturuldu"]}},
        "kurallar": [{"kaynak": "siparis", "islem": "iptal", "izin": {"rol": "musteri"}}],
    }
    ks = ayristir(veri)
    assert ks.kural("siparis.iptal").uc is None and ks.tanimlar["siparis"].gecisler == {}


def test_temel_ornek_gecerli():
    ks = ayristir(temel())
    assert ks.kural("siparis.iptal").risk == "yuksek"


def _degistir(yol, deger):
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


S = ("kaynaklar", "siparis")
K = ("kurallar", 0)


@pytest.mark.parametrize(
    ("yol", "deger", "mesaj"),
    [
        ((*S, "gecisler", "kargolandi"), None, "ulaşılamayan durum\\(lar\\): kargolandi"),
        ((*S, "gecisler", "odendi", "onceki"), "kayip", "tanımsız durum 'kayip'"),
        (
            (*S, "gecisler", "iade"),
            {"onceki": "odendi", "uc": "POST /x", "rol": "admin"},
            "tanımsız durum 'iade'",
        ),
        ((*S, "gecisler", "odendi", "rol"), "kurye", "tanımsız rol 'kurye'"),
        ((*S, "gecisler", "odendi", "sahip"), "ben", "'sahip'"),
        ((*S, "gecisler", "odendi", "uc"), "/siparisler/{id}/odeme", "METOT /yol"),
        ((*S, "olustur", "id"), "id", "JSON yolu"),
        ((*S, "olustur", "uc"), "OLUSTUR /siparisler", "METOT /yol"),
        ((*S, "oku", "durum_alani"), None, "'durum_alani' zorunlu"),
        ((*S, "sahipler"), {"kurye": "$.id"}, "tanımsız rol 'kurye'"),
        ((*S, "durum_makinesi"), {}, "bilinmeyen alan"),
        (("kaynaklar", "iade", "olustur", "once", "kaynak"), "iade", "kendisi olan kaynak"),
        (("kaynaklar", "iade", "olustur", "once", "durum"), "iptal_edildi", "tanımsız durum"),
        (("kaynaklar", "iade", "olustur", "once", "parametre"), "id", "olustur.uc içinde geçmeli"),
        ((*K, "basari"), {"durum": "x", "kod": 200}, "tam olarak biri"),
        ((*K, "basari"), {}, "tam olarak biri"),
        ((*K, "basari"), {"kod": [200, 700]}, "HTTP yanıt kodu"),
        ((*K, "basari"), {"kod": True}, "HTTP yanıt kodu"),
        ((*K, "risk"), "kritik", "'risk'"),
        ((*K, "uc"), "POST siparisler", "METOT /yol"),
        ((*K, "aciklama"), "yazım hatası", "bilinmeyen alan"),
        ((*K, "izin"), {"rol": "admin", "sahip": "kendisi"}, "'admin' rolünün bu kaynakta sahipliği yok"),
        ((*S, "gecisler", "kargolandi", "sahip"), "kendisi", "'satici' rolünün bu kaynakta sahipliği yok"),
    ],
)
def test_gecersiz_yeni_alanlar(yol, deger, mesaj):
    with pytest.raises(KuralHatasi, match=mesaj):
        ayristir(_degistir(yol, deger))


def test_uclar_openapi_ile_karsilastirilir():
    sema = [u.ad for u in openapi_yukle(DEMO_SEMA)]
    assert eksik_uclar(yukle(ORNEK), sema) == []
    veri = _degistir((*K, "uc"), "POST /siparisler/{id}/iptal-et")
    assert eksik_uclar(ayristir(veri), sema) == ["siparis.iptal: POST /siparisler/{id}/iptal-et"]


def test_cli_dogrula_openapi(tmp_path, capsys):
    assert main(["dogrula", str(ORNEK), "--openapi", str(DEMO_SEMA)]) == 0
    assert "Tüm uçlar OpenAPI şemasında var" in capsys.readouterr().out
    import yaml

    bozuk = tmp_path / "bozuk.yaml"
    bozuk.write_text(yaml.safe_dump(_degistir((*K, "uc"), "DELETE /siparisler/{id}")), encoding="utf-8")
    assert main(["dogrula", str(bozuk), "--openapi", str(DEMO_SEMA)]) == 2
    assert "DELETE /siparisler/{id}" in capsys.readouterr().err
