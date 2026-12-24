"""T26: bulgu sınıflandırma, risk ve parmak izi (K-04)."""

from pathlib import Path

import pytest
import yaml

from radde.bulgu import (
    RISKLER,
    SINIFLAR,
    SONUCLAR,
    Bulgu,
    BulguHatasi,
    bulgu_olustur,
    bulgular,
    kombinasyon_parmak_izi,
    ozetle,
    parmak_izi,
    parmak_izi_coz,
    risk,
    risk_hesapla,
    siniflandir,
    sonuc,
)
from radde.harita import Kombinasyon, tum_kombinasyonlar
from radde.kural import ayristir, yukle

KOK = Path(__file__).resolve().parents[1]
KURALLAR = yukle(KOK / "ornekler" / "kurallar" / "siparis.yaml")


def kural_seti(izin, **kural):
    """İki rol, iki durumlu tek kurallık küçük set."""
    return ayristir(
        {
            "roller": ["musteri", "admin"],
            "kaynaklar": {"siparis": {"durumlar": ["olusturuldu", "kargolandi"]}},
            "kurallar": [{"kaynak": "siparis", "islem": "iptal", "izin": izin, **kural}],
        }
    )


def komb(ks, kural, rol, sahip, durum):
    return Kombinasyon(kural, rol, sahip, durum, ks.kural(kural).izinli_mi(rol, sahip, durum))


# ---------------------------------------------------------------- parmak izi


def test_parmak_izi_bicimi():
    assert parmak_izi("siparis.iptal", "musteri", "baskasi", "kargolandi") == (
        "siparis.iptal/musteri/baskasi/kargolandi"
    )


def test_parmak_izi_coz_geri_donusum():
    pi = parmak_izi_coz("iade.onayla/satici/kendisi/acildi")
    parcalar = (pi.kaynak, pi.islem, pi.rol, pi.sahip, pi.durum)
    assert parcalar == ("iade", "onayla", "satici", "kendisi", "acildi")
    assert pi.kural == "iade.onayla"
    assert str(pi) == "iade.onayla/satici/kendisi/acildi"


@pytest.mark.parametrize(
    "metin",
    [
        "siparis.iptal/musteri/herhangi/kargolandi",  # herhangi bir test sahipliği değil
        "siparis/musteri/baskasi/kargolandi",  # işlem eksik
        "siparis.iptal/musteri/baskasi",  # durum eksik
        "Siparis.iptal/musteri/baskasi/kargolandi",  # büyük harf
        "siparis.iptal/musteri/baskasi/kargolandi ",  # sondaki boşluk
        "siparis.iptal/musteri/baskasi/kargolandi/x",  # fazla parça
        "",
        None,
    ],
)
def test_gecersiz_parmak_izi(metin):
    with pytest.raises(BulguHatasi, match="Geçersiz parmak izi"):
        parmak_izi_coz(metin)


def test_parmak_izi_uretirken_de_dogrular():
    with pytest.raises(BulguHatasi):
        parmak_izi("siparis.iptal", "musteri", "herhangi", "kargolandi")


# ---------------------------------------------------------------- sınıf önceliği


@pytest.mark.parametrize(
    ("kural", "rol", "sahip", "beklenen"),
    [
        # BFLA: rol bu işlemi hiçbir durumda yapamaz
        ("siparis.kargola", "musteri", "kendisi", "BFLA"),
        ("siparis.kargola", "musteri", "baskasi", "BFLA"),
        ("siparis.iade_ac", "satici", "kendisi", "BFLA"),
        ("siparis.kargola", "admin", "baskasi", "BFLA"),
        # BOLA: rol izinli ama başkasının kaydında hiçbir durumda değil
        ("siparis.iptal", "musteri", "baskasi", "BOLA"),
        ("siparis.goruntule", "musteri", "baskasi", "BOLA"),
        ("siparis.goruntule", "satici", "baskasi", "BOLA"),
        ("iade.onayla", "satici", "baskasi", "BOLA"),
        # DURUM: rol ve sahiplik izinli, aşama yanlış
        ("siparis.iptal", "musteri", "kendisi", "DURUM"),
        ("siparis.kargola", "satici", "kendisi", "DURUM"),
        ("iade.onayla", "admin", "baskasi", "DURUM"),
        ("iade.onayla", "satici", "kendisi", "DURUM"),
    ],
)
def test_siniflandir(kural, rol, sahip, beklenen):
    assert siniflandir(KURALLAR, KURALLAR.kural(kural), rol, sahip) == beklenen


