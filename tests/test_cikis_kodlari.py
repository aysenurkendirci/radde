"""T37: çıkış kodları tüm komutlarda aynı anlamı taşır (radde/kapi.py).

0 temiz · 1 bulgu · 2 yapılandırma ya da girdi hatası · 3 hedefe ulaşılamadı ya da hiçbir hücre denenemedi.

Ağ gerekmez: hedef ``httpx.MockTransport`` ile taklit edilir. "Hedef kapalı" ayrıca gerçekten kapalı bir
yerel portla da denenir.
"""

from __future__ import annotations

import json
import socket
import urllib.error
from pathlib import Path

import httpx
import pytest

from radde import cli
from radde import openapi as openapi_modulu
from radde.istemci import Istemci
from radde.kapi import CIKIS_AYAR, CIKIS_TEMIZ, CIKIS_ULASILAMADI
from radde.oturum import Oturumlar
from radde.yapilandirma import yukle as hedef_yukle

KOK = Path(__file__).resolve().parents[1]
KURALLAR = KOK / "ornekler" / "kurallar" / "siparis.yaml"
HEDEF = KOK / "ornekler" / "hedef-demo.yaml"
SEMA = KOK / "tests" / "veri" / "demo-api-openapi.json"
KULLANICILAR = ("musteri1", "musteri2", "satici1", "satici2", "admin1", "admin2")


def _parola(ad: str) -> str:
    return f"{ad}-cikis-testi"


@pytest.fixture(autouse=True)
def parolalar(monkeypatch):
    for ad in KULLANICILAR:
        monkeypatch.setenv(f"{ad.upper()}_PAROLA", _parola(ad))


def giris_yaniti(istek: httpx.Request) -> httpx.Response:
    govde = json.loads(istek.content)
    ad = govde["kullanici"]
    if govde["parola"] != _parola(ad):
        return httpx.Response(401, json={"detail": "Kullanıcı adı ya da parola hatalı"})
    return httpx.Response(200, json={"token": f"tok-{ad}", "kullanici_id": KULLANICILAR.index(ad) + 1})


@pytest.fixture
def sahte_hedef(monkeypatch):
    """Komutun HTTP istemcisini ``isleyici``ye bağlar (hız sınırı beklemesi yok); istekleri kaydeder."""
    istekler: list[str] = []

    def bagla(isleyici):
        def kaydeden(istek: httpx.Request) -> httpx.Response:
            istekler.append(f"{istek.method} {istek.url.path}")
            return isleyici(istek)

        def _baglan(hedef, roller, yikici_izin):
            y = hedef_yukle(hedef, roller=roller)
            istemci = httpx.Client(transport=httpx.MockTransport(kaydeden))
            return Oturumlar(Istemci(y.hedef, yikici_izin, istemci=istemci, uyku=lambda _: None), y)

        monkeypatch.setattr(cli, "_baglan", _baglan)
        return istekler

    return bagla


def tara(tmp_path: Path, hedef: Path = HEDEF) -> list[str]:
    return [
        "tara",
        "--hedef", str(hedef),
        "--kurallar", str(KURALLAR),
        "--cikti", str(tmp_path / "raporlar"),
        "--yoksay", str(tmp_path / "yok.yaml"),
    ]  # fmt: skip


def baglanti_reddedildi(istek: httpx.Request) -> httpx.Response:
    raise httpx.ConnectError("Connection refused", request=istek)


def kapali_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]  # soket kapanınca port boşta kalır


# ---------------------------------------------------------------- 2: yapılandırma ya da girdi hatası


