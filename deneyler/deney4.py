"""Deney 4 (T42): bilerek zafiyetli dış uygulamalarda, motor ayarlanmadan.

Motor koduna dokunulmaz; yalnızca ``ornekler/deney4/`` altındaki hedef ve kural dosyaları yazılır.
Uygulama yerelde, Docker ile ve yalnızca 127.0.0.1'e bağlı çalıştırılır (SECURITY.md). Her uygulama iki
modda taranır: açıklı ve (destekliyorsa) düzeltilmiş. Bulgular uygulamanın belgelenmiş yetki açıklarıyla
kural adı üzerinden eşleştirilir.

Kullanım (repo kökünden; VAmPI için Docker, crAPI için yerel servis çalışıyor):

    python deneyler/deney4.py          # VAmPI: docs/deneyler/deney4.json ve deney4.md
    python deneyler/deney4.py --crapi  # crAPI: docs/deneyler/deney4-crapi.*

crAPI yerelde ayrıca çalışıyorsa, ``--crapi`` yalnızca iki GET tabanlı BOLA kuralını tarar;
video silme kuralını çalıştırmaz. Rapor ``docs/deneyler/deney4-crapi.*`` dosyalarına yazılır.

VAmPI kullanıcıları için parola notları docs/deneyler/deney4.md'de; crAPI ön koşulları
docs/deneyler/crapi-hazirlik.md'de. Ölçüm fonksiyonu (``olc``) saf; tests/test_deney4.py sınar.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from collections import Counter
from collections.abc import Mapping
from dataclasses import replace
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

KOK = Path(__file__).resolve().parents[1]

# Etiket değil özet: imaj sabitlenir, deney yeniden üretilebilsin.
VAMPI_IMAJ = "erev0s/vampi@sha256:d3d562f8fc1660767228018cc9f48a26782321a3f142f319b13592061284bd71"
VAMPI_ADRES = "http://127.0.0.1:5002"
VAMPI_KONTEYNER = "radde-deney4-vampi"
VAMPI_PAROLALARI = ("VAMPI_NAME1_PAROLA", "VAMPI_NAME2_PAROLA", "VAMPI_ADMIN_PAROLA")
EN_FAZLA_DENEME = 3  # VAmPI'nin /createdb'si arada bir 500 veriyor (örnek kitap başlığı çakışması)
CRAPI_ADRES = "http://127.0.0.1:8888"
CRAPI_PAROLALARI = ("CRAPI_KULLANICI1_PAROLA", "CRAPI_KULLANICI2_PAROLA", "CRAPI_ADMIN_PAROLA")
CRAPI_OKUMA_KURALLARI = ("arac.konum", "rapor.goruntule")
CRAPI_KURAL_YAZIM_SURESI = {
    "tahmin": "1 saat 20 dakika",
    "dayanak": "`feature/57-crapi` dalının açılması ile ilk crAPI ölçüm commit'i arasındaki Git zaman damgaları",
    "sinir": "Aktif kural yazım süresi ayrıca ölçülmedi; aralık keşif ve ilk ölçüm hazırlığını da içerir",
}
CRAPI_DUZELTILMIS_TEKRAR = {"istek": 38, "bulgu": 0, "crapi_commit": "285ccc3"}
CRAPI_YETKI_DISI = [
    "C-07: admin video silme (yıkıcı; bu çalıştırmada kapsam dışı)",
    "C-14: kimlik doğrulamasız uç (mevcut kural biçimi oturum açmış rollerle sınırlı)",
]
CRAPI_ACIKLARI: list[dict[str, Any]] = [
    {
        "kod": "C-01",
        "ad": "Başka kullanıcının araç konumunu görüntüleme",
        "sinif": "BOLA",
        "kural": "arac.konum",
        "duzeltilmis": False,
    },
    {
        "kod": "C-02",
        "ad": "Başka kullanıcının mekanik raporunu görüntüleme",
        "sinif": "BOLA",
        "kural": "rapor.goruntule",
        "duzeltilmis": False,
    },
]

# VAmPI README'sindeki yetkiyle ilgili açıklar. "kural": eşleşen kural adı (yoksa kural yazılamadı).
# "duzeltilmis": vulnerable=0 modunda da var mı (VAmPI bu açığı bayrağa bağlamamış).
VAMPI_ACIKLARI: list[dict[str, Any]] = [
    {
        "kod": "V-01",
        "ad": "Broken Object Level Authorization (kitabın gizli içeriği)",
        "sinif": "BOLA",
        "kural": "kitap.goruntule",
        "duzeltilmis": False,
    },
    {
        "kod": "V-02",
        "ad": "Unauthorized Password Change (başkasının parolası)",
        "sinif": "BOLA",
        "kural": "hesap.parola_degistir",
        "duzeltilmis": False,
    },
    {
        "kod": "V-03",
        "ad": "Excessive Data Exposure (hata ayıklama ucu parolaları döker)",
        "sinif": "BFLA",
        "kural": "hesap.hata_ayiklama_listesi",
        "duzeltilmis": True,
    },
    {
        "kod": "V-04",
        "ad": "Mass Assignment (kayıtta admin: true)",
        "sinif": "BFLA",
        "kural": None,
        "duzeltilmis": False,
        "neden": "Yetki, istek gövdesindeki bir alanla yükseltiliyor. Kural biçimi erişimi rol, sahiplik ve "
        "durumla ifade eder; gövdedeki ayrıcalıklı alanı ve sonucunu (yeni hesabın admin olması) değil.",
    },
]
# README'deki yetkiyle ilgisi olmayan açıklar: deneyin kapsamı dışında, sayılmaz.
VAMPI_YETKI_DISI = [
    "SQL injection",
    "User and password enumeration",
    "RegexDOS",
    "Lack of resources & rate limiting",
    "JWT authentication bypass via weak signing key",
]
# Belgelenmiş açığı olmayan, yalnızca yanlış alarmı ölçen kurallar.
VAMPI_KONTROL_KURALLARI = ["hesap.sil"]


# ---------------------------------------------------------------- ölçüm (saf)


def _ihlaller(rapor: Mapping[str, Any], kural: str) -> list[dict]:
    return [h for h in rapor["harita"] if h["kural"] == kural and h["sonuc"] == "ihlal"]


def _tekil(hucreler: list[Mapping[str, Any]]) -> int:
    """Sahiplikten bağımsız (rol, durum) sayısı. Kaynaklarda ``sahipler`` yokken ``kendisi`` ve ``baskasi``
    aynı kullanıcıyla denenir (T20), her sonuç iki hücrede görünür."""
    return len({(h.get("rol"), h.get("durum")) for h in hucreler})


def _raporlanan_sinif(rapor: Mapping[str, Any], kural: str) -> list[str]:
    return sorted({b["sinif"] for b in rapor["bulgular"] if b["kural"] == kural})


def olc(
    acikli: Mapping[str, Any],
    duzeltilmis: Mapping[str, Any] | None,
    aciklar: list[Mapping[str, Any]],
    kontrol_kurallari: list[str],
) -> dict[str, Any]:
    """İki moddan ölçümler.

    - Açıklı modda: kuralı yazılabilen açıkların kaçında o kuralda en az bir ihlal var (recall).
    - **Ayırt edilemeyen:** açık düzeltilmiş modda yokken (``duzeltilmis: False``) kuralı orada da ihlal
      veriyorsa, açıklı moddaki ihlal açığın kanıtı sayılamaz; açık ``bulunan``'a girmez.
    - Düzeltilmiş modda: açık yoksa ya da kontrol kuralıysa her ihlal hücresi yanlış alarmdır. Açık düzeltilmiş
      modda da varsa (``duzeltilmis: True``) ihlal doğru bulgudur.
    """
    satirlar = []
    for a in aciklar:
        s: dict[str, Any] = {k: a[k] for k in ("kod", "ad", "sinif", "kural", "duzeltilmis")}
        if a["kural"] is None:
            s.update(kapsam="kural yazılamadı", neden=a.get("neden", ""))
        else:
            ihlal = _ihlaller(acikli, a["kural"])
            s.update(
                kapsam="kural var",
                acikli_ihlal=len(ihlal),
                acikli_ihlal_tekil=_tekil(ihlal),
                raporlanan_sinif=_raporlanan_sinif(acikli, a["kural"]),
            )
            if duzeltilmis is not None:
                duz = _ihlaller(duzeltilmis, a["kural"])
                s.update(duzeltilmis_ihlal=len(duz), duzeltilmis_ihlal_tekil=_tekil(duz))
                if not a["duzeltilmis"] and duz:
                    s["kapsam"] = "ayırt edilemedi"
        satirlar.append(s)

    kapsanan = [s for s in satirlar if s["kural"]]
    ayirt_edilemeyen = [s["kod"] for s in kapsanan if s["kapsam"] == "ayırt edilemedi"]
    bulunan = [s["kod"] for s in kapsanan if s["acikli_ihlal"] > 0 and s["kod"] not in ayirt_edilemeyen]
    sonuc: dict[str, Any] = {
        "aciklar": satirlar,
        "belgelenen": len(aciklar),
        "kural_yazilabilen": len(kapsanan),
        "bulunan": bulunan,
        "ayirt_edilemeyen": ayirt_edilemeyen,
        # Raporlanan sınıf belgelenen sınıftan farklıysa: açık bulundu ama yanlış sınıflandı.
        "yanlis_sinif": [
            s["kod"] for s in kapsanan if s["kod"] in bulunan and s["sinif"] not in s["raporlanan_sinif"]
        ],
        "recall_kapsanan": round(len(bulunan) / len(kapsanan), 3) if kapsanan else None,
        "recall_hepsi": round(len(bulunan) / len(aciklar), 3) if aciklar else None,
    }
    if duzeltilmis is not None:
        temiz_olmali = {s["kural"] for s in kapsanan if not s["duzeltilmis"]} | set(kontrol_kurallari)
        yasak = [h for h in duzeltilmis["harita"] if h["kural"] in temiz_olmali and h["beklenen"] == "yasak"]
        denenen = [h for h in yasak if h["sonuc"] != "denenemedi"]
        yanlis = [h for h in denenen if h["sonuc"] == "ihlal"]
        sonuc["yanlis_alarm"] = {
            "hucre": len(yanlis),
            "hucre_tekil": _tekil(yanlis),
            "denenen_yasak_hucre": len(denenen),
            "denenen_yasak_hucre_tekil": _tekil(denenen),
            "oran": round(len(yanlis) / len(denenen), 3) if denenen else None,
            "kurallar": sorted({h["kural"] for h in yanlis}),
        }
    sonuc["denenemedi"] = {
        "acikli": sum(1 for h in acikli["harita"] if h["sonuc"] == "denenemedi"),
        **(
            {"duzeltilmis": sum(1 for h in duzeltilmis["harita"] if h["sonuc"] == "denenemedi")}
            if duzeltilmis is not None
            else {}
        ),
    }
    return sonuc


# ---------------------------------------------------------------- çalıştırma


def _docker(*args: str, kontrol: bool = True) -> subprocess.CompletedProcess:
    return subprocess.run(["docker", *args], check=kontrol, capture_output=True, text=True)


def _bekle(adres: str, yol: str, sure: float = 60) -> None:
    import httpx

    son = time.monotonic() + sure
    while time.monotonic() < son:
        try:
            if httpx.get(adres + yol, timeout=5).status_code == 200:
                return
        except httpx.TransportError:
            pass
        time.sleep(1)
    raise RuntimeError(f"{adres}{yol} {sure:.0f} sn içinde 200 dönmedi")


def _vampi_baslat(vulnerable: int) -> None:
    _docker("rm", "-f", VAMPI_KONTEYNER, kontrol=False)
    _docker(
        "run", "-d", "--rm", "--name", VAMPI_KONTEYNER,
        "-p", "127.0.0.1:5002:5000",  # yalnızca bu makineden erişilir
        "-e", f"vulnerable={vulnerable}", VAMPI_IMAJ,
    )  # fmt: skip
    _bekle(VAMPI_ADRES, "/")
    # Konteyner boş veritabanıyla açılır ve motor ilk sıfırlamadan önce giriş yapar: önce örnek veriyi yükle.
    for _ in range(EN_FAZLA_DENEME):
        try:
            _bekle(VAMPI_ADRES, "/createdb", sure=5)
            return
        except RuntimeError:
            continue
    raise RuntimeError("VAmPI örnek verisi yüklenemedi")


def _sifirlanamadi(rapor: Mapping[str, Any]) -> int:
    return sum(1 for h in rapor["harita"] if "sıfırlanamadı" in (h.get("aciklama") or ""))


def vampi_calistir() -> dict[str, Any]:
    from radde import __version__
    from radde.istemci import Istemci
    from radde.karsilastir import VARSAYILAN_YONTEM, YONTEMLER, karar_fonksiyonu
    from radde.kural import yukle
    from radde.oturum import Oturumlar
    from radde.yapilandirma import yukle as hedef_yukle
    from radde.yurutucu import tara

    eksik = [d for d in VAMPI_PAROLALARI if not os.environ.get(d)]
    if eksik:
        raise SystemExit(f"Ortam değişkeni eksik: {', '.join(eksik)} (docs/deneyler/deney4.md, 'Hazırlık')")
    kural_dosyasi = "ornekler/deney4/vampi.yaml"
    kurallar = yukle(KOK / kural_dosyasi)
    raporlar, bilgi = {}, {}
    try:
        for mod, vulnerable in (("acikli", 1), ("duzeltilmis", 0)):
            _vampi_baslat(vulnerable)
            deneme = 0
            while deneme < EN_FAZLA_DENEME:
                deneme += 1
                yap = hedef_yukle(KOK / "ornekler" / "deney4" / "hedef-vampi.yaml", roller=kurallar.roller)
                o = Oturumlar(Istemci(yap.hedef, yikici_izin=True), yap)
                basla = time.monotonic()
                r = tara(
                    kurallar,
                    o,
                    kural_dosyasi=kural_dosyasi,
                    karar=karar_fonksiyonu(VARSAYILAN_YONTEM, kurallar, o),
                    karsilastirma_yontemi=YONTEMLER[VARSAYILAN_YONTEM],
                )
                sure = time.monotonic() - basla
                if not _sifirlanamadi(r):
                    break
            raporlar[mod] = r
            bilgi[mod] = {"tarama_denemesi": deneme, "istek": r["tarama"].get("istek_sayisi")}
            # Süre makineye bağlı: dosyalara yazılmaz, yalnızca ekranda gösterilir.
            print(f"VAmPI {mod}: {sure:.1f} sn, {deneme}. tarama denemesi", file=sys.stderr)
    finally:
        _docker("rm", "-f", VAMPI_KONTEYNER, kontrol=False)

    sonuc = olc(raporlar["acikli"], raporlar["duzeltilmis"], VAMPI_ACIKLARI, VAMPI_KONTROL_KURALLARI)
    sonuc.update(
        uygulama="VAmPI",
        imaj=VAMPI_IMAJ,
        radde=__version__,
        kurallar=kural_dosyasi,
        kural_sayisi=len(kurallar.kurallar),
        kombinasyon=len(raporlar["acikli"]["harita"]),
        yontem=VARSAYILAN_YONTEM,
        calisma=bilgi,
        yetki_disi=VAMPI_YETKI_DISI,
        kontrol_kurallari=VAMPI_KONTROL_KURALLARI,
        bulgular={m: sorted(b["parmak_izi"] for b in r["bulgular"]) for m, r in raporlar.items()},
        siniflar={
            m: dict(sorted(Counter(b["sinif"] for b in r["bulgular"]).items())) for m, r in raporlar.items()
        },
    )
    return sonuc


def _crapi_okuma_kurallari(kurallar):
    secilen = tuple(k for k in kurallar.kurallar if k.ad in CRAPI_OKUMA_KURALLARI)
    bulunan = {k.ad for k in secilen}
    if bulunan != set(CRAPI_OKUMA_KURALLARI):
        raise RuntimeError(f"crAPI okuma kuralları eksik: {', '.join(sorted(set(CRAPI_OKUMA_KURALLARI) - bulunan))}")
    if any(k.uc is None or k.uc.split(" ", 1)[0] != "GET" for k in secilen):
        raise RuntimeError("crAPI okuma taramasına GET dışı bir kural girdi")
    return replace(kurallar, kurallar=secilen)


def _crapi_adresini_dogrula(adres: str) -> None:
    ayrismis = urlsplit(adres)
    if ayrismis.scheme != "http" or ayrismis.hostname not in {"127.0.0.1", "localhost"}:
        raise RuntimeError("crAPI hedefi yalnızca http://127.0.0.1 veya http://localhost olabilir")


def crapi_calistir() -> dict[str, Any]:
    eksik = [d for d in CRAPI_PAROLALARI if not os.environ.get(d)]
    if eksik:
        raise SystemExit(f"Ortam değişkeni eksik: {', '.join(eksik)} (docs/deneyler/crapi-hazirlik.md)")

    from radde import __version__
    from radde.istemci import Istemci
    from radde.karsilastir import VARSAYILAN_YONTEM, YONTEMLER, karar_fonksiyonu
    from radde.kural import yukle
    from radde.oturum import Oturumlar
    from radde.yapilandirma import yukle as hedef_yukle
    from radde.yurutucu import tara

    kural_dosyasi = "ornekler/deney4/crapi.yaml"
    kurallar = yukle(KOK / kural_dosyasi)
    kurallar = _crapi_okuma_kurallari(kurallar)
    yap = hedef_yukle(
        KOK / "ornekler" / "deney4" / "hedef-crapi.yaml",
        ortam=os.environ,
        roller=kurallar.roller,
    )
    _crapi_adresini_dogrula(yap.hedef.adres)
    if yap.hedef.sifirla:
        raise RuntimeError("crAPI okuma ölçümünde hedef sıfırlama ucu kullanılamaz")

    oturumlar = Oturumlar(Istemci(yap.hedef), yap)
    oturumlar.hepsi_giris()
    basla = time.monotonic()
    rapor = tara(
        kurallar,
        oturumlar,
        kural_dosyasi=kural_dosyasi,
        karar=karar_fonksiyonu(VARSAYILAN_YONTEM, kurallar, oturumlar),
        karsilastirma_yontemi=YONTEMLER[VARSAYILAN_YONTEM],
    )
    sure = round(time.monotonic() - basla, 2)
    sonuc = olc(rapor, None, CRAPI_ACIKLARI, [])
    sonuc.update(
        uygulama="OWASP crAPI",
        surum="1.1.6-rc8 (yerel kurulum; kullanıcı tarafından sağlanır)",
        hedef=yap.hedef.adres,
        radde=__version__,
        kurallar=kural_dosyasi,
        kural_sayisi=len(kurallar.kurallar),
        kombinasyon=len(rapor["harita"]),
        yontem=VARSAYILAN_YONTEM,
        calisma={"acikli": {"istek": rapor["tarama"]["istek_sayisi"], "sure_sn": sure}},
        yetki_disi=CRAPI_YETKI_DISI,
        kontrol_kurallari=[],
        bulgular={"acikli": sorted(b["parmak_izi"] for b in rapor["bulgular"])},
        siniflar={"acikli": dict(sorted(Counter(b["sinif"] for b in rapor["bulgular"]).items()))},
        kural_yazim_suresi=CRAPI_KURAL_YAZIM_SURESI,
        duzeltilmis_tekrar=CRAPI_DUZELTILMIS_TEKRAR,
    )
    return sonuc


# ---------------------------------------------------------------- rapor


def _yuzde(x: float | None) -> str:
    return "—" if x is None else f"%{100 * x:.0f}"


_MODLAR = {"acikli": "Açıklı (vulnerable=1)", "duzeltilmis": "Düzeltilmiş (vulnerable=0)"}


def markdown(s: Mapping[str, Any]) -> str:
    c = s["calisma"]
    ya = s["yanlis_alarm"]
    satirlar = [
        "# Deney 4: VAmPI (motor ayarsız)",
        "",
        "> Bu dosya `python deneyler/deney4.py` ile üretilir, elle düzenlenmez.",
        "",
        f"**Ortam:** radde {s['radde']} · `{s['imaj']}` · kurallar `{s['kurallar']}` ({s['kural_sayisi']} kural, "
        f"{s['kombinasyon']} kombinasyon) · yöntem `{s['yontem']}` · istek: açıklı {c['acikli']['istek']}, "
        f"düzeltilmiş {c['duzeltilmis']['istek']} · tarama denemesi: açıklı {c['acikli']['tarama_denemesi']}, "
        f"düzeltilmiş {c['duzeltilmis']['tarama_denemesi']} · süre makineye bağlı olduğu için yazılmaz",
        "",
        "## Özet",
        "",
        "| Ölçüt | Değer |",
        "|---|---|",
        f"| Belgelenmiş yetki açığı | {s['belgelenen']} |",
        f"| Kuralı yazılabilen | {s['kural_yazilabilen']} |",
        f"| Bulunan | {len(s['bulunan'])} ({', '.join(s['bulunan']) or '—'}) |",
        f"| Ayırt edilemeyen (düzeltilmiş modda da aynı ihlal) | {len(s['ayirt_edilemeyen'])} "
        f"({', '.join(s['ayirt_edilemeyen']) or '—'}) |",
        f"| Bulundu ama yanlış sınıflandı | {len(s['yanlis_sinif'])} ({', '.join(s['yanlis_sinif']) or '—'}) |",
        f"| Recall (kuralı yazılabilenler) | {_yuzde(s['recall_kapsanan'])} |",
        f"| Recall (belgelenmiş tüm yetki açıkları) | {_yuzde(s['recall_hepsi'])} |",
        f"| Düzeltilmiş modda yanlış alarm | {ya['hucre']} / {ya['denenen_yasak_hucre']} yasak hücre "
        f"({_yuzde(ya['oran'])}); tekil (rol, durum): {ya['hucre_tekil']} / {ya['denenen_yasak_hucre_tekil']} · "
        f"kurallar: {', '.join(ya['kurallar']) or '—'} |",
        f"| Denenemeyen hücre | açıklı {s['denenemedi']['acikli']}, düzeltilmiş {s['denenemedi']['duzeltilmis']} |",
        "",
        "## Açıklar",
        "",
        "Kaynaklarda sahiplik tanımlı olmadığından `kendisi` ve `baskasi` aynı kullanıcıyla denenir; her sonuç "
        "iki hücrede görünür. İhlal sütunlarında parantez içindeki sayı tekil (rol, durum) sayısıdır.",
        "",
        "| Kod | Açık | Belgelenen sınıf | Raporlanan sınıf | Kural | Açıklı modda ihlal | Düzeltilmiş modda ihlal "
        "| Sonuç |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for a in s["aciklar"]:
        if a["kural"] is None:
            satirlar.append(
                f"| {a['kod']} | {a['ad']} | {a['sinif']} | — | yazılamadı | — | — | kural yazılamadı |"
            )
            continue
        duz = f"{a['duzeltilmis_ihlal']} ({a['duzeltilmis_ihlal_tekil']})" + (
            ", açık bu modda da var" if a["duzeltilmis"] else ""
        )
        if a["kod"] in s["ayirt_edilemeyen"]:
            sonuc = "ayırt edilemedi"
        elif a["kod"] in s["yanlis_sinif"]:
            sonuc = "bulundu, yanlış sınıf"
        else:
            sonuc = "bulundu" if a["kod"] in s["bulunan"] else "bulunamadı"
        satirlar.append(
            f"| {a['kod']} | {a['ad']} | {a['sinif']} | {', '.join(a['raporlanan_sinif']) or '—'} | "
            f"`{a['kural']}` | {a['acikli_ihlal']} ({a['acikli_ihlal_tekil']}) | {duz} | {sonuc} |"
        )
    satirlar += ["", "Kural yazılamayanlar:", ""]
    satirlar += [f"- **{a['kod']}:** {a['neden']}" for a in s["aciklar"] if a["kural"] is None]
    satirlar += [
        "",
        f"Kapsam dışı (yetkiyle ilgisiz, README'de listeli): {', '.join(s['yetki_disi'])}.",
        "",
        "## Bulgular",
        "",
        "Sınıflar: "
        + " · ".join(
            f"{_MODLAR[m]}: " + (", ".join(f"{k} {v}" for k, v in d.items()) or "yok")
            for m, d in s["siniflar"].items()
        ),
        "",
    ]
    for mod, baslik in _MODLAR.items():
        satirlar += [f"**{baslik}:**", ""]
        satirlar += [f"- `{p}`" for p in s["bulgular"][mod]] or ["- yok"]
        satirlar.append("")
    satirlar.append(_YORUM)
    return "\n".join(satirlar).rstrip() + "\n"


def crapi_markdown(s: Mapping[str, Any]) -> str:
    d = s["duzeltilmis_tekrar"]
    satirlar = [
        "# Deney 4: OWASP crAPI (yerel, okuma kontrolleri)",
        "",
        "> Bu dosya `python deneyler/deney4.py --crapi` ile üretilir.",
        "",
        f"**Ortam:** radde {s['radde']} · crAPI {s['surum']} · hedef `{s['hedef']}` · "
        f"kurallar `{s['kurallar']}` ({s['kural_sayisi']} kural, {s['kombinasyon']} kombinasyon) · "
        f"yöntem `{s['yontem']}` · istek {s['calisma']['acikli']['istek']} · "
        f"süre {s['calisma']['acikli']['sure_sn']:.2f} sn",
        "",
        "## Özet",
        "",
        "| Ölçüt | Değer |",
        "|---|---|",
        f"| Belgelenmiş ve kapsamdaki yetki açığı | {s['belgelenen']} |",
        f"| Kuralı yazılabilen | {s['kural_yazilabilen']} |",
        f"| Bulunan | {len(s['bulunan'])} ({', '.join(s['bulunan']) or '—'}) |",
        f"| Recall (kuralı yazılabilenler) | {_yuzde(s['recall_kapsanan'])} |",
        f"| Denenemeyen hücre | {s['denenemedi']['acikli']} |",
        "",
        "## Açıklar",
        "",
        "| Kod | Açık | Belgelenen sınıf | Raporlanan sınıf | Kural | İhlal hücresi | Sonuç |",
        "|---|---|---|---|---|---:|---|",
    ]
    for a in s["aciklar"]:
        sonuc = "bulundu" if a["kod"] in s["bulunan"] else "bulunamadı"
        satirlar.append(
            f"| {a['kod']} | {a['ad']} | {a['sinif']} | {', '.join(a['raporlanan_sinif']) or '—'} | "
            f"`{a['kural']}` | {a['acikli_ihlal']} | {sonuc} |"
        )
    satirlar += [
        "",
        "## Kapsam sınırı",
        "",
        "- Yalnızca `arac.konum` ve `rapor.goruntule` GET kuralları tarandı.",
        "- crAPI C-07 video silme kuralı yıkıcı olduğu için hiç çalıştırılmadı; C-14 kimliksiz uç mevcut "
        "oturum açmış rol modeliyle ölçülemiyor.",
        "- Rapor kuralının 6 hücresini hazırlarken `contact_mechanic` POST ucu çağrılır; başarılı istekler "
        "yeni mekanik raporu kayıtları oluşturdu.",
        "- crAPI giriş yanıtında kullanıcı kimliği olmadığı için sahiplik rol ayrımıyla (`sahip`, `diger`) "
        "modellendi. Bu yüzden belgelenen sınıf BOLA iken motor ihlali rol farkı olarak BFLA raporluyor; "
        "`diger` rolünün kendi kaydı olmadığından `diger/kendisi` hücresi de sahibin kaydına erişiyor "
        "(her açıkta 2 ihlal hücresi, 1 tekil ihlal).",
        f"- Düzeltilmiş crAPI (yerel imaj, `{d['crapi_commit']}`) ile tekrar ölçüldü: {d['istek']} istek, "
        f"{d['bulgu']} bulgu (yanlış alarm yok). Bu ölçüm betikle üretilmedi; ayrıntı "
        "[`hadrian-crapi.md`](./hadrian-crapi.md)'de.",
        "",
        "## Kural yazım süresi",
        "",
        f"Yaklaşık **{s['kural_yazim_suresi']['tahmin']}**. Dayanak: "
        f"{s['kural_yazim_suresi']['dayanak']}. {s['kural_yazim_suresi']['sinir']}.",
        "",
        "## Bulgular",
        "",
        "Sınıflar: " + (", ".join(f"{k} {v}" for k, v in s["siniflar"]["acikli"].items()) or "yok"),
        "",
    ]
    satirlar += [f"- `{p}`" for p in s["bulgular"]["acikli"]] or ["- yok"]
    satirlar += ["", "Kapsam dışı:", ""]
    satirlar += [f"- {neden}" for neden in s["yetki_disi"]]
    satirlar.append("")
    return "\n".join(satirlar)


_YORUM = """## Hazırlık

