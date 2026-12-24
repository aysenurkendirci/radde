"""Doğruluk testleri (T12): her açık iki yönlü denenir.

- açıklı modda istismar başarılı olmalı,
- düzeltilmiş modda başarısız olmalı ve docs/acik-listesi.md'deki kodu dönmeli,
- yalnızca kendi kodu açıkken başarılı, kendi kodu dışındaki herkes açıkken başarısız olmalı
  (açıklar birbirinden bağımsız; Deney 1 her açığı ayrı sayabilsin).
"""

from __future__ import annotations

import ast
import re
from collections.abc import Callable
from pathlib import Path

import pytest
import yaml

import aciklar_uret
from app.aciklar import BILINEN

KOK = Path(__file__).resolve().parents[2]
ACIKLAR_YAML = yaml.safe_load((KOK / "demo-api" / "aciklar.yaml").read_text(encoding="utf-8"))["aciklar"]


def _b01(api):
    return api.istek("musteri2", "GET", f"/siparisler/{api.siparis()}")


def _b02(api):
    return api.istek("musteri2", "GET", f"/siparisler/{api.siparis()}/fatura")


def _b03(api):
    return api.istek(
        "musteri2", "PATCH", f"/siparisler/{api.siparis()}/adres", json={"adres": "Başka bir yer"}
    )


def _b04(api):
    return api.istek("musteri2", "GET", f"/iadeler/{api.iade()}")


def _b05(api):
    return api.istek("musteri2", "GET", "/kullanicilar/1")


def _b06(api):
    return api.istek("satici2", "PATCH", "/urunler/1", json={"fiyat": 1})


def _b07(api):
    return api.istek("satici2", "POST", f"/siparisler/{api.siparis('odendi')}/kargo")


def _b08(api):
    return api.istek("musteri2", "PATCH", "/kullanicilar/1", json={"telefon": "0000"})


def _f01(api):
    return api.istek("musteri1", "GET", "/admin/kullanicilar")


def _f02(api):
    return api.istek("satici1", "DELETE", "/admin/kullanicilar/2")


def _f03(api):
    return api.istek("musteri1", "POST", "/urunler", json={"ad": "Sahte ürün", "fiyat": 1})


def _f04(api):
    return api.istek("musteri1", "POST", f"/siparisler/{api.siparis('kargolandi')}/teslim")


def _f05(api):
    return api.istek("musteri1", "PATCH", "/admin/kullanicilar/1/rol", json={"rol": "admin"})


def _f06(api):
    return api.istek("satici1", "GET", "/admin/raporlar/satis")


def _d01(api):
    return api.istek("musteri1", "POST", f"/siparisler/{api.siparis('kargolandi')}/iptal")


def _d02(api):
    return api.istek("musteri1", "POST", f"/siparisler/{api.siparis('kargolandi')}/iade")


def _d03(api):
    return api.istek("satici1", "POST", f"/siparisler/{api.siparis('olusturuldu')}/kargo")


def _d04(api):
    return api.istek("musteri1", "POST", f"/iadeler/{api.iade('acildi')}/onay")


def _d05(api):
    return api.istek("satici1", "POST", f"/iadeler/{api.iade('onaylandi')}/onay")


def _d06(api):
    return api.istek("musteri1", "POST", f"/siparisler/{api.siparis('iptal_edildi')}/odeme")


ISTISMARLAR: dict[str, tuple[Callable, int]] = {  # kod -> (istismar, düzeltilmiş sürümde beklenen kod)
    "B-01": (_b01, 404), "B-02": (_b02, 404), "B-03": (_b03, 404), "B-04": (_b04, 404),
    "B-05": (_b05, 404), "B-06": (_b06, 404), "B-07": (_b07, 404), "B-08": (_b08, 404),
    "F-01": (_f01, 403), "F-02": (_f02, 403), "F-03": (_f03, 403),
    "F-04": (_f04, 403), "F-05": (_f05, 403), "F-06": (_f06, 403),
    "D-01": (_d01, 409), "D-02": (_d02, 409), "D-03": (_d03, 409),
    "D-04": (_d04, 403), "D-05": (_d05, 409), "D-06": (_d06, 409),
}  # fmt: skip

KODLAR = sorted(ISTISMARLAR)


def basarili(r) -> bool:
    return 200 <= r.status_code < 300


def test_her_acigin_bir_istismari_var():
    assert set(ISTISMARLAR) == BILINEN
    assert len(BILINEN) == 20


@pytest.mark.parametrize("kod", KODLAR)
def test_acikli_surumde_istismar_basarili(api, monkeypatch, kod):
    monkeypatch.setenv("RADDE_DEMO_MOD", "acikli")
    r = ISTISMARLAR[kod][0](api)
    assert basarili(r), f"{kod}: {r.status_code} {r.text}"


