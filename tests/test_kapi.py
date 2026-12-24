"""T37: CI kapısı kararı (eşik, yalnızca yeni bulgular) ve çıkış kodu sabitleri."""

import copy
import json
from pathlib import Path

import pytest

from radde.kapi import (
    CIKIS_AYAR,
    CIKIS_BULGU,
    CIKIS_TEMIZ,
    CIKIS_ULASILAMADI,
    RISK_SIRASI,
    denenen_hucre_sayisi,
    denenme_orani,
    esigi_gecer_mi,
    esik_dogrula,
    hic_denenmedi_mi,
    kapi,
    parmak_izleri,
)

KOK = Path(__file__).resolve().parents[1]
ORNEK = json.loads((KOK / "ornekler" / "rapor-ornek.json").read_text(encoding="utf-8"))
YOK_SAYILAN = "siparis.odeme/musteri/kendisi/iptal_edildi"  # örnekte yok sayılmış
ACIK = [b["parmak_izi"] for b in ORNEK["bulgular"] if not b["yok_sayildi"]]


def rapor_riskli(**riskler):
    """Örnek rapor; verilen parmak izlerinin riski değiştirilmiş."""
    r = copy.deepcopy(ORNEK)
    for b in r["bulgular"]:
        if b["parmak_izi"] in riskler:
            b["risk"] = riskler[b["parmak_izi"]]
    return r


def bos_rapor():
    r = copy.deepcopy(ORNEK)
    r["bulgular"] = []
    return r


# ---------------------------------------------------------------- çıkış kodları


def test_cikis_kodlari_sozlesmeyle_ayni():
    assert (CIKIS_TEMIZ, CIKIS_BULGU, CIKIS_AYAR, CIKIS_ULASILAMADI) == (0, 1, 2, 3)


def test_ornek_rapor_kapiyi_kapatir():
    s = kapi(ORNEK)
    assert s.kapali and s.cikis_kodu == CIKIS_BULGU
    assert list(s.sayilan) == ACIK  # rapordaki sırayla
    assert s.yok_sayilan == (YOK_SAYILAN,)
    assert s.esik_alti == () and s.onceden_var == ()


def test_bulgusuz_rapor_kapiyi_acar():
    s = kapi(bos_rapor())
    assert not s.kapali and s.cikis_kodu == CIKIS_TEMIZ


def test_yalnizca_yok_sayilan_bulgu_kapiyi_kapatmaz():
    """K-04: yok sayılan bulgu raporda kalır ama CI kapısını etkilemez."""
    r = copy.deepcopy(ORNEK)
    r["bulgular"] = [b for b in r["bulgular"] if b["yok_sayildi"]]
    s = kapi(r)
    assert s.cikis_kodu == CIKIS_TEMIZ
    assert s.yok_sayilan == (YOK_SAYILAN,)


# ---------------------------------------------------------------- eşik


@pytest.mark.parametrize(
    ("risk", "esik", "gecer"),
    [
        ("yuksek", "yuksek", True),
        ("orta", "yuksek", False),
        ("dusuk", "yuksek", False),
        ("yuksek", "orta", True),
        ("orta", "orta", True),
        ("dusuk", "orta", False),
        ("yuksek", "dusuk", True),
        ("orta", "dusuk", True),
        ("dusuk", "dusuk", True),
    ],
)
def test_esik_seviye_ve_ustunu_sayar(risk, esik, gecer):
    assert esigi_gecer_mi(risk, esik) is gecer


def test_gecersiz_esik():
    with pytest.raises(ValueError, match="Geçersiz eşik: 'kritik'"):
        esik_dogrula("kritik")
    with pytest.raises(ValueError):
        kapi(ORNEK, esik="Yuksek")  # büyük harf de geçersiz
    assert RISK_SIRASI == ("dusuk", "orta", "yuksek")


def test_esik_altindaki_bulgular_kapiyi_kapatmaz():
    a, b = ACIK[0], ACIK[1]
    r = rapor_riskli(**{a: "orta", b: "dusuk"})
    s = kapi(r, esik="yuksek")
    assert set(s.esik_alti) == {a, b}
    assert a not in s.sayilan and b not in s.sayilan
    assert len(s.sayilan) == len(ACIK) - 2
    s = kapi(r, esik="orta")
    assert s.esik_alti == (b,) and a in s.sayilan


def test_hepsi_esik_altindaysa_kapi_acik():
    r = rapor_riskli(**dict.fromkeys(ACIK, "orta"))
    assert kapi(r, esik="yuksek").cikis_kodu == CIKIS_TEMIZ
    assert kapi(r, esik="orta").cikis_kodu == CIKIS_BULGU
    assert kapi(r).cikis_kodu == CIKIS_BULGU  # varsayılan eşik: hepsi


@pytest.mark.parametrize("risk", RISK_SIRASI)
def test_yok_sayilan_esik_ne_olursa_olsun_sayilmaz(risk):
    r = rapor_riskli(**{YOK_SAYILAN: risk})
    for esik in RISK_SIRASI:
        s = kapi(r, esik=esik)
        assert s.yok_sayilan == (YOK_SAYILAN,)  # eşiğin altında olsa da "yok sayıldı" yazılır
        assert YOK_SAYILAN not in s.esik_alti + s.sayilan


# ---------------------------------------------------------------- yalnızca yeni


def test_ayni_rapora_gore_yeni_bulgu_yok():
    s = kapi(ORNEK, eski=ORNEK)
    assert s.yalniz_yeni and s.cikis_kodu == CIKIS_TEMIZ
    assert list(s.onceden_var) == ACIK


