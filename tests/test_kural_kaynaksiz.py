"""#59 3/3: kaynaksız (koleksiyon) işlem (``kaynak`` yerine ``koleksiyon``).

İşlem tek bir kayda değil koleksiyona yapılır; hazırlık yoktur, yalnızca rol boyutu vardır. Haritada her rol
için tek hücre çıkar, parmak izinde sahip ve durumun yerinde ``-`` durur. Gerçek demo API'deki davranış
tests/entegrasyon/test_kaynaksiz_demo.py'de.
"""

import copy
from pathlib import Path
from types import SimpleNamespace

import pytest

from radde.bulgu import BulguHatasi, bulgu_olustur, parmak_izi, parmak_izi_coz, siniflandir
from radde.harita import Kombinasyon, kombinasyonlar, sahiplikler, tablo, tum_kombinasyonlar
from radde.kural import DURUMSUZ, SAHIPSIZ, KuralHatasi, ayristir, yukle
from radde.yoksay import parmak_izi_sorunu
from radde.yurutucu import deneyecek_kullanici

KOK = Path(__file__).resolve().parents[1]


def temel():
    return {
        "roller": ["musteri", "satici", "admin"],
        "kaynaklar": {"urun": {"durumlar": ["taslak", "yayinda"]}},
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
                "basari": {"kod": 201},
                "izin": {"rol": ["satici", "admin"]},
            },
            {
                "kaynak": "urun",
                "islem": "yayinla",
                "izin": {"rol": "satici", "sahip": "kendisi", "durum": "taslak"},
            },
        ],
    }


def test_kaynaksiz_kural_ayristirilir():
    ks = ayristir(temel())
    listele = ks.kural("kullanici.listele")
    assert listele.kaynaksiz and listele.kaynak == "kullanici" and listele.uc == "GET /admin/kullanicilar"
    assert "kullanici" not in ks.kaynaklar  # koleksiyon adı kaynak olarak tanımlanmaz
    assert not ks.kural("urun.yayinla").kaynaksiz


def test_koleksiyon_adi_kaynakla_ayni_olabilir_durumlari_karismaz():
    ks = ayristir(temel())
    assert ks.durumlari(ks.kural("urun.ekle")) == (DURUMSUZ,)
    assert ks.durumlari(ks.kural("urun.yayinla")) == ("taslak", "yayinda")


def test_harita_rol_basina_tek_hucre():
    ks = ayristir(temel())
    hucreler = {
        (k.rol, k.sahip, k.durum): k.beklenen_izinli for k in kombinasyonlar(ks, ks.kural("urun.ekle"))
    }
    assert hucreler == {
        ("musteri", "-", "-"): False,
        ("satici", "-", "-"): True,
        ("admin", "-", "-"): True,
    }
    assert sahiplikler(ks.kural("urun.ekle")) == (SAHIPSIZ,)
    assert sahiplikler(ks.kural("urun.yayinla")) == ("kendisi", "baskasi")
    assert len(tum_kombinasyonlar(ks)) == 3 + 3 + 3 * 2 * 2


def test_tablo_tek_sutun():
    ks = ayristir(temel())
    assert tablo(ks, ks.kural("kullanici.listele"), "musteri").splitlines() == [
        "### kullanici.listele · rol: musteri",
        "",
        "| Kaynaksız işlem |",
        "|---|",
        "| Yasak |",
    ]
    assert "| Aşama | Kendi kaydı | Başkasının kaydı |" in tablo(ks, ks.kural("urun.yayinla"), "satici")


def test_yalniz_kaynaksiz_kurallardan_olusan_dosya():
    v = temel()
    v["kaynaklar"] = {}
    v["kurallar"] = v["kurallar"][:2]
    assert len(tum_kombinasyonlar(ayristir(v))) == 6


@pytest.mark.parametrize(
    ("degistir", "mesaj"),
    [
        (lambda k: k.update(kaynak="urun"), "tam olarak biri"),
        (lambda k: k.pop("koleksiyon"), "tam olarak biri"),
        (lambda k: k.update(koleksiyon="Kullanici"), "'koleksiyon' küçük harf"),
        (lambda k: k.update(koleksiyon=["kullanici"]), "'koleksiyon' küçük harf"),
        (lambda k: k.update(izin={"rol": "admin", "sahip": "kendisi"}), "'sahip' ve 'durum' yazılmaz"),
        (lambda k: k.update(izin={"rol": "admin", "sahip": "herhangi"}), "'sahip' ve 'durum' yazılmaz"),
        (lambda k: k.update(izin=[{"rol": "satici"}, {"rol": "admin", "durum": "x"}]), r"izin\[2\]"),
        (lambda k: k.update(basari={"durum": "silindi"}), "işlem kaynaksız"),
        (lambda k: k.update(uc="GET /admin/kullanicilar/{id}"), "ucunda parametre olamaz"),
        (lambda k: k.update(izin={"rol": "misafir"}), "tanımsız rol"),
    ],
)
def test_hatali_kaynaksiz_kural(degistir, mesaj):
    v = temel()
    degistir(v["kurallar"][0])
    with pytest.raises(KuralHatasi, match=mesaj):
        ayristir(v)


