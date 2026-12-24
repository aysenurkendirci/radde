"""T39 (1/2): demo API'nin tam kural dosyası (ornekler/kurallar/demo-tam.yaml).

- Düzeltilmiş sürümde hiç bulgu, kısıtlı ya da denenemeyen hücre çıkmamalı (yanlış alarm yok).
- Açıklı sürümde dosyanın kapsadığı 12 açığın hepsi bulunmalı ve her bulgu bilinen bir açıkla
  açıklanmalı. Eşleştirme açığın sınıfının bozduğu boyutta yapılır (docs/acik-listesi.md, "Etki alanı").
"""

import importlib.util
import json

import jsonschema
import pytest
import yaml

from radde.istemci import Istemci
from radde.karsilastir import VARSAYILAN_YONTEM, YONTEMLER, karar_fonksiyonu
from radde.kural import yukle
from radde.oturum import Oturumlar
from radde.yapilandirma import yukle as hedef_yukle
from radde.yurutucu import tara

from .conftest import KOK, PAROLALAR

KURALLAR = yukle(KOK / "ornekler" / "kurallar" / "demo-tam.yaml")
SEMA = json.loads((KOK / "radde" / "rapor.schema.json").read_text(encoding="utf-8"))
ACIKLAR = yaml.safe_load((KOK / "demo-api" / "aciklar.yaml").read_text(encoding="utf-8"))["aciklar"]

KAPSANAN = {"B-01", "B-02", "B-03", "B-04", "B-07", "F-04", "D-01", "D-02", "D-03", "D-04", "D-05", "D-06"}
# Kullanıcı, ürün ve admin uçları: kural biçimiyle yazılamaz (docs/deneyler/deney1.md)
KAPSAM_DISI = {"B-05", "B-06", "B-08", "F-01", "F-02", "F-03", "F-05", "F-06"}

# Eşleştirme tek yerde: deney ile test aynı ölçsün (deneyler/deney1.py).
_spec = importlib.util.spec_from_file_location("deney1", KOK / "deneyler" / "deney1.py")
deney1 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(deney1)


def eslesen_aciklar(bulgu: dict) -> set[str]:
    """Bulgunun açıklayabildiği açık kodları (sınıfın bozduğu boyutta)."""
    return deney1.eslesen_aciklar(bulgu, KURALLAR.kural(bulgu["kural"]).uc, ACIKLAR)


@pytest.fixture(scope="module")
def taramalar(demo):
    sonuc = {}
    # Ortam değişkenleri her durumda geri alınır: tarama hata verse de açıklı mod sonraki testlere sızmaz.
    with pytest.MonkeyPatch.context() as mp:
        mp.delenv("RADDE_DEMO_ACIKLAR", raising=False)
        for mod in ("acikli", "duzeltilmis"):
            mp.setenv("RADDE_DEMO_MOD", mod)
            yap = hedef_yukle(KOK / "ornekler" / "hedef-demo.yaml", ortam=PAROLALAR, roller=KURALLAR.roller)
            o = Oturumlar(Istemci(yap.hedef, istemci=demo, uyku=lambda _: None), yap)
            sonuc[mod] = tara(
                KURALLAR,
                o,
                kural_dosyasi="ornekler/kurallar/demo-tam.yaml",
                karar=karar_fonksiyonu(VARSAYILAN_YONTEM, KURALLAR, o),
                karsilastirma_yontemi=YONTEMLER[VARSAYILAN_YONTEM],
            )
    return sonuc


def test_kapsam_tanimi_tam():
    assert KAPSANAN | KAPSAM_DISI == {a["kod"] for a in ACIKLAR} and not KAPSANAN & KAPSAM_DISI


def test_raporlar_semaya_uyar(taramalar):
    for r in taramalar.values():
        jsonschema.validate(r, SEMA)
        assert len(r["harita"]) == 294


def test_duzeltilmis_surumde_yanlis_alarm_yok(taramalar):
    r = taramalar["duzeltilmis"]
    sorunlu = [h for h in r["harita"] if h["sonuc"] != "uyumlu"]
    assert r["bulgular"] == [] and sorunlu == [], sorunlu[:3]


def test_acikli_surumde_kapsanan_aciklarin_hepsi_bulunur(taramalar):
    bulunan = set().union(*(eslesen_aciklar(b) for b in taramalar["acikli"]["bulgular"]))
    assert KAPSANAN - bulunan == set()
    assert bulunan <= KAPSANAN  # kapsam dışı uçlara kural yok, onlardan bulgu çıkamaz


def test_acikli_surumde_her_bulgu_bir_acikla_aciklanir(taramalar):
    r = taramalar["acikli"]
    aciklanamayan = [b["parmak_izi"] for b in r["bulgular"] if not eslesen_aciklar(b)]
    assert aciklanamayan == []
    assert {h["sonuc"] for h in r["harita"]} <= {"uyumlu", "ihlal"}
