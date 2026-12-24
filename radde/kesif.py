"""Kuraldan bağımsız BFLA keşfi ve yetki matrisi taslağı (T22).

OpenAPI'deki her uç her rolün bir kullanıcısıyla bir kez denenir. Varsayılan olarak yalnızca
güvenli metotlar (GET, HEAD) denenir; ``tum_metotlar`` ile POST/PUT/PATCH de denenir, DELETE ise
ayrıca ``--yikici-izin`` ister. Yol parametrelerine ``1`` konur (seed kayıtları).

Çıktı bir taslaktır: kullanıcı düzeltir ve kural dosyasına dönüştürür.
"""

from __future__ import annotations

import re
from collections import Counter
from typing import Any

from radde.istemci import GuvenlikHatasi
from radde.openapi import Uc
from radde.oturum import Oturumlar

GUVENLI = {"GET", "HEAD"}
_PARAMETRE = re.compile(r"\{[^}]+\}")


def _yuksek_riskli(uc: Uc, yaygin_guvenlik: tuple[str, ...]) -> bool:
    return "admin" in uc.yol.lower() or uc.guvenlik != yaygin_guvenlik


def kesfet(uclar: list[Uc], oturumlar: Oturumlar, roller: list[str], *, tum_metotlar: bool = False) -> dict:
    yaygin = Counter(u.guvenlik for u in uclar).most_common(1)[0][0] if uclar else ()
    kayitlar: list[dict[str, Any]] = []
    for uc in uclar:
        kayit: dict[str, Any] = {
            "uc": uc.ad,
            "guvenlik": list(uc.guvenlik),
            "yuksek_riskli": _yuksek_riskli(uc, yaygin),
            "roller": {},
        }
        if uc.metot not in GUVENLI and not tum_metotlar:
            kayit["denenmedi"] = "güvenli olmayan metot (--tum-metotlar ile denenir)"
            kayitlar.append(kayit)
            continue
        yol = _PARAMETRE.sub("1", uc.yol)
        for rol in roller:
            kullanicilar = oturumlar.yapilandirma.rolun_kullanicilari(rol)
            if not kullanicilar:
                continue
            ad = kullanicilar[0].ad
            try:
                y = oturumlar.istek(ad, uc.metot, yol, json_govde={} if uc.govde_semasi else None)
                kayit["roller"][rol] = {"karar": "izinli" if y.basarili else "yasak", "kod": y.kod}
            except GuvenlikHatasi as e:
                kayit["roller"][rol] = {"karar": "denenmedi", "neden": str(e)}
        kayitlar.append(kayit)
    return {
        "aciklama": (
            "Radde keşif taslağı: uçların her rolle denenmesinden çıkarıldı. "
            "Düzeltip kural dosyasına dönüştür."
        ),
        "uclar": kayitlar,
    }
