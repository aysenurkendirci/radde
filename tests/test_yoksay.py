"""T27: yok sayma dosyası (.radde-yoksay.yaml) ve ``radde yoksay``."""

from datetime import date
from pathlib import Path

import pytest
import yaml

from radde import cli
from radde.kural import yukle as kural_yukle
from radde.yoksay import (
    YoksayHatasi,
    YoksayKaydi,
    ayristir,
    eslestir,
    kayit_ekle,
    kurallarla_dogrula,
    parmak_izi_sorunu,
    yukle,
)

KOK = Path(__file__).resolve().parents[1]
KURALLAR = kural_yukle(KOK / "ornekler" / "kurallar" / "siparis.yaml")
PI = "siparis.iptal/musteri/baskasi/kargolandi"
PI2 = "siparis.goruntule/musteri/baskasi/odendi"
BUGUN = date(2026, 12, 24)


def kayit(**degisiklik):
    ham = {
        "parmak_izi": PI,
        "gerekce": "Destek ekibi iptal edebiliyor.",
        "ekleyen": "aysenur",
        "tarih": BUGUN,
    }
    ham.update(degisiklik)
    return {k: v for k, v in ham.items() if v is not None}


# ---------------------------------------------------------------- dosya biçimi


def test_gecerli_kayit():
    [k] = ayristir([kayit(bitis="2027-03-01")])
    assert k == YoksayKaydi(PI, "Destek ekibi iptal edebiliyor.", "aysenur", BUGUN, date(2027, 3, 1))


def test_bos_dosya_bos_liste():
    assert ayristir(None) == []
    assert ayristir([]) == []


def test_tarih_metin_ya_da_yaml_tarihi_olabilir():
    metin = f"- parmak_izi: {PI}\n  gerekce: x\n  ekleyen: y\n  tarih: 2026-12-24\n  bitis: '2027-01-01'\n"
    [k] = ayristir(yaml.safe_load(metin))
    assert (k.tarih, k.bitis) == (BUGUN, date(2027, 1, 1))


def test_bosluklar_kirpilir():
    [k] = ayristir([kayit(gerekce="  neden  ", ekleyen=" yagmur ")])
    assert (k.gerekce, k.ekleyen) == ("neden", "yagmur")


@pytest.mark.parametrize(
    ("ham", "mesaj"),
    [
        (kayit(gerekce=None), "'gerekce' zorunlu"),
        (kayit(gerekce=""), "'gerekce' zorunlu ve boş olamaz"),
        (kayit(gerekce="   "), "'gerekce' zorunlu ve boş olamaz"),
        (kayit(gerekce=42), "'gerekce' zorunlu ve boş olamaz"),
        (kayit(ekleyen=None), "'ekleyen' zorunlu"),
        (kayit(ekleyen=""), "'ekleyen' zorunlu ve boş olamaz"),
        (kayit(tarih=None), "'tarih' zorunlu"),
        (kayit(tarih="24.12.2026"), "YYYY-AA-GG"),
        (kayit(bitis="yarin"), "YYYY-AA-GG"),
        (kayit(bitis="2026-12-01"), "önce olamaz"),
        (kayit(parmak_izi="siparis.iptal/musteri/herhangi/kargolandi"), "Geçersiz parmak izi"),
        (kayit(parmak_izi=None), "'parmak_izi' zorunlu"),
        (kayit(kural="siparis.iptal"), "bilinmeyen alan"),
        ("metin", "sözlük"),
    ],
)
def test_gecersiz_kayitlar(ham, mesaj):
    with pytest.raises(YoksayHatasi, match=mesaj):
        ayristir([ham])


def test_liste_olmayan_dosya():
    with pytest.raises(YoksayHatasi, match="liste"):
        ayristir({"parmak_izi": PI})


def test_ayni_parmak_izi_iki_kez():
    with pytest.raises(YoksayHatasi, match=r"zaten kayit\[1\]"):
        ayristir([kayit(), kayit(gerekce="başka")])