@pytest.mark.parametrize(
    ("argv", "mesaj"),
    [
        (["dogrula", "{yok}"], "yok.yaml"),
        (["harita", str(KURALLAR), "--rol", "kurye"], "tanımsız rol 'kurye'"),
        (["harita", str(KURALLAR), "--kural", "siparis.uc"], "tanımsız kural 'siparis.uc'"),
        (["uclar", "{yok}"], "Şema okunamadı"),
        (["rapor", "{yok}"], "yok.yaml"),
        (["fark", "{yok}", "{yok}"], "yok.yaml"),
        (["tara", "--hedef", str(HEDEF), "--kurallar", "{yok}"], "yok.yaml"),
        (["tara", "--hedef", "{yok}", "--kurallar", str(KURALLAR)], "yok.yaml"),
        (["kesif", "--hedef", "{yok}"], "yok.yaml"),
        (["yoksay", "siparis.iptal/musteri/x/odendi", "--gerekce", "x", "--ekleyen", "a", "--dosya", "{yok}"],
         "Geçersiz parmak izi"),
    ],
)  # fmt: skip
def test_ayar_hatasi_her_komutta_2(tmp_path, capsys, argv, mesaj):
    yok = str(tmp_path / "yok.yaml")
    assert cli.main([a.replace("{yok}", yok) for a in argv]) == CIKIS_AYAR
    err = capsys.readouterr().err
    assert err.startswith("Hata: ")
    assert mesaj in err
    assert "Traceback" not in err


def test_argparse_hatasi_da_2():
    with pytest.raises(SystemExit) as e:
        cli.main(["tara", "--hedef", str(HEDEF)])  # --kurallar eksik
    assert e.value.code == CIKIS_AYAR


def test_eksik_uc_2(tmp_path, capsys):
    bozuk = tmp_path / "k.yaml"
    bozuk.write_text(KURALLAR.read_text(encoding="utf-8").replace("/siparisler/{id}/iptal", "/yok/{id}"),
                     encoding="utf-8")  # fmt: skip
    assert cli.main(["dogrula", str(bozuk), "--openapi", str(SEMA)]) == CIKIS_AYAR
    assert "OpenAPI şemasında bulunmayan" in capsys.readouterr().err


# ---------------------------------------------------------------- tara: giriş ön denetimi


def test_tara_yanlis_parola_taramadan_once_2(tmp_path, capsys, monkeypatch, sahte_hedef):
    monkeypatch.setenv("MUSTERI2_PAROLA", "yanlis")
    istekler = sahte_hedef(lambda i: giris_yaniti(i) if i.url.path == "/auth/giris" else httpx.Response(500))
    assert cli.main(tara(tmp_path)) == CIKIS_AYAR
    err = capsys.readouterr().err
    assert "musteri2 giriş yapamadı" in err
    assert "401" in err
    assert istekler == ["POST /auth/giris", "POST /auth/giris"]  # musteri2'de durdu, tarama başlamadı
    assert not (tmp_path / "raporlar").exists()


def test_tara_beklenmeyen_giris_yaniti_2(tmp_path, capsys, sahte_hedef):
    sahte_hedef(lambda i: httpx.Response(200, json={"baska": "alan"}))
    assert cli.main(tara(tmp_path)) == CIKIS_AYAR
    assert "giriş yanıtı beklenen biçimde değil" in capsys.readouterr().err


# ---------------------------------------------------------------- 3: hedefe ulaşılamadı


def test_tara_hedef_kapali_3(tmp_path, capsys, sahte_hedef):
    istekler = sahte_hedef(baglanti_reddedildi)
    assert cli.main(tara(tmp_path)) == CIKIS_ULASILAMADI
    err = capsys.readouterr().err
    assert "Hata: hedefe ulaşılamadı (http://localhost:8000/auth/giris): Connection refused" in err
    assert "Traceback" not in err
    assert istekler == ["POST /auth/giris"]
    assert not (tmp_path / "raporlar").exists()


def test_tara_zaman_asimi_3(tmp_path, capsys, sahte_hedef):
    def zaman_asimi(istek):
        raise httpx.ReadTimeout("timed out", request=istek)

    sahte_hedef(zaman_asimi)
    assert cli.main(tara(tmp_path)) == CIKIS_ULASILAMADI
    assert "timed out" in capsys.readouterr().err


def test_tara_gercekten_kapali_port_3(tmp_path, capsys):
    """Taklit yok: gerçek istemci, kimsenin dinlemediği bir yerel port."""
    adres = f"http://127.0.0.1:{kapali_port()}"
    hedef = tmp_path / "hedef.yaml"
    metin = HEDEF.read_text(encoding="utf-8").replace("http://localhost:8000", adres)
    hedef.write_text(metin, encoding="utf-8")
    assert cli.main(tara(tmp_path, hedef)) == CIKIS_ULASILAMADI
    err = capsys.readouterr().err
    assert f"Hata: hedefe ulaşılamadı ({adres}/auth/giris)" in err
    assert not (tmp_path / "raporlar").exists()


