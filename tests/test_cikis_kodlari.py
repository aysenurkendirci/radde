"""T37: çıkış kodları tüm komutlarda aynı anlamı taşır (radde/kapi.py).

0 temiz · 1 bulgu (``--esik``, ``--yalniz-yeni``) · 2 yapılandırma ya da girdi hatası ·
3 hedefe ulaşılamadı ya da hiçbir hücre denenemedi.

Ağ gerekmez: hedef ``httpx.MockTransport`` ile taklit edilir. "Hedef kapalı" ayrıca gerçekten kapalı bir
yerel portla da denenir.
"""

from __future__ import annotations

import copy
import json
import socket
import urllib.error
from pathlib import Path

import httpx
import pytest

from radde import cli, yurutucu
from radde import openapi as openapi_modulu
from radde.istemci import Istemci
from radde.kapi import CIKIS_AYAR, CIKIS_BULGU, CIKIS_TEMIZ, CIKIS_ULASILAMADI
from radde.oturum import Oturumlar
from radde.yapilandirma import yukle as hedef_yukle
from radde.yoksay import kayit_ekle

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


# ---------------------------------------------------------------- tara: kapı kararı (--esik, --yalniz-yeni)

ORNEK_YOLU = KOK / "ornekler" / "rapor-ornek.json"
ORNEK = json.loads(ORNEK_YOLU.read_text(encoding="utf-8"))
YOK_SAYILAN = next(b["parmak_izi"] for b in ORNEK["bulgular"] if b["yok_sayildi"])
ACIK = [b["parmak_izi"] for b in ORNEK["bulgular"] if not b["yok_sayildi"]]


def ornek(**riskler) -> dict:
    """Örnek rapor; verilen parmak izlerinin riski değiştirilmiş."""
    r = copy.deepcopy(ORNEK)
    for b in r["bulgular"]:
        b["risk"] = riskler.get(b["parmak_izi"], b["risk"])
    return r


@pytest.fixture
def kapi_taramasi(tmp_path, monkeypatch, sahte_hedef):
    """Giriş istekleri taklit edilir; ``radde.yurutucu.tara`` verilen raporu döndürür.

    Yok sayma dosyası örnek rapordaki kaydı (süresiz) içerir; ``argv`` komutun ek seçenekleridir.
    """
    yoksay_dosyasi = tmp_path / "yok.yaml"
    kayit_ekle(yoksay_dosyasi, YOK_SAYILAN, "örnek raporda yok sayılmış", "test")
    istekler = sahte_hedef(giris_yaniti)

    def calistir(rapor: dict, *argv: str) -> int:
        monkeypatch.setattr(yurutucu, "tara", lambda *a, **k: copy.deepcopy(rapor))
        return cli.main([*tara(tmp_path), *argv])

    calistir.istekler = istekler  # type: ignore[attr-defined]
    return calistir


def eski_rapor(tmp_path: Path, rapor: dict) -> str:
    yol = tmp_path / "eski" / "rapor.json"
    yol.parent.mkdir(exist_ok=True)
    yol.write_text(json.dumps(rapor, ensure_ascii=False), encoding="utf-8")
    return str(yol)


def test_tara_bulgu_varsa_1_ve_rapor_yazilir(tmp_path, capsys, kapi_taramasi):
    assert kapi_taramasi(ornek()) == CIKIS_BULGU
    out = capsys.readouterr().out
    assert f"Kapı kapalı: {len(ACIK)} bulgu (eşik: dusuk; 1 yok sayıldı)" in out
    assert "  - siparis.kargola/musteri/kendisi/odendi (BFLA, risk: yuksek)" in out
    assert all(f"  - {pi} (" in out for pi in ACIK)
    assert f"  - {YOK_SAYILAN}" not in out  # K-04: yok sayılan kapıyı etkilemez
    for ad in ("rapor.json", "rapor.md", "rapor.html"):
        assert (tmp_path / "raporlar" / ad).exists()  # kapı kapalı da olsa raporlar yazılır


def test_tara_yalnizca_yok_sayilan_bulgu_varsa_0(capsys, kapi_taramasi):
    r = ornek()
    r["bulgular"] = [b for b in r["bulgular"] if b["yok_sayildi"]]
    assert kapi_taramasi(r) == CIKIS_TEMIZ
    assert "Kapı açık: kapatan bulgu yok (eşik: dusuk; 1 yok sayıldı)" in capsys.readouterr().out