def test_ayni_ad_iki_kez_yazilamaz():
    v = temel()
    v["kurallar"].append({"kaynak": "urun", "islem": "ekle", "izin": {"rol": "satici"}})
    with pytest.raises(KuralHatasi, match="ikinci kural"):
        ayristir(v)


def test_kaynaklar_sozluk_olmali():
    v = temel()
    v["kaynaklar"] = []
    with pytest.raises(KuralHatasi, match="'kaynaklar' bir sözlük olmalı"):
        ayristir(v)


# ---- Parmak izi, sınıf, yok sayma ----


def test_parmak_izi_kaynaksizda_sahip_ve_durum_tire():
    pi = parmak_izi_coz("kullanici.listele/musteri/-/-")
    assert (pi.kaynak, pi.islem, pi.rol, pi.sahip, pi.durum) == ("kullanici", "listele", "musteri", "-", "-")
    assert str(pi) == "kullanici.listele/musteri/-/-"
    assert parmak_izi_coz("urun.guncelle/satici/baskasi/-").sahip == "baskasi"  # durumsuz kaynak aynı kalır


@pytest.mark.parametrize("metin", ["kullanici.listele/musteri/-/taslak", "kullanici.listele/musteri/-"])
def test_parmak_izinde_tek_tire_sahip_gecersiz(metin):
    with pytest.raises(BulguHatasi, match="kaynaksız işlemde"):
        parmak_izi_coz(metin)


def test_kaynaksiz_yasak_hucre_her_zaman_bfla():
    ks = ayristir(temel())
    assert siniflandir(ks, ks.kural("kullanici.listele"), "musteri", SAHIPSIZ) == "BFLA"
    with pytest.raises(BulguHatasi, match="sahip şunlardan biri olmalı: -"):
        siniflandir(ks, ks.kural("kullanici.listele"), "musteri", "kendisi")


def test_bulgu_olustur_kaynaksiz():
    ks = ayristir(temel())
    k = Kombinasyon("urun.ekle", "musteri", SAHIPSIZ, DURUMSUZ, False)
    b = bulgu_olustur(ks, k, True)
    assert (b.parmak_izi, b.sinif, b.risk) == ("urun.ekle/musteri/-/-", "BFLA", "yuksek")
    assert bulgu_olustur(ks, k, False) is None
    with pytest.raises(BulguHatasi, match="sahip şunlardan biri olmalı"):
        bulgu_olustur(ks, Kombinasyon("urun.ekle", "musteri", "baskasi", DURUMSUZ, False), True)
    assert parmak_izi("urun.ekle", "musteri", SAHIPSIZ, DURUMSUZ) == "urun.ekle/musteri/-/-"


@pytest.mark.parametrize(
    ("metin", "sorun"),
    [
        ("kullanici.listele/musteri/-/-", None),
        ("kullanici.listele/musteri/kendisi/-", "kaynaksız işlem; sahip ve durum '-' olmalı"),
        ("urun.yayinla/satici/-/-", "kaynağa bağlı; sahip 'kendisi' ya da 'baskasi' olmalı"),
        ("urun.yayinla/satici/kendisi/taslak", None),
    ],
)
def test_yok_sayma_kaydi_kuralla_dogrulanir(metin, sorun):
    s = parmak_izi_sorunu(metin, ayristir(temel()))
    assert s is None if sorun is None else sorun in s


def test_deneyen_rolun_ilk_kullanicisi():
    ks = ayristir(temel())
    oturumlar = SimpleNamespace(
        yapilandirma=SimpleNamespace(
            rolun_kullanicilari=lambda rol: [SimpleNamespace(ad=f"{rol}1"), SimpleNamespace(ad=f"{rol}2")]
        )
    )
    # Hazırlık yok: koleksiyon adı kaynak tanımı olmasa da (kullanici) sahip "-" kaynağa bakmadan çözülür.
    h = SimpleNamespace(kaynak="kullanici", sahipler={})
    assert deneyecek_kullanici(ks, oturumlar, h, "musteri", SAHIPSIZ) == "musteri1"


def test_mevcut_kural_dosyalari_etkilenmez():
    assert len(tum_kombinasyonlar(yukle(KOK / "ornekler" / "kurallar" / "siparis.yaml"))) == 168
    assert len(tum_kombinasyonlar(yukle(KOK / "ornekler" / "deney3" / "demo-tam.yaml"))) == 294  # #59 öncesi
    v = copy.deepcopy(temel())
    v["kurallar"] = v["kurallar"][2:]
    assert not any(k.kaynaksiz for k in ayristir(v).kurallar)
