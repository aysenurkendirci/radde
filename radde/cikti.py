"""Rapor çıktıları (T29): ``rapor.json``, ``rapor.md`` ve tek dosyalık ``rapor.html``.

Rapor ``radde/rapor.py`` ile üretilir (T28). Yazmadan önce iki denetim yapılır: rapor şemaya
uymalı (``radde/rapor.schema.json``) ve ``rapor.gizli_bilgi_kaldi_mi`` hiçbir gizli bilgi
bulmamalı (JWT, opak ``Bearer``/``Basic`` değerleri). Biri tutmazsa hiçbir dosya yazılmaz.
"""

from __future__ import annotations

import html
import json
from collections import Counter
from importlib import resources
from pathlib import Path

from radde.rapor import RaporHatasi, gizli_bilgi_kaldi_mi

SONUC_SIMGE = {"uyumlu": "✅", "ihlal": "🔴", "kisitli": "🟡", "belirsiz": "❔", "denenemedi": "⏸"}
SAHIP_ADI = {"kendisi": "Kendi kaydı", "baskasi": "Başkasının kaydı"}
DURUMSUZ_ADI = "durumsuz"  # durumsuz kaynağın tek aşaması ("-"); tabloda çıplak "-" boş hücre gibi okunur
SAHIPSIZ = "-"  # kaynaksız işlem (#59 3/3): tek hücre, sahip ve durum "-"


def sema() -> dict:
    return json.loads(resources.files("radde").joinpath("rapor.schema.json").read_text(encoding="utf-8"))


def maskeleme_denetle(rapor: dict) -> None:
    kalan = gizli_bilgi_kaldi_mi(rapor)
    if kalan:
        raise RaporHatasi(f"Raporda maskelenmemiş gizli bilgi var: {', '.join(kalan[:3])}")


def dogrula(rapor: dict) -> None:
    import jsonschema

    try:
        jsonschema.validate(rapor, sema())
    except jsonschema.ValidationError as e:
        yer = "/".join(str(p) for p in e.absolute_path) or "kök"
        raise RaporHatasi(f"Rapor şemaya uymuyor ({yer}): {e.message}") from None
    maskeleme_denetle(rapor)


def ozet(rapor: dict) -> dict:
    acik = [b for b in rapor["bulgular"] if not b["yok_sayildi"]]
    return {
        "kombinasyon": len(rapor["harita"]),
        "sonuclar": dict(Counter(h["sonuc"] for h in rapor["harita"])),
        "bulgu": len(acik),
        "yok_sayilan": len(rapor["bulgular"]) - len(acik),
        "sinif": dict(Counter(b["sinif"] for b in acik)),
        "risk": dict(Counter(b["risk"] for b in acik)),
        "kural": dict(Counter(b["kural"] for b in acik)),
    }


KARAR_ADI = {"izinli": "İzinli", "yasak": "Yasak", None: "?"}  # capitalize() Türkçe İ'yi bilmez


def _hucre_metni(h: dict) -> str:
    return f"{KARAR_ADI[h['beklenen']]} → {KARAR_ADI[h['gercek']]} {SONUC_SIMGE[h['sonuc']]}"


def _tablolar(rapor: dict) -> list[tuple[str, str, list[str], dict]]:
    """(kural, rol, durumlar, {(durum, sahip): hücre}) — yalnızca uyumlu olmayan hücre içerenler."""
    gruplar: dict[tuple[str, str], dict] = {}
    durum_sirasi: dict[str, list[str]] = {}
    for h in rapor["harita"]:
        gruplar.setdefault((h["kural"], h["rol"]), {})[(h["durum"], h["sahip"])] = h
        durumlar = durum_sirasi.setdefault(h["kural"], [])
        if h["durum"] not in durumlar:
            durumlar.append(h["durum"])
    return [
        (kural, rol, durum_sirasi[kural], hucreler)
        for (kural, rol), hucreler in gruplar.items()
        if any(h["sonuc"] != "uyumlu" for h in hucreler.values())
    ]


