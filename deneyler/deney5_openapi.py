"""Deney 5 (T43): demo API'nin OpenAPI belgesini Hadrian'ın okuyabileceği biçime çevirir.

FastAPI OpenAPI 3.1 üretiyor; Hadrian v1.0.0'ın kullandığı ayrıştırıcı 3.0 bekliyor ve örneğin sayı olan
``exclusiveMinimum``'da duruyor. Anlamı değiştirmeden 3.0.3'e indirilir:

- ``exclusiveMinimum: n`` -> ``minimum: n`` + ``exclusiveMinimum: true`` (Maximum için de aynı)
- ``anyOf: [X, {type: null}]`` -> ``X`` + ``nullable: true`` (X bir $ref ise ``allOf: [X]`` ile)
- ``const: v`` -> ``enum: [v]``; şemadaki ``examples: [...]`` -> ``example``

Ayrıca Hadrian temel adresi ``servers[0]``'dan aldığı için ``servers`` eklenir. Yalnızca standart kütüphane.

Kullanım: python3 deneyler/deney5_openapi.py GIRDI.json CIKTI.json http://localhost:8000
"""

from __future__ import annotations

import json
import sys


def _null_mu(s: object) -> bool:
    return isinstance(s, dict) and s.get("type") == "null" and len(s) == 1


def sema_30(x: object) -> object:
    """Bir şemayı (ve içindekileri) OpenAPI 3.0 biçimine çevirir."""
    if isinstance(x, list):
        return [sema_30(v) for v in x]
    if not isinstance(x, dict):
        return x
    d = {k: sema_30(v) for k, v in x.items()}

    for sinir, taban in (("exclusiveMinimum", "minimum"), ("exclusiveMaximum", "maximum")):
        deger = d.get(sinir)
        if isinstance(deger, (int, float)) and not isinstance(deger, bool):
            d[taban] = deger
            d[sinir] = True

    secenekler = d.get("anyOf")
    if isinstance(secenekler, list) and any(_null_mu(s) for s in secenekler):
        kalan = [s for s in secenekler if not _null_mu(s)]
        del d["anyOf"]
        if len(kalan) == 1 and "$ref" not in kalan[0]:
            d = {**kalan[0], **d}
        elif len(kalan) == 1:
            d["allOf"] = kalan
        else:
            d["anyOf"] = kalan
        d["nullable"] = True

    if "const" in d:
        d["enum"] = [d.pop("const")]
    if isinstance(d.get("examples"), list) and d["examples"] and "schema" not in d:
        d["example"] = d.pop("examples")[0]
    return d


def hadrian_icin(belge: dict, adres: str) -> dict:
    yeni = sema_30(belge)
    yeni["openapi"] = "3.0.3"
    yeni["servers"] = [{"url": adres}]
    return yeni


def main() -> None:
    girdi, cikti, adres = sys.argv[1:4]
    with open(girdi, encoding="utf-8") as f:
        belge = json.load(f)
    yeni = hadrian_icin(belge, adres.rstrip("/"))
    with open(cikti, "w", encoding="utf-8") as f:
        json.dump(yeni, f, ensure_ascii=False)
    print(f"{len(yeni['paths'])} yol, OpenAPI {belge.get('openapi')} -> {yeni['openapi']}")


if __name__ == "__main__":
    main()
