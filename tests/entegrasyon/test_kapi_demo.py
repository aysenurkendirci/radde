"""T37 kabul testi: ``radde tara`` komutu demo API'ye karşı; çıkış kodu CI kapısının kararı.

Komutun kendi HTTP istemcisi yerine demo API'nin TestClient'ı bağlanır; geri kalan her şey (giriş ön
denetimi, tarama, yok sayma, rapor yazma, kapı kararı) komut satırındaki yolun aynısıdır.
"""

import json

import httpx
import pytest
from app.db import sifirla

from radde import cli
from radde.istemci import Istemci
from radde.kapi import CIKIS_BULGU, CIKIS_TEMIZ, CIKIS_ULASILAMADI
from radde.oturum import Oturumlar
from radde.yapilandirma import yukle as hedef_yukle

from .conftest import KOK, PAROLALAR


@pytest.fixture
def tara(demo, mod, monkeypatch, tmp_path):
    def _baglan(hedef, roller, yikici_izin):
        y = hedef_yukle(hedef, ortam=PAROLALAR, roller=roller)
        return Oturumlar(Istemci(y.hedef, yikici_izin, istemci=demo, uyku=lambda _: None), y)

    monkeypatch.setattr(cli, "_baglan", _baglan)
    sifirla()

    def calistir(cikti: str, *argv: str) -> int:
        return cli.main(
            [
                "tara",
                "--hedef", str(KOK / "ornekler" / "hedef-demo.yaml"),
                "--kurallar", str(KOK / "ornekler" / "kurallar" / "siparis.yaml"),
                "--yoksay", str(tmp_path / "yok.yaml"),
                "--cikti", str(tmp_path / cikti),
                *argv,
            ]
        )  # fmt: skip

    return calistir


def test_duzeltilmis_demo_kapiyi_acar(tara, capsys):
    assert tara("duzeltilmis") == CIKIS_TEMIZ
    assert "Kapı açık: kapatan bulgu yok (eşik: dusuk)" in capsys.readouterr().out


def test_acikli_demo_kapiyi_kapatir_ayni_bulgular_yeni_sayilmaz(tara, mod, tmp_path, capsys):
    mod("acikli")
    assert tara("ilk") == CIKIS_BULGU
    rapor = json.loads((tmp_path / "ilk" / "rapor.json").read_text(encoding="utf-8"))
    assert rapor["bulgular"]
    out = capsys.readouterr().out
    assert f"Kapı kapalı: {len(rapor['bulgular'])} bulgu (eşik: dusuk)" in out
    for b in rapor["bulgular"]:
        assert f"  - {b['parmak_izi']} ({b['sinif']}, risk: {b['risk']})" in out

    # Aynı sürüm yeniden taranınca bulgular var olan borçtur, yeni değil.
    assert tara("ikinci", "--yalniz-yeni", str(tmp_path / "ilk" / "rapor.json")) == CIKIS_TEMIZ
    assert f"{len(rapor['bulgular'])} eski raporda da var" in capsys.readouterr().out


class KopanBaglanti:
    """Demo API istemcisi; ``sinir``. istekten sonra hedef "gider" (bağlantı reddedilir)."""

    def __init__(self, istemci, sinir: int):
        self.istemci, self.sinir, self.sayi = istemci, sinir, 0

    def request(self, metot, adres, **kw):
        self.sayi += 1
        if self.sayi > self.sinir:
            raise httpx.ConnectError("Connection refused", request=httpx.Request(metot, adres))
        return self.istemci.request(metot, adres, **kw)


def test_tarama_ortasinda_kopunca_denenenler_raporda_kalir(demo, mod, monkeypatch, tmp_path, capsys):
    """#42: kesintiye kadar denenen hücreler ve bulgular raporda; kalanlar nedenli denenemedi; çıkış 3."""
    mod("acikli")
    sifirla()
    baglanti = KopanBaglanti(demo, sinir=300)

    def _baglan(hedef, roller, yikici_izin):
        y = hedef_yukle(hedef, ortam=PAROLALAR, roller=roller)
        return Oturumlar(Istemci(y.hedef, yikici_izin, istemci=baglanti, uyku=lambda _: None), y)

    monkeypatch.setattr(cli, "_baglan", _baglan)
    argv = [
        "tara",
        "--hedef", str(KOK / "ornekler" / "hedef-demo.yaml"),
        "--kurallar", str(KOK / "ornekler" / "kurallar" / "siparis.yaml"),
        "--yoksay", str(tmp_path / "yok.yaml"),
        "--cikti", str(tmp_path / "r"),
    ]  # fmt: skip
    assert cli.main(argv) == CIKIS_ULASILAMADI
    assert "Yarım rapor yine de yazıldı" in capsys.readouterr().err
    assert baglanti.sayi == 301  # kopunca yeni istek atılmadı

    rapor = json.loads((tmp_path / "r" / "rapor.json").read_text(encoding="utf-8"))
    kesilen = [h for h in rapor["harita"] if h.get("aciklama", "").startswith("tarama kesildi")]
    denenen = [h for h in rapor["harita"] if h["sonuc"] != "denenemedi"]
    assert kesilen and denenen  # tarama ortada kesildi
    assert all(h["sonuc"] == "denenemedi" for h in kesilen)
    assert rapor["harita"].index(kesilen[0]) + len(kesilen) == len(rapor["harita"])  # kesilenler sonda
    ihlaller = {
        f"{h['kural']}/{h['rol']}/{h['sahip']}/{h['durum']}" for h in denenen if h["sonuc"] == "ihlal"
    }
    assert ihlaller  # açıklı modda kesintiden önce bulunanlar
    assert ihlaller == {b["parmak_izi"] for b in rapor["bulgular"]}
