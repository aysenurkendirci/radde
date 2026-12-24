"""T30 kabul: rapordaki yeniden üretme komutları elle çalıştırılınca açık yeniden üretiliyor.

Demo API gerçek bir portta (uvicorn) açıklı modda başlatılır; her bulgunun ``curl`` betiği bash
ile çalıştırılır ve ihlal adımının 2xx döndüğü denetlenir. bash, curl ya da jq yoksa atlanır
(CI'daki Ubuntu'da üçü de var).
"""

import os
import re
import shutil
import socket
import subprocess
import sys
import time

import httpx
import pytest

from .conftest import KOK, KULLANICILAR, PAROLALAR
from .test_motor_demo import raporlar  # noqa: F401  (fixture)

ARACLAR = {a: shutil.which(a) for a in ("bash", "curl", "jq")}
pytestmark = pytest.mark.skipif(not all(ARACLAR.values()), reason=f"gerekli araç yok: {ARACLAR}")


def _bos_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@pytest.fixture(scope="module")
def canli_demo():
    port = _bos_port()
    ortam = {
        **os.environ,
        **PAROLALAR,
        "RADDE_DB_URL": "sqlite://",
        "RADDE_DEMO": "1",
        "RADDE_DEMO_MOD": "acikli",
        "RADDE_JWT_ANAHTARI": "yeniden-uretme-testi-imza-anahtari-0123456789",
    }
    ortam.pop("RADDE_DEMO_ACIKLAR", None)
    surec = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", str(port)],
        cwd=KOK / "demo-api",
        env=ortam,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    adres = f"http://127.0.0.1:{port}"
    try:
        for _ in range(100):
            try:
                if httpx.get(f"{adres}/saglik", timeout=1).status_code == 200:
                    break
            except httpx.HTTPError:
                time.sleep(0.1)
        else:
            pytest.fail("demo API başlamadı")
        tokenlar = {}
        for ad in KULLANICILAR:
            r = httpx.post(
                f"{adres}/auth/giris", json={"kullanici": ad, "parola": PAROLALAR[f"{ad.upper()}_PAROLA"]}
            )
            tokenlar[f"TOKEN_{ad.upper()}"] = r.json()["token"]
        yield adres, tokenlar
    finally:
        surec.terminate()
        surec.wait(timeout=10)


def test_komutlar_acigi_yeniden_uretir(raporlar, canli_demo):  # noqa: F811
    adres, tokenlar = canli_demo
    bulgular = raporlar["acikli"]["bulgular"]
    assert bulgular
    for b in bulgular:
        p = subprocess.run(
            [ARACLAR["bash"]],
            input=b["yeniden_uretme"].encode(),
            capture_output=True,
            env={**os.environ, "HEDEF": adres, **tokenlar},
            timeout=60,
        )
        cikti = p.stdout.decode(errors="replace")
        assert p.returncode == 0, (b["parmak_izi"], p.stderr.decode(errors="replace"))
        kodlar = re.findall(r"^HTTP/[\d.]+ (\d{3})", cikti, re.M)
        assert kodlar and kodlar[-1].startswith("2"), (b["parmak_izi"], cikti[-400:])
