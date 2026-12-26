"""#59 3/3: kaynaksız (koleksiyon) işlem gerçek demo API'de (F-01, F-03, F-06).

Bu uçlar tek bir kayda değil koleksiyona yapılır; kural ``kaynak`` yerine ``koleksiyon`` ile yazılır, haritada
yalnızca rol boyutu vardır (sahip ve durum ``-``).

- Açıklı sürümde F-01 (giriş yapan herkes kullanıcı listesini görür), F-03 (satıcı dışındaki roller ürün
  ekler) ve F-06 (satıcı satış raporunu görür) BFLA olarak bulunmalı.
- Koleksiyon adı bir kaynakla aynı olabilir (``urun.ekle`` ve ``urun.guncelle``); kaynağa bağlı kural
  bundan etkilenmez (B-06 yine BOLA).
- Düzeltilmiş sürümde hiç bulgu, kısıtlı ya da denenemeyen hücre çıkmamalı.
"""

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
                "govde": {"ad": "Test", "fiyat": 100},
            },
        }
    },
    "kurallar": [
        {
            "koleksiyon": "kullanici",
            "islem": "listele",
            "uc": "GET /admin/kullanicilar",
            "izin": {"rol": "admin"},
        },
        {
            "koleksiyon": "urun",
            "islem": "ekle",
            "uc": "POST /urunler",
            "govde": {"ad": "Radde test ürünü", "fiyat": 100},
            "basari": {"kod": 201},
            "izin": {"rol": "satici"},
        },
        {
            "koleksiyon": "rapor",
            "islem": "satis",
            "uc": "GET /admin/raporlar/satis",
            "izin": {"rol": "admin"},
        },
        {
            "kaynak": "urun",
            "islem": "guncelle",
            "uc": "PATCH /urunler/{id}",
            "govde": {"fiyat": 150},
            "basari": {"kod": 200},
            "izin": {"rol": "satici", "sahip": "kendisi"},
        },
    ],
}


def _tara(demo, mod, yontem):
    ks = ayristir(KURAL)
    yap = hedef_yukle(KOK / "ornekler" / "hedef-demo.yaml", ortam=PAROLALAR, roller=ks.roller)
    o = Oturumlar(Istemci(yap.hedef, istemci=demo, uyku=lambda _: None), yap)
    with pytest.MonkeyPatch.context() as mp:
        mp.delenv("RADDE_DEMO_ACIKLAR", raising=False)
        mp.setenv("RADDE_DEMO_MOD", mod)
        return tara(ks, o, karar=karar_fonksiyonu(yontem, ks, o), karsilastirma_yontemi=YONTEMLER[yontem])


@pytest.fixture(scope="module")
def taramalar(demo):
    return {(mod, y): _tara(demo, mod, y) for mod in ("acikli", "duzeltilmis") for y in YONTEMLER}


def test_raporlar_semaya_uyar_ve_koleksiyonda_rol_basina_tek_hucre(taramalar):
    for r in taramalar.values():
        jsonschema.validate(r, SEMA)
        assert (
            len(r["harita"]) == 3 * 3 + 3 * 2
        )  # 3 koleksiyon kuralı x 3 rol + urun.guncelle x 3 rol x 2 sahip
        koleksiyon = [h for h in r["harita"] if h["kural"] != "urun.guncelle"]
        assert {(h["sahip"], h["durum"]) for h in koleksiyon} == {("-", "-")}


def test_acikli_surumde_f01_f03_f06_bulunur(taramalar):
    beklenen = {
        "kullanici.listele/musteri/-/-": "BFLA",  # F-01
        "kullanici.listele/satici/-/-": "BFLA",  # F-01: yalnızca giriş yapılmış mı bakılıyor
        "urun.ekle/musteri/-/-": "BFLA",  # F-03
        "urun.ekle/admin/-/-": "BFLA",  # F-03: denetim tümden kalkmış
        "rapor.satis/satici/-/-": "BFLA",  # F-06
        "urun.guncelle/satici/baskasi/-": "BOLA",  # B-06: aynı adlı kaynak etkilenmez
    }
    for (mod, _), r in taramalar.items():
        if mod == "acikli":
            assert {b["parmak_izi"]: b["sinif"] for b in r["bulgular"]} == beklenen


def test_duzeltilmis_surumde_yanlis_alarm_yok(taramalar):
    for (mod, _), r in taramalar.items():
        if mod == "duzeltilmis":
            assert r["bulgular"] == [] and {h["sonuc"] for h in r["harita"]} == {"uyumlu"}


def test_kaynaksiz_bulguda_hazirlik_ve_degisken_yok(taramalar):
    bulgular = {b["parmak_izi"]: b for b in taramalar[("acikli", "kod")]["bulgular"]}
    f01 = bulgular["kullanici.listele/musteri/-/-"]
    assert (f01["kanit"]["istek"]["yol"], f01["kanit"]["istek"]["kullanici"]) == (
        "/admin/kullanicilar",
        "musteri1",
    )
    assert f01["en_kisa_yol"] == [
        {
            "sira": 1,
            "islem": "listele",
            "uc": "GET /admin/kullanicilar",
            "kullanici": "musteri1",
            "ihlal": True,
        }
    ]
    assert "_ID" not in f01["yeniden_uretme"]
    assert (
        "curl -sS -i -w" in f01["yeniden_uretme"] and '"$HEDEF/admin/kullanicilar"' in f01["yeniden_uretme"]
    )
    f03 = bulgular["urun.ekle/musteri/-/-"]
    assert f03["kanit"]["istek"]["govde"] == {"ad": "Radde test ürünü", "fiyat": 100}


def test_md_ve_html_raporda_kaynaksiz_tablo_tek_sutun(taramalar):
    from radde.cikti import html_rapor, markdown

    r = taramalar[("acikli", "kod")]
    md = markdown(r)
    assert (
        "### `kullanici.listele` · rol: `musteri`\n\n| Kaynaksız işlem |\n|---|\n| Yasak → İzinli 🔴 |" in md
    )
    assert "### `urun.guncelle` · rol: `satici`\n\n| Aşama | Kendi kaydı | Başkasının kaydı |" in md
    h = html_rapor(r)
    assert "<tr><th>Kaynaksız işlem</th></tr>\n<tr><td class='ihlal'>Yasak → İzinli 🔴</td></tr>" in h