def test_bfla_bolaya_onceliklidir():
    # Müşteri kargolayamaz; başkasının kaydında denese de sınıf BFLA olur (K-04: ilk eşleşen).
    assert siniflandir(KURALLAR, KURALLAR.kural("siparis.kargola"), "musteri", "baskasi") == "BFLA"


def test_bola_duruma_onceliklidir():
    # Başkasının kargolanmış siparişini iptal: hem sahiplik hem aşama yanlış -> BOLA.
    assert siniflandir(KURALLAR, KURALLAR.kural("siparis.iptal"), "musteri", "baskasi") == "BOLA"


def test_yalnizca_baskasina_izin_veren_kuralda_kendisi_durumdur():
    # Görevler ayrılığı gibi "yalnızca başkası" kuralında kendi kaydı BOLA değildir.
    ks = kural_seti({"rol": "musteri", "sahip": "baskasi"})
    assert siniflandir(ks, ks.kural("siparis.iptal"), "musteri", "kendisi") == "DURUM"


def test_herhangi_sahiplikte_baskasi_durumdur():
    ks = kural_seti({"rol": "musteri", "durum": "olusturuldu"})  # sahip: herhangi
    assert siniflandir(ks, ks.kural("siparis.iptal"), "musteri", "baskasi") == "DURUM"


def test_siniflandir_gecersiz_girdi():
    k = KURALLAR.kural("siparis.iptal")
    with pytest.raises(BulguHatasi, match="tanımsız rol"):
        siniflandir(KURALLAR, k, "kurye", "kendisi")
    with pytest.raises(BulguHatasi, match="sahip"):
        siniflandir(KURALLAR, k, "musteri", "herhangi")


def _acik_kombinasyonlari():
    """demo-api/aciklar.yaml'daki açıklardan kural dosyasında karşılığı olanlar (uç eşleşmesiyle)."""
    aciklar = yaml.safe_load((KOK / "demo-api" / "aciklar.yaml").read_text(encoding="utf-8"))["aciklar"]
    uctan_kurala = {k.uc: k for k in KURALLAR.kurallar if k.uc}
    return [pytest.param(a, uctan_kurala[a["uc"]], id=a["kod"]) for a in aciklar if a["uc"] in uctan_kurala]


# acik-listesi.md "Radde sınıflandırmasıyla farklar": D-04 listede DURUM, Radde'de BFLA.
BILINEN_SINIF_FARKLARI = {"D-04": "BFLA"}


@pytest.mark.parametrize(("acik", "kural"), _acik_kombinasyonlari())
def test_demo_api_aciklari_kurala_gore_yasak_ve_dogru_siniflaniyor(acik, kural):
    roller = [acik["rol"]]
    sahipler = ["kendisi", "baskasi"] if acik["sahip"] == "*" else [acik["sahip"]]
    durumlar = list(KURALLAR.kaynaklar[kural.kaynak]) if acik["durum"] == "*" else [acik["durum"]]
    beklenen_sinif = BILINEN_SINIF_FARKLARI.get(acik["kod"], acik["sinif"])
    for rol in roller:
        for sahip in sahipler:
            for durum in durumlar:
                izinli = kural.izinli_mi(rol, sahip, durum)
                assert not izinli, f"{acik['kod']}: kural bu kombinasyona izin veriyor"
            assert siniflandir(KURALLAR, kural, rol, sahip) == beklenen_sinif, acik["kod"]


def test_acik_kontrolu_bos_degil():
    # Uç eşleşmesi bozulursa yukarıdaki test sessizce hiç çalışmaz; en az yedi açık eşleşmeli.
    assert len(_acik_kombinasyonlari()) >= 7


# ---------------------------------------------------------------- risk


KISISEL = {"id": 46, "durum": "odendi", "adres": "Örnek Mah. 1, Ankara", "tutar": 450}
KISISELSIZ = {"id": 46, "durum": "odendi", "tutar": 450}


def test_risk_okuma_orta_yazma_yuksek():
    ks = kural_seti({"rol": "musteri"}, uc="GET /siparisler/{id}")
    assert risk_hesapla(ks.kural("siparis.iptal"), KISISELSIZ) == "orta"  # GET, kişisel veri yok
    assert risk_hesapla(ks.kural("siparis.iptal")) == "orta"  # gövde bilinmiyor
    assert risk_hesapla(KURALLAR.kural("siparis.iptal")) == "yuksek"  # POST
    assert risk_hesapla(KURALLAR.kural("siparis.iptal"), KISISELSIZ) == "yuksek"


