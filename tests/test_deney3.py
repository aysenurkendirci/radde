"""Deney 3 (T41) saf fonksiyonları: sanal roller, doğru uydurma ve CI süresi modeli. Ağ gerektirmez."""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest
import yaml

from radde.harita import tum_kombinasyonlar
from radde.kural import ayristir as kural_ayristir
from radde.yapilandirma import ayristir as hedef_ayristir

KOK = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("deney3", KOK / "deneyler" / "deney3.py")
deney3 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(deney3)

KURAL = yaml.safe_load((KOK / deney3.KURAL_DOSYASI).read_text(encoding="utf-8"))
HEDEF = yaml.safe_load((KOK / deney3.HEDEF_DOSYASI).read_text(encoding="utf-8"))
ORTAM = {
    f"{a.upper()}_PAROLA": "x" for a in ("musteri1", "musteri2", "satici1", "satici2", "admin1", "admin2")
}


def _yukle(n: int):
    kv, hv = deney3.sanal_rollerle(KURAL, HEDEF, n)
    kurallar = kural_ayristir(kv)
    return kurallar, hedef_ayristir(hv, ortam=ORTAM, roller=kurallar.roller)


def test_sanal_roller_sirayla_eklenir_ve_dosyalar_motorla_yuklenir():
    kurallar, yap = _yukle(6)
    assert kurallar.roller == ("musteri", "satici", "admin", "musteri_2", "satici_2", "admin_2")
    # Her sanal rolün iki kullanıcısı var ve kaynak rolün hesaplarıyla giriş yapıyor.
    for sanal, kaynak in (("musteri_2", "musteri"), ("satici_2", "satici"), ("admin_2", "admin")):
        sanallar = yap.rolun_kullanicilari(sanal)
        kaynaklar = yap.rolun_kullanicilari(kaynak)
        assert [k.giris.govde for k in sanallar] == [k.giris.govde for k in kaynaklar]
        assert len(sanallar) == 2


def test_sanal_rolun_izinleri_ve_sahipligi_kaynak_rolle_ayni():
    kurallar, _ = _yukle(5)
    assert (
        kurallar.tanimlar["siparis"].sahipler["musteri_2"] == kurallar.tanimlar["siparis"].sahipler["musteri"]
    )
    assert kurallar.tanimlar["iade"].sahipler["satici_2"] == kurallar.tanimlar["iade"].sahipler["satici"]
    assert "admin_2" not in kurallar.tanimlar["siparis"].sahipler  # admin'in sahipliği yok, sanalının da
    for kural in kurallar.kurallar:
        for durum in kurallar.kaynaklar[kural.kaynak]:
            for sahip in ("kendisi", "baskasi"):
                assert kural.izinli_mi("musteri_2", sahip, durum) == kural.izinli_mi("musteri", sahip, durum)
                assert kural.izinli_mi("satici_2", sahip, durum) == kural.izinli_mi("satici", sahip, durum)