def test_bos_eski_rapora_gore_hepsi_yeni():
    s = kapi(ORNEK, eski=bos_rapor())
    assert list(s.sayilan) == ACIK and s.onceden_var == ()


def test_yalnizca_yeni_cikan_bulgu_sayilir():
    eski = copy.deepcopy(ORNEK)
    yeni_pi = ACIK[-1]
    eski["bulgular"] = [b for b in eski["bulgular"] if b["parmak_izi"] != yeni_pi]
    s = kapi(ORNEK, eski=eski)
    assert s.sayilan == (yeni_pi,)
    assert len(s.onceden_var) == len(ACIK) - 1


def test_eski_raporda_yok_sayilmis_olsa_da_yeni_sayilmaz():
    """Eski raporda yok sayılmış, yeni raporda yok sayma süresi dolmuş: var olan borç, yeni açık değil."""
    yeni = copy.deepcopy(ORNEK)
    for b in yeni["bulgular"]:
        if b["parmak_izi"] == YOK_SAYILAN:
            b["yok_sayildi"] = False
            b.pop("yok_sayma", None)
    s = kapi(yeni, eski=ORNEK)
    assert YOK_SAYILAN in s.onceden_var and YOK_SAYILAN not in s.sayilan
    # --yalniz-yeni olmadan süresi dolan bulgu kapıyı kapatır.
    assert YOK_SAYILAN in kapi(yeni).sayilan


def test_esik_ve_yalniz_yeni_birlikte():
    a = ACIK[0]
    r = rapor_riskli(**{a: "dusuk"})
    s = kapi(r, esik="orta", eski=bos_rapor())
    assert s.esik_alti == (a,)
    assert len(s.sayilan) == len(ACIK) - 1


def test_grup_onceligi():
    """Bir bulgu tek gruba girer: yok sayılan → eşik altı → eski raporda var → sayılan."""
    a = ACIK[0]
    r = rapor_riskli(**{a: "dusuk", YOK_SAYILAN: "dusuk"})
    s = kapi(r, esik="orta", eski=ORNEK)  # ikisi de eski raporda var ve eşiğin altında
    assert s.yok_sayilan == (YOK_SAYILAN,)
    assert s.esik_alti == (a,)  # eşik, "eski raporda var mı"dan önce bakılır
    assert set(s.onceden_var) == set(ACIK) - {a}
    assert s.sayilan == ()
    toplam = s.sayilan + s.yok_sayilan + s.esik_alti + s.onceden_var
    assert sorted(toplam) == sorted(b["parmak_izi"] for b in r["bulgular"])


def test_parmak_izleri_yok_sayilanlari_da_icerir():
    assert parmak_izleri(ORNEK) == set(ACIK) | {YOK_SAYILAN}


# ---------------------------------------------------------------- özet satırı


def test_ozet_satiri():
    assert kapi(bos_rapor()).ozet() == "Kapı açık: kapatan bulgu yok (eşik: dusuk)"
    assert kapi(ORNEK).ozet() == f"Kapı kapalı: {len(ACIK)} bulgu (eşik: dusuk; 1 yok sayıldı)"
    s = kapi(rapor_riskli(**{ACIK[0]: "orta"}), esik="yuksek", eski=bos_rapor())
    assert s.ozet() == (
        f"Kapı kapalı: {len(ACIK) - 1} bulgu "
        "(eşik: yuksek; yalnızca yeni bulgular; 1 yok sayıldı; 1 eşiğin altında)"
    )
    assert "eski raporda da var" in kapi(ORNEK, eski=ORNEK).ozet()


# ---------------------------------------------------------------- hiç denenemedi


def test_ornek_raporda_denenen_hucre_var():
    denenemeyen = sum(h["sonuc"] == "denenemedi" for h in ORNEK["harita"])
    assert denenen_hucre_sayisi(ORNEK["harita"]) == len(ORNEK["harita"]) - denenemeyen
    assert not hic_denenmedi_mi(ORNEK)


def test_hicbir_hucre_denenemediyse_sonuc_sayilmaz():
    r = copy.deepcopy(ORNEK)
    r["bulgular"] = []
    for h in r["harita"]:
        h.update(gercek=None, sonuc="denenemedi", aciklama="Hedef sıfırlanamadı")
    assert hic_denenmedi_mi(r)
    assert kapi(r).cikis_kodu == CIKIS_TEMIZ  # kapı kararı tek başına yeşil derdi; CLI 3 verir


def test_tek_denenen_hucre_yeterli():
    r = copy.deepcopy(ORNEK)
    for h in r["harita"][1:]:
        h.update(gercek=None, sonuc="denenemedi")
    assert not hic_denenmedi_mi(r)


def test_bos_harita_denenemedi_sayilmaz():
    r = bos_rapor()
    r["harita"] = []
    assert not hic_denenmedi_mi(r)  # kural seti boşsa denenecek hücre yok; hata değil


def test_denenme_orani():
    harita = ORNEK["harita"]
    denenen = sum(1 for h in harita if h["sonuc"] != "denenemedi")
    assert denenme_orani(harita) == pytest.approx(100 * denenen / len(harita))
    assert denenme_orani([]) == 100.0  # denenecek bir şey yoktu
    assert denenme_orani([{"sonuc": "denenemedi"}, {"sonuc": "denenemedi"}]) == 0.0
    assert denenme_orani([{"sonuc": "denenemedi"}, {"sonuc": "kisitli"}]) == 50.0
    assert denenme_orani(iter(harita)) == denenme_orani(harita)  # üreteç de olur