@pytest.mark.parametrize("kod", KODLAR)
def test_duzeltilmis_surumde_istismar_basarisiz(api, kod):
    istismar, beklenen = ISTISMARLAR[kod]
    r = istismar(api)
    assert r.status_code == beklenen, f"{kod}: {r.status_code} {r.text}"


@pytest.mark.parametrize("kod", KODLAR)
def test_yalnizca_kendi_kodu_acikken_basarili(api, monkeypatch, kod):
    monkeypatch.setenv("RADDE_DEMO_ACIKLAR", kod)
    assert basarili(ISTISMARLAR[kod][0](api))


@pytest.mark.parametrize("kod", KODLAR)
def test_kendi_kodu_kapaliyken_digerleri_tetiklemez(api, monkeypatch, kod):
    monkeypatch.setenv("RADDE_DEMO_ACIKLAR", ",".join(k for k in KODLAR if k != kod))
    assert not basarili(ISTISMARLAR[kod][0](api))


# ---- aciklar.yaml ve docs/acik-listesi.md eşleşiyor mu? ----


def _belgedeki_aciklar() -> dict[str, dict]:
    metin = (KOK / "docs" / "acik-listesi.md").read_text(encoding="utf-8")
    sinif = None
    sonuc = {}
    for satir in metin.splitlines():
        if satir.startswith("## "):
            sinif = satir[3:].split()[0]
        m = re.match(r"\| ([BFD]-\d\d) \| `(\w+) ([^`]+)` \| (\w+) / (\w+|\*) / (\w+|\*) \|", satir)
        if m:
            kod, metot, yol, rol, sahip, durum = m.groups()
            sonuc[kod] = {"sinif": sinif, "uc": f"{metot} {yol}", "rol": rol, "sahip": sahip, "durum": durum}
    return sonuc


def test_aciklar_yaml_belgeyle_ayni():
    belge = _belgedeki_aciklar()
    assert set(belge) == BILINEN
    yaml_kayitlari = {
        a["kod"]: {k: a[k] for k in ("sinif", "uc", "rol", "sahip", "durum")} for a in ACIKLAR_YAML
    }
    assert yaml_kayitlari == belge
    for a in ACIKLAR_YAML:
        assert ISTISMARLAR[a["kod"]][1] == a["duzeltilmis_kod"], a["kod"]


def test_her_acik_kodda_isaretli():
    kod_metni = "\n".join(p.read_text(encoding="utf-8") for p in (KOK / "demo-api" / "app").rglob("*.py"))
    for kod in BILINEN:
        assert f'acik("{kod}")' in kod_metni, kod


def _acik_cagrilari(kaynak: str) -> set[tuple[str, int]]:
    """Koddaki gerçek ``acik("...")`` çağrıları (kod, satır). Belge yorumundaki örnek çağrı değildir."""
    return {
        (d.args[0].value, d.lineno)
        for d in ast.walk(ast.parse(kaynak))
        if isinstance(d, ast.Call)
        and getattr(d.func, "id", getattr(d.func, "attr", None)) == "acik"
        and d.args
        and isinstance(d.args[0], ast.Constant)
    }


def test_kod_yerleri_guncel():
    """Her ``yer`` koddaki ``acik("<kod>")`` çağrısını gösterir.

    Satırlar kaydıysa: python demo-api/aciklar_uret.py
    """
    for a in ACIKLAR_YAML:
        dosya, no = a["yer"].rsplit(":", 1)
        cagrilar = _acik_cagrilari((KOK / dosya).read_text(encoding="utf-8"))
        assert (a["kod"], int(no)) in cagrilar, f"{a['kod']}: {a['yer']} bir acik(...) çağrısı değil"


def test_uretici_belge_yorumundaki_ornegi_saymaz():
    """D-01 bir kez app/aciklar.py'nin belge yorumundaki örneğe bağlanmıştı (#40)."""
    kaynak = "\n".join(
        [
            '"""Örnek: ``if acik("D-01"): ...``"""',  # belge yorumu
            '# acik("D-02")',  # yorum satırı
            "x = \"acik('D-03')\"",  # metin
            'if acik("D-01"):',  # gerçek çağrı: 4. satır
            "    pass",
        ]
    )
    assert aciklar_uret.acik_cagrilari(kaynak) == [("D-01", 4)]
    assert _acik_cagrilari(kaynak) == {("D-01", 4)}


def test_uretici_ciktisi_guncel():
    """aciklar.yaml elle düzenlenmemiş ya da üretici yeniden çalıştırılmış olmalı."""
    yerler = aciklar_uret.kod_yerleri()
    assert {a["kod"]: a["yer"] for a in ACIKLAR_YAML} == {k: f"{d}:{n}" for k, (d, n) in yerler.items()}
