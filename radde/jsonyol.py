"""Küçük JSON yolu okuyucu: ``$``, ``$.a``, ``$.a.b``, ``$.liste[0].alan``.

Kural ve hedef dosyalarındaki ``id: "$.id"``, ``durum_alani: "$.durum"`` gibi alanlar için yeterlidir;
filtre ve joker desteklenmez.
"""

from __future__ import annotations

import re
from typing import Any

_PARCA = re.compile(r"\.([A-Za-z_][A-Za-z0-9_]*)|\[(\d+)\]")


class JsonYoluHatasi(ValueError):
    pass


def oku(veri: Any, yol: str) -> Any:
    if not yol.startswith("$"):
        raise JsonYoluHatasi(f"JSON yolu '$' ile başlamalı: {yol}")
    konum, deger = 1, veri
    while konum < len(yol):
        m = _PARCA.match(yol, konum)
        if not m:
            raise JsonYoluHatasi(f"Desteklenmeyen JSON yolu: {yol}")
        anahtar, sira = m.groups()
        try:
            deger = deger[anahtar] if anahtar is not None else deger[int(sira)]
        except (KeyError, IndexError, TypeError):
            raise JsonYoluHatasi(f"'{yol}' yanıtta bulunamadı") from None
        konum = m.end()
    return deger
