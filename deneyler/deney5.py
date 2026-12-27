"""Deney 5 (T43): Hadrian v1.0.0'ın demo API sonuçlarını açık listesine göre değerlendirir, Radde ile karşılaştırır.

Girdi (docs/deneyler/deney5/, .github/workflows/deney5-hadrian.yml çalıştırmasının artefaktı):

- ``hadrian-<mod>.json``: Hadrian'ın JSON raporu (Authorization başlıkları silinmiş)
- ``demo-api-<mod>.log``: tarama boyunca demo API'nin erişim günlüğü (metot, yol, durum kodu; bulgu olmayanlar dahil)

Hadrian kayıt oluşturmaz, yol parametresine ``1`` koyar ve isteği yapanın kim olduğunu günlüğe yazmaz. İsteklerin
kimden geldiği, Hadrian'ın belirli çalışma sırasından çıkarılır (pkg/runner/library.go ve execution.go):
işlemler yola ve metoda göre sıralı, her işlemde şablonlar dosya adı sırasıyla, her şablonda saldırgan-kurban
çiftleri roles.yaml sırasıyla (saldırganın seviyesi kurbanınkinden düşük, seviyesi 0 olan atlanır) gönderilir.
Her işlem bloğundaki istek sayısının beklenenle tutması bu çıkarımı doğrular; tutmazsa betik durur.

Kaydın her istekten önceki durumu, başarılı durum geçişlerinin sırayla uygulanmasıyla bulunur. Hadrian'ın
kendi istekleri de durumu değiştirir (örneğin sipariş 1'i iptal eder).

Bir bulgu, isteğin hücresi (uç, saldırganın rolü, kayıtla sahiplik ilişkisi, kaydın durumu) bir açığınkiyle
aynıysa o açığı bulmuş sayılır. Hadrian'ın bulguya verdiği kategori eşleşmeyi etkilemez, ayrıca raporlanır.

Kullanım: python deneyler/deney5.py   (docs/deneyler/deney5.json ve .md yazar)
"""

from __future__ import annotations

import json
import re
from collections import Counter
from collections.abc import Iterable, Mapping
from pathlib import Path
from typing import Any

KOK = Path(__file__).resolve().parents[1]
VERI = KOK / "docs" / "deneyler" / "deney5"
MODLAR = ("acikli", "duzeltilmis")
SINIFLAR = ("BOLA", "BFLA", "DURUM")
HADRIAN = "Hadrian v1.0.0 (praetorian-inc/hadrian, 9513d9e)"
CALISTIRMA = (
    51664998764  # GitHub Actions çalıştırması: artefakt 30 gün tutulur, kopyası docs/deneyler/deney5/
)

TUM = frozenset({"GET", "POST", "PUT", "PATCH", "DELETE"})
# Hadrian v1.0.0 templates/rest, dosya sırasıyla: (kimlik, metotlar, yol parametresi şart mı, saldırgan kimlikli mi).
# Hepsi yalnızca kimlik isteyen işlemlere uygulanır. 08-api9 yalnızca kimlik istemeyen işlemlere uygulandığı için
# yok; onun istekleri (/debug, /metrics ...) şemadaki işlemlere gitmez ve günlükten ayıklanır.
SABLONLAR = (
    ("01-api1-bola-read", frozenset({"GET"}), True, True),
    ("02-api1-bola-write", frozenset({"PUT", "PATCH"}), True, True),
    ("03-api1-bola-delete", frozenset({"DELETE"}), True, True),
    ("04-api2-broken-auth-no-token", TUM, False, False),
    ("05-api3-excessive-data-exposure", frozenset({"GET"}), False, True),
    ("06-api5-bfla-admin-access", TUM, False, True),
    ("07-api8-security-misconfiguration", TUM, False, True),
)