def markdown(rapor: dict) -> str:
    t, o = rapor["tarama"], ozet(rapor)
    sonuclar = ", ".join(f"{v} {k}" for k, v in sorted(o["sonuclar"].items()))
    s = [
        "# Radde raporu",
        "",
        f"**Hedef:** `{t['hedef']}` · **Kurallar:** `{t['kural_dosyasi'] or '-'}` · "
        f"**Zaman:** {t['baslangic']} · **Süre:** {t['sure_sn']} sn · **İstek:** {t['istek_sayisi']} · "
        f"**Yöntem:** `{t['karsilastirma_yontemi']}` · {t['motor_surumu']}",
        "",
        "## Özet",
        "",
        f"- **{o['bulgu']} bulgu**" + (f" (+{o['yok_sayilan']} yok sayıldı)" if o["yok_sayilan"] else ""),
        "- Sınıf: " + (", ".join(f"{k} {v}" for k, v in sorted(o["sinif"].items())) or "-"),
        "- Risk: " + (", ".join(f"{k} {v}" for k, v in sorted(o["risk"].items())) or "-"),
        f"- {o['kombinasyon']} kombinasyon: {sonuclar}",
        "",
    ]
    tablolar = _tablolar(rapor)
    s += ["## Radde Haritası", ""]
    if not tablolar:
        s += ["Tüm hücreler kurala uyuyor. ✅", ""]
    for kural, rol, durumlar, hucreler in tablolar:
        if (SAHIPSIZ, SAHIPSIZ) in hucreler:
            hucre = _hucre_metni(hucreler[(SAHIPSIZ, SAHIPSIZ)])
            s += [f"### `{kural}` · rol: `{rol}`", "", "| Kaynaksız işlem |", "|---|", f"| {hucre} |", ""]
            continue
        s += [
            f"### `{kural}` · rol: `{rol}`",
            "",
            "| Aşama | Kendi kaydı | Başkasının kaydı |",
            "|---|---|---|",
        ]
        for d in durumlar:
            satir = [
                _hucre_metni(hucreler[(d, sh)]) if (d, sh) in hucreler else "-"
                for sh in ("kendisi", "baskasi")
            ]
            asama = DURUMSUZ_ADI if d == "-" else f"`{d}`"
            s.append(f"| {asama} | {satir[0]} | {satir[1]} |")
        s.append("")
    s += ["Gösterim: kural → gerçek. ✅ uyumlu · 🔴 ihlal · 🟡 kısıtlı · ❔ belirsiz · ⏸ denenemedi", ""]

    acik = [b for b in rapor["bulgular"] if not b["yok_sayildi"]]
    s += ["## Bulgular", ""]
    if not acik:
        s += ["Bulgu yok.", ""]
    for b in acik:
        yol = " → ".join(f"{a['islem']} ({a['kullanici']})" for a in b["en_kisa_yol"])
        istek, yanit = b["kanit"]["istek"], b["kanit"]["yanit"]
        s += [
            f"### {b['sinif']} · {b['risk']} · `{b['parmak_izi']}`",
            "",
            f"- **En kısa ihlal yolu:** {yol}",
            f"- **Kanıt:** `{istek['metot']} {istek['yol']}` ({istek['kullanici']}) → {yanit['kod']}",
        ]
        if "dogrulama" in b["kanit"]:
            dg = b["kanit"]["dogrulama"]
            s.append(f"- **Yeniden okuma:** `{dg['once']}` → `{dg['sonra']}`")
        s += [
            "",
            "<details><summary>Yeniden üretme komutu</summary>",
            "",
            "```bash",
            b["yeniden_uretme"].rstrip(),
            "```",
            "",
            "</details>",
            "",
        ]
    yok = [b for b in rapor["bulgular"] if b["yok_sayildi"]]
    if yok:
        s += ["## Yok sayılanlar", "", "| Parmak izi | Gerekçe | Ekleyen | Bitiş |", "|---|---|---|---|"]
        for b in yok:
            y = b.get("yok_sayma", {})
            s.append(
                f"| `{b['parmak_izi']}` | {y.get('gerekce', '')} | {y.get('ekleyen', '')} | {y.get('bitis', '-')} |"
            )
        s.append("")
    return "\n".join(s)


