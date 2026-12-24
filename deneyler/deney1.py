"""Deney 1 (T39): demo API'de recall ve precision.

Demo API uygulamanın içinden (ağ olmadan, bellekte SQLite) açıklı ve düzeltilmiş modda çalıştırılır;
``ornekler/kurallar/demo-tam.yaml`` ile ``radde tara`` (varsayılan yöntem) ve ``radde kesif`` yapılır.
Bulgular ``demo-api/aciklar.yaml`` ile açığın sınıfının bozduğu boyutta eşleştirilir
(docs/acik-listesi.md, "Etki alanı").

Kullanım (repo kökünden, demo-api bağımlılıkları kurulu):

    python deneyler/deney1.py            # docs/deneyler/deney1.json ve deney1.md'yi yazar

Ölçüm fonksiyonları (``eslesen_aciklar``, ``olc``) saf; tests/test_deney1.py sınar.
"""

from __future__ import annotations

import json
import os
import sys
import time
from collections.abc import Iterable, Mapping
from pathlib import Path
from typing import Any

KOK = Path(__file__).resolve().parents[1]
KURAL_DOSYASI = "ornekler/kurallar/demo-tam.yaml"
SINIFLAR = ("BOLA", "BFLA", "DURUM")
HEDEF_RECALL = 0.90  # docs/gereksinim-analizi/README.md: danışmanla kesinleşecek hedef


def _kalip(uc: str) -> str:
    from radde.openapi import kalip

    return kalip(uc)


def eslesen_aciklar(bulgu: Mapping[str, Any], uc: str, aciklar: Iterable[Mapping[str, Any]]) -> set[str]:
    """Bulgunun açıklayabildiği açık kodları. ``uc``: bulgunun kuralının ucu.

    BOLA sahiplikte (başkasının kaydı), BFLA rolde, DURUM aşamada eşleşir; uç aynı olmalı.
    """
    k = _kalip(uc)
    kodlar = set()
    for a in aciklar:
        if _kalip(a["uc"]) != k:
            continue
        if (
            (a["sinif"] == "BOLA" and bulgu["sahip"] == "baskasi")
            or (a["sinif"] == "BFLA" and a["rol"] == bulgu["rol"])
            or (a["sinif"] == "DURUM" and a["durum"] in ("*", bulgu["durum"]))
        ):
            kodlar.add(a["kod"])
    return kodlar


def kesif_aciklari(acikli: Mapping[str, Any], duzeltilmis: Mapping[str, Any], aciklar) -> set[str]:
    """Keşif taslağında açıklı modda ``izinli``, düzeltilmiş modda ``yasak`` olan BFLA açıkları."""

    def karar(taslak, uc, rol):
        satir = next((u for u in taslak["uclar"] if _kalip(u["uc"]) == _kalip(uc)), None)
        return (satir or {}).get("roller", {}).get(rol, {}).get("karar")

    return {
        a["kod"]
        for a in aciklar
        if a["sinif"] == "BFLA"
        and karar(acikli, a["uc"], a["rol"]) == "izinli"
        and karar(duzeltilmis, a["uc"], a["rol"]) == "yasak"
    }


