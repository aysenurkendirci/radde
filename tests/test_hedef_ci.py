"""CI kapısının hedefi (ornekler/hedef-ci.yaml), demo hedefinden yalnızca hız sınırında ayrılmalı."""

from dataclasses import replace
from pathlib import Path

import yaml

from radde.yapilandirma import yukle

ORNEKLER = Path(__file__).resolve().parents[1] / "ornekler"
ORTAM = {f"{ad}_PAROLA": "x" for ad in ("MUSTERI1", "MUSTERI2", "SATICI1", "SATICI2", "ADMIN1", "ADMIN2")}


def test_hedef_ci_yalniz_hizda_ayrilir():
    demo = yukle(ORNEKLER / "hedef-demo.yaml", ortam=ORTAM)
    ci = yukle(ORNEKLER / "hedef-ci.yaml", ortam=ORTAM)
    assert demo.hedef.saniyede_istek == 10
    assert ci.hedef.saniyede_istek == 100
    assert replace(ci.hedef, saniyede_istek=demo.hedef.saniyede_istek) == demo.hedef
    assert ci.kullanicilar == demo.kullanicilar


def test_kapi_hedef_ci_ve_tam_kural_setini_kullanir():
    yol = ORNEKLER.parent / ".github" / "workflows" / "radde-kapisi.yml"
    is_akisi = yaml.safe_load(yol.read_text(encoding="utf-8"))
    tara = next(a for a in is_akisi["jobs"]["tara"]["steps"] if a.get("id") == "tara")["run"]
    assert "--hedef ornekler/hedef-ci.yaml" in tara
    assert "--kurallar ornekler/kurallar/demo-tam.yaml" in tara
    assert "--en-az-denenen 100" in tara