_CSS = """
:root{--zemin:#f8fafc;--yuzey:#fff;--yazi:#1e293b;--soluk:#475569;--cizgi:#cbd5e1;--hata:#ba1a1a;
--hata-zemin:#ffdad6;--iyi:#166534;--iyi-zemin:#dcfce7;--vurgu:#245b96}
@media (prefers-color-scheme:dark){:root{--zemin:#0f172a;--yuzey:#1e293b;--yazi:#e2e8f0;--soluk:#cbd5e1;
--cizgi:#475569;--hata:#ffb4ab;--hata-zemin:#93000a;--iyi:#86efac;--iyi-zemin:#14532d;--vurgu:#93c5fd}}
*{box-sizing:border-box}body{margin:0;background:var(--zemin);color:var(--yazi);font:14px/1.5 system-ui,sans-serif}
main{max-width:1100px;margin:0 auto;padding:24px 16px}h1{font-size:24px;margin:0 0 4px}h2{font-size:18px;margin:32px 0 12px}
h3{font-size:15px;margin:20px 0 8px}code,pre{font-family:ui-monospace,monospace;font-size:12px}
.ust{color:var(--soluk);margin-bottom:16px}.kartlar{display:grid;grid-template-columns:repeat(auto-fit,minmax(160px,1fr));gap:12px}
.kart{background:var(--yuzey);border:1px solid var(--cizgi);border-radius:6px;padding:12px}.kart b{display:block;font-size:22px}
.tablo{overflow-x:auto}table{border-collapse:collapse;width:100%;background:var(--yuzey);border:1px solid var(--cizgi)}
th,td{border:1px solid var(--cizgi);padding:6px 10px;text-align:left}td.ihlal{background:var(--hata-zemin);font-weight:600}
.bulgu{background:var(--yuzey);border:1px solid var(--cizgi);border-left:4px solid var(--hata);border-radius:6px;padding:12px 16px;margin:12px 0}
pre{background:var(--zemin);border:1px solid var(--cizgi);border-radius:4px;padding:10px;overflow-x:auto;white-space:pre}
.etiket{display:inline-block;padding:1px 8px;border-radius:3px;background:var(--hata-zemin);font-weight:600;font-size:12px}
"""


