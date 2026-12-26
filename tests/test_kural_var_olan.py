"""#59 2/3: var olan kaynak (``olustur`` yerine ``var_olan``).

Kayıt API'den oluşturulmaz, hedefte zaten vardır. ``var_olan: kimlik`` ile kaydın id'si sahibinin giriş
kimliği, ``var_olan: {rol: [id, ...]}`` ile kural dosyasında verilen id'dir. Her rol kendi kaydının sahibidir.
Gerçek demo API'deki davranış tests/entegrasyon/test_var_olan_demo.py'de.
"""

import copy
from types import SimpleNamespace

import pytest

from radde.harita import tum_kombinasyonlar
from radde.hazirlayici import Adim, HazirlamaHatasi, Hazirlayici
from radde.istemci import Yanit
from radde.kural import DURUMSUZ, VAR_OLAN_KIMLIK, KuralHatasi, VarOlan, ayristir
from radde.yeniden import komutlar


def temel():
    return {
        "roller": ["musteri", "admin"],
        "kaynaklar": {"kullanici": {"var_olan": "kimlik"}},
        "kurallar": [
            {
                "kaynak": "kullanici",
                "islem": "goruntule",
                "uc": "GET /kullanicilar/{id}",
                "izin": [{"rol": "musteri", "sahip": "kendisi"}, {"rol": "admin"}],
            }
        ],
    }


def test_var_olan_kaynak_durumsuz_ve_her_rol_sahibi():
    t = ayristir(temel()).tanimlar["kullanici"]
    assert t.var_olan == VarOlan() and t.olustur is None
    assert t.durumsuz and t.durumlar == (DURUMSUZ,)
    assert t.sahipler == {"admin": VAR_OLAN_KIMLIK, "musteri": VAR_OLAN_KIMLIK}


def test_harita_rol_ve_sahiplik_basina_tek_hucre():
    ks = ayristir(temel())
    hucreler = {(k.rol, k.sahip): k.beklenen_izinli for k in tum_kombinasyonlar(ks)}
    assert hucreler == {
        ("musteri", "kendisi"): True,
        ("musteri", "baskasi"): False,
        ("admin", "kendisi"): True,
        ("admin", "baskasi"): True,
    }


def test_rol_basina_kayit_idleri():
    v = temel()
    v["kaynaklar"]["kullanici"]["var_olan"] = {"musteri": [11, 12], "admin": ["a-1"]}
    t = ayristir(v).tanimlar["kullanici"]
    assert t.var_olan.kayit_id("musteri", 0) == 11
    assert t.var_olan.kayit_id("musteri", 1) == 12
    assert t.var_olan.kayit_id("admin", 0) == "a-1"
    assert t.var_olan.kayit_id("admin", 1) is None


def _degistir(yol, deger):
    def f(v):
        hedef = v
        for anahtar in yol[:-1]:
            hedef = hedef[anahtar]
        hedef[yol[-1]] = deger

    return f


@pytest.mark.parametrize(
    "degistir, mesaj",
    [
        (_degistir(("kaynaklar", "kullanici", "durumlar"), ["aktif", "pasif"]), "durumsuz olmalı"),
        (_degistir(("kaynaklar", "kullanici", "sahipler"), {"musteri": "$.id"}), "'sahipler' yazılmaz"),
        (
            _degistir(
                ("kaynaklar", "kullanici", "olustur"),
                {"uc": "POST /kullanicilar", "rol": "admin", "id": "$.id"},
            ),
            "birlikte yazılamaz",
        ),
        (_degistir(("kaynaklar", "kullanici", "var_olan"), "seed"), "rol -> kayıt id'leri"),
        (_degistir(("kaynaklar", "kullanici", "var_olan"), {}), "rol -> kayıt id'leri"),
        (_degistir(("kaynaklar", "kullanici", "var_olan"), {"musteri": [1]}), "eksik: admin"),
        (
            _degistir(("kaynaklar", "kullanici", "var_olan"), {"musteri": [], "admin": [1]}),
            "boş olmayan listesi",
        ),
        (
            _degistir(("kaynaklar", "kullanici", "var_olan"), {"musteri": [True], "admin": [1]}),
            "boş olmayan listesi",
        ),
        (
            _degistir(("kaynaklar", "kullanici", "var_olan"), {"satici": [1], "musteri": [1], "admin": [1]}),
            "satici",
        ),
    ],
)
def test_hatali_var_olan(degistir, mesaj):
    v = temel()
    degistir(v)
    with pytest.raises(KuralHatasi, match=mesaj):
        ayristir(v)


