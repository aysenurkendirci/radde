"""Sürüm farkı (T34): ``radde fark eski.json yeni.json``.

İki rapor parmak iziyle (K-04) eşleştirilir: yeni çıkan, kapanan ve süren bulgular; haritada
"dün yasaktı, bugün izinli" hücreleri. Yok sayılan bulgular yeni/süren sayılmaz.
"""

from __future__ import annotations

from typing import Any


def _anahtar(h: dict) -> str:
    return f"{h['kural']}/{h['rol']}/{h['sahip']}/{h['durum']}"


def _kisa(b: dict) -> dict:
    return {k: b[k] for k in ("parmak_izi", "sinif", "risk", "kural", "rol", "sahip", "durum")}


def fark(eski: dict, yeni: dict) -> dict[str, Any]:
    eski_b = {b["parmak_izi"]: b for b in eski["bulgular"] if not b["yok_sayildi"]}
    yeni_b = {b["parmak_izi"]: b for b in yeni["bulgular"] if not b["yok_sayildi"]}
    eski_h = {_anahtar(h): h for h in eski["harita"]}
    degisen = []
    for h in yeni["harita"]:
        o = eski_h.get(_anahtar(h))
        if o is None or (o["gercek"], o["sonuc"]) == (h["gercek"], h["sonuc"]):
            continue
        if h["sonuc"] == "ihlal" and o["sonuc"] != "ihlal":
            tur = "yeni_ihlal"  # dün yasaktı (ya da denenemedi), bugün izinli
        elif o["sonuc"] == "ihlal" and h["sonuc"] != "ihlal":
            tur = "kapandi"
        else:
            tur = "degisti"
        degisen.append(
            {
                "kural": h["kural"], "rol": h["rol"], "sahip": h["sahip"], "durum": h["durum"],
                "eski": o["gercek"], "yeni": h["gercek"],
                "eski_sonuc": o["sonuc"], "yeni_sonuc": h["sonuc"], "tur": tur,
            }
        )  # fmt: skip
    return {
        "eski": {k: eski["tarama"][k] for k in ("hedef", "baslangic", "motor_surumu")},
        "yeni": {k: yeni["tarama"][k] for k in ("hedef", "baslangic", "motor_surumu")},
        "yeni_bulgular": [_kisa(b) for p, b in yeni_b.items() if p not in eski_b],
        "kapanan": [_kisa(b) for p, b in eski_b.items() if p not in yeni_b],
        "suren": [_kisa(b) for p, b in yeni_b.items() if p in eski_b],
        "degisen_hucreler": degisen,
    }


def markdown(f: dict) -> str:
    s = [
        "# Radde sürüm farkı",
        "",
        f"Eski: {f['eski']['baslangic']} · Yeni: {f['yeni']['baslangic']}",
        "",
        f"**{len(f['yeni_bulgular'])} yeni** · {len(f['kapanan'])} kapanan · {len(f['suren'])} süren bulgu",
        "",
    ]
    for baslik, anahtar in (
        ("Yeni çıkanlar", "yeni_bulgular"),
        ("Kapananlar", "kapanan"),
        ("Sürenler", "suren"),
    ):
        if f[anahtar]:
            s += (
                [f"## {baslik}", ""]
                + [f"- `{b['parmak_izi']}` · {b['sinif']} · {b['risk']}" for b in f[anahtar]]
                + [""]
            )
    dun = [h for h in f["degisen_hucreler"] if h["tur"] == "yeni_ihlal"]
    if dun:
        s += [
            "## Dün yasaktı, bugün izinli",
            "",
            "| Kural | Rol | Sahiplik | Aşama | Eski → Yeni |",
            "|---|---|---|---|---|",
        ]
        s += [
            f"| `{h['kural']}` | {h['rol']} | {h['sahip']} | `{h['durum']}` | {h['eski']} → {h['yeni']} 🔴 |"
            for h in dun
        ]
        s.append("")
    return "\n".join(s)