Docker çalışırken repo kökünden:

```bash
export VAMPI_NAME1_PAROLA=... VAMPI_NAME2_PAROLA=... VAMPI_ADMIN_PAROLA=...
python deneyler/deney4.py
```

Parolalar VAmPI'nin örnek kullanıcılarınındır (VAmPI kaynağı, `models/user_model.py`,
`init_db_users`). Değerler `.env` dosyasında tutulur, repoya yazılmaz. Betik imajı özetiyle
sabitlenmiş VAmPI'yi yalnızca `127.0.0.1:5002`'ye bağlı başlatır, iki modu sırayla tarar ve
konteyneri kapatır.

## Yorum

**Bulunanlar.** V-01'in bulguları açıklı modda çıkıp düzeltilmiş modda kayboluyor: açık gerçekten
ayırt ediliyor. V-03 VAmPI'nin bayrağına bağlı değil; düzeltilmiş modda da hata ayıklama ucu herkese
açık, oradaki bulgular yanlış alarm değil.

**Ayırt edilemeyen: V-02.** Parola değiştirme kuralı iki modda da aynı ihlalleri veriyor. Açıklı
moddaki ihlal, düzeltilmiş moddaki yanlış alarmla aynı sinyal olduğu için açığın kanıtı sayılmadı;
V-02 "bulunan"a girmiyor.

