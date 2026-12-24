from pathlib import Path

import pytest

from radde.cli import main
from radde.harita import kombinasyonlar, tum_kombinasyonlar
from radde.kural import KuralHatasi, ayristir, yukle

ORNEK = Path(__file__).resolve().parents[1] / "ornekler" / "kurallar" / "siparis.yaml"


def temel(**kural):
    return {
        "roller": ["musteri", "admin"],
        "kaynaklar": {"siparis": {"durumlar": ["olusturuldu", "kargolandi"]}},
        "kurallar": [{"kaynak": "siparis", "islem": "iptal", "izin": {"rol": "musteri"}, **kural}],
    }


@pytest.fixture(scope="module")
def kurallar():
    return yukle(ORNEK)


@pytest.mark.parametrize(
    ("rol", "sahip", "durum", "beklenen"),
    [
        ("musteri", "kendisi", "odendi", True),  # izinli
        ("musteri", "kendisi", "kargolandi", False),  # durum ihlali
        ("musteri", "baskasi", "odendi", False),  # BOLA
        ("satici", "kendisi", "odendi", False),  # BFLA
        ("admin", "baskasi", "teslim_edildi", True),  # admin her zaman
    ],
)
def test_siparis_iptal(kurallar, rol, sahip, durum, beklenen):
    assert kurallar.kural("siparis.iptal").izinli_mi(rol, sahip, durum) is beklenen


def test_iadeye_ilgili_satici_ya_da_admin_karar_verir(kurallar):
    onayla = kurallar.kural("iade.onayla")
    assert onayla.izinli_mi("satici", "kendisi", "acildi")
    assert onayla.izinli_mi("admin", "baskasi", "acildi")
    assert not onayla.izinli_mi("satici", "baskasi", "acildi")  # başka satıcının iadesi
    assert not onayla.izinli_mi("musteri", "kendisi", "acildi")  # açan kişi karar veremez
    assert not onayla.izinli_mi("satici", "kendisi", "onaylandi")  # çift onay


def test_iptal_edilmis_siparis(kurallar):
    assert not kurallar.kural("siparis.iptal").izinli_mi("admin", "baskasi", "iptal_edildi")
    assert not kurallar.kural("siparis.odeme").izinli_mi("musteri", "kendisi", "iptal_edildi")  # D-06
    assert kurallar.kural("siparis.odeme").izinli_mi("musteri", "kendisi", "olusturuldu")


def test_kombinasyon_sayisi(kurallar):
    # 3 rol x 2 sahiplik x 5 durum
    assert len(kombinasyonlar(kurallar, kurallar.kural("siparis.iptal"))) == 30
    assert len(tum_kombinasyonlar(kurallar)) == 5 * 30 + 3 * 2 * 3


def test_kosul_yoksa_varsayilan_ret():
    ks = ayristir(temel(izin={"rol": "musteri", "durum": "olusturuldu"}))
    assert not ks.kural("siparis.iptal").izinli_mi("admin", "kendisi", "olusturuldu")


@pytest.mark.parametrize(
    ("degisiklik", "mesaj"),
    [
        ({"izin": {"rol": "kurye"}}, "tanımsız rol"),
        ({"izin": {"rol": "musteri", "durum": "kayip"}}, "tanımsız durum"),
        ({"izin": {"rol": "musteri", "sahip": "ben"}}, "'sahip'"),
        ({"izin": {"rol": "musteri", "yetki": "x"}}, "bilinmeyen alan"),
        ({"kaynak": "urun"}, "tanımsız kaynak"),
        ({"izin": []}, "en az bir koşul"),
    ],
)
def test_gecersiz_kurallar(degisiklik, mesaj):
    with pytest.raises(KuralHatasi, match=mesaj):
        ayristir(temel(**degisiklik))


def test_ayni_kural_iki_kez():
    veri = temel()
    veri["kurallar"].append(dict(veri["kurallar"][0]))
    with pytest.raises(KuralHatasi, match="ikinci kural"):
        ayristir(veri)


def test_cli_harita(capsys):
    assert main(["harita", str(ORNEK), "--rol", "musteri", "--kural", "siparis.iptal"]) == 0
    cikti = capsys.readouterr().out
    assert "| odendi | İzinli | Yasak |" in cikti
    assert "| kargolandi | Yasak | Yasak |" in cikti


def test_cli_gecersiz_dosya(tmp_path, capsys):
    dosya = tmp_path / "bozuk.yaml"
    dosya.write_text("roller: [musteri]\n", encoding="utf-8")
    assert main(["dogrula", str(dosya)]) == 2
    assert "eksik" in capsys.readouterr().err
