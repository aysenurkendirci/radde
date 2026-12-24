"""F3 kabul: üç karar yöntemi demo API'ye karşı (T23–T25) ve yok sayma (T27)."""

import datetime as dt

import jsonschema
import pytest

from radde.istemci import Istemci
from radde.karsilastir import YONTEMLER, karar_fonksiyonu
from radde.oturum import Oturumlar
from radde.yapilandirma import yukle as hedef_yukle
from radde.yoksay import kayit_olustur, uygula
from radde.yurutucu import tara

from .conftest import KOK, PAROLALAR
from .test_motor_demo import BEKLENEN_ACIKLAR, SEMA


@pytest.fixture(scope="module")
def taramalar(demo, kurallar):
    sonuc = {}

    def getir(mod, yontem):
        if (mod, yontem) not in sonuc:
            # Ortam her durumda geri alınır: tarama hata verse de açıklı mod sonraki testlere sızmaz.
            with pytest.MonkeyPatch.context() as mp:
                mp.setenv("RADDE_DEMO_MOD", mod)
                mp.delenv("RADDE_DEMO_ACIKLAR", raising=False)
                yap = hedef_yukle(
                    KOK / "ornekler" / "hedef-demo.yaml", ortam=PAROLALAR, roller=kurallar.roller
                )
                o = Oturumlar(Istemci(yap.hedef, istemci=demo, uyku=lambda _: None), yap)
                sonuc[(mod, yontem)] = tara(
                    kurallar,
                    o,
                    karar=karar_fonksiyonu(yontem, kurallar, o),
                    karsilastirma_yontemi=YONTEMLER[yontem],
                )
        return sonuc[(mod, yontem)]

    return getir


@pytest.mark.parametrize("yontem", ["kod+govde", "kod+govde+okuma"])
def test_yontemler_ayni_aciklari_bulur_yanlis_alarm_yok(taramalar, yontem):
    acikli, duzeltilmis = taramalar("acikli", yontem), taramalar("duzeltilmis", yontem)
    for r in (acikli, duzeltilmis):
        jsonschema.validate(r, SEMA)
        assert r["tarama"]["karsilastirma_yontemi"] == YONTEMLER[yontem]
    bulunan = {b["parmak_izi"] for b in acikli["bulgular"]}
    assert {k: v for k, v in BEKLENEN_ACIKLAR.items() if v not in bulunan} == {}
    assert duzeltilmis["bulgular"] == []
    assert {h["sonuc"] for h in duzeltilmis["harita"]} == {"uyumlu"}


def test_yeniden_okuma_kanita_yazilir(taramalar):
    r = taramalar("acikli", "kod+govde+okuma")
    d01 = next(b for b in r["bulgular"] if b["parmak_izi"] == "siparis.iptal/musteri/kendisi/kargolandi")
    assert d01["kanit"]["dogrulama"]["once"] == "kargolandi"
    assert d01["kanit"]["dogrulama"]["sonra"] == "iptal_edildi"
    assert d01["kanit"]["dogrulama"]["istek"]["kullanici"] == "admin1"


def test_yok_sayilan_bulgu_raporda_kalir(taramalar):
    import copy

    r = copy.deepcopy(taramalar("acikli", "kod+govde+okuma"))
    pi = BEKLENEN_ACIKLAR["D-06"]
    kayit = kayit_olustur({"parmak_izi": pi, "gerekce": "deneme", "ekleyen": "test", "tarih": "2026-12-24"})
    uygula(r, [kayit], bugun=dt.date(2026, 12, 24))
    jsonschema.validate(r, SEMA)
    yok = [b for b in r["bulgular"] if b["yok_sayildi"]]
    assert [b["parmak_izi"] for b in yok] == [pi] and yok[0]["yok_sayma"]["ekleyen"] == "test"