def test_hata_mesajinda_kayit_sirasi_var():
    with pytest.raises(YoksayHatasi, match=r"kayit\[2\]"):
        ayristir([kayit(), kayit(parmak_izi=PI2, gerekce="")])


def test_dosya_yoksa_bos_liste(tmp_path):
    assert yukle(tmp_path / "yok.yaml") == []


def test_bozuk_yaml(tmp_path):
    yol = tmp_path / ".radde-yoksay.yaml"
    yol.write_text("- parmak_izi: [kapanmamis\n", encoding="utf-8")
    with pytest.raises(YoksayHatasi, match="YAML okunamadı"):
        yukle(yol)


def test_hata_mesajinda_dosya_adi_var(tmp_path):
    yol = tmp_path / ".radde-yoksay.yaml"
    yol.write_text(f"- parmak_izi: {PI}\n  ekleyen: x\n  tarih: 2026-12-24\n", encoding="utf-8")
    with pytest.raises(YoksayHatasi, match=r"\.radde-yoksay\.yaml: kayit\[1\]: 'gerekce' zorunlu"):
        yukle(yol)


# ---------------------------------------------------------------- süre ve eşleştirme


def test_bitis_gunu_dahil_gecerli():
    k = YoksayKaydi(PI, "x", "y", BUGUN, bitis=date(2027, 3, 1))
    assert k.aktif_mi(date(2027, 2, 28))
    assert k.aktif_mi(date(2027, 3, 1))
    assert not k.aktif_mi(date(2027, 3, 2))


def test_bitissiz_kayit_hep_gecerli():
    assert YoksayKaydi(PI, "x", "y", BUGUN).aktif_mi(date(2100, 1, 1))


def test_eslestirme():
    kayitlar = ayristir(
        [
            kayit(),  # bulgusu var, süresiz -> aktif
            kayit(parmak_izi=PI2, bitis="2026-12-31"),  # bulgusu var, süresi doldu
            kayit(parmak_izi="iade.onayla/satici/baskasi/acildi"),  # bulgusu yok
        ]
    )
    e = eslestir([PI, PI2, "siparis.kargola/musteri/kendisi/odendi"], kayitlar, bugun=date(2027, 1, 1))
    assert list(e.aktif) == [PI]
    assert [k.parmak_izi for k in e.suresi_dolan] == [PI2]
    assert [k.parmak_izi for k in e.kullanilmayan] == ["iade.onayla/satici/baskasi/acildi"]


def test_suresi_dolan_kayit_bulguyu_yeniden_gosterir():
    # Kabul kriteri: süresi dolan kayıt tekrar bulgu olarak görünüyor.
    [k] = ayristir([kayit(bitis="2027-01-10")])
    assert PI in eslestir([PI], [k], bugun=date(2027, 1, 10)).aktif
    sonra = eslestir([PI], [k], bugun=date(2027, 1, 11))
    assert PI not in sonra.aktif
    assert sonra.suresi_dolan == [k]


def test_rapor_alani():
    k = YoksayKaydi(PI, "neden", "aysenur", BUGUN)
    assert k.rapor_alani() == {"gerekce": "neden", "ekleyen": "aysenur", "tarih": "2026-12-24"}
    k = YoksayKaydi(PI, "neden", "aysenur", BUGUN, date(2027, 3, 1))
    assert k.rapor_alani()["bitis"] == "2027-03-01"


# ---------------------------------------------------------------- kural dosyasıyla denetim


def test_parmak_izi_sorunu():
    assert parmak_izi_sorunu(PI, KURALLAR) is None
    assert "tanımsız kural" in parmak_izi_sorunu("siparis.sil/admin/kendisi/odendi", KURALLAR)
    assert "tanımsız rol" in parmak_izi_sorunu("siparis.iptal/kurye/kendisi/odendi", KURALLAR)
    assert "tanımsız durum" in parmak_izi_sorunu("siparis.iptal/admin/kendisi/acildi", KURALLAR)
    assert "Geçersiz parmak izi" in parmak_izi_sorunu("siparis.iptal", KURALLAR)