def test_kisisel_veri_ifsasi_okumadan_once_gelir():
    """K-04: kişisel veri döndüren okuma yüksek; iç içe ve liste içinde de aranır."""
    ks = kural_seti({"rol": "musteri"}, uc="GET /siparisler/{id}")
    k = ks.kural("siparis.iptal")
    assert risk_hesapla(k, KISISEL) == "yuksek"
    assert risk_hesapla(k, {"siparis": {"musteri": {"Telefon": "555"}}}) == "yuksek"
    assert risk_hesapla(k, [{"id": 1}, {"eposta": "a@b.c"}]) == "yuksek"
    assert risk_hesapla(k, [{"id": 1, "durum": "odendi"}]) == "orta"
    assert risk_hesapla(k, "adres") == "orta"  # düz metin alan değildir


def test_risk_fonksiyonu_metodu_dogrudan_alir():
    k = KURALLAR.kural("siparis.goruntule")
    assert risk(k, "get", KISISELSIZ) == "orta"
    assert risk(k, "HEAD", KISISEL) == "yuksek"
    assert risk(k, "DELETE", None) == "yuksek"


def test_risk_kural_dosyasindan_ezilir():
    ks = kural_seti({"rol": "musteri"}, uc="GET /siparisler/{id}", risk="yuksek")
    assert risk_hesapla(ks.kural("siparis.iptal"), KISISELSIZ) == "yuksek"
    ks = kural_seti({"rol": "musteri"}, uc="POST /siparisler/{id}/iptal", risk="dusuk")
    assert risk_hesapla(ks.kural("siparis.iptal"), KISISEL) == "dusuk"  # kural her şeyi ezer


def test_uc_yoksa_guvenli_taraf_yuksek():
    assert risk_hesapla(kural_seti({"rol": "musteri"}).kural("siparis.iptal")) == "yuksek"


@pytest.mark.parametrize(
    ("beklenen", "gercek", "sonuc_"),
    [
        (True, True, "uyumlu"),
        (False, False, "uyumlu"),
        (False, True, "ihlal"),
        (True, False, "kisitli"),
        (True, None, "denenemedi"),
        (False, None, "denenemedi"),
    ],
)
def test_hucre_sonucu(beklenen, gercek, sonuc_):
    assert sonuc(beklenen, gercek) == sonuc_
    assert sonuc_ in SONUCLAR


# ---------------------------------------------------------------- bulgu üretimi


def test_uyumlu_hucre_bulgu_degildir():
    k = komb(KURALLAR, "siparis.iptal", "musteri", "kendisi", "odendi")  # izinli
    assert bulgu_olustur(KURALLAR, k, True) is None
    k = komb(KURALLAR, "siparis.iptal", "musteri", "kendisi", "kargolandi")  # yasak
    assert bulgu_olustur(KURALLAR, k, False) is None


def test_denenemeyen_hucre_bulgu_degildir():
    k = komb(KURALLAR, "siparis.iptal", "musteri", "baskasi", "kargolandi")
    assert bulgu_olustur(KURALLAR, k, None) is None


def test_fazla_yetki_bulgusu():
    k = komb(KURALLAR, "siparis.iptal", "musteri", "baskasi", "kargolandi")
    b = bulgu_olustur(KURALLAR, k, True)
    assert b == Bulgu(
        parmak_izi="siparis.iptal/musteri/baskasi/kargolandi",
        sinif="BOLA",
        risk="yuksek",
        kural="siparis.iptal",
        rol="musteri",
        sahip="baskasi",
        durum="kargolandi",
    )


def test_fazla_kisitlama_bulgu_degildir():
    # Kural izin veriyor ama API reddetti: güvenlik açığı değil; hücre "kisitli", bulgu listesine girmez.
    k = komb(KURALLAR, "siparis.iptal", "musteri", "kendisi", "odendi")
    assert bulgu_olustur(KURALLAR, k, False) is None


def test_okuma_bulgusunun_riski_yanit_govdesinden():
    k = komb(KURALLAR, "siparis.goruntule", "musteri", "baskasi", "odendi")
    assert bulgu_olustur(KURALLAR, k, True, KISISEL).risk == "yuksek"
    assert bulgu_olustur(KURALLAR, k, True, KISISELSIZ).risk == "orta"
    sonuc_ = bulgular(KURALLAR, [(k, True, KISISEL)])
    assert [b.risk for b in sonuc_] == ["yuksek"]