def test_var_olan_ust_kaynak_olamaz():
    v = temel()
    v["kaynaklar"]["adres"] = {
        "olustur": {
            "uc": "POST /kullanicilar/{kullanici_id}/adresler",
            "rol": "musteri",
            "id": "$.id",
            "once": {"kaynak": "kullanici", "parametre": "kullanici_id"},
        }
    }
    with pytest.raises(KuralHatasi, match="üst kaynak olamaz"):
        ayristir(v)


class SahteOturumlar:
    """Hazırlayıcının kullandığı kadarı: yapılandırma, kimlik ve istek."""

    def __init__(self, kimlikler, okuma_kodu=200):
        kullanicilar = {
            "musteri": [SimpleNamespace(ad="musteri1"), SimpleNamespace(ad="musteri2")],
            "admin": [SimpleNamespace(ad="admin1")],
        }
        self.yapilandirma = SimpleNamespace(rolun_kullanicilari=lambda rol: kullanicilar.get(rol, []))
        self._kimlikler = kimlikler
        self.okuma_kodu = okuma_kodu
        self.istekler = []

    def kimlik(self, ad):
        return self._kimlikler.get(ad)

    def istek(self, ad, metot, yol, json_govde=None, yikici=False):
        self.istekler.append((ad, metot, yol))
        return Yanit(kod=self.okuma_kodu, govde={}, basliklar={}, kayit=None)


def test_hazirlik_sahibin_kimligiyle_olusturma_yok():
    o = SahteOturumlar({"musteri1": 7, "musteri2": 8, "admin1": 1})
    h = Hazirlayici(ayristir(temel()), o).hazirla("kullanici", DURUMSUZ, rol="musteri")
    assert (h.id, h.parametreler, h.sahipler, h.adimlar) == (7, {"id": 7}, {"musteri": "musteri1"}, [])
    assert o.istekler == []  # hiçbir şey oluşturulmadı


def test_hazirlik_rol_basina_idlerle():
    v = temel()
    v["kaynaklar"]["kullanici"]["var_olan"] = {"musteri": [11, 12], "admin": [5]}
    h = Hazirlayici(ayristir(v), SahteOturumlar({})).hazirla("kullanici", DURUMSUZ, rol="admin")
    assert (h.id, h.sahipler) == (5, {"admin": "admin1"})


def test_hazirlik_okuma_verilmisse_kayit_okunur():
    v = temel()
    v["kaynaklar"]["kullanici"]["oku"] = {"uc": "GET /kullanicilar/{id}", "rol": "admin"}
    o = SahteOturumlar({"musteri1": 7})
    h = Hazirlayici(ayristir(v), o).hazirla("kullanici", DURUMSUZ, rol="musteri")
    assert o.istekler == [("admin1", "GET", "/kullanicilar/7")]
    assert [a.islem for a in h.adimlar] == ["kullanici oku"]
    o.okuma_kodu = 404
    hz = Hazirlayici(ayristir(v), o)
    with pytest.raises(HazirlamaHatasi, match="okunamadı"):
        hz.hazirla("kullanici", DURUMSUZ, rol="musteri")


@pytest.mark.parametrize(
    "kimlikler, rol, mesaj",
    [
        ({}, "musteri", "giris.kimlik"),
        ({"musteri1": 7}, None, "denenen rol gerekli"),
        ({"musteri1": 7}, "satici", "test kullanıcısı yok"),
    ],
)
def test_hazirlik_hatalari(kimlikler, rol, mesaj):
    hz = Hazirlayici(ayristir(temel()), SahteOturumlar(kimlikler))
    with pytest.raises(HazirlamaHatasi, match=mesaj):
        hz.hazirla("kullanici", DURUMSUZ, rol=rol)


def test_yeniden_uretme_var_olan_kaydin_idsini_yazar():
    ks = ayristir(temel())
    h = Hazirlayici(ks, SahteOturumlar({"musteri1": 7})).hazirla("kullanici", DURUMSUZ, rol="musteri")
    ihlal = Adim(1, "goruntule", "GET /kullanicilar/{id}", "musteri2", "kullanici", 200, ihlal=True)
    betik = komutlar([*h.adimlar, ihlal], degiskenler={"KULLANICI_ID": h.id})
    assert "KULLANICI_ID=7" in betik
    assert '"$HEDEF/kullanicilar/$KULLANICI_ID"' in betik


def test_mevcut_kural_dosyalari_etkilenmez():
    v = copy.deepcopy(temel())
    del v["kaynaklar"]["kullanici"]["var_olan"]
    v["kaynaklar"]["kullanici"]["sahipler"] = {"musteri": "$.id"}
    t = ayristir(v).tanimlar["kullanici"]
    assert t.var_olan is None and t.sahipler == {"musteri": "$.id"}