def html_rapor(rapor: dict) -> str:
    e = html.escape
    t, o = rapor["tarama"], ozet(rapor)
    parcalar = [
        "<!doctype html><html lang='tr'><head><meta charset='utf-8'>",
        "<meta name='viewport' content='width=device-width,initial-scale=1'><title>Radde raporu</title>",
        f"<style>{_CSS}</style></head><body><main>",
        "<h1>Radde raporu</h1>",
        f"<p class='ust'>Hedef <code>{e(t['hedef'])}</code> · {e(t['baslangic'])} · {t['sure_sn']} sn · "
        f"{t['istek_sayisi']} istek · yöntem <code>{e(t['karsilastirma_yontemi'])}</code> · {e(t['motor_surumu'])}</p>",
        "<div class='kartlar'>",
        f"<div class='kart'>Bulgu<b>{o['bulgu']}</b>{o['yok_sayilan']} yok sayıldı</div>",
    ]
    for sinif in ("BOLA", "BFLA", "DURUM"):
        parcalar.append(f"<div class='kart'>{sinif}<b>{o['sinif'].get(sinif, 0)}</b></div>")
    parcalar.append(
        f"<div class='kart'>Kombinasyon<b>{o['kombinasyon']}</b>{o['sonuclar'].get('uyumlu', 0)} uyumlu</div></div>"
    )

    parcalar.append("<h2>Radde Haritası</h2>")
    tablolar = _tablolar(rapor)
    if not tablolar:
        parcalar.append("<p>Tüm hücreler kurala uyuyor. ✅</p>")
    for kural, rol, durumlar, hucreler in tablolar:
        parcalar.append(
            f"<h3><code>{e(kural)}</code> · rol <code>{e(rol)}</code></h3><div class='tablo'><table>"
        )
        kaynaksiz = (SAHIPSIZ, SAHIPSIZ) in hucreler
        if kaynaksiz:
            parcalar.append("<tr><th>Kaynaksız işlem</th></tr>")
        else:
            parcalar.append("<tr><th>Aşama</th><th>Kendi kaydı</th><th>Başkasının kaydı</th></tr>")
        for d in durumlar:
            if kaynaksiz:
                satir = []
            else:
                satir = [f"<td>{DURUMSUZ_ADI}</td>" if d == "-" else f"<td><code>{e(d)}</code></td>"]
            for sh in (SAHIPSIZ,) if kaynaksiz else ("kendisi", "baskasi"):
                h = hucreler.get((d, sh))
                sinif = " class='ihlal'" if h and h["sonuc"] == "ihlal" else ""
                baslik = f" title='{e(h.get('aciklama', ''))}'" if h and h.get("aciklama") else ""
                satir.append(f"<td{sinif}{baslik}>{e(_hucre_metni(h)) if h else '-'}</td>")
            parcalar.append("<tr>" + "".join(satir) + "</tr>")
        parcalar.append("</table></div>")

    parcalar.append("<h2>Bulgular</h2>")
    acik = [b for b in rapor["bulgular"] if not b["yok_sayildi"]]
    if not acik:
        parcalar.append("<p>Bulgu yok.</p>")
    for b in acik:
        yol = " → ".join(f"{e(a['islem'])} ({e(a['kullanici'])})" for a in b["en_kisa_yol"])
        istek, yanit = b["kanit"]["istek"], b["kanit"]["yanit"]
        parcalar += [
            "<div class='bulgu'>",
            f"<span class='etiket'>{e(b['sinif'])} · {e(b['risk'])}</span> <code>{e(b['parmak_izi'])}</code>",
            f"<p><b>En kısa ihlal yolu:</b> {yol}</p>",
            f"<p><b>Kanıt:</b> <code>{e(istek['metot'])} {e(istek['yol'])}</code> ({e(istek['kullanici'])}) → {yanit['kod']}</p>",
        ]
        if "dogrulama" in b["kanit"]:
            dg = b["kanit"]["dogrulama"]
            parcalar.append(
                f"<p><b>Yeniden okuma:</b> <code>{e(dg['once'])}</code> → <code>{e(dg['sonra'])}</code></p>"
            )
        parcalar.append(
            f"<details><summary>Yeniden üretme komutu</summary><pre>{e(b['yeniden_uretme'])}</pre></details></div>"
        )
    yok = [b for b in rapor["bulgular"] if b["yok_sayildi"]]
    if yok:
        parcalar.append(
            "<h2>Yok sayılanlar</h2><div class='tablo'><table><tr><th>Parmak izi</th><th>Gerekçe</th><th>Ekleyen</th></tr>"
        )
        for b in yok:
            y = b.get("yok_sayma", {})
            parcalar.append(
                f"<tr><td><code>{e(b['parmak_izi'])}</code></td><td>{e(y.get('gerekce', ''))}</td><td>{e(y.get('ekleyen', ''))}</td></tr>"
            )
        parcalar.append("</table></div>")
    parcalar.append("</main></body></html>")
    return "\n".join(parcalar) + "\n"


def yaz(rapor: dict, klasor: str | Path) -> dict[str, Path]:
    """Raporu doğrular ve ``rapor.json``, ``rapor.md``, ``rapor.html`` olarak yazar."""
    dogrula(rapor)
    klasor = Path(klasor)
    klasor.mkdir(parents=True, exist_ok=True)
    yollar = {"json": klasor / "rapor.json", "md": klasor / "rapor.md", "html": klasor / "rapor.html"}
    yollar["json"].write_text(json.dumps(rapor, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    yollar["md"].write_text(markdown(rapor) + "\n", encoding="utf-8")
    yollar["html"].write_text(html_rapor(rapor), encoding="utf-8")
    return yollar


def oku(yol: str | Path) -> dict:
    try:
        rapor = json.loads(Path(yol).read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        raise RaporHatasi(f"{yol}: JSON okunamadı: {e}") from None
    dogrula(rapor)
    return rapor