def test_kombinasyon_kuralla_uyusmazsa_hata():
    k = Kombinasyon("siparis.iptal", "musteri", "kendisi", "odendi", beklenen_izinli=False)  # aslında izinli
    with pytest.raises(BulguHatasi, match="uyuşmuyor"):
        bulgu_olustur(KURALLAR, k, True)


def test_tanimsiz_kural_ve_durum():
    with pytest.raises(BulguHatasi, match="olmayan kural"):
        bulgu_olustur(KURALLAR, Kombinasyon("siparis.sil", "admin", "kendisi", "odendi", False), True)
    with pytest.raises(BulguHatasi, match="tanımsız durum"):
        bulgu_olustur(KURALLAR, Kombinasyon("siparis.iptal", "admin", "kendisi", "kayip", True), False)


def test_bulgular_sirayi_korur_ve_yalnizca_farklari_alir():
    sonuclar = [
        (komb(KURALLAR, "siparis.goruntule", "musteri", "baskasi", "odendi"), True),  # BOLA
        (komb(KURALLAR, "siparis.iptal", "musteri", "kendisi", "odendi"), True),  # uyumlu
        (komb(KURALLAR, "siparis.kargola", "musteri", "kendisi", "odendi"), True),  # BFLA
        (komb(KURALLAR, "siparis.iptal", "musteri", "kendisi", "kargolandi"), None),  # denenemedi
    ]
    sonuc = bulgular(KURALLAR, sonuclar)
    assert [b.parmak_izi for b in sonuc] == [
        "siparis.goruntule/musteri/baskasi/odendi",
        "siparis.kargola/musteri/kendisi/odendi",
    ]


def test_ayni_kombinasyon_iki_kez_hata():
    k = komb(KURALLAR, "siparis.iptal", "musteri", "kendisi", "odendi")
    with pytest.raises(BulguHatasi, match="iki kez"):
        bulgular(KURALLAR, [(k, True), (k, False)])


def test_api_kurala_tam_uyarsa_bulgu_yok():
    hepsi = tum_kombinasyonlar(KURALLAR)
    assert bulgular(KURALLAR, [(k, k.beklenen_izinli) for k in hepsi]) == []


def test_api_kuralin_tersiyse_her_yasak_hucre_bulgu():
    """Sabit sayı yok: kural dosyası değişse de (ör. yeni durum) test kendi sayısını hesaplar."""
    hepsi = tum_kombinasyonlar(KURALLAR)
    sonuc = bulgular(KURALLAR, [(k, not k.beklenen_izinli) for k in hepsi])
    yasaklar = [k for k in hepsi if not k.beklenen_izinli]
    assert 0 < len(yasaklar) < len(hepsi)
    assert [b.parmak_izi for b in sonuc] == [kombinasyon_parmak_izi(k) for k in yasaklar]
    assert all(b.sinif in SINIFLAR and b.risk in RISKLER for b in sonuc)
    # Sınıf yalnızca rol ve sahipliğe bağlı: aynı kural/rol/sahip için tüm aşamalarda aynı.
    gruplar: dict[tuple, set] = {}
    for b in sonuc:
        gruplar.setdefault((b.kural, b.rol, b.sahip), set()).add(b.sinif)
    assert all(len(s) == 1 for s in gruplar.values())


# ---------------------------------------------------------------- özet


def test_ozet_sifirlari_da_yazar():
    o = ozetle([])
    assert o.toplam == 0
    assert o.sinif == {"BFLA": 0, "BOLA": 0, "DURUM": 0}
    assert o.risk == {"yuksek": 0, "orta": 0, "dusuk": 0}
    assert o.kural == {}


def test_ozet_sayimlari():
    sonuclar = [
        (komb(KURALLAR, "siparis.iptal", "musteri", "baskasi", "kargolandi"), True),
        (komb(KURALLAR, "siparis.iptal", "musteri", "kendisi", "kargolandi"), True),
        (komb(KURALLAR, "siparis.goruntule", "musteri", "baskasi", "odendi"), True, KISISELSIZ),
    ]
    o = ozetle(bulgular(KURALLAR, sonuclar))
    assert o.toplam == 3
    assert o.sinif == {"BFLA": 0, "BOLA": 2, "DURUM": 1}
    assert o.risk == {"yuksek": 2, "orta": 1, "dusuk": 0}
    assert o.kural == {"siparis.iptal": 2, "siparis.goruntule": 1}
