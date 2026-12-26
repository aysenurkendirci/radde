"""#59 1/3: durumsuz kaynak gerçek demo API'de (B-06, ``PATCH /urunler/{id}``).

Ürünün durumu yok; kural dosyası ``durumlar`` yazmadan tanımlar. Açıklı sürümde satıcı başka satıcının ürününü
güncelleyebiliyor (B-06): tek bulgu ``urun.guncelle/satici/baskasi/-`` olmalı. Düzeltilmiş sürümde hiç bulgu,
kısıtlı ya da denenemeyen hücre çıkmamalı. ``oku`` verilmezse sahiplik oluşturma yanıtından çıkarılır.
"""

import copy
import json

import jsonschema
import pytest

from radde.istemci import Istemci
from radde.karsilastir import YONTEMLER, karar_fonksiyonu
from radde.kural import ayristir
from radde.oturum import Oturumlar
from radde.yapilandirma import yukle as hedef_yukle
from radde.yurutucu import tara

from .conftest import KOK, PAROLALAR

SEMA = json.loads((KOK / "radde" / "rapor.schema.json").read_text(encoding="utf-8"))

KURAL = {
    "roller": ["musteri", "satici", "admin"],
    "kaynaklar": {
        "urun": {
            "sahipler": {"satici": "$.satici_id"},
            "olustur": {
                "uc": "POST /urunler",
                "rol": "satici",
                "id": "$.id",
                "govde": {"ad": "Radde test ürünü", "fiyat": 100},
            },
            "oku": {"uc": "GET /urunler/{id}", "rol": "musteri"},
        }
    },
    "kurallar": [
        {
            "kaynak": "urun",
            "islem": "guncelle",
            "uc": "PATCH /urunler/{id}",
            "govde": {"fiyat": 150},
            "basari": {"kod": 200},
            "izin": {"rol": "satici", "sahip": "kendisi"},
        }
    ],
}


def _okusuz():
    veri = copy.deepcopy(KURAL)
    del veri["kaynaklar"]["urun"]["oku"]
    return veri


@pytest.fixture(scope="module")
def taramalar(demo):
    sonuc = {}
    with pytest.MonkeyPatch.context() as mp:
        mp.delenv("RADDE_DEMO_ACIKLAR", raising=False)
        for ad, veri in (("oku", KURAL), ("okusuz", _okusuz())):
            ks = ayristir(veri)
            for mod in ("acikli", "duzeltilmis"):
                mp.setenv("RADDE_DEMO_MOD", mod)
                for yontem in YONTEMLER:
                    yap = hedef_yukle(KOK / "ornekler" / "hedef-demo.yaml", ortam=PAROLALAR, roller=ks.roller)
                    o = Oturumlar(Istemci(yap.hedef, istemci=demo, uyku=lambda _: None), yap)
                    sonuc[(ad, mod, yontem)] = tara(
                        ks, o, karar=karar_fonksiyonu(yontem, ks, o), karsilastirma_yontemi=YONTEMLER[yontem]
                    )
    return sonuc


def test_raporlar_semaya_uyar(taramalar):
    for r in taramalar.values():
        jsonschema.validate(r, SEMA)
        assert len(r["harita"]) == 6 and {h["durum"] for h in r["harita"]} == {"-"}


def test_acikli_surumde_b06_bulunur(taramalar):
    for (_, mod, _), r in taramalar.items():
        if mod != "acikli":
            continue
        assert [b["parmak_izi"] for b in r["bulgular"]] == ["urun.guncelle/satici/baskasi/-"]
        assert r["bulgular"][0]["sinif"] == "BOLA"
        assert {h["sonuc"] for h in r["harita"]} == {"uyumlu", "ihlal"}


def test_duzeltilmis_surumde_yanlis_alarm_yok(taramalar):
    for (_, mod, _), r in taramalar.items():
        if mod != "duzeltilmis":
            continue
        assert r["bulgular"] == [] and {h["sonuc"] for h in r["harita"]} == {"uyumlu"}


def test_hazirlik_yalniz_olusturma_adimi(taramalar):
    bulgu = taramalar[("oku", "acikli", "kod+govde+okuma")]["bulgular"][0]
    assert [a["islem"] for a in bulgu["en_kisa_yol"]] == ["urun oluştur", "guncelle"]
    assert bulgu["en_kisa_yol"][0]["kullanici"] == "satici1"
    assert bulgu["en_kisa_yol"][1]["kullanici"] == "satici2"
