"""#59 1/3: durumsuz kaynak (``durumlar`` yazılmayan kaynak).

Kaynağın tek, örtük durumu ``-`` olur; harita her rol ve sahiplik için tek hücre üretir, parmak izi biçimi
(``<kaynak>.<islem>/<rol>/<sahip>/<durum>``) değişmez. Gerçek demo API'deki davranış
tests/entegrasyon/test_durumsuz_demo.py'de.
"""

import copy
import json
from pathlib import Path

import jsonschema
import pytest

from radde.bulgu import BulguHatasi, parmak_izi, parmak_izi_coz, siniflandir
from radde.harita import tum_kombinasyonlar
from radde.kural import DURUMSUZ, KuralHatasi, ayristir, yukle

KOK = Path(__file__).resolve().parents[1]
SEMA = json.loads((KOK / "radde" / "rapor.schema.json").read_text(encoding="utf-8"))


def temel():
    return {
        "roller": ["musteri", "satici", "admin"],
        "kaynaklar": {
            "urun": {
                "sahipler": {"satici": "$.satici_id"},
                "olustur": {
                    "uc": "POST /urunler",
                    "rol": "satici",
                    "id": "$.id",
                    "govde": {"ad": "a", "fiyat": 1},
                },
                "oku": {"uc": "GET /urunler/{id}", "rol": "musteri"},
            },
            "siparis": {
                "durumlar": ["olusturuldu", "odendi"],
                "olustur": {
                    "uc": "POST /urunler/{urun_id}/siparis",
                    "rol": "musteri",
                    "id": "$.id",
                    "once": {"kaynak": "urun", "parametre": "urun_id"},
                },
                "oku": {"uc": "GET /siparisler/{id}", "rol": "admin", "durum_alani": "$.durum"},
                "gecisler": {
                    "odendi": {"onceki": "olusturuldu", "uc": "POST /siparisler/{id}/odeme", "rol": "musteri"}
                },
            },
        },
        "kurallar": [
            {
                "kaynak": "urun",
                "islem": "guncelle",
                "uc": "PATCH /urunler/{id}",
                "basari": {"kod": 200},
                "izin": {"rol": "satici", "sahip": "kendisi"},
            }
        ],
    }


def test_durumsuz_kaynagin_tek_ortuk_durumu_var():
    ks = ayristir(temel())
    assert ks.kaynaklar["urun"] == (DURUMSUZ,) == ("-",)
    assert ks.tanimlar["urun"].durumsuz and not ks.tanimlar["siparis"].durumsuz
    assert ks.tanimlar["urun"].oku.durum_alani is None
    assert ks.tanimlar["siparis"].olustur.once.durum == DURUMSUZ


def test_harita_rol_ve_sahiplik_basina_tek_hucre():
    ks = ayristir(temel())
    hucreler = tum_kombinasyonlar(ks)
    assert len(hucreler) == 3 * 2
    assert {h.durum for h in hucreler} == {"-"}
    izinli = {(h.rol, h.sahip) for h in hucreler if h.beklenen_izinli}
    assert izinli == {("satici", "kendisi")}


def test_siniflandirma_durumsuz_kaynakta():
    ks = ayristir(temel())
    kural = ks.kural("urun.guncelle")
    assert siniflandir(ks, kural, "satici", "baskasi") == "BOLA"
    assert siniflandir(ks, kural, "musteri", "kendisi") == "BFLA"


def test_parmak_izi_durum_yerinde_tire():
    assert parmak_izi("urun.guncelle", "satici", "baskasi", "-") == "urun.guncelle/satici/baskasi/-"
    assert parmak_izi_coz("urun.guncelle/satici/baskasi/-").durum == "-"
    gecersizler = (
        "urun.guncelle/satici/baskasi/--",
        "urun.guncelle/satici/baskasi/-x",
        "urun.guncelle/-/baskasi/-",
    )
    for gecersiz in gecersizler:
        with pytest.raises(BulguHatasi):
            parmak_izi_coz(gecersiz)


def test_sema_durumsuz_hucreyi_ve_bulguyu_kabul_eder():
    durum = {"$ref": "#/$defs/durum", "$defs": SEMA["$defs"]}
    pi = {"$ref": "#/$defs/parmak_izi", "$defs": SEMA["$defs"]}
    jsonschema.validate("-", durum)
    jsonschema.validate("urun.guncelle/satici/baskasi/-", pi)
    for gecersiz in ("--", "", "Odendi"):
        with pytest.raises(jsonschema.ValidationError):
            jsonschema.validate(gecersiz, durum)


