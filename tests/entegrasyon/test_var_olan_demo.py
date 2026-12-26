"""#59 2/3: var olan kaynak gerçek demo API'de (B-05, B-08, F-05; F-02 sınırı).

Kullanıcı kaydı API'den oluşturulmaz, seed'de vardır; kural dosyası ``var_olan: kimlik`` ile tanımlar.
Kaydın id'si, sahibi olan test kullanıcısının giriş yanıtındaki ``kullanici_id``'dir.

- Açıklı sürümde başkasının kaydını okuma (B-05) ve güncelleme (B-08), kendi rolünü değiştirme (F-05)
  bulunmalı. Açıklar uçta yalnızca rol değil sahiplik denetimini de kaldırdığı için satıcı hücreleri de
  ihlal verir.
- F-02 (satıcının kullanıcı silmesi) bu modelle bulunamaz: satıcının kendi rolündeki kayıtların ürünü var,
  silme her iki sürümde de 409 döner. Bu sınır testte sabitlenir.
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

SAHIBI_YA_DA_ADMIN = [
    {"rol": "musteri", "sahip": "kendisi"},
    {"rol": "satici", "sahip": "kendisi"},
    {"rol": "admin"},
]

KURAL = {
    "roller": ["musteri", "satici", "admin"],
    "kaynaklar": {"kullanici": {"var_olan": "kimlik"}},
    "kurallar": [
        {
            "kaynak": "kullanici",
            "islem": "goruntule",
            "uc": "GET /kullanicilar/{id}",
            "izin": SAHIBI_YA_DA_ADMIN,
        },
        {
            "kaynak": "kullanici",
            "islem": "guncelle",
            "uc": "PATCH /kullanicilar/{id}",
            "govde": {"adres": "Radde test adresi"},
            "basari": {"kod": 200},
            "izin": SAHIBI_YA_DA_ADMIN,
        },
        {
            "kaynak": "kullanici",
            "islem": "rol_degistir",
            "uc": "PATCH /admin/kullanicilar/{id}/rol",
            "govde": {"rol": "admin"},
            "izin": {"rol": "admin"},
        },
        {
            "kaynak": "kullanici",
            "islem": "sil",
            "uc": "DELETE /admin/kullanicilar/{id}",
            "izin": {"rol": "admin"},
        },
    ],
}


def _tara(demo, veri, mod, yontem, *, sifirla=True, yikici=True):
    ks = ayristir(veri)
    yap = hedef_yukle(KOK / "ornekler" / "hedef-demo.yaml", ortam=PAROLALAR, roller=ks.roller)
    if not sifirla:
        object.__setattr__(yap.hedef, "sifirla", None)
    o = Oturumlar(Istemci(yap.hedef, istemci=demo, uyku=lambda _: None, yikici_izin=yikici), yap)
    with pytest.MonkeyPatch.context() as mp:
        mp.delenv("RADDE_DEMO_ACIKLAR", raising=False)
        mp.setenv("RADDE_DEMO_MOD", mod)
        return tara(ks, o, karar=karar_fonksiyonu(yontem, ks, o), karsilastirma_yontemi=YONTEMLER[yontem])


@pytest.fixture(scope="module", autouse=True)
def _sonra_sifirla(demo):
    """Taramanın son hücreleri admin kayıtlarını siler; oturumu paylaşan sonraki testler temiz başlasın."""
    yield
    assert demo.post("/test/sifirla").status_code < 300


@pytest.fixture(scope="module")
def taramalar(demo):
    return {(mod, y): _tara(demo, KURAL, mod, y) for mod in ("acikli", "duzeltilmis") for y in YONTEMLER}


def test_raporlar_semaya_uyar(taramalar):
    for r in taramalar.values():
        jsonschema.validate(r, SEMA)
        assert len(r["harita"]) == 4 * 6 and {h["durum"] for h in r["harita"]} == {"-"}


def test_acikli_surumde_b05_b08_f05_bulunur(taramalar):
    beklenen = {
        "kullanici.goruntule/musteri/baskasi/-": "BOLA",  # B-05
        "kullanici.goruntule/satici/baskasi/-": "BOLA",
        "kullanici.guncelle/musteri/baskasi/-": "BOLA",  # B-08
        "kullanici.guncelle/satici/baskasi/-": "BOLA",
        "kullanici.rol_degistir/musteri/kendisi/-": "BFLA",  # F-05
        "kullanici.rol_degistir/satici/kendisi/-": "BFLA",
    }
    for (mod, _), r in taramalar.items():
        if mod == "acikli":
            assert {b["parmak_izi"]: b["sinif"] for b in r["bulgular"]} == beklenen


def test_f02_bu_modelle_bulunamaz(taramalar):
    """Satıcının kendi rolündeki kayıtların ürünü var: silme iki sürümde de 409, hücre uyumlu kalır."""
    r = taramalar[("acikli", "kod+govde+okuma")]
    for sahip in ("kendisi", "baskasi"):
        (h,) = [
            h for h in r["harita"] if (h["kural"], h["rol"], h["sahip"]) == ("kullanici.sil", "satici", sahip)
        ]
        assert (h["gercek"], h["sonuc"]) == ("yasak", "uyumlu")


def test_duzeltilmis_surumde_yanlis_alarm_yok(taramalar):
    for (mod, _), r in taramalar.items():
        if mod == "duzeltilmis":
            assert r["bulgular"] == [] and {h["sonuc"] for h in r["harita"]} == {"uyumlu"}


def test_kayit_sahibin_kimligi_baskasi_ayni_rolden(taramalar):
    bulgular = {b["parmak_izi"]: b for b in taramalar[("acikli", "kod")]["bulgular"]}
    b05 = bulgular["kullanici.goruntule/musteri/baskasi/-"]
    assert b05["kanit"]["istek"]["yol"] == "/kullanicilar/1"  # musteri1'in kaydı (seed id 1)
    assert b05["kanit"]["istek"]["kullanici"] == "musteri2"
    assert [a["islem"] for a in b05["en_kisa_yol"]] == ["goruntule"]  # oluşturma adımı yok
    assert "KULLANICI_ID=1" in b05["yeniden_uretme"]
    f05 = bulgular["kullanici.rol_degistir/musteri/kendisi/-"]
    assert (f05["kanit"]["istek"]["yol"], f05["kanit"]["istek"]["kullanici"]) == (
        "/admin/kullanicilar/1/rol",
        "musteri1",
    )


def test_sifirla_yoksa_yazma_hucreleri_denenemez(demo):
    # Önceki taramaların son hücreleri admin kayıtlarını sildi; bu tarama sıfırlamayacağı için önce bir kez.
    assert demo.post("/test/sifirla").status_code < 300
    r = _tara(demo, KURAL, "acikli", "kod", sifirla=False)
    denenemeyen = {h["kural"] for h in r["harita"] if h["sonuc"] == "denenemedi"}
    assert denenemeyen == {"kullanici.guncelle", "kullanici.rol_degistir", "kullanici.sil"}
    assert all("sifirla" in h["aciklama"] for h in r["harita"] if h["sonuc"] == "denenemedi")
    # Okuma hücreleri yine denenir; B-05 bulunur.
    assert {b["parmak_izi"] for b in r["bulgular"]} == {
        "kullanici.goruntule/musteri/baskasi/-",
        "kullanici.goruntule/satici/baskasi/-",
    }