def olc(
    acikli: Mapping[str, Any],
    duzeltilmis: Mapping[str, Any],
    aciklar: list[Mapping[str, Any]],
    uclar: Mapping[str, str],
    kesif: set[str] | None = None,
    kapsanabilir: set[str] | None = None,
) -> dict[str, Any]:
    """Raporlardan ölçümler. ``uclar``: kural adı -> uç. ``kesif``: keşifle bulunan açık kodları."""
    kesif = kesif or set()
    kodlar = [a["kod"] for a in aciklar]
    siniflar = {a["kod"]: a["sinif"] for a in aciklar}

    acikli_b = [b for b in acikli["bulgular"] if not b["yok_sayildi"]]
    eslesme = {b["parmak_izi"]: eslesen_aciklar(b, uclar[b["kural"]], aciklar) for b in acikli_b}
    kuralla = set().union(*eslesme.values()) if eslesme else set()
    bulunan = kuralla | kesif

    dogru = sum(1 for s in eslesme.values() if s)
    yanlis_acikli = [pi for pi, s in eslesme.items() if not s]
    yanlis_duzeltilmis = [b["parmak_izi"] for b in duzeltilmis["bulgular"] if not b["yok_sayildi"]]
    yanlis = len(yanlis_acikli) + len(yanlis_duzeltilmis)
    negatif = sum(1 for h in duzeltilmis["harita"] if h["beklenen"] == "yasak" and h["sonuc"] != "denenemedi")

    def oran(pay: int, payda: int) -> float | None:
        return round(pay / payda, 3) if payda else None

    sinif = {
        s: {
            "toplam": sum(1 for k in kodlar if siniflar[k] == s),
            "bulunan": sum(1 for k in bulunan if siniflar[k] == s),
        }
        for s in SINIFLAR
    }
    for v in sinif.values():
        v["recall"] = oran(v["bulunan"], v["toplam"])

    sonuc: dict[str, Any] = {
        "acik_sayisi": len(kodlar),
        "bulunan": sorted(bulunan),
        "kuralla_bulunan": sorted(kuralla),
        "yalniz_kesifle_bulunan": sorted(kesif - kuralla),
        "bulunamayan": sorted(set(kodlar) - bulunan),
        "recall": oran(len(bulunan), len(kodlar)),
        "recall_yalniz_kural": oran(len(kuralla), len(kodlar)),
        "sinif": sinif,
        "bulgu": {"acikli": len(acikli_b), "duzeltilmis": len(yanlis_duzeltilmis)},
        "dogru_bulgu": dogru,
        "yanlis_alarm": {"acikli_aciklanamayan": yanlis_acikli, "duzeltilmis": yanlis_duzeltilmis},
        "precision": oran(dogru, dogru + yanlis),
        "yanlis_alarm_orani": oran(len(yanlis_duzeltilmis), negatif),
        "duzeltilmis_yasak_hucre": negatif,
    }
    if kapsanabilir is not None:
        sonuc["kapsanabilir"] = sorted(kapsanabilir)
        sonuc["recall_kapsanabilir"] = oran(len(kuralla & kapsanabilir), len(kapsanabilir))
    return sonuc


# ---------------------------------------------------------------- çalıştırma


def _demo_ortami() -> dict[str, str]:
    kullanicilar = ("musteri1", "musteri2", "satici1", "satici2", "admin1", "admin2")
    parolalar = {f"{a.upper()}_PAROLA": f"{a}-deney1" for a in kullanicilar}
    os.environ.update(parolalar)
    os.environ.update(
        {
            "RADDE_DB_URL": "sqlite://",
            "RADDE_DEMO": "1",
            "RADDE_JWT_ANAHTARI": "deney1-yerel-imza-anahtari-0123456789abcdef",
        }
    )
    os.environ.pop("RADDE_DEMO_ACIKLAR", None)
    sys.path.insert(0, str(KOK / "demo-api"))
    return parolalar


def calistir() -> dict[str, Any]:
    import yaml

    parolalar = _demo_ortami()
    from app.main import app  # noqa: PLC0415  (ortam ayarlandıktan sonra)
    from fastapi.testclient import TestClient

    from radde import __version__
    from radde.istemci import Istemci
    from radde.karsilastir import VARSAYILAN_YONTEM, YONTEMLER, karar_fonksiyonu
    from radde.kesif import kesfet
    from radde.kural import yukle
    from radde.openapi import yukle as openapi_yukle
    from radde.oturum import Oturumlar
    from radde.yapilandirma import yukle as hedef_yukle
    from radde.yurutucu import tara

    kurallar = yukle(KOK / KURAL_DOSYASI)
    aciklar = yaml.safe_load((KOK / "demo-api" / "aciklar.yaml").read_text(encoding="utf-8"))["aciklar"]
    uclar = {k.ad: k.uc for k in kurallar.kurallar}
    sema_uclari = openapi_yukle(KOK / "tests" / "veri" / "demo-api-openapi.json")
    kural_kaliplari = {_kalip(u) for u in uclar.values()}
    kapsanabilir = {a["kod"] for a in aciklar if _kalip(a["uc"]) in kural_kaliplari}

    raporlar, taslaklar, sureler = {}, {}, {}
    with TestClient(app, base_url="http://localhost:8000") as c:
        for mod in ("acikli", "duzeltilmis"):
            os.environ["RADDE_DEMO_MOD"] = mod
            yap = hedef_yukle(KOK / "ornekler" / "hedef-demo.yaml", ortam=parolalar, roller=kurallar.roller)
            o = Oturumlar(Istemci(yap.hedef, istemci=c, uyku=lambda _: None), yap)
            basla = time.monotonic()
            raporlar[mod] = tara(
                kurallar,
                o,
                kural_dosyasi=KURAL_DOSYASI,
                karar=karar_fonksiyonu(VARSAYILAN_YONTEM, kurallar, o),
                karsilastirma_yontemi=YONTEMLER[VARSAYILAN_YONTEM],
            )
            # 5 saniyeye yuvarlanır: yeniden çalıştırmak her seferinde fark üretmesin.
            sureler[mod] = int(5 * round((time.monotonic() - basla) / 5))
            taslaklar[mod] = kesfet(sema_uclari, o, list(kurallar.roller))

    kesif = kesif_aciklari(taslaklar["acikli"], taslaklar["duzeltilmis"], aciklar)
    sonuc = olc(raporlar["acikli"], raporlar["duzeltilmis"], aciklar, uclar, kesif, kapsanabilir)
    sonuc["ortam"] = {
        "motor": f"radde {__version__}",
        "kural_dosyasi": KURAL_DOSYASI,
        "yontem": VARSAYILAN_YONTEM,
        "kombinasyon": len(raporlar["acikli"]["harita"]),
        "istek": {m: r["tarama"]["istek_sayisi"] for m, r in raporlar.items()},
        "sure_sn": sureler,
    }
    sonuc["aciklar"] = [
        {
            "kod": a["kod"],
            "sinif": a["sinif"],
            "uc": a["uc"],
            "kural": a["kod"] in sonuc["kuralla_bulunan"],
            "kesif": a["kod"] in kesif,
        }
        for a in aciklar
    ]
    return sonuc