def test_tara_esik_secilen_seviye_ve_ustunu_sayar(capsys, kapi_taramasi):
    a, b = ACIK[0], ACIK[1]
    r = ornek(**{**dict.fromkeys(ACIK, "dusuk"), a: "orta", b: "yuksek", YOK_SAYILAN: "yuksek"})
    assert kapi_taramasi(r, "--esik", "yuksek") == CIKIS_BULGU
    out = capsys.readouterr().out
    assert f"Kapı kapalı: 1 bulgu (eşik: yuksek; 1 yok sayıldı; {len(ACIK) - 1} eşiğin altında)" in out
    assert f"  - {b} (" in out
    assert f"  - {a} (" not in out
    assert kapi_taramasi(r, "--esik", "orta") == CIKIS_BULGU
    assert "Kapı kapalı: 2 bulgu (eşik: orta;" in capsys.readouterr().out
    assert kapi_taramasi(r, "--esik", "dusuk") == CIKIS_BULGU
    assert f"Kapı kapalı: {len(ACIK)} bulgu (eşik: dusuk; 1 yok sayıldı)" in capsys.readouterr().out


def test_tara_hepsi_esik_altindaysa_0(capsys, kapi_taramasi):
    r = ornek(**dict.fromkeys(ACIK, "orta"))
    assert kapi_taramasi(r, "--esik", "yuksek") == CIKIS_TEMIZ
    assert f"Kapı açık: kapatan bulgu yok (eşik: yuksek; 1 yok sayıldı; {len(ACIK)} eşiğin altında)" in (
        capsys.readouterr().out
    )


def test_tara_gecersiz_esik_2():
    with pytest.raises(SystemExit) as e:
        cli.main(["tara", "--hedef", str(HEDEF), "--kurallar", str(KURALLAR), "--esik", "kritik"])
    assert e.value.code == CIKIS_AYAR


def test_tara_yalniz_yeni_ayni_bulgular_0(tmp_path, capsys, kapi_taramasi):
    assert kapi_taramasi(ornek(), "--yalniz-yeni", eski_rapor(tmp_path, ORNEK)) == CIKIS_TEMIZ
    out = capsys.readouterr().out
    beklenen = f"(eşik: dusuk; yalnızca yeni bulgular; 1 yok sayıldı; {len(ACIK)} eski raporda da var)"
    assert f"Kapı açık: kapatan bulgu yok {beklenen}" in out


def test_tara_yalniz_yeni_yalnizca_yeni_parmak_izi_sayilir(tmp_path, capsys, kapi_taramasi):
    eski = copy.deepcopy(ORNEK)
    yeni = ACIK[-1]
    eski["bulgular"] = [b for b in eski["bulgular"] if b["parmak_izi"] != yeni]
    assert kapi_taramasi(ornek(), "--yalniz-yeni", eski_rapor(tmp_path, eski)) == CIKIS_BULGU
    out = capsys.readouterr().out
    assert "Kapı kapalı: 1 bulgu (eşik: dusuk; yalnızca yeni bulgular;" in out
    assert f"{len(ACIK) - 1} eski raporda da var" in out
    assert f"  - {yeni} (" in out


def test_tara_yalniz_yeni_ve_esik_birlikte(tmp_path, kapi_taramasi):
    eski = copy.deepcopy(ORNEK)
    yeni = ACIK[-1]
    eski["bulgular"] = [b for b in eski["bulgular"] if b["parmak_izi"] != yeni]
    r = ornek(**{yeni: "orta"})
    assert kapi_taramasi(r, "--yalniz-yeni", eski_rapor(tmp_path, eski), "--esik", "yuksek") == CIKIS_TEMIZ
    assert kapi_taramasi(r, "--yalniz-yeni", eski_rapor(tmp_path, eski), "--esik", "orta") == CIKIS_BULGU


def test_tara_yalniz_yeni_eski_rapor_ayni_klasorde_olabilir(tmp_path, kapi_taramasi):
    """Eski rapor taramadan önce okunur; yeni rapor aynı yola yazılsa da karşılaştırma bozulmaz."""
    yol = tmp_path / "raporlar" / "rapor.json"
    yol.parent.mkdir()
    yol.write_text(json.dumps(ORNEK, ensure_ascii=False), encoding="utf-8")
    r = ornek()
    r["bulgular"] = []
    assert kapi_taramasi(r, "--yalniz-yeni", str(yol)) == CIKIS_TEMIZ
    assert json.loads(yol.read_text(encoding="utf-8"))["bulgular"] == []  # yeni rapor yazıldı


