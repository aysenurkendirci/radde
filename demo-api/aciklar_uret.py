"""docs/acik-listesi.md -> demo-api/aciklar.yaml, ve belgedeki "Kod yeri" sütununu günceller.

Kullanım (repo kökünden): python demo-api/aciklar_uret.py
Açık eklendiğinde ya da kod satırları kaydığında yeniden çalıştırılır; test_aciklar.py eşleşmeyi denetler.
"""

from __future__ import annotations

import ast
import re
from pathlib import Path

KOK = Path(__file__).resolve().parents[1]
BELGE = KOK / "docs" / "acik-listesi.md"
CIKTI = KOK / "demo-api" / "aciklar.yaml"
SATIR = re.compile(
    r"^\| ([BFD]-\d\d) \| `(\w+) ([^`]+)` \| (\w+) / (\w+|\*) / (\w+|\*) \|([^|]*)\|([^|]*)\|([^|]*)\|$"
)


def acik_cagrilari(kaynak: str) -> list[tuple[str, int]]:
    """Koddaki ``acik("B-01")`` çağrıları: (kod, satır), satır sırasıyla.

    Metin değil sözdizimi ağacı taranır; belge yorumu ya da yorum satırındaki örnek sayılmaz.
    """
    cagrilar = []
    for d in ast.walk(ast.parse(kaynak)):
        if not isinstance(d, ast.Call) or len(d.args) != 1 or not isinstance(d.args[0], ast.Constant):
            continue
        ad = d.func.id if isinstance(d.func, ast.Name) else getattr(d.func, "attr", None)
        if ad == "acik" and isinstance(d.args[0].value, str):
            cagrilar.append((d.args[0].value, d.lineno))
    return sorted(cagrilar, key=lambda c: c[1])


def kod_yerleri() -> dict[str, tuple[str, int]]:
    """Her açık kodunun koddaki ilk çağrı yeri (dosya, satır)."""
    yerler: dict[str, tuple[str, int]] = {}
    for dosya in sorted((KOK / "demo-api" / "app").rglob("*.py")):
        for kod, no in acik_cagrilari(dosya.read_text(encoding="utf-8")):
            yerler.setdefault(kod, (dosya.relative_to(KOK).as_posix(), no))
    return yerler


def main() -> None:
    yerler = kod_yerleri()
    sinif = None
    kayitlar = []
    yeni_satirlar = []
    for satir in BELGE.read_text(encoding="utf-8").splitlines():
        if satir.startswith("## "):
            sinif = satir[3:].split()[0]
        m = SATIR.match(satir)
        if m:
            kod, metot, yol, rol, sahip, durum, acikli, duzeltilmis, _ = m.groups()
            dosya, no = yerler[kod]
            bag = f"[{Path(dosya).name}:{no}](../{dosya}#L{no})"
            satir = f"| {kod} | `{metot} {yol}` | {rol} / {sahip} / {durum} |{acikli}|{duzeltilmis}| {bag} |"
            kod_beklenen = re.search(r"`(\d{3})`", duzeltilmis)
            kayitlar.append(
                (kod, sinif, f"{metot} {yol}", rol, sahip, durum, int(kod_beklenen.group(1)), dosya, no)
            )
        yeni_satirlar.append(satir)
    BELGE.write_text("\n".join(yeni_satirlar) + "\n", encoding="utf-8", newline="\n")

    satirlar = [
        "# Üretildi: python demo-api/aciklar_uret.py (kaynak: docs/acik-listesi.md). Elle düzenlemeyin.",
        "aciklar:",
    ]
    for kod, sinif_, uc, rol, sahip, durum, beklenen, dosya, no in kayitlar:
        satirlar += [
            f"  - kod: {kod}",
            f"    sinif: {sinif_}",
            f'    uc: "{uc}"',
            f"    rol: {rol}",
            f'    sahip: "{sahip}"',
            f'    durum: "{durum}"',
            f"    duzeltilmis_kod: {beklenen}",
            f"    yer: {dosya}:{no}",
        ]
    CIKTI.write_text("\n".join(satirlar) + "\n", encoding="utf-8", newline="\n")
    print(f"{len(kayitlar)} açık yazıldı: {CIKTI.relative_to(KOK)}")


if __name__ == "__main__":
    main()