def test_kombinasyon_rol_sayisiyla_dogrusal_buyur():
    sayilar = [len(tum_kombinasyonlar(_yukle(n)[0])) for n in (3, 4, 5, 6)]
    assert sayilar[0] == 294
    assert {b - a for a, b in zip(sayilar, sayilar[1:], strict=False)} == {294 // 3}


def test_kaynak_veri_degismez_ve_az_rol_reddedilir():
    once = yaml.safe_dump(KURAL), yaml.safe_dump(HEDEF)
    deney3.sanal_rollerle(KURAL, HEDEF, 6)
    assert (yaml.safe_dump(KURAL), yaml.safe_dump(HEDEF)) == once
    with pytest.raises(ValueError, match="az olamaz"):
        deney3.sanal_rollerle(KURAL, HEDEF, 2)


def test_dogru_uydur():
    a, b, artik = deney3.dogru_uydur([1, 2, 3], [12, 22, 32])
    assert (round(a, 6), round(b, 6), round(artik, 6)) == (10, 2, 0)
    _, _, artik = deney3.dogru_uydur([0, 1, 2], [0, 2, 1])
    assert artik == pytest.approx(1.0)  # doğru y = 0,5x + 0,5; en büyük artık x=1'de
    with pytest.raises(ValueError):
        deney3.dogru_uydur([1], [1])
    with pytest.raises(ValueError):
        deney3.dogru_uydur([2, 2], [1, 3])


def test_ci_modeli():
    olcumler = [{"is_sn": 180, "tara_sn": 137}, {"is_sn": 190, "tara_sn": 142}]
    c = deney3.ci_sabiti(olcumler)
    assert c["sabit_sn"] == 48  # en kötüsü (190 - 142), ortalaması değil
    assert c["sabit_sn_ort"] == 45.5
    assert c["istek_basi_sn"] == round(142 / deney3.CI_ISTEK, 4)
    assert deney3.ci_suresi(1000, 40, 0.1) == 140
    assert deney3.en_fazla_istek(600, 40, 0.1) == 5600
    assert deney3.en_fazla_istek(30, 40, 0.1) == 0


def test_kapasite_verim_ve_sinirda_sigan_istek():
    k = deney3.kapasite([{"hiz": 100, "istek_sn": 74.5}, {"hiz": 10, "istek_sn": 10.0}], 49, 600)
    assert [(x["verim"], x["en_fazla_istek"]) for x in k] == [(74, 41049), (100, 5510)]
    assert k[0]["hiz"] == 100  # ölçüm alanları korunur


def test_markdown_ozet_ve_tablolar():
    TEMIZ = {"bulgu": 0, "denenemedi": 0}
    s = {
        "radde": "0.1.0",
        "kurallar": deney3.KURAL_DOSYASI,
        "yontem": "kod+govde+okuma",
        "rol_sayisi": [
            {"rol": 3, "roller": ["a", "b", "c"], "kombinasyon": 300, "istek": 2600, **TEMIZ},
            {"rol": 4, "roller": ["a", "b", "c", "a_2"], "kombinasyon": 400, "istek": 3460, **TEMIZ},
        ],
        "kural_basina": [
            {"kural": "k.bir", "uc": "GET /k/{id}", "durum": 2, "kombinasyon": 12, "istek": 100, "giris": 4},
            {"kural": "k.iki", "uc": "GET /k/{id}/x", "durum": 2, "kombinasyon": 12, "istek": 90, "giris": 4},
        ],
        "toplanabilirlik": {"kural_basina_toplam_istek": 186, "tam_tarama_istek": 186, "esit": True},
        "dogru": {"istek_kombinasyon": 8.6, "sabit": 20.0, "en_buyuk_artik": 0.0},
        "ci": {
            "sabit_sn": 49, "sabit_sn_ort": 44.0, "istek_basi_sn": 0.1036, "olcumler": deney3.CI_OLCUMLERI,
            "istek": 1370, "hiz": 10, "sinir_sn": 600, "en_fazla_istek": 5318, "hiz_calistirma": 1,
            "kapasite": deney3.kapasite(
                [{"hiz": 10, "istek": 2530, "tara_sn": 254, "is_sn": 300, "istek_sn": 10.0},
                 {"hiz": 100, "istek": 2530, "tara_sn": 35, "is_sn": 77, "istek_sn": 74.5}], 49, 600,
            ),
        },
    }  # fmt: skip
    md = deney3.markdown(s)
    assert "| 2 (hesap) | — | 200 |" in md  # 300 - (400 - 300)
    assert "| 4 | a, b, c, a_2 | 400 | 3.460 | +860 | 0 | 0 |" in md
    assert "| `k.iki` | `GET /k/{id}/x` | 2 | 12 | 90 | 7,5 | 186 |" in md  # birikimli: 100 + (90 - 4)
    assert "**5.318** istek" in md and "(eşit)" in md
    assert "kombinasyon başına **8,60** istek" in md and "× 0,104 sn" in md  # Türkçe ondalık
    assert "| 100 | 2.530 | 74,5 | %74 | 35 sn | 1 dk 17 sn | 41.049 |" in md
    # 49 + 2530 × 0,1036 = 311 sn tahmin, 300 sn ölçülen
    assert "model 5 dk 11 sn diyor, ölçülen iş 5 dk 00 sn (model 11 sn ihtiyatlı)" in md
