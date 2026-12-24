"""Açıklı / düzeltilmiş mod (T08).

Her açık koda tek satırla eklenir: ``if acik("D-01"): ...``. Kodlar docs/acik-listesi.md ile aynıdır.

- ``RADDE_DEMO_MOD=acikli``: tüm açıklar açık; ``duzeltilmis`` (varsayılan): hepsi kapalı.
- ``RADDE_DEMO_ACIKLAR=B-01,D-03``: verilirse moddan önce gelir; yalnızca bu kodlar açılır.

Ayarlar her çağrıda ortamdan okunur; testler modu istek arasında değiştirebilir.
"""

from __future__ import annotations

import os

BILINEN = frozenset(
    [f"B-{i:02d}" for i in range(1, 9)]
    + [f"F-{i:02d}" for i in range(1, 7)]
    + [f"D-{i:02d}" for i in range(1, 7)]
)
MODLAR = ("acikli", "duzeltilmis")


def mod() -> str:
    deger = os.environ.get("RADDE_DEMO_MOD", "duzeltilmis").strip() or "duzeltilmis"
    if deger not in MODLAR:
        raise ValueError(f"RADDE_DEMO_MOD şunlardan biri olmalı: {', '.join(MODLAR)} (verilen: {deger})")
    return deger


def secili_aciklar() -> frozenset[str] | None:
    ham = os.environ.get("RADDE_DEMO_ACIKLAR", "").strip()
    if not ham:
        return None
    kodlar = frozenset(k.strip().upper() for k in ham.split(",") if k.strip())
    bilinmeyen = kodlar - BILINEN
    if bilinmeyen:
        raise ValueError(f"RADDE_DEMO_ACIKLAR içinde bilinmeyen kod: {', '.join(sorted(bilinmeyen))}")
    return kodlar


def acik(kod: str) -> bool:
    """Verilen açık şu an açıksa True."""
    if kod not in BILINEN:
        raise ValueError(f"Bilinmeyen açık kodu: {kod}")
    secili = secili_aciklar()
    if secili is not None:
        return kod in secili
    return mod() == "acikli"


def acik_olanlar() -> list[str]:
    return sorted(k for k in BILINEN if acik(k))
