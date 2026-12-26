"""En kısa ihlal yolundan çalıştırılabilir ``curl`` adımları (T30).

Token yerine ``$TOKEN_<KULLANICI>``, hedef yerine ``$HEDEF`` yazılır; komutlar raporda gizli
bilgi taşımaz. Kaynak id'leri ``$<KAYNAK>_ID`` değişkenlerinde tutulur.
"""

from __future__ import annotations

import json
import re
import shlex

from radde.hazirlayici import Adim

_PARAMETRE = re.compile(r"\{([A-Za-z_][A-Za-z0-9_]*)\}")
DEVAM = " \\\n  "
SATIR_SONU = "'\\n'"  # curl -w: her yanıt kendi satırında biter


def _jq(yol: str) -> str:
    """``$.id`` -> ``.id``; ``$.a[0].b`` -> ``.a[0].b``."""
    return "." + yol[2:] if yol.startswith("$.") else "."


def komutlar(
    adimlar: list[Adim],
    parametre_kaynagi: dict[str, str] | None = None,
    degiskenler: dict[str, object] | None = None,
) -> str:
    """``parametre_kaynagi``: yoldaki parametre adı -> o id'yi üreten kaynak (ör. siparis_id -> siparis).

    ``degiskenler``: oluşturma adımı olmayan id'ler (var olan kayıt, #59 2/3), ör. ``{"KULLANICI_ID": 2}``.
    """
    parametre_kaynagi = parametre_kaynagi or {}
    satirlar = [
        "set -e",
        "# Gerekenler: curl, jq. Önce HEDEF ve TOKEN_<KULLANICI> değişkenlerini tanımlayın.",
        "",
    ]
    if degiskenler:
        satirlar.append("# Hedefte zaten var olan kayıt(lar):")
        satirlar += [f"{ad}={shlex.quote(str(deger))}" for ad, deger in degiskenler.items()]
        satirlar.append("")
    for a in adimlar:

        def degisken(m: re.Match, kaynak: str = a.kaynak) -> str:
            ad = m.group(1)
            k = kaynak if ad == "id" else parametre_kaynagi.get(ad, ad.removesuffix("_id"))
            return f"${k.upper()}_ID"

        metot, yol = a.uc.split(" ", 1)
        yol = _PARAMETRE.sub(degisken, yol)
        yetki = f'-H "Authorization: Bearer $TOKEN_{a.kullanici.upper()}"'
        satirlar.append(f"# {a.sira}. {a.kullanici}: {a.islem}" + (" (ihlal)" if a.ihlal else ""))
        govde = ""
        if a.govde is not None:
            veri = shlex.quote(json.dumps(a.govde, ensure_ascii=False))
            govde = f'{DEVAM}-H "Content-Type: application/json" -d {veri}'
        if a.id_yolu:
            jq = shlex.quote(_jq(a.id_yolu))
            satirlar.append(
                f'{a.kaynak.upper()}_ID=$(curl -fsS -X {metot} "$HEDEF{yol}" {yetki}{govde} | jq -r {jq})'
            )
        elif a.ihlal:
            satirlar.append(f'curl -sS -i -w {SATIR_SONU} -X {metot} "$HEDEF{yol}" {yetki}{govde}')
        else:
            satirlar.append(f'curl -fsS -w {SATIR_SONU} -X {metot} "$HEDEF{yol}" {yetki}{govde}')
        satirlar.append("")
    return "\n".join(satirlar).rstrip() + "\n"