@pytest.mark.parametrize(
    ("icerik", "mesaj"),
    [
        (None, "rapor.json"),  # dosya yok
        ("{", "JSON okunamadı"),
        ('{"sema_surumu": 1}', "Rapor şemaya uymuyor"),
    ],
)
def test_tara_yalniz_yeni_bozuk_eski_rapor_taramadan_once_2(tmp_path, capsys, kapi_taramasi, icerik, mesaj):
    yol = tmp_path / "eski" / "rapor.json"
    if icerik is not None:
        yol.parent.mkdir()
        yol.write_text(icerik, encoding="utf-8")
    assert kapi_taramasi(ornek(), "--yalniz-yeni", str(yol)) == CIKIS_AYAR
    assert mesaj in capsys.readouterr().err
    assert kapi_taramasi.istekler == []  # hedefe hiç istek atılmadı
    assert not (tmp_path / "raporlar").exists()


def test_tara_yalniz_yeni_baska_hedef_uyarisi(tmp_path, capsys, kapi_taramasi):
    eski = copy.deepcopy(ORNEK)
    eski["tarama"]["hedef"] = "http://staging.example:8000"
    assert kapi_taramasi(ornek(), "--yalniz-yeni", eski_rapor(tmp_path, eski)) == CIKIS_TEMIZ
    assert "Uyarı: --yalniz-yeni raporu başka bir hedefe ait (http://staging.example:8000)" in (
        capsys.readouterr().err
    )


def test_tara_hic_denenmediyse_kapi_karari_verilmez(tmp_path, capsys, kapi_taramasi):
    r = ornek()
    r["bulgular"] = []
    for h in r["harita"]:
        h.update(gercek=None, sonuc="denenemedi", aciklama="Hedef sıfırlanamadı")
    assert kapi_taramasi(r, "--yalniz-yeni", eski_rapor(tmp_path, ORNEK)) == CIKIS_ULASILAMADI
    assert "Kapı" not in capsys.readouterr().out


# ---------------------------------------------------------------- kısmi deneme (#42)

DENENEMEYEN = sum(1 for h in ORNEK["harita"] if h["sonuc"] == "denenemedi")  # örnekte meşru 1 hücre


def kismi(denenemeyen: int, neden: str = "Hedef sıfırlanamadı: POST /test/sifirla") -> dict:
    """Örnek rapor; ilk ``denenemeyen`` uyumlu hücre denenemedi yapılmış (bulgular yerinde)."""
    r = ornek()
    for h in [h for h in r["harita"] if h["sonuc"] == "uyumlu"][:denenemeyen]:
        h.update(gercek=None, sonuc="denenemedi", aciklama=neden)
    return r


def test_tum_hucreler_denendiyse_uyari_yok(capsys, kapi_taramasi):
    r = ornek()
    for h in r["harita"]:
        if h["sonuc"] == "denenemedi":
            h.update(gercek=h["beklenen"], sonuc="uyumlu")
            h.pop("aciklama", None)
    assert kapi_taramasi(r) == CIKIS_BULGU
    assert "Uyarı:" not in capsys.readouterr().err


def test_kismi_deneme_uyarisi_en_sik_nedenle(capsys, kapi_taramasi):
    toplam = len(ORNEK["harita"])
    r = ornek()
    uyumlu = [h for h in r["harita"] if h["sonuc"] == "uyumlu"]
    for i, h in enumerate(uyumlu[:155]):  # haritada önce gelen 5 hücre azınlık nedeninde
        neden = "başka bir neden" if i < 5 else "Hedef sıfırlanamadı: POST /test/sifirla"
        h.update(gercek=None, sonuc="denenemedi", aciklama=neden)
    for h in r["harita"]:
        if h["sonuc"] == "denenemedi" and "aciklama" not in h:
            h["aciklama"] = "başka bir neden"  # örnekteki meşru hücre de azınlıkta
    ilk = next(h for h in r["harita"] if h["sonuc"] == "denenemedi")
    assert ilk["aciklama"] == "başka bir neden"  # "ilk neden" ile "en sık neden" ayrışsın
    eksik = 150 + 5 + DENENEMEYEN
    assert kapi_taramasi(r) == CIKIS_BULGU  # eşik verilmedi: yalnızca uyarı, kapı kararı yine verilir
    err = capsys.readouterr().err
    yuzde = f"{100 * eksik / toplam:.1f}".replace(".", ",")
    assert f"Uyarı: {eksik}/{toplam} hücre denenemedi (%{yuzde}). En sık neden: Hedef sıfırlanamadı" in err


def test_nedeni_yazilmamis_hucre(capsys, kapi_taramasi):
    kapi_taramasi(ornek())  # örnekteki denenemedi hücresinin açıklaması yok
    assert "En sık neden: neden yazılmamış" in capsys.readouterr().err