def test_kurallarla_dogrula():
    kayitlar = ayristir([kayit(), kayit(parmak_izi="siparis.iptal/kurye/kendisi/odendi")])
    assert kurallarla_dogrula(kayitlar, KURALLAR) == [
        "siparis.iptal/kurye/kendisi/odendi: tanımsız rol 'kurye'"
    ]


# ---------------------------------------------------------------- kayıt ekleme


def test_yeni_dosya_olusturur(tmp_path):
    yol = tmp_path / ".radde-yoksay.yaml"
    yeni = kayit_ekle(yol, PI, "Destek ekibi iptal edebiliyor.", "aysenur", bugun=BUGUN)
    assert yeni.tarih == BUGUN
    metin = yol.read_text(encoding="utf-8")
    assert metin.startswith("# Radde yok sayma listesi")
    assert yukle(yol) == [yeni]


def test_mevcut_icerigi_ve_yorumlari_korur(tmp_path):
    yol = tmp_path / ".radde-yoksay.yaml"
    yol.write_text(
        f"# ekibin notu\n- parmak_izi: {PI}  # satır sonu yorumu\n"
        "  gerekce: ilk\n  ekleyen: y\n  tarih: 2026-12-01",
        encoding="utf-8",
    )  # sonda satır sonu yok
    kayit_ekle(yol, PI2, "ikinci", "aysenur", bitis=date(2027, 1, 31), bugun=BUGUN)
    metin = yol.read_text(encoding="utf-8")
    assert "# ekibin notu" in metin and "# satır sonu yorumu" in metin
    assert [k.parmak_izi for k in yukle(yol)] == [PI, PI2]
    assert yukle(yol)[1].bitis == date(2027, 1, 31)


@pytest.mark.parametrize(
    "gerekce",
    ["tırnak \" ve ' içerir", "iki: nokta # diyez", "çok\nsatırlı", "- tire ile başlar", "yes", "2026-12-24"],
)
def test_ozel_karakterli_gerekce_bozulmadan_yazilir(tmp_path, gerekce):
    yol = tmp_path / ".radde-yoksay.yaml"
    kayit_ekle(yol, PI, gerekce, "ayşenur", bugun=BUGUN)
    [k] = yukle(yol)
    assert (k.gerekce, k.ekleyen) == (gerekce.strip(), "ayşenur")


def test_gerekcesiz_kayit_reddedilir_ve_dosyaya_dokunulmaz(tmp_path):
    # Kabul kriteri: gerekçesiz kayıt reddediliyor.
    yol = tmp_path / ".radde-yoksay.yaml"
    with pytest.raises(YoksayHatasi, match="'gerekce' zorunlu ve boş olamaz"):
        kayit_ekle(yol, PI, "   ", "aysenur", bugun=BUGUN)
    assert not yol.exists()


def test_ayni_parmak_izi_eklenemez(tmp_path):
    yol = tmp_path / ".radde-yoksay.yaml"
    kayit_ekle(yol, PI, "ilk", "aysenur", bugun=BUGUN)
    once = yol.read_text(encoding="utf-8")
    with pytest.raises(YoksayHatasi, match="zaten yok sayılıyor"):
        kayit_ekle(yol, PI, "ikinci", "aysenur", bugun=BUGUN)
    assert yol.read_text(encoding="utf-8") == once


def test_gecmis_bitis_reddedilir(tmp_path):
    with pytest.raises(YoksayHatasi, match="geçmişte"):
        kayit_ekle(tmp_path / "y.yaml", PI, "x", "y", bitis=date(2026, 12, 23), bugun=BUGUN)


def test_bugun_biten_kayit_eklenebilir(tmp_path):
    k = kayit_ekle(tmp_path / "y.yaml", PI, "x", "y", bitis=BUGUN, bugun=BUGUN)
    assert k.aktif_mi(BUGUN)


