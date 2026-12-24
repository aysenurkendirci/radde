"""T37 kabul testi: ``radde tara`` komutu demo API'ye karşı; çıkış kodu CI kapısının kararı.

Komutun kendi HTTP istemcisi yerine demo API'nin TestClient'ı bağlanır; geri kalan her şey (giriş ön
denetimi, tarama, yok sayma, rapor yazma, kapı kararı) komut satırındaki yolun aynısıdır.
"""

import json

import pytest
from app.db import sifirla

from radde import cli
from radde.istemci import Istemci
from radde.kapi import CIKIS_BULGU, CIKIS_TEMIZ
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
