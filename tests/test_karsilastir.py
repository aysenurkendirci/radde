"""T23, T24, T25: yanıt karşılaştırıcı, yeniden okuma, yöntem seçimi (sahte nesnelerle)."""

from dataclasses import dataclass, field
from types import SimpleNamespace

import pytest

from radde.harita import Kombinasyon
from radde.hazirlayici import Hazirlik
from radde.karsilastir import alan_farki, govde_karari, karar_fonksiyonu
from radde.kural import ayristir
from radde.yurutucu import Deneme

KURALLAR = ayristir(
    {
        "roller": ["musteri", "admin"],
        "kaynaklar": {
            "siparis": {
                "durumlar": ["olusturuldu", "kargolandi"],
                "sahipler": {"musteri": "$.musteri_id"},
                "olustur": {"uc": "POST /siparisler", "rol": "musteri", "id": "$.id"},
                "oku": {"uc": "GET /siparisler/{id}", "rol": "admin", "durum_alani": "$.durum"},
                "gecisler": {
                    "kargolandi": {
                        "onceki": "olusturuldu",
                        "uc": "POST /siparisler/{id}/kargo",
                        "rol": "admin",
                    }
                },
            }
        },
        "kurallar": [
            {
                "kaynak": "siparis",
                "islem": "iptal",
                "uc": "POST /siparisler/{id}/iptal",
                "basari": {"durum": "iptal_edildi"},
                "izin": {"rol": "musteri", "sahip": "kendisi", "durum": "olusturuldu"},
            },
            {
                "kaynak": "siparis",
                "islem": "goruntule",
                "uc": "GET /siparisler/{id}",
                "izin": [{"rol": "musteri", "sahip": "kendisi"}, {"rol": "admin"}],
            },
        ],
    }
)


# ---- T23: gövde kararı ----


@pytest.mark.parametrize(
    ("kod", "govde", "referans", "referans_var", "beklenen"),
    [
        (403, {"id": 1}, None, False, "yasak"),
        (200, [], [{"id": 1}], True, "yasak"),  # 200 + boş liste, izinli kullanıcı dolu aldı
        (200, {}, {"id": 1, "durum": "x"}, True, "yasak"),
        (200, {"hata": "yetkisiz"}, None, False, "yasak"),  # 200 + hata gövdesi
        (200, {"error": "forbidden"}, {"id": 1}, True, "yasak"),
        (200, {"success": False, "veri": None}, None, False, "yasak"),
        (200, {"id": 2, "durum": "odendi"}, {"id": 1, "durum": "odendi"}, True, "izinli"),
        (200, {"mesaj": "tamam"}, {"id": 1, "durum": "x"}, True, "belirsiz"),
        (200, [], None, False, "belirsiz"),
        (204, None, None, False, "izinli"),
    ],
)
def test_govde_karari(kod, govde, referans, referans_var, beklenen):
    assert govde_karari(kod, govde, referans, referans_var=referans_var)[0] == beklenen


def test_alan_farki_dinamik_alanlari_yok_sayar():
    assert alan_farki({"id": 1, "durum": "a", "tarih": "x"}, {"id": 2, "durum": "b", "tarih": "y"}) == [
        "durum"
    ]


# ---- T24 ve T25: karar fonksiyonları ----


@dataclass
class SahteOturumlar:
    yanitlar: dict = field(default_factory=dict)
    yapilandirma: object = field(
        default_factory=lambda: SimpleNamespace(
            rolun_kullanicilari=lambda rol: [SimpleNamespace(ad=f"{rol}1"), SimpleNamespace(ad=f"{rol}2")]
        )
    )

    def istek(self, ad, metot, yol, json_govde=None):
        kod, govde = self.yanitlar.get(ad, (200, {"id": 1, "durum": "olusturuldu"}))
        return SimpleNamespace(kod=kod, govde=govde, basarili=200 <= kod < 300)


@dataclass
class SahteHazirlayici:
    sonra: str
    oturumlar: SahteOturumlar

    def durum_oku(self, kaynak, parametreler):
        return self.sonra


def deneme(kural, durum, kod, govde=None, rol="musteri", sahip="baskasi"):
    k = Kombinasyon(kural, rol, sahip, durum, False)
    h = Hazirlik("siparis", durum, 42, {"id": 42}, {"musteri": "musteri1"}, [])
    y = SimpleNamespace(kod=kod, govde=govde, basarili=200 <= kod < 300)
    return Deneme(k, KURALLAR.kural(kural), h, "musteri2", y)


def test_403_dondu_ama_islem_yapildi_yakalanir():
    o = SahteOturumlar()
    karar = karar_fonksiyonu("kod+govde+okuma", KURALLAR, o)
    gercek, dogrulama, neden = karar(
        deneme("siparis.iptal", "olusturuldu", 403), SahteHazirlayici("iptal_edildi", o)
    )
    assert gercek == "izinli" and "403" in neden
    assert dogrulama == {
        "istek": {
            "metot": "GET",
            "yol": "/siparisler/42",
            "kullanici": "admin1",
            "basliklar": {"Authorization": "Bearer $TOKEN_ADMIN1"},
        },
        "once": "olusturuldu",
        "sonra": "iptal_edildi",
    }
    # Aynı durum yalnızca koda bakan yöntemlerde kaçar.
    for yontem in ("kod", "kod+govde"):
        assert (
            karar_fonksiyonu(yontem, KURALLAR, o)(deneme("siparis.iptal", "olusturuldu", 403), None)[0]
            == "yasak"
        )


def test_200_dondu_ama_islem_yapilmadi():
    o = SahteOturumlar()
    karar = karar_fonksiyonu("kod+govde+okuma", KURALLAR, o)
    gercek, _, neden = karar(
        deneme("siparis.iptal", "olusturuldu", 200, {}), SahteHazirlayici("olusturuldu", o)
    )
    assert gercek == "yasak" and "değişmedi" in neden
    assert (
        karar_fonksiyonu("kod", KURALLAR, o)(deneme("siparis.iptal", "olusturuldu", 200, {}), None)[0]
        == "izinli"
    )


def test_okuma_isleminde_izinli_yanitla_karsilastirilir():
    o = SahteOturumlar(yanitlar={"musteri1": (200, [{"id": 42}])})
    karar = karar_fonksiyonu("kod+govde", KURALLAR, o)
    assert karar(deneme("siparis.goruntule", "olusturuldu", 200, []), None)[0] == "yasak"  # 200 + boş liste


def test_bilinmeyen_yontem():
    with pytest.raises(ValueError, match="Bilinmeyen yöntem"):
        karar_fonksiyonu("sezgi", KURALLAR, SahteOturumlar())