@pytest.mark.parametrize(
    ("degistir", "mesaj"),
    [
        (lambda v: v["kaynaklar"]["urun"].update(gecisler={}), "'gecisler' yazılamaz"),
        (lambda v: v["kaynaklar"]["urun"]["oku"].update(durum_alani="$.durum"), "'durum_alani' yazılamaz"),
        (lambda v: v["kurallar"][0]["izin"].update(durum="-"), "koşulda 'durum' yazılamaz"),
        (lambda v: v["kurallar"][0].update(basari={"durum": "guncellendi"}), "yalnızca 'kod'"),
        (lambda v: v["kaynaklar"]["siparis"]["olustur"]["once"].update(durum="-"), "durumsuz; 'durum'"),
        (lambda v: v["kaynaklar"]["siparis"]["durumlar"].append("-"), "durum adı olamaz"),
        (lambda v: v["kaynaklar"]["siparis"]["oku"].pop("durum_alani"), "'durum_alani' zorunlu"),
        (lambda v: v["kaynaklar"].update(urun=None), "bir sözlük olmalı"),
    ],
)
def test_durumsuz_kaynakta_durum_alanlari_yazilamaz(degistir, mesaj):
    veri = copy.deepcopy(temel())
    degistir(veri)
    with pytest.raises(KuralHatasi, match=mesaj):
        ayristir(veri)


def test_durumlu_ust_kaynakta_once_durumu_zorunlu():
    veri = temel()
    veri["kaynaklar"]["urun"]["durumlar"] = ["satista"]
    veri["kaynaklar"]["urun"]["oku"]["durum_alani"] = "$.durum"
    with pytest.raises(KuralHatasi, match="'durum' zorunlu"):
        ayristir(veri)


# demo-tam.yaml #59 ile genişledi; öncesi Deney 3 için ornekler/deney3/demo-tam.yaml'da sabit.
@pytest.mark.parametrize(("dosya", "hucre"), [("kurallar/siparis.yaml", 168), ("deney3/demo-tam.yaml", 294)])
def test_mevcut_kural_dosyalari_degismedi(dosya, hucre):
    ks = yukle(KOK / "ornekler" / dosya)
    assert not any(t.durumsuz for t in ks.tanimlar.values())
    assert len(tum_kombinasyonlar(ks)) == hucre


def test_yalniz_baskasinin_kaydinda_izinli_rolde_durum_sinifi():
    """Durumsuz kaynakta da DURUM çıkabilir: rol yalnızca başkasının kaydında izinliyse kendi kaydı ihlali."""
    veri = temel()
    veri["kurallar"][0]["izin"] = {"rol": "satici", "sahip": "baskasi"}
    ks = ayristir(veri)
    kural = ks.kurallar[0]
    assert siniflandir(ks, kural, "satici", "kendisi") == "DURUM"
    assert siniflandir(ks, kural, "musteri", "baskasi") == "BFLA"


def test_md_ve_html_raporda_durumsuz_asama_adi():
    from radde.cikti import html_rapor, markdown

    hucre = {"kural": "urun.guncelle", "rol": "satici", "durum": DURUMSUZ, "beklenen": "yasak"}
    rapor = {
        "tarama": {
            "hedef": "http://localhost:8000", "kural_dosyasi": "", "baslangic": "2026-12-26T00:00:00+00:00",
            "sure_sn": 1, "istek_sayisi": 1, "karsilastirma_yontemi": "durum_kodu", "motor_surumu": "radde",
        },
        "harita": [
            {**hucre, "sahip": "kendisi", "beklenen": "izinli", "gercek": "izinli", "sonuc": "uyumlu"},
            {**hucre, "sahip": "baskasi", "gercek": "izinli", "sonuc": "ihlal"},
        ],
        "bulgular": [],
    }  # fmt: skip
    assert "| durumsuz | İzinli → İzinli ✅ | Yasak → İzinli 🔴 |" in markdown(rapor)
    assert "<tr><td>durumsuz</td>" in html_rapor(rapor)