def test_tara_hicbir_hucre_denenemediyse_3_ve_rapor_yazilir(tmp_path, capsys, sahte_hedef):
    """Herkes giriş yapıyor ama hedef sıfırlanamıyor: 0 bulgu bir sonuç değildir, kapı yeşil yanmamalı."""
    istekler = sahte_hedef(lambda i: giris_yaniti(i) if i.url.path == "/auth/giris" else httpx.Response(500))
    assert cli.main(tara(tmp_path)) == CIKIS_ULASILAMADI
    cikti = capsys.readouterr()
    neden = "İlk neden: Hedef sıfırlanamadı: POST /test/sifirla"
    assert f"Hata: hiçbir hücre denenemedi, sonuç yok. {neden}" in cikti.err
    rapor = json.loads((tmp_path / "raporlar" / "rapor.json").read_text(encoding="utf-8"))
    assert rapor["harita"]
    assert {h["sonuc"] for h in rapor["harita"]} == {"denenemedi"}
    assert rapor["bulgular"] == []
    assert f"{len(rapor['harita'])} denenemedi" in cikti.out
    assert istekler.count("POST /auth/giris") == len(KULLANICILAR)  # her kullanıcı bir kez giriş yaptı
    assert istekler.count("POST /test/sifirla") == len(rapor["harita"])


# ---------------------------------------------------------------- kesif ve uclar


def test_kesif_hedef_kapali_3(tmp_path, capsys, sahte_hedef):
    sahte_hedef(baglanti_reddedildi)
    argv = ["kesif", "--hedef", str(HEDEF), "--cikti", str(tmp_path / "taslak.yaml")]
    assert cli.main(argv) == CIKIS_ULASILAMADI  # şema indirilmeden önce
    assert "hedefe ulaşılamadı" in capsys.readouterr().err
    assert not (tmp_path / "taslak.yaml").exists()


def test_kesif_yanlis_parola_2(tmp_path, capsys, monkeypatch, sahte_hedef):
    monkeypatch.setenv("ADMIN2_PAROLA", "yanlis")
    sahte_hedef(giris_yaniti)
    argv = ["kesif", "--hedef", str(HEDEF), "--openapi", str(SEMA), "--cikti", str(tmp_path / "t.yaml")]
    assert cli.main(argv) == CIKIS_AYAR
    assert "admin2 giriş yapamadı" in capsys.readouterr().err


def test_kesif_basarili_0(tmp_path, sahte_hedef):
    sahte_hedef(lambda i: giris_yaniti(i) if i.url.path == "/auth/giris" else httpx.Response(403))
    argv = ["kesif", "--hedef", str(HEDEF), "--openapi", str(SEMA), "--cikti", str(tmp_path / "t.yaml")]
    assert cli.main(argv) == CIKIS_TEMIZ
    assert (tmp_path / "t.yaml").exists()


def test_uclar_sema_adresine_ulasilamadi_3(monkeypatch, capsys):
    def ulasilamadi(*a, **k):
        raise urllib.error.URLError(ConnectionRefusedError(111, "Connection refused"))

    monkeypatch.setattr(openapi_modulu.urllib.request, "urlopen", ulasilamadi)
    assert cli.main(["uclar", "http://localhost:8000/openapi.json"]) == CIKIS_ULASILAMADI
    assert "Hata: hedefe ulaşılamadı: Şema adresine ulaşılamadı" in capsys.readouterr().err


def test_uclar_sema_adresi_http_hatasi_2(monkeypatch, capsys):
    """Sunucu yanıt verdiyse (ör. 404) hedefe ulaşılmıştır: adres ya da yol yanlış, yani ayar hatası."""

    def bulunamadi(adres, **k):
        raise urllib.error.HTTPError(adres, 404, "Not Found", {}, None)  # type: ignore[arg-type]

    monkeypatch.setattr(openapi_modulu.urllib.request, "urlopen", bulunamadi)
    assert cli.main(["uclar", "http://localhost:8000/yok.json"]) == CIKIS_AYAR
    assert "Şema indirilemedi" in capsys.readouterr().err