# ornekler/deney5/roles.yaml sırası ve seviyeleri; anonim (0) saldırgan olmaz.
ROLLER = (
    ("anonim", 0),
    ("musteri2", 10),
    ("satici2", 20),
    ("musteri1", 30),
    ("satici1", 40),
    ("admin1", 100),
)
KULLANICILAR = {
    "musteri1": ("musteri", 1),
    "musteri2": ("musteri", 2),
    "satici1": ("satici", 3),
    "satici2": ("satici", 4),
    "admin1": ("admin", 5),
}
# id'si 1 olan kayıtların sahipleri (deneyler/deney5_hazirla.py ve demo API başlangıç verisi).
# Sipariş ve iadede müşteri ve satıcı ayrı ayrı sahip; kullanıcı kaydının sahibi kendisi; ürünün sahibi satıcısı.
KAYIT_SAHIPLERI: dict[str, dict[str, int]] = {
    "siparisler": {"musteri": 1, "satici": 3},
    "iadeler": {"musteri": 1, "satici": 3},
    "kullanicilar": {"musteri": 1, "satici": 1, "admin": 1},
    "urunler": {"satici": 3},
}
BASLANGIC_DURUMU = {"siparisler": "odendi", "iadeler": "acildi"}  # deney5_hazirla.py denetliyor
# demo-api/app/durum.py'deki SIPARIS ve IADE tablolarının hedef durumları (yalnızca kaydın durumunu değiştirenler).
GECISLER = {
    ("POST", "/siparisler/{id}/odeme"): "odendi",
    ("POST", "/siparisler/{id}/kargo"): "kargolandi",
    ("POST", "/siparisler/{id}/teslim"): "teslim_edildi",
    ("POST", "/siparisler/{id}/iptal"): "iptal_edildi",
    ("POST", "/iadeler/{id}/onay"): "onaylandi",
    ("POST", "/iadeler/{id}/red"): "reddedildi",
}
KATEGORI_SINIF = {"API1": "BOLA", "API5": "BFLA"}
YETKI_KATEGORILERI = ("API1", "API5")

# Hadrian'ın bulamadığı açıkların nedeni; dayandığı gözlem (açığın rolündeki saldırganların o uçtaki istekleri,
# kaydın durumu ve yanıt kodu) raporda veriden hesaplanıp yanına yazılır.
NEDENLER = {
    "B-03": "Hadrian'ın yazma gövdesi (`name`, `description`) uca uymuyor, istekler 422 alıyor. Açık ayrıca yalnızca "
    "`olusturuldu` durumunda var, sipariş 1 `odendi`.",
    "B-07": "Kargo isteklerinden önce Hadrian sipariş 1'i kendisi iptal ediyor (`/iptal` yolu `/kargo`'dan önce "
    "sıralanıyor), istekler `iptal_edildi` durumunda 409 alıyor. Açıklı sürümdeki 409 ile düzeltilmiş sürümdeki "
    "404 arasındaki fark değerlendirilmiyor.",
    "D-01": "Sipariş hiç `kargolandi` durumuna geçmiyor: Hadrian kayıt hazırlamıyor, durum sırası kurmuyor.",
    "D-02": "Sipariş hiç `kargolandi` durumuna geçmiyor.",
    "D-03": "Sipariş hiç `olusturuldu` durumunda değil.",
    "F-02": "Satıcının silme isteği rol denetimini geçiyor ama kullanıcı 1'e bağlı kayıtlar olduğu için 409 alıyor "
    "(düzeltilmiş sürümde 403). Hadrian yalnızca 2xx yanıtı bulgu sayıyor.",
    "F-03": "Hadrian'ın gövdesi ürün şemasına uymuyor, istekler 422 alıyor.",
    "F-04": "Sipariş hiç `kargolandi` durumuna geçmiyor.",
    "F-05": "Hadrian'ın gövdesi rol değiştirme şemasına uymuyor, istekler 422 alıyor.",
}

_SATIR = re.compile(r'"([A-Z]+) (\S+) HTTP/1\.1" (\d{3})')


def ciftler(roller: Iterable[tuple[str, int]] = ROLLER) -> list[tuple[str, str]]:
    """Hadrian'ın bir şablonda denediği (saldırgan, kurban) çiftleri, gönderme sırasıyla."""
    roller = list(roller)
    return [(a, k) for a, sa in roller if sa > 0 for k, sk in roller if a != k and sa < sk]


def kalip(yol: str) -> str:
    """``/siparisler/1/iptal`` -> ``/siparisler/{id}/iptal``."""
    return re.sub(r"/\d+(?=/|$)", "/{id}", yol)


def gunluk_oku(metin: str) -> list[tuple[str, str, int]]:
    """Erişim günlüğünden (metot, yol, durum kodu); istek olmayan satırlar atlanır."""
    return [(m[1], m[2].split("?")[0], int(m[3])) for m in map(_SATIR.search, metin.splitlines()) if m]


def _beklenen(metot: str, uc: str) -> list[tuple[str, str | None, str | None]]:
    yol_parametresi = "{" in uc
    sira = []
    for sablon, metotlar, param_sart, kimlikli in SABLONLAR:
        if metot not in metotlar or (param_sart and not yol_parametresi):
            continue
        sira += [(sablon, a, k) for a, k in ciftler()] if kimlikli else [(sablon, None, None)]
    return sira


def _kaynak(uc: str) -> str | None:
    parca = uc.strip("/").split("/")
    if "{id}" not in parca:
        return None
    return parca[parca.index("{id}") - 1]