def test_bozuk_dosyaya_ekleme_yapilmaz(tmp_path):
    yol = tmp_path / ".radde-yoksay.yaml"
    yol.write_text("parmak_izi: liste degil\n", encoding="utf-8")
    with pytest.raises(YoksayHatasi, match="liste"):
        kayit_ekle(yol, PI, "x", "y", bugun=BUGUN)
    assert yol.read_text(encoding="utf-8") == "parmak_izi: liste degil\n"


def test_gecersiz_parmak_izi_eklenmez(tmp_path):
    with pytest.raises(YoksayHatasi, match="Geçersiz parmak izi"):
        kayit_ekle(tmp_path / "y.yaml", "siparis.iptal", "x", "y", bugun=BUGUN)


@pytest.mark.parametrize(
    "icerik",
    [
        "[]\n",
        "# notlar\n[]",
        f"[{{parmak_izi: {PI2}, gerekce: ilk, ekleyen: y, tarih: 2026-12-01}}]\n",
        "--- []\n",
    ],
)
def test_akis_bicimindeki_dosyaya_eklenir_ve_gecerli_kalir(tmp_path, icerik):
    """#27 incelemesi: sona '- parmak_izi: ...' eklemek akış biçiminde geçersiz YAML üretirdi."""
    yol = tmp_path / ".radde-yoksay.yaml"
    yol.write_text(icerik, encoding="utf-8")
    once = [k.parmak_izi for k in yukle(yol)]
    kayit_ekle(yol, PI, "yeni", "aysenur", bugun=BUGUN)
    assert [k.parmak_izi for k in yukle(yol)] == [*once, PI]
    if icerik.startswith("# notlar"):
        assert yol.read_text(encoding="utf-8").startswith("# notlar\n")


def test_sona_ekleme_blok_dosyada_metni_aynen_birakir(tmp_path):
    yol = tmp_path / ".radde-yoksay.yaml"
    kayit_ekle(yol, PI, "ilk", "aysenur", bugun=BUGUN)
    once = yol.read_text(encoding="utf-8")
    kayit_ekle(yol, PI2, "ikinci", "aysenur", bugun=BUGUN)
    assert yol.read_text(encoding="utf-8").startswith(once)


def test_suresi_dolan_kayit_yenilenir(tmp_path):
    yol = tmp_path / ".radde-yoksay.yaml"
    kayit_ekle(yol, PI, "ilk", "aysenur", bitis=date(2026, 12, 31), bugun=BUGUN)
    kayit_ekle(yol, PI2, "ikinci", "aysenur", bugun=BUGUN)
    sonra = date(2027, 2, 1)
    with pytest.raises(YoksayHatasi, match="--yenile"):
        kayit_ekle(yol, PI, "uzat", "yagmur", bitis=date(2027, 6, 1), bugun=sonra)
    yeni = kayit_ekle(yol, PI, "uzat", "yagmur", bitis=date(2027, 6, 1), bugun=sonra, yenile=True)
    kayitlar = yukle(yol)
    assert [k.parmak_izi for k in kayitlar] == [PI, PI2]  # sırası korunur, kopya olmaz
    assert kayitlar[0] == yeni and (yeni.gerekce, yeni.ekleyen, yeni.tarih) == ("uzat", "yagmur", sonra)
    assert yol.read_text(encoding="utf-8").startswith("# Radde yok sayma listesi")


def test_gecerli_kayit_yenile_ile_de_ezilmez(tmp_path):
    yol = tmp_path / ".radde-yoksay.yaml"
    kayit_ekle(yol, PI, "ilk", "aysenur", bitis=date(2027, 1, 31), bugun=BUGUN)
    once = yol.read_text(encoding="utf-8")
    with pytest.raises(YoksayHatasi, match="2027-01-31 tarihine kadar"):
        kayit_ekle(yol, PI, "ikinci", "aysenur", bugun=BUGUN, yenile=True)
    assert yol.read_text(encoding="utf-8") == once


# ---------------------------------------------------------------- komut satırı


