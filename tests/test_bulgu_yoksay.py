"""T26 (sınıf ve risk) ve T27 (yok sayma)."""

import datetime as dt
from pathlib import Path

import pytest

from radde.bulgu import risk, siniflandir
from radde.cli import main
from radde.kural import yukle
from radde.yoksay import YoksayHatasi, kayit_ekle, kayit_olustur, uygula
from radde.yoksay import yukle as yoksay_yukle

KURALLAR = yukle(Path(__file__).resolve().parents[1] / "ornekler" / "kurallar" / "siparis.yaml")


@pytest.mark.parametrize(
    ("kural", "rol", "sahip", "sinif"),
    [
        ("siparis.kargola", "musteri", "kendisi", "BFLA"),  # müşteri hiçbir durumda kargolayamaz
        ("iade.onayla", "musteri", "kendisi", "BFLA"),  # D-04: açan karar veremez -> BFLA (K-04)
        ("siparis.goruntule", "musteri", "baskasi", "BOLA"),
        ("siparis.iptal", "musteri", "baskasi", "BOLA"),  # başkasının + yanlış aşama -> BOLA önce
        ("siparis.kargola", "satici", "baskasi", "BOLA"),
        ("siparis.iptal", "musteri", "kendisi", "DURUM"),
        ("siparis.odeme", "musteri", "kendisi", "DURUM"),
        ("iade.onayla", "satici", "kendisi", "DURUM"),
        ("siparis.iptal", "admin", "baskasi", "DURUM"),  # sahipliği olmayan rol: sahiplik ihlali olmaz
    ],
)
def test_siniflandirma(kural, rol, sahip, sinif):
    assert siniflandir(KURALLAR, KURALLAR.kural(kural), rol, sahip) == sinif


def test_risk():
    goruntule = KURALLAR.kural("siparis.goruntule")
    assert risk(KURALLAR.kural("siparis.iptal"), "POST", {"id": 1}) == "yuksek"  # yazma
    assert risk(goruntule, "GET", {"id": 1, "adres": "Ankara"}) == "yuksek"  # kişisel veri ifşası
    assert risk(goruntule, "GET", [{"id": 1, "durum": "odendi"}]) == "orta"  # okuma
    ezilmis = type(goruntule)(goruntule.kaynak, goruntule.islem, goruntule.kosullar, risk="dusuk")
    assert risk(ezilmis, "POST", {}) == "dusuk"


KAYIT = {
    "parmak_izi": "siparis.iptal/musteri/baskasi/kargolandi",
    "gerekce": "Test ortamında bilerek açık.",
    "ekleyen": "yagmur",
    "tarih": "2026-12-01",
}


@pytest.mark.parametrize(
    ("degisiklik", "mesaj"),
    [
        ({"gerekce": ""}, "'gerekce' zorunlu"),
        ({"gerekce": None}, "'gerekce' zorunlu"),
        ({"ekleyen": " "}, "'ekleyen' zorunlu"),
        ({"parmak_izi": "siparis.iptal/musteri"}, "parmak izi"),
        ({"tarih": "01.12.2026"}, "YYYY-AA-GG"),
        ({"bitis": "2026-11-01"}, "bitiş tarihi .* önce olamaz"),
        ({"neden": "x"}, "bilinmeyen alan"),
    ],
)
def test_gecersiz_kayit_reddedilir(degisiklik, mesaj):
    ham = {**KAYIT, **degisiklik}
    ham = {k: v for k, v in ham.items() if v is not None or k == "gerekce"}
    with pytest.raises(YoksayHatasi, match=mesaj):
        kayit_olustur(ham)


def _rapor():
    pi = KAYIT["parmak_izi"]
    return {
        "bulgular": [
            {"parmak_izi": pi, "yok_sayildi": False},
            {"parmak_izi": "a.b/c/kendisi/d", "yok_sayildi": False},
        ]
    }


def test_yok_sayma_ve_suresi_dolan_kayit():
    kayit = kayit_olustur({**KAYIT, "bitis": "2027-01-31"})
    r = _rapor()
    e = uygula(r, [kayit], bugun=dt.date(2027, 1, 31))
    assert r["bulgular"][0]["yok_sayildi"] is True
    assert r["bulgular"][0]["yok_sayma"]["bitis"] == "2027-01-31"
    assert r["bulgular"][1]["yok_sayildi"] is False
    assert list(e.aktif) == [KAYIT["parmak_izi"]] and e.suresi_dolan == []
    e = uygula(r, [kayit], bugun=dt.date(2027, 2, 1))  # süresi doldu: yeniden bulgu
    assert r["bulgular"][0]["yok_sayildi"] is False and "yok_sayma" not in r["bulgular"][0]
    assert e.suresi_dolan == [kayit]


def test_bulgusu_olmayan_kayit_kullanilmayan_sayilir():
    kayit = kayit_olustur({**KAYIT, "parmak_izi": "siparis.kargola/satici/baskasi/odendi"})
    e = uygula(_rapor(), [kayit], bugun=dt.date(2027, 1, 1))
    assert e.kullanilmayan == [kayit] and not e.aktif


def test_dosyaya_ekleme_digerlerini_korur(tmp_path):
    """Geçerli kayıt sessizce güncellenmez (gerekçe değişikliği iz bıraksın); süresi dolmuşsa yenilenir."""
    dosya = tmp_path / ".radde-yoksay.yaml"
    pi, pi2 = KAYIT["parmak_izi"], "iade.onayla/satici/kendisi/acildi"
    gun = dt.date(2026, 12, 1)
    kayit_ekle(dosya, pi, KAYIT["gerekce"], "yagmur", bitis=dt.date(2026, 12, 31), bugun=gun)
    kayit_ekle(dosya, pi2, KAYIT["gerekce"], "yagmur", bugun=gun)
    with pytest.raises(YoksayHatasi, match="zaten yok sayılıyor"):
        kayit_ekle(dosya, pi, "Güncellendi.", "yagmur", bugun=gun)
    kayit_ekle(dosya, pi, "Güncellendi.", "yagmur", bugun=dt.date(2027, 1, 2), yenile=True)
    kayitlar = yoksay_yukle(dosya)
    assert [k.parmak_izi for k in kayitlar] == [pi, pi2]
    assert kayitlar[0].gerekce == "Güncellendi."
    assert yoksay_yukle(tmp_path / "yok.yaml") == []


def test_cli_yoksay(tmp_path, capsys):
    dosya = tmp_path / "y.yaml"
    pi = KAYIT["parmak_izi"]
    assert main(["yoksay", pi, "--gerekce", "bilerek", "--ekleyen", "ayse", "--dosya", str(dosya)]) == 0
    assert yoksay_yukle(dosya)[0].ekleyen == "ayse"
    assert main(["yoksay", pi, "--gerekce", " ", "--ekleyen", "ayse", "--dosya", str(dosya)]) == 2
    assert "'gerekce' zorunlu" in capsys.readouterr().err
