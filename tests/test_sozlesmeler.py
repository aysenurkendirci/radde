"""Sözleşme testleri: örnek rapor şemaya ve kural dosyasına uyuyor mu? (docs/sozlesmeler.md)"""

import json
import re
import shutil
import subprocess
from pathlib import Path

import jsonschema
import pytest

from radde.kural import yukle

KOK = Path(__file__).resolve().parents[1]
SEMA = json.loads((KOK / "docs" / "rapor.schema.json").read_text(encoding="utf-8"))
ORNEK_YOLU = KOK / "ornekler" / "rapor-ornek.json"
ORNEK = json.loads(ORNEK_YOLU.read_text(encoding="utf-8"))
KURALLAR = yukle(KOK / "ornekler" / "kurallar" / "siparis.yaml")


def karar(izinli: bool) -> str:
    return "izinli" if izinli else "yasak"


def sinif(kural: str, rol: str, sahip: str) -> str:
    """K-04 / T26 sınıf önceliği: BFLA -> BOLA -> DURUM."""
    k = KURALLAR.kural(kural)
    durumlar = KURALLAR.kaynaklar[k.kaynak]
    if not any(k.izinli_mi(rol, s, d) for s in ("kendisi", "baskasi") for d in durumlar):
        return "BFLA"
    if sahip == "baskasi" and not any(k.izinli_mi(rol, "baskasi", d) for d in durumlar):
        return "BOLA"
    return "DURUM"


def test_sema_gecerli():
    jsonschema.Draft202012Validator.check_schema(SEMA)


def test_ornek_semaya_uyuyor():
    jsonschema.validate(ORNEK, SEMA)


def test_sema_maskelenmemis_tokeni_reddeder():
    bozuk = json.loads(json.dumps(ORNEK))
    bozuk["bulgular"][0]["kanit"]["istek"]["basliklar"]["Authorization"] = "Bearer eyJhbGciOiJIUzI1NiJ9.x.y"
    with pytest.raises(jsonschema.ValidationError):
        jsonschema.validate(bozuk, SEMA)


def test_ornekte_token_yok():
    metin = ORNEK_YOLU.read_text(encoding="utf-8")
    assert not re.search(r"eyJ[A-Za-z0-9_-]{8,}", metin), "örnek raporda JWT benzeri değer var"


def test_harita_kural_dosyasiyla_uyumlu():
    for h in ORNEK["harita"]:
        beklenen = KURALLAR.kural(h["kural"]).izinli_mi(h["rol"], h["sahip"], h["durum"])
        assert h["beklenen"] == karar(beklenen), h
        if h["gercek"] is None:
            assert h["sonuc"] == "denenemedi", h
        else:
            assert h["sonuc"] == ("uyumlu" if h["beklenen"] == h["gercek"] else "ihlal"), h


def test_harita_her_kombinasyonu_kapsiyor():
    from radde.harita import tum_kombinasyonlar

    beklenen = {(k.kural, k.rol, k.sahip, k.durum) for k in tum_kombinasyonlar(KURALLAR)}
    hucreler = [(h["kural"], h["rol"], h["sahip"], h["durum"]) for h in ORNEK["harita"]]
    assert len(hucreler) == len(set(hucreler)) and set(hucreler) == beklenen


def test_ornek_panel_icin_her_durumu_iceriyor():
    """Panel bu dosyayla geliştirilir: yok sayılmış bulgu ve denenemeyen hücre örneği olmalı."""
    assert any(h["sonuc"] == "denenemedi" for h in ORNEK["harita"])
    yok_sayilan = [b for b in ORNEK["bulgular"] if b["yok_sayildi"]]
    assert yok_sayilan and all("yok_sayma" in b for b in yok_sayilan)
    assert all("yok_sayma" not in b for b in ORNEK["bulgular"] if not b["yok_sayildi"])


def _calisan_bash() -> str | None:
    """Çalışan bir bash; Windows'taki kurulu olmayan WSL yönlendiricisini saymaz."""
    yol = shutil.which("bash")
    if yol is None:
        return None
    try:
        calisti = subprocess.run([yol, "-c", "true"], capture_output=True, timeout=10).returncode == 0
        return yol if calisti else None
    except (OSError, subprocess.TimeoutExpired):
        return None


BASH = _calisan_bash()


@pytest.mark.skipif(BASH is None, reason="çalışan bash yok")
@pytest.mark.parametrize("bulgu", ORNEK["bulgular"], ids=lambda b: b["parmak_izi"])
def test_yeniden_uretme_betigi_bash_ile_gecerli(bulgu):
    betik = bulgu["yeniden_uretme"]
    assert "\\n" not in betik, "betikte satır sonu yerine yazı olarak \\n var"
    sonuc = subprocess.run([BASH, "-n"], input=betik.encode(), capture_output=True)
    assert sonuc.returncode == 0, sonuc.stderr.decode(errors="replace")


def test_her_ihlal_bir_bulgu():
    ihlaller = {
        f"{h['kural']}/{h['rol']}/{h['sahip']}/{h['durum']}" for h in ORNEK["harita"] if h["sonuc"] == "ihlal"
    }
    parmak_izleri = [b["parmak_izi"] for b in ORNEK["bulgular"]]
    assert len(parmak_izleri) == len(set(parmak_izleri)), "parmak izi tekrar ediyor"
    assert set(parmak_izleri) == ihlaller


@pytest.mark.parametrize("bulgu", ORNEK["bulgular"], ids=lambda b: b["parmak_izi"])
def test_bulgu_k04_kurallarina_uyuyor(bulgu):
    assert bulgu["parmak_izi"] == f"{bulgu['kural']}/{bulgu['rol']}/{bulgu['sahip']}/{bulgu['durum']}"
    assert bulgu["sinif"] == sinif(bulgu["kural"], bulgu["rol"], bulgu["sahip"])
    assert bulgu["en_kisa_yol"][-1].get("ihlal") is True
    kullanicilar = ORNEK["tarama"]["kullanicilar"]
    assert kullanicilar[bulgu["kanit"]["istek"]["kullanici"]] == bulgu["rol"]