KAPSANAMAYAN = (
    "kural yazılamıyor, çünkü kural biçimi kaynağın API'den oluşturulmasını ve bir durum alanı "
    "taşımasını istiyor (T18'de biçim genişletmesi gerekir)"
)


def neden(acik: Mapping[str, Any], kapsanabilir: bool) -> str:
    """Bulunamayan açık için açıklama."""
    if kapsanabilir:
        return "Uç kural dosyasında var ama bulunamadı: incelenmeli."
    metot, yol = acik["uc"].split(" ", 1)
    kaynak = "admin" if "/admin/" in yol else "kullanıcı" if "kullanici" in yol else "ürün"
    kesif = (
        "keşif varsayılan olarak yalnızca GET dener; POST/PATCH gövde doğrulamasına takılır, DELETE "
        "`--yikici-izin` ister"
        if metot != "GET"
        else "keşif yol parametresine 1 koyar; bu, deneyen kullanıcının kendi kaydı olduğundan ayırt edici değil"
    )
    baslik = {"admin": "Admin", "kullanıcı": "Kullanıcı", "ürün": "Ürün"}[
        kaynak
    ]  # capitalize() Türkçe İ'yi bilmez
    return f"{baslik} ucu (`{acik['uc']}`): {KAPSANAMAYAN}. Keşif: {kesif}."