def test_cli_ekler(tmp_path, capsys):
    yol = tmp_path / ".radde-yoksay.yaml"
    kod = cli.main(["yoksay", PI, "--gerekce", "neden", "--ekleyen", "aysenur", "--dosya", str(yol)])
    assert kod == 0
    assert f"Eklendi: {PI}" in capsys.readouterr().out
    [k] = yukle(yol)
    assert (k.parmak_izi, k.gerekce, k.ekleyen, k.tarih) == (PI, "neden", "aysenur", date.today())


def test_cli_bitis_ve_kural_denetimi(tmp_path):
    yol = tmp_path / ".radde-yoksay.yaml"
    argv = ["yoksay", PI, "--gerekce", "x", "--ekleyen", "a", "--dosya", str(yol), "--bitis", "2999-01-01"]
    assert cli.main([*argv, "--kurallar", str(KOK / "ornekler" / "kurallar" / "siparis.yaml")]) == 0
    assert yukle(yol)[0].bitis == date(2999, 1, 1)


def test_cli_kural_dosyasinda_olmayan_parmak_izi(tmp_path, capsys):
    yol = tmp_path / ".radde-yoksay.yaml"
    kurallar = str(KOK / "ornekler" / "kurallar" / "siparis.yaml")
    pi = "siparis.iptal/kurye/kendisi/odendi"
    argv = ["yoksay", pi, "--gerekce", "x", "--ekleyen", "a", "--dosya", str(yol), "--kurallar", kurallar]
    assert cli.main(argv) == 1
    assert "tanımsız rol 'kurye'" in capsys.readouterr().err
    assert not yol.exists()


def test_cli_bos_gerekce(tmp_path, capsys):
    yol = tmp_path / ".radde-yoksay.yaml"
    assert cli.main(["yoksay", PI, "--gerekce", "", "--ekleyen", "a", "--dosya", str(yol)]) == 1
    assert "gerekce" in capsys.readouterr().err


def test_cli_gerekce_secenegi_zorunlu(tmp_path):
    with pytest.raises(SystemExit) as e:
        cli.main(["yoksay", PI, "--ekleyen", "a", "--dosya", str(tmp_path / "y.yaml")])
    assert e.value.code == 2


def test_cli_gecersiz_bitis_bicimi(tmp_path):
    with pytest.raises(SystemExit) as e:
        cli.main(
            ["yoksay", PI, "--gerekce", "x", "--bitis", "01.03.2027", "--dosya", str(tmp_path / "y.yaml")]
        )
    assert e.value.code == 2


def test_cli_ekleyen_git_kullanicisindan(tmp_path, monkeypatch):
    monkeypatch.setattr(cli, "git_kullanicisi", lambda: "git-adi")
    yol = tmp_path / ".radde-yoksay.yaml"
    assert cli.main(["yoksay", PI, "--gerekce", "x", "--dosya", str(yol)]) == 0
    assert yukle(yol)[0].ekleyen == "git-adi"


def test_cli_ekleyen_bulunamazsa_hata(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(cli, "git_kullanicisi", lambda: None)
    yol = tmp_path / ".radde-yoksay.yaml"
    assert cli.main(["yoksay", PI, "--gerekce", "x", "--dosya", str(yol)]) == 1
    assert "--ekleyen" in capsys.readouterr().err
    assert not yol.exists()


def test_cli_yenile(tmp_path, capsys):
    yol = tmp_path / ".radde-yoksay.yaml"
    yol.write_text(
        f"- parmak_izi: {PI}\n  gerekce: eski\n  ekleyen: y\n  tarih: 2020-01-01\n  bitis: 2020-02-01\n",
        encoding="utf-8",
    )
    argv = ["yoksay", PI, "--gerekce", "yeni", "--ekleyen", "a", "--dosya", str(yol)]
    assert cli.main(argv) == 1
    assert "--yenile" in capsys.readouterr().err
    assert cli.main([*argv, "--yenile"]) == 0
    assert f"Yenilendi: {PI}" in capsys.readouterr().out
    [k] = yukle(yol)
    assert (k.gerekce, k.bitis) == ("yeni", None)