def test_en_az_denenen_altinda_3_kapi_karari_yok(tmp_path, capsys, kapi_taramasi):
    r = kismi(150)
    oran = 100 * (len(ORNEK["harita"]) - 150 - DENENEMEYEN) / len(ORNEK["harita"])
    assert kapi_taramasi(r, "--en-az-denenen", "90") == CIKIS_ULASILAMADI
    cikti = capsys.readouterr()
    assert f"Hata: denenen hücre oranı %{oran:.1f}".replace(".", ",") in cikti.err
    assert "en az %90 isteniyordu (--en-az-denenen); kapı kararı verilmedi" in cikti.err
    assert "Kapı" not in cikti.out
    assert (tmp_path / "raporlar" / "rapor.json").exists()  # rapor yine yazıldı


def test_en_az_denenen_ustunde_kapi_karari_verilir(capsys, kapi_taramasi):
    r = kismi(150)  # ~%10 denendi
    assert kapi_taramasi(r, "--en-az-denenen", "5") == CIKIS_BULGU
    assert "Kapı kapalı" in capsys.readouterr().out


def test_en_az_denenen_sinirda_gecer(kapi_taramasi):
    toplam = len(ORNEK["harita"])
    oran = 100 * (toplam - DENENEMEYEN) / toplam  # örnek rapor: 167/168
    alt = f"{oran - 0.001:.3f}".replace(".", ",")  # Türkçe ondalık da kabul
    ust = f"{oran + 0.001:.3f}"
    assert kapi_taramasi(ornek(), "--en-az-denenen", alt) == CIKIS_BULGU
    assert kapi_taramasi(ornek(), "--en-az-denenen", ust) == CIKIS_ULASILAMADI
    assert kapi_taramasi(ornek(), "--en-az-denenen", "0") == CIKIS_BULGU
    yari = kismi(len(ORNEK["harita"]) // 2 - DENENEMEYEN)  # tam olarak %50 denendi
    assert kapi_taramasi(yari, "--en-az-denenen", "50") == CIKIS_BULGU  # eşitlik geçer
    assert kapi_taramasi(yari, "--en-az-denenen", "50,01") == CIKIS_ULASILAMADI


@pytest.mark.parametrize("deger", ["150", "-1", "yuzde", ""])
def test_en_az_denenen_gecersiz_2(deger, capsys):
    with pytest.raises(SystemExit) as e:
        cli.main(["tara", "--hedef", str(HEDEF), "--kurallar", str(KURALLAR), "--en-az-denenen", deger])
    assert e.value.code == CIKIS_AYAR
    assert "0 ile 100 arasında bir yüzde olmalı" in capsys.readouterr().err


# ---------------------------------------------------------------- tarama ortasında bağlantı kopması (#42)


def test_tarama_ortasinda_kopunca_yarim_rapor_yazilir_3(tmp_path, capsys, sahte_hedef):
    """10. sıfırlamada hedef gider: o ana kadarki hücreler ve kalanlar raporda, çıkış 3."""
    sayac = {"sifirla": 0}

    def isleyici(istek):
        if istek.url.path == "/auth/giris":
            return giris_yaniti(istek)
        if istek.url.path == "/test/sifirla":
            sayac["sifirla"] += 1
            if sayac["sifirla"] == 10:
                raise httpx.ConnectError("Connection refused", request=istek)
            return httpx.Response(200, json={})
        return httpx.Response(500, json={"detail": "hazırlanamadı"})

    istekler = sahte_hedef(isleyici)
    assert cli.main(tara(tmp_path)) == CIKIS_ULASILAMADI
    cikti = capsys.readouterr()
    beklenen = "Hata: tarama kesildi: hedefe ulaşılamadı (Connection refused). Yarım rapor yine de yazıldı."
    assert beklenen in cikti.err
    assert "Kapı" not in cikti.out
    assert "Traceback" not in cikti.err
    for ad in ("rapor.json", "rapor.md", "rapor.html"):
        assert (tmp_path / "raporlar" / ad).exists()
    rapor = json.loads((tmp_path / "raporlar" / "rapor.json").read_text(encoding="utf-8"))
    kesilen = [h for h in rapor["harita"] if h["aciklama"].startswith("tarama kesildi")]
    assert len(rapor["harita"]) == len(ORNEK["harita"])  # her hücre raporda
    assert len(kesilen) == len(rapor["harita"]) - 9  # 10. hücreden sonrası denenmedi
    assert all(h["sonuc"] == "denenemedi" for h in rapor["harita"])
    assert istekler.count("POST /test/sifirla") == 10  # kopunca istek atmayı bıraktı