**Yanlış sınıf.** Sahiplik rol ayrımıyla modellendiği için (aşağıda 4. madde) BOLA açıkları raporda
BFLA olarak görünüyor; Özet'teki "yanlış sınıflandı" satırı bunu sayıyor.

**Yanlış alarmlar: yalnızca yanıt koduna bakılan yazma ucu.** Düzeltilmiş VAmPI, parola değiştirme
isteğinde yoldaki kullanıcı adını yok sayıp **çağıranın kendi** parolasını değiştiriyor ve yine
`204` dönüyor. Kaynakta okunabilir bir durum alanı olmadığından kural `basari: { kod: [204] }` ile
yazılabildi; motor işlemin hangi hesaba uygulandığını göremiyor. Demo API'de bu sorun yok, çünkü orada
her yazma işlemi `basari: { durum: ... }` ile yeniden okunarak doğrulanıyor (T24). Durumsuz kaynaklar
için "işlem sonrası şu alan şu değeri almalı" biçiminde bir başarı ölçütü bu yanlış alarmı kapatır ve
V-02'yi ayırt edilebilir kılar.

**Biçim zorlamaları.** Kurallar motor koduna dokunmadan yazıldı ama kural biçimi VAmPI'ye doğrudan
uymuyor. Yapılanlar `ornekler/deney4/` dosyalarının başında yazılı:

1. Kaynaklarda durum alanı yok: her kaynağa tek bir `success` durumu verildi, yanıttaki sabit bir
   alandan okunuyor.
2. `POST /books/v1` yanıtı kitabın kimliğini döndürmüyor: kitap, yanıttaki sabit `status`
   değeriyle aynı başlıkla oluşturuldu ki `id: $.status` başlığı versin.
3. Hesap API'den oluşturulmuyor, var olan kullanılıyor: `olustur` yerine `GET /me` okundu.
4. Giriş yanıtında kullanıcı kimliği yok, `sahipler` yazılamıyor: sahiplik rol ayrımıyla
   (`sahip` / `diger`) modellendi. Bu yüzden BOLA açıkları raporda **BFLA** sınıfında görünüyor; açık
   bulunuyor ama sınıfı yanlış.
5. Motor her rol için iki kullanıcı istiyor, VAmPI'de sıfırlamadan sağ çıkan üç hesap var: her rolün
   ikinci kaydı aynı hesaba giriş yapıyor. Sahiplik tanımsız olduğundan motor yalnızca ilk kullanıcıyı
   kullanıyor, sonuç etkilenmiyor.

Bunlar kural biçimi için girdi: var olan (API'den oluşturulmayan) kaynak, durumsuz kaynak, kimliği
yanıt dışından (ör. istek gövdesinden ya da ayrı bir uçtan) alınan kaynak ve kullanıcı kimliğini girişten
sonra ayrı bir uçtan (`GET /me`) okuma. Biçimi genişletmek T18'in konusu; bu deney motoru değiştirmedi.

**Hedeften gelen gürültü.** VAmPI'nin `/createdb` ucu örnek kitaplara `randrange(100)` ile başlık
veriyor; başlıklar çakışınca 500 dönüyor. Bu her sıfırlamada yaklaşık %3, motor her kombinasyondan önce
sıfırladığı için 24 hücrelik bir taramada yaklaşık yarı yarıya. Böyle bir hücre "denenemedi" kalırsa
betik taramayı yineliyor (en çok üç kez); deneme sayısı Ortam satırında, kalan denenemeyen hücre Özet'te.

**Kural yazma süresi.** Hedef ve kural dosyaları, VAmPI'nin OpenAPI şeması ve kaynak kodu okunarak
yaklaşık 45 dakikada yazıldı (keşif dahil). Sürenin çoğu kodlamaya değil, biçimin uymadığı yerlere
çözüm aramaya gitti. Süre betikle ölçülmedi, yazarın notudur.

## Geçerlilik sınırları

- Tek uygulama, dört belgelenmiş yetki açığı: sayılar küçük, oranlar genellenemez.
- Kurallar VAmPI'nin kaynak kodu görülerek yazıldı; kara kutu bir hedefte yetki kuralını çıkarmak daha
  uzun sürer ve eksik kalabilir.
- Doğruluk, açığın kuralı üzerinden eşleştirildi: bir kuraldaki her ihlal o kuralın açığına sayıldı.

## crAPI

crAPI'nin yerel okuma ölçümleri ve bu deneyin kapsam sınırları ayrı rapordadır:
[`deney4-crapi.md`](./deney4-crapi.md).
"""


def main() -> None:
    parser = argparse.ArgumentParser(description="Deney 4: yerel yetki ölçümleri")
    parser.add_argument("--crapi", action="store_true", help="yerel crAPI'de yalnızca okuma (GET) kurallarını çalıştır")
    args = parser.parse_args()
    sonuc = crapi_calistir() if args.crapi else vampi_calistir()
    klasor = KOK / "docs" / "deneyler"
    klasor.mkdir(parents=True, exist_ok=True)
    if args.crapi:
        (klasor / "deney4-crapi.json").write_text(
            json.dumps(sonuc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n"
        )
        (klasor / "deney4-crapi.md").write_text(crapi_markdown(sonuc), encoding="utf-8", newline="\n")
        return
    # newline="\n": Windows'ta da LF yazılsın, betiği yeniden çalıştırmak gereksiz fark üretmesin.
    (klasor / "deney4.json").write_text(
        json.dumps(sonuc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n"
    )
    (klasor / "deney4.md").write_text(markdown(sonuc), encoding="utf-8", newline="\n")
    print(
        f"VAmPI: {len(sonuc['bulunan'])}/{sonuc['kural_yazilabilen']} kapsanan açık bulundu, "
        f"yanlış alarm {sonuc['yanlis_alarm']['hucre']} hücre -> docs/deneyler/deney4.md",
        file=sys.stderr,
    )


if __name__ == "__main__":
    main()