def markdown(s: dict[str, Any]) -> str:
    def yuzde(x: float | None) -> str:
        return "-" if x is None else f"%{x * 100:.1f}".replace(".", ",")

    o = s["ortam"]
    satirlar = [
        "# Deney 1: demo API'de recall ve precision",
        "",
        "Üretildi: `python deneyler/deney1.py` · ham sonuç: [deney1.json](deney1.json).",
        "",
        f"**Ortam:** {o['motor']} · kurallar `{o['kural_dosyasi']}` ({o['kombinasyon']} kombinasyon) · "
        f"yöntem `{o['yontem']}` · demo API uygulamanın içinden, bellekte SQLite · "
        f"istek: açıklı {o['istek']['acikli']}, düzeltilmiş {o['istek']['duzeltilmis']} · "
        f"süre (5 sn'ye yuvarlı): açıklı ~{o['sure_sn']['acikli']} sn, düzeltilmiş ~{o['sure_sn']['duzeltilmis']} sn",
        "",
        "## Sonuç",
        "",
        "| Ölçü | Değer |",
        "|---|---|",
        f"| Recall (kural + keşif) | **{len(s['bulunan'])} / {s['acik_sayisi']} = {yuzde(s['recall'])}** |",
        f"| Recall (yalnız kural) | {len(s['kuralla_bulunan'])} / {s['acik_sayisi']} = {yuzde(s['recall_yalniz_kural'])} |",
        f"| Recall (kural biçiminin kapsayabildiği {len(s.get('kapsanabilir', []))} açık) | "
        f"{yuzde(s.get('recall_kapsanabilir'))} |",
        f"| Precision | **{yuzde(s['precision'])}** ({s['dogru_bulgu']} doğru bulgu, "
        f"{len(s['yanlis_alarm']['acikli_aciklanamayan']) + len(s['yanlis_alarm']['duzeltilmis'])} yanlış alarm) |",
        f"| Yanlış alarm oranı (düzeltilmiş sürüm) | {yuzde(s['yanlis_alarm_orani'])} "
        f"({s['bulgu']['duzeltilmis']} / {s['duzeltilmis_yasak_hucre']} yasak hücre) |",
        f"| Hedef recall (gereksinim belgesi taslağı) | %{HEDEF_RECALL * 100:.0f} |",
        "",
        "## Sınıf bazında",
        "",
        "| Sınıf | Bulunan / Toplam | Recall |",
        "|---|---|---|",
    ]
    for sinif, v in s["sinif"].items():
        satirlar.append(f"| {sinif} | {v['bulunan']} / {v['toplam']} | {yuzde(v['recall'])} |")
    satirlar += [
        "",
        "## Açık bazında",
        "",
        "| Kod | Sınıf | Uç | Kuralla | Keşifle |",
        "|---|---|---|---|---|",
    ]
    for a in s["aciklar"]:
        satirlar.append(
            f"| {a['kod']} | {a['sinif']} | `{a['uc']}` | {'✅' if a['kural'] else '—'} | {'✅' if a['kesif'] else '—'} |"
        )
    satirlar += ["", "## Bulunamayan açıklar", ""]
    kapsanabilir = set(s.get("kapsanabilir", []))
    if not s["bulunamayan"]:
        satirlar.append("Yok.")
    acik_bilgisi = {a["kod"]: a for a in s["aciklar"]}
    for kod in s["bulunamayan"]:
        satirlar.append(f"- **{kod}**: {neden(acik_bilgisi[kod], kod in kapsanabilir)}")
    hedefe_gore = "üstünde" if (s["recall"] or 0) >= HEDEF_RECALL else "altında"
    satirlar += [
        "",
        "## Değerlendirme",
        "",
        f"- Kural biçiminin yazılabildiği uçlarda tespit tam ({yuzde(s.get('recall_kapsanabilir'))}); "
        f"düzeltilmiş sürümde yanlış alarm oranı {yuzde(s['yanlis_alarm_orani'])}. DURUM açıklarının "
        f"tamamı bulundu ({s['sinif']['DURUM']['bulunan']} / {s['sinif']['DURUM']['toplam']}).",
        f"- Toplam recall ({yuzde(s['recall'])}) %{HEDEF_RECALL * 100:.0f} hedefinin {hedefe_gore}. Eksik kısım "
        "tespit yönteminden değil kural biçiminin kapsamından geliyor: API'den oluşturulamayan ya da durumu "
        "olmayan kaynaklar (kullanıcı, ürün) için biçimin genişletilmesi gerekir.",
        "",
        "## Geçerlilik sınırları",
        "",
        "- **Kurallar açıkları bilen ekip tarafından yazıldı** ve demo API de aynı ekibin. %100 precision ve "
        "kapsanan açıklarda %100 recall bu yüzden üst sınır olarak okunmalı; kuralların bağımsız yazıldığı "
        "gerçek uygulamalardaki ölçüm Deney 4'ün (crAPI, VAmPI) konusu.",
        "- Demo API dürüst yanıt kodları döndürüyor; yanıltıcı yanıtlarda yöntemlerin farkı Deney 2'nin konusu.",
        "- Hedef sayılar gereksinim belgesinde danışmanla kesinleşecek (docs/gereksinim-analizi/README.md); "
        "belge repoya eklenince bu tablo güncellenir.",
    ]
    return "\n".join(satirlar) + "\n"


def main() -> None:
    sonuc = calistir()
    klasor = KOK / "docs" / "deneyler"
    klasor.mkdir(parents=True, exist_ok=True)
    # newline="\n": Windows'ta da LF yazılsın, betiği yeniden çalıştırmak gereksiz fark üretmesin.
    (klasor / "deney1.json").write_text(
        json.dumps(sonuc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n"
    )
    (klasor / "deney1.md").write_text(markdown(sonuc), encoding="utf-8", newline="\n")
    print(
        f"recall {sonuc['recall']} (yalnız kural {sonuc['recall_yalniz_kural']}), precision {sonuc['precision']}, "
        f"yanlış alarm oranı {sonuc['yanlis_alarm_orani']} -> docs/deneyler/deney1.md"
    )


if __name__ == "__main__":
    main()