def sahiplik(uc: str, saldirgan: str | None) -> str | None:
    """Saldırganın, uçtaki 1 numaralı kayıtla ilişkisi: ``kendisi``, ``baskasi`` ya da (kayıt yoksa) None."""
    kaynak = _kaynak(uc)
    if kaynak is None or saldirgan is None:
        return None
    rol, kimlik = KULLANICILAR[saldirgan]
    return "kendisi" if KAYIT_SAHIPLERI.get(kaynak, {}).get(rol) == kimlik else "baskasi"


def istekleri_coz(gunluk: list[tuple[str, str, int]], kimlikli: set[tuple[str, str]]) -> list[dict[str, Any]]:
    """Kimlik isteyen işlemlere giden istekleri şablon, saldırgan ve kaydın önceki durumuyla eşler."""
    satirlar = [(m, kalip(y), k) for m, y, k in gunluk if (m, kalip(y)) in kimlikli]
    bloklar: list[list[tuple[str, str, int]]] = []
    for s in satirlar:
        if bloklar and bloklar[-1][0][:2] == s[:2]:
            bloklar[-1].append(s)
        else:
            bloklar.append([s])

    durum = dict(BASLANGIC_DURUMU)
    istekler = []
    for blok in bloklar:
        metot, uc = blok[0][:2]
        beklenen = _beklenen(metot, uc)
        if len(blok) != len(beklenen):
            raise SystemExit(
                f"{metot} {uc}: günlükte {len(blok)} istek var, Hadrian'ın sırasına göre {len(beklenen)}"
            )
        kaynak = _kaynak(uc)
        for (_, _, kod), (sablon, saldirgan, kurban) in zip(blok, beklenen, strict=True):
            istekler.append(
                {
                    "metot": metot,
                    "uc": uc,
                    "sablon": sablon,
                    "saldirgan": saldirgan,
                    "kurban": kurban,
                    "kod": kod,
                    "sahip": sahiplik(uc, saldirgan),
                    "durum": durum.get(kaynak) if kaynak else None,
                }
            )
            if 200 <= kod < 300 and (metot, uc) in GECISLER and kaynak in durum:
                durum[kaynak] = GECISLER[(metot, uc)]
    return istekler


def bulgulari_bagla(
    bulgular: list[Mapping[str, Any]], istekler: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    """Her bulguyu, kimliğinden (şablon-metot-yol-saldırgan-kurban) tek bir isteğe bağlar."""
    dizin = {}
    for i in istekler:
        anahtar = f"{i['sablon']}-{i['metot']}-{i['uc'].replace('/', '-')}-{i['saldirgan']}-{i['kurban']}"
        dizin[anahtar] = i
    sonuc = []
    for b in bulgular:
        istek = dizin.get(b["id"])
        kod = ((b.get("evidence") or {}).get("response") or {}).get("status_code")
        if istek is None or istek["kod"] != kod:
            raise SystemExit(f"Bulgu günlükteki bir istekle eşleşmedi: {b['id']} ({kod})")
        sonuc.append({**istek, "kategori": b["category"][:4]})
    return sonuc


def eslesen_aciklar(istek: Mapping[str, Any], aciklar: Iterable[Mapping[str, Any]]) -> set[str]:
    """İsteğin hücresi hangi açıklarınkiyle aynı: uç, rol, sahiplik ve kaydın durumu."""
    if istek["saldirgan"] is None:
        return set()
    rol = KULLANICILAR[istek["saldirgan"]][0]
    kodlar = set()
    for a in aciklar:
        metot, uc = a["uc"].split(" ", 1)
        if (metot, uc) != (istek["metot"], istek["uc"]) or a["rol"] != rol:
            continue
        if a["sahip"] != "*" and a["sahip"] != istek["sahip"]:
            continue
        if a["durum"] != "*" and a["durum"] != istek["durum"]:
            continue
        kodlar.add(a["kod"])
    return kodlar


def _tekil(bulgular: Iterable[Mapping[str, Any]]) -> set[tuple]:
    """Kurban isteği etkilemiyor (Hadrian REST'te kurbanın kimliğini kullanmaz): aynı isteğin tekrarları bir sayılır."""
    return {(b["sablon"], b["metot"], b["uc"], b["saldirgan"]) for b in bulgular}


def _oran(pay: int, payda: int) -> float | None:
    return round(pay / payda, 3) if payda else None


def olc(
    bulgular: Mapping[str, list[dict[str, Any]]],
    istekler: Mapping[str, list[dict[str, Any]]],
    aciklar: list[Mapping[str, Any]],
    radde: Mapping[str, Any],
) -> dict[str, Any]:
    """``bulgular`` ve ``istekler``: mod -> bulgulari_bagla / istekleri_coz çıktısı. ``radde``: deney1.json."""
    siniflar = {a["kod"]: a["sinif"] for a in aciklar}
    acikli = [{**b, "aciklar": sorted(eslesen_aciklar(b, aciklar))} for b in bulgular["acikli"]]
    bulunan = set().union(*(b["aciklar"] for b in acikli)) if acikli else set()

    # Hadrian'ın tetiklediği (2xx aldığı) ama bulgu olarak raporlamadığı açık hücreleri.
    raporlanan = {(b["sablon"], b["metot"], b["uc"], b["saldirgan"], b["kurban"]) for b in bulgular["acikli"]}
    tetiklenen = set()
    for i in istekler["acikli"]:
        if (
            200 <= i["kod"] < 300
            and (i["sablon"], i["metot"], i["uc"], i["saldirgan"], i["kurban"]) not in raporlanan
        ):
            tetiklenen |= eslesen_aciklar(i, aciklar)

    def kesinlik(kategoriler: tuple[str, ...] | None) -> dict[str, Any]:
        sec = [b for b in acikli if kategoriler is None or b["kategori"] in kategoriler]
        duz = [b for b in bulgular["duzeltilmis"] if kategoriler is None or b["kategori"] in kategoriler]
        dogru = [b for b in sec if b["aciklar"]]
        yanlis_acikli = [b for b in sec if not b["aciklar"]]
        return {
            "bulgu": {"acikli": len(sec), "duzeltilmis": len(duz)},
            "dogru": len(dogru),
            "yanlis": {"acikli": len(yanlis_acikli), "duzeltilmis": len(duz)},
            "precision": _oran(len(dogru), len(sec) + len(duz)),
            "tekil": {
                "acikli": len(_tekil(sec)),
                "duzeltilmis": len(_tekil(duz)),
                "dogru": len(_tekil(dogru)),
                "precision": _oran(len(_tekil(dogru)), len(_tekil(sec)) + len(_tekil(duz))),
            },
        }

    # Doğru bulgularda Hadrian'ın kategorisi ile açığın sınıfı.
    kategori_sinif = Counter()
    for b in acikli:
        for kod in b["aciklar"]:
            kategori_sinif[f"{b['kategori']}->{siniflar[kod]}"] += 1

    # Düzeltilmiş moddaki yanlış alarmların nedeni.
    def neden(b: Mapping[str, Any]) -> str:
        if b["sahip"] == "kendisi":
            return "saldırgan kaydın sahibi"
        if b["sahip"] is None:
            return "kayıtsız uç (liste ya da oluşturma), yanıt rolün izinli verisi"
        return "diğer"

    yanlis_neden = Counter(neden(b) for b in bulgular["duzeltilmis"])

    r_bulunan = set(radde["bulunan"])
    r_kural = set(radde["kuralla_bulunan"])
    kodlar = [a["kod"] for a in aciklar]

    def sinif_ozeti(kume: set[str]) -> dict[str, Any]:
        o = {}
        for s in SINIFLAR:
            toplam = sum(1 for k in kodlar if siniflar[k] == s)
            n = sum(1 for k in kume if siniflar[k] == s)
            o[s] = {"toplam": toplam, "bulunan": n, "recall": _oran(n, toplam)}
        return o

    gozlem = {}
    for a in aciklar:
        if a["kod"] in bulunan:
            continue
        metot, uc = a["uc"].split(" ", 1)
        c = Counter(
            f"{i['saldirgan']}: {i['durum'] or '—'} → {i['kod']}"
            for i in istekler["acikli"]
            if (i["metot"], i["uc"]) == (metot, uc)
            and i["saldirgan"]
            and KULLANICILAR[i["saldirgan"]][0] == a["rol"]
        )
        gozlem[a["kod"]] = dict(sorted(c.items()))

    return {
        "acik_sayisi": len(kodlar),
        "bulunamayan_gozlem": gozlem,
        "hadrian": {
            "bulunan": sorted(bulunan),
            "bulunamayan": sorted(set(kodlar) - bulunan),
            "tetiklenip_raporlanmayan": sorted(tetiklenen - bulunan),
            "recall": _oran(len(bulunan), len(kodlar)),
            "sinif": sinif_ozeti(bulunan),
            "kesinlik_tum": kesinlik(None),
            "kesinlik_yetki": kesinlik(YETKI_KATEGORILERI),
            "kategori": {
                m: dict(sorted(Counter(b["kategori"] for b in bulgular[m]).items())) for m in MODLAR
            },
            "kategori_sinif": dict(sorted(kategori_sinif.items())),
            "duzeltilmis_yanlis_neden": dict(sorted(yanlis_neden.items())),
            "istek": {m: len(istekler[m]) for m in MODLAR},
        },
        "radde": {
            "bulunan": sorted(r_bulunan),
            "recall": radde["recall"],
            "kuralla_bulunan": sorted(r_kural),
            "recall_yalniz_kural": radde["recall_yalniz_kural"],
            "precision": radde["precision"],
            "sinif": sinif_ozeti(r_bulunan),
        },
        "karsilastirma": {
            "ikisi": sorted(bulunan & r_bulunan),
            "yalniz_hadrian": sorted(bulunan - r_bulunan),
            "yalniz_radde": sorted(r_bulunan - bulunan),
            "hicbiri": sorted(set(kodlar) - bulunan - r_bulunan),
            "birlesim_recall": _oran(len(bulunan | r_bulunan), len(kodlar)),
            "birlesim_recall_yalniz_kural": _oran(len(bulunan | r_kural), len(kodlar)),
        },
        "acik_bulgulari": {
            k: sorted(
                {f"{b['saldirgan']} {b['kategori']} {b['sablon'][:2]}" for b in acikli if k in b["aciklar"]}
            )
            for k in sorted(bulunan)
        },
    }


# ---------------------------------------------------------------- çalıştırma


def calistir() -> dict[str, Any]:
    import yaml

    aciklar = yaml.safe_load((KOK / "demo-api" / "aciklar.yaml").read_text(encoding="utf-8"))["aciklar"]
    sema = json.loads((KOK / "tests" / "veri" / "demo-api-openapi.json").read_text(encoding="utf-8"))
    kimlikli = {
        (m.upper(), y) for y, ops in sema["paths"].items() for m, op in ops.items() if op.get("security")
    }
    radde = json.loads((KOK / "docs" / "deneyler" / "deney1.json").read_text(encoding="utf-8"))

    bulgular, istekler, toplam_istek = {}, {}, {}
    for mod in MODLAR:
        gunluk = gunluk_oku((VERI / f"demo-api-{mod}.log").read_text(encoding="utf-8"))
        toplam_istek[mod] = len(gunluk)
        istekler[mod] = istekleri_coz(gunluk, kimlikli)
        rapor = json.loads((VERI / f"hadrian-{mod}.json").read_text(encoding="utf-8"))
        bulgular[mod] = bulgulari_bagla(rapor["findings"], istekler[mod])

    sonuc = olc(bulgular, istekler, aciklar, radde)
    sonuc["ortam"] = {
        "arac": HADRIAN,
        "calistirma": CALISTIRMA,
        "toplam_istek": toplam_istek,
        "radde_istek": radde["ortam"]["istek"],
        "radde_kombinasyon": radde["ortam"]["kombinasyon"],
    }
    return sonuc


def _yuzde(x: float | None) -> str:
    return "—" if x is None else f"%{x * 100:.0f}"


def _radde_dayanagi(r: Mapping[str, Any], h: Mapping[str, Any], k: Mapping[str, Any]) -> str:
    """Radde sayısının dayanağı: Deney 1'deki kural + keşif toplamı mı, yalnız kural mı (Hadrian kural dosyası kullanmıyor)."""
    metin = (
        "Radde sütunundaki bulunan açık ve sınıf satırları Deney 1'deki kural + keşif toplamı; Hadrian kural dosyası "
        "olmadan çalıştığı için yalnız kural dosyasıyla bulunanlar da ayrıca verildi. Karşılaştırmalar kural + keşif "
        "toplamıyla yapıldı."
    )
    kesif = [a for a in r["bulunan"] if a not in set(r["kuralla_bulunan"])]
    if not kesif:
        return metin
    if set(kesif) <= set(h["bulunan"]):
        son = f"Hadrian bunları da buluyor, bu yüzden yalnız kuralla birleşim de {_yuzde(k['birlesim_recall_yalniz_kural'])}."
    else:
        son = f"yalnız kuralla birleşim {_yuzde(k['birlesim_recall_yalniz_kural'])}."
    return f"{metin} Keşfin eklediği açıklar: {', '.join(kesif)}; {son}"


def markdown(s: dict[str, Any], aciklar: list[Mapping[str, Any]]) -> str:
    h, r, k = s["hadrian"], s["radde"], s["karsilastirma"]
    o = s["ortam"]
    aciklama = {
        a["kod"]: f"{a['sinif']} · `{a['uc']}` · {a['rol']}, {a['sahip']}, {a['durum']}" for a in aciklar
    }
    sat = [
        "# Deney 5: Radde ile Hadrian, demo API",
        "",
        f"Üretildi: `python deneyler/deney5.py`. Hadrian çalıştırması: GitHub Actions "
        f"[{o['calistirma']}](https://github.com/aysenurkendirci/radde/actions/runs/{o['calistirma']}) "
        "(`.github/workflows/deney5-hadrian.yml`); ham çıktılar `docs/deneyler/deney5/`. Radde sonuçları Deney 1'den "
        "(`docs/deneyler/deney1.json`).",
        "",
        "## Özet",
        "",
        "| | Radde | Hadrian |",
        "|---|---:|---:|",
        f"| Bulunan açık (20) | {len(r['bulunan'])} ({_yuzde(r['recall'])}) | "
        f"{len(h['bulunan'])} ({_yuzde(h['recall'])}) |",
        f"| Bulunan açık, yalnız kural dosyasıyla | {len(r['kuralla_bulunan'])} "
        f"({_yuzde(r['recall_yalniz_kural'])}) | — |",
    ]
    for c in SINIFLAR:
        sat.append(
            f"| {c} | {r['sinif'][c]['bulunan']}/{r['sinif'][c]['toplam']} | "
            f"{h['sinif'][c]['bulunan']}/{h['sinif'][c]['toplam']} |"
        )
    kt, ky = h["kesinlik_tum"], h["kesinlik_yetki"]
    sat += [
        f"| Precision | {_yuzde(r['precision'])} | {_yuzde(kt['precision'])} (yalnız API1+API5: "
        f"{_yuzde(ky['precision'])}) |",
        f"| Düzeltilmiş sürümde bulgu (yanlış alarm) | 0 | {kt['bulgu']['duzeltilmis']} |",
        f"| İstek (açıklı / düzeltilmiş) | {o['radde_istek']['acikli']} / {o['radde_istek']['duzeltilmis']} | "
        f"{o['toplam_istek']['acikli']} / {o['toplam_istek']['duzeltilmis']} |",
        "",
        _radde_dayanagi(r, h, k),
        "",
        f"İkisinin birlikte bulduğu: {len(k['ikisi'])} · yalnız Hadrian: {len(k['yalniz_hadrian'])} · "
        f"yalnız Radde: {len(k['yalniz_radde'])} · hiçbiri: {len(k['hicbiri'])} · birleşim: "
        f"{_yuzde(k['birlesim_recall'])}.",
        "",
        "## Açık bazında",
        "",
        "| Açık | Hücre | Radde | Hadrian | Hadrian'ın bulgusu (saldırgan, kategori, şablon) |",
        "|---|---|:-:|:-:|---|",
    ]
    for a in aciklar:
        kod = a["kod"]
        hb = "; ".join(s["acik_bulgulari"].get(kod, [])) or (
            "tetikledi, raporlamadı" if kod in h["tetiklenip_raporlanmayan"] else ""
        )
        sat.append(
            f"| {kod} | {aciklama[kod]} | {'✓' if kod in r['bulunan'] else '–'} | "
            f"{'✓' if kod in h['bulunan'] else '–'} | {hb} |"
        )
    sat += [
        "",
        "## Hadrian neden bulamadı",
        "",
        "Gözlem: açığın rolündeki saldırganların açıklı sürümde o uca attığı istekler (kaydın istekten önceki durumu → "
        "yanıt kodu, sayı).",
        "",
        "| Açık | Neden | Gözlem |",
        "|---|---|---|",
    ]
    for kod in h["bulunamayan"]:
        g = ", ".join(f"{x} ×{n}" for x, n in s["bulunamayan_gozlem"].get(kod, {}).items()) or "istek yok"
        sat.append(f"| {kod} | {NEDENLER.get(kod, '')} | {g} |")
    sat += [
        "",
        "## Hadrian bulguları",
        "",
        "| Kategori | Açıklı | Düzeltilmiş |",
        "|---|---:|---:|",
    ]
    for kat in sorted(set(h["kategori"]["acikli"]) | set(h["kategori"]["duzeltilmis"])):
        sat.append(
            f"| {kat} | {h['kategori']['acikli'].get(kat, 0)} | {h['kategori']['duzeltilmis'].get(kat, 0)} |"
        )
    sat += [
        f"| **Toplam** | **{kt['bulgu']['acikli']}** | **{kt['bulgu']['duzeltilmis']}** |",
        f"| Tekil istek (kurban hariç) | {kt['tekil']['acikli']} | {kt['tekil']['duzeltilmis']} |",
        "",
        f"- Açıklı sürümdeki {kt['bulgu']['acikli']} bulgunun {kt['dogru']}'i bir açığın hücresine düşüyor, "
        f"{kt['yanlis']['acikli']}'i hiçbir açığa düşmüyor. Düzeltilmiş sürümdeki {kt['bulgu']['duzeltilmis']} "
        "bulgunun hepsi yanlış alarm.",
        f"- Tekil isteklerle (aynı isteğin farklı kurbanlar için tekrarı bir sayılınca) precision "
        f"{_yuzde(kt['tekil']['precision'])}; yalnız yetki kategorilerinde (API1, API5) "
        f"{_yuzde(ky['tekil']['precision'])}.",
        "- Doğru bulgularda Hadrian'ın kategorisi ve açığın sınıfı: "
        + ", ".join(f"{x}: {n}" for x, n in h["kategori_sinif"].items())
        + ".",
        "- Düzeltilmiş sürümdeki yanlış alarmların nedeni: "
        + ", ".join(f"{x}: {n}" for x, n in h["duzeltilmis_yanlis_neden"].items())
        + ".",
    ]
    sat += [
        "",
        *TARTISMA.format(
            ikisi=", ".join(k["ikisi"]),
            yalniz_h=", ".join(k["yalniz_hadrian"]) or "yok",
            yalniz_r=", ".join(k["yalniz_radde"]) or "yok",
            hicbiri=", ".join(k["hicbiri"]) or "yok",
            birlesim=_yuzde(k["birlesim_recall"]),
            h_istek=o["toplam_istek"]["acikli"],
            r_istek=o["radde_istek"]["acikli"],
            kat=f"{o['radde_istek']['acikli'] / o['toplam_istek']['acikli']:.1f}".replace(".", ","),
            sahip=h["duzeltilmis_yanlis_neden"].get("saldırgan kaydın sahibi", 0),
            liste=h["duzeltilmis_yanlis_neden"].get(
                "kayıtsız uç (liste ya da oluşturma), yanıt rolün izinli verisi", 0
            ),
            yanlis=kt["bulgu"]["duzeltilmis"],
            bulgu=kt["bulgu"]["acikli"] + kt["bulgu"]["duzeltilmis"],
            cozulen=h["istek"]["acikli"],
        ).splitlines(),
    ]
    return "\n".join(sat) + "\n"


TARTISMA = """## Yöntem

- **Kurulum.** Hadrian v1.0.0, sürüm arşivi sha256 ile ve şablonları etiketin commit'iyle doğrulanarak, demo API'nin iki
  sürümüne karşı CI'da çalıştırıldı (8 REST şablonu, saniyede 20 istek, LLM ayıklaması yok). Demo API'nin başlangıç
  verisinde sipariş ve iade olmadığı için tarama öncesinde API üzerinden hazırlandı: sipariş 1 `odendi`, iade 1 `acildi`
  (`deneyler/deney5_hazirla.py`). Roller `ornekler/deney5/roles.yaml`: Hadrian rol çiftlerini yalnızca seviyeyle kuruyor,
  id'si 1 olan kayıtların sahipleri (musteri1, satici1) aynı roldeki diğer kullanıcının üstünde.
- **İsteklerin kimden geldiği.** Hadrian kimin istek attığını günlüğe yazmıyor. Çalışma sırası belirli olduğundan
  (işlemler yola ve metoda göre, şablonlar dosya adına göre, çiftler roles.yaml sırasıyla) demo API'nin erişim günlüğündeki
  her istek bir şablona ve saldırgana bağlandı ({cozulen} istek). Her işlem bloğunun uzunluğu beklenenle tuttu ve
  {bulgu} bulgunun her biri kimliğinden (şablon, işlem, saldırgan, kurban) tam olarak bir isteğe, aynı yanıt koduyla bağlandı.
- **Kaydın durumu.** Her isteğin gördüğü durum, o ana kadarki başarılı geçişler sırayla uygulanarak bulundu; Hadrian'ın
  kendi istekleri de durumu değiştiriyor.
- **Eşleştirme.** Bir bulgu, isteğinin hücresi (uç, saldırganın rolü, kayıtla sahiplik ilişkisi, kaydın durumu) bir açığın
  hücresiyle aynıysa o açığı bulmuş sayıldı. Hadrian'ın bulguya verdiği kategori eşleşmeyi etkilemedi. Düzeltilmiş
  sürümdeki her bulgu yanlış alarm sayıldı.

## Tartışma

- **İki aracın bulduğu açıklar.** İkisinin birlikte bulduğu: {ikisi}. Yalnız Hadrian: {yalniz_h}.
  Yalnız Radde: {yalniz_r}. Hiçbiri: {hicbiri}. Birlikte kullanıldıklarında recall {birlesim}.
  #59'dan önce durumsuz ve başlangıçta var olan kayıtlardaki (kullanıcı, ürün) BOLA açıkları (B-05, B-06, B-08) yalnız
  Hadrian'daydı: kural biçimi bu kaynakları yazamıyordu. Biçim genişleyince Radde de buluyor. Radde'nin tek başına
  bulduklarının çoğu kaydın belirli bir durumda olmasını gerektiren açıklar.
- **Hadrian'ın DURUM bulguları rastlantısal.** D-04 ve D-05, Hadrian'ın kendi isteklerinin iade 1'i sırayla `acildi` ve
  `onaylandi` durumlarından geçirmesiyle; D-06, Hadrian'ın sipariş 1'i önce iptal edip (`/iptal`, `/odeme`'den önce
  sıralanıyor) sonra ödemesiyle bulundu. Üçü de "BFLA - yönetici ucuna erişim" (API5) olarak raporlandı; durum
  ihlali olduğu söylenmiyor. Aynı sıralama B-07'yi de kaçırtıyor: kargo istekleri iptal edilmiş siparişe gidiyor.
- **Precision düşük, nedeni yöntemsel.** Hadrian REST'te kurbanın kimliğini kullanmıyor; her istek 1 numaralı kayda gidiyor.
  Düzeltilmiş sürümdeki {yanlis} yanlış alarmın {sahip}'i saldırganın zaten sahibi olduğu kaydı okuması ya da
  değiştirmesi, {liste}'si liste ucunun rolün kendi verisini döndürmesi. Hangi seviye sırası seçilirse seçilsin kaydın sahibi
  yöneticiden düşük kaldığı sürece bu yanlış alarmlar kalıyor. Bulguların bir kısmı aynı isteğin farklı kurbanlar için
  tekrarı (tekil sayılar tabloda).
- **Maliyet.** Hadrian açıklı sürümde {h_istek} istek attı, Radde {r_istek} (yaklaşık {kat} kat). Radde'nin fazlası,
  her hücre için kaydı istenen durumda yeniden hazırlamaktan geliyor; DURUM açıklarını bulmasını sağlayan da bu.

## Geçerlilik sınırları

- **Kurulum seçimleri sonucu etkiliyor.** Seviye sırası, hazırlanan kayıtlar ve durumları (sipariş 1 `odendi`, iade 1
  `acildi`) hangi çiftlerin ve durumların denendiğini belirliyor. Başka bir hazırlıkla Hadrian başka DURUM açıklarına
  rastlayabilir ya da bulduklarını kaçırabilir. Sonuç bu kurulum için belirli: iki çalıştırmada bulgu sayıları aynıydı.
- **LLM ayıklaması kullanılmadı.** `--llm-host` (ya da LLM ortam değişkenleri) verilirse Hadrian her bulguyu bir LLM'e
  gösterip `is_vulnerability` ve güven puanı atıyor (pkg/runner/rest.go); şablonlardaki `requires_llm_triage` alanı
  v1.0.0'da okunmuyor. Buradaki yanlış alarm sayıları bu adımsız; adımın onları ne kadar azalttığı ölçülmedi.
- **Açık listesi ve demo API bizim.** Radde'nin kuralları bu açıkları bilen ekip tarafından yazıldı (Deney 1). Hadrian'ın
  şablonları ise bu API'den bağımsız; bu açıdan karşılaştırma Hadrian'ın lehine değil, Radde'nin lehine yanlı.
- **Sınıf dışı bulgular.** API3 (aşırı veri) açık listemizde yok; bu bulgular hücresi bir açığa düşmüyorsa yanlış alarm
  sayıldı. Yalnız yetki kategorileriyle (API1, API5) precision ayrıca verildi.
- Radde sayıları Deney 1'den (yerel, TestClient); istek sayıları karşılaştırılabilir, süreler karşılaştırılamaz.
"""


def main() -> None:
    import yaml

    aciklar = yaml.safe_load((KOK / "demo-api" / "aciklar.yaml").read_text(encoding="utf-8"))["aciklar"]
    s = calistir()
    (KOK / "docs" / "deneyler" / "deney5.json").write_text(
        json.dumps(s, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n"
    )
    (KOK / "docs" / "deneyler" / "deney5.md").write_text(markdown(s, aciklar), encoding="utf-8", newline="\n")
    h = s["hadrian"]
    print(f"Hadrian: {len(h['bulunan'])}/{s['acik_sayisi']} açık, precision {h['kesinlik_tum']['precision']}")


if __name__ == "__main__":
    main()
