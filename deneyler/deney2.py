"""Deney 2 (T40): karşılaştırma yöntemlerinin etkisi.

Soru (ikinci araştırma sorusu): kural tabanlı yanıt karşılaştırması yanlış alarmları ve kaçırılan ihlalleri nasıl
etkiler? Üç yöntem (radde/karsilastir.py):

- ``kod``: 2xx izinli sayılır.
- ``kod+govde``: 2xx'te gövdedeki hata alanına ve boşluğa da bakılır; okumada yanıt izinli kullanıcınınkiyle
  karşılaştırılır.
- ``kod+govde+okuma`` (varsayılan): ayrıca yazmadan sonra kaynağın durumu yeniden okunur.

Demo API dürüst yanıt veriyor (Deney 1); orada üç yöntem aynı sonucu verir. Fark, API'nin yanıtı işlemin gerçek
sonucundan ayrıldığında ortaya çıkar. Bu yüzden demo API'nin önüne **yalnızca bu deney için** bir yanıltıcı katman
konur (ASGI ara katmanı; demo API'nin kodu değişmez). Her profil, gerçek API'lerde görülen bir yanıltma biçimini
uygular:

- ``durust``: katman yok (Deney 1 ile aynı).
- ``yumusak_ret``: reddedilen istek (403, 404, 409) ``200 {"hata": ...}`` döner.
- ``bos_yanit``: reddedilen okuma (GET 403, 404) ``200 {}`` döner.
- ``sahte_basari``: reddedilen yazma (403, 404, 409) işlem yapılmadan ucun başarı koduyla ``{"id": ...}`` döner.
- ``sessiz_basari``: yalnızca **açık sayesinde** yapılan yazma (düzeltilmiş denetim reddederdi) gerçekten yapılır
  ama ``403`` döner. Bunun için ``app.durum.denetle`` sarılır: açıklı denetim geçip düzeltilmiş denetim geçemiyorsa
  istek işaretlenir.

Giriş, sıfırlama ve sağlık uçları hiçbir profilde değişmez. Her profil, yöntem ve mod için tam tarama yapılır
(``ornekler/kurallar/demo-tam.yaml``). Gerçek ihlal kümesi, dürüst profilde varsayılan yöntemin açıklı moddaki
bulgularıdır (Deney 1: precision %100, kapsanan açıklarda recall %100). Yanıltma API'nin davranışını değil yalnızca
yanıtını değiştirdiği için gerçek ihlaller her profilde aynıdır: bu kümenin dışındaki her bulgu yanlış alarm,
kümeden kaçan her bulgu kaçırılmış ihlaldir.

Kullanım (repo kökünden, demo-api bağımlılıkları kurulu):

    python deneyler/deney2.py            # docs/deneyler/deney2.json ve deney2.md'yi yazar

Saf fonksiyonları ve katmanı tests/test_deney2.py, katmanın gerçek demo API'nin önündeki davranışını
tests/entegrasyon/test_deney2_katman.py sınar.
"""

from __future__ import annotations

import json
import os
import re
import sys
import time
from collections import Counter
from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from contextvars import ContextVar
from pathlib import Path
from typing import Any

KOK = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))

from deney1 import KURAL_DOSYASI, eslesen_aciklar  # noqa: E402

PROFILLER = ("durust", "yumusak_ret", "bos_yanit", "sahte_basari", "sessiz_basari")
YONTEM_SIRASI = ("kod", "kod+govde", "kod+govde+okuma")
REFERANS_YONTEM = "kod+govde+okuma"
MODLAR = ("acikli", "duzeltilmis")
REDDEDILEN = (403, 404, 409)
OKUMA = ("GET", "HEAD")
HARIC = ("/auth/", "/test/", "/saglik", "/openapi.json", "/docs", "/redoc")
PROFIL_ACIKLAMA = {
    "durust": "Yanıtlar API'nin gerçek kararını söylüyor (Deney 1).",
    "yumusak_ret": 'Reddedilen istek (403, 404, 409) `200 {"hata": ...}` dönüyor.',
    "bos_yanit": "Reddedilen okuma (GET 403, 404) `200 {}` dönüyor.",
    "sahte_basari": "Reddedilen yazma (403, 404, 409) işlem yapılmadan ucun OpenAPI'de belgelenen başarı koduyla ve "
    '`{"id": ...}` gövdesiyle dönüyor.',
    "sessiz_basari": "Yalnızca açık sayesinde yapılan yazma gerçekten yapılıyor ama `403` dönüyor.",
}

# Yanlış alarm ve kaçan hücre nedenleri (yanlis_nedeni).
OKUMA_HUCRESI = "okuma"
KODLA_TANIMLI = "yazma, başarı yalnız yanıt koduyla tanımlı"
ZATEN_HEDEFTE = "yazma, kayıt zaten hedef durumda"
DOGRULANABILIR = "yazma, durum doğrulanabilir"

# Açık sayesinde geçen istek: denetle sarmalayıcısı işaretler, katman yanıtı yeniden yazarken okur. Uç fonksiyonu
# iş parçacığında çalışırken bağlamın kopyasını görür; nesnenin kendisi paylaşıldığı için işaret katmana ulaşır.
ACIK_KULLANILDI: ContextVar[dict | None] = ContextVar("acik_kullanildi", default=None)


def _detay(govde: bytes, kod: int) -> str:
    try:
        veri = json.loads(govde or b"null")
    except ValueError:
        veri = None
    if isinstance(veri, dict) and isinstance(veri.get("detail"), str):
        return veri["detail"]
    return f"istek reddedildi ({kod})"


def _yol_kimligi(yol: str) -> int | None:
    return next((int(p) for p in yol.strip("/").split("/") if p.isdigit()), None)


def basari_kodlari(sema: Mapping[str, Any]) -> list[tuple[str, re.Pattern[str], int]]:
    """OpenAPI şemasından her uç için (metot, yol deseni, ilk 2xx yanıt kodu).

    Sabit yollar parametreli olanlardan önce gelir (``/x/ozet``, ``/x/{id}``'den önce denenir).
    """
    uclar = []
    for yol, islemler in sema.get("paths", {}).items():
        parcalar = yol.split("/")
        desen = re.compile(
            "/".join("[^/]+" if p.startswith("{") and p.endswith("}") else re.escape(p) for p in parcalar)
        )
        parametre = sum(1 for p in parcalar if p.startswith("{"))
        for metot, islem in islemler.items():
            if not isinstance(islem, Mapping) or "responses" not in islem:
                continue
            kodlar = [int(k) for k in islem["responses"] if k.isdigit() and 200 <= int(k) < 300]
            uclar.append((parametre, metot.upper(), desen, min(kodlar, default=200)))
    return [(m, d, k) for _, m, d, k in sorted(uclar, key=lambda u: u[0])]


def donustur(
    profil: str,
    metot: str,
    yol: str,
    kod: int,
    govde: bytes,
    *,
    acik_kullanildi: bool = False,
    basari_kodu: int = 200,
) -> tuple[int, Any] | None:
    """Profile göre yeni (kod, gövde); yanıt değişmeyecekse None."""
    okuma = metot.upper() in OKUMA
    if profil == "yumusak_ret" and kod in REDDEDILEN:
        return 200, {"hata": _detay(govde, kod)}
    if profil == "bos_yanit" and okuma and kod in (403, 404):
        return 200, {}
    if profil == "sahte_basari" and not okuma and kod in REDDEDILEN:
        return basari_kodu, {"id": _yol_kimligi(yol)}
    if profil == "sessiz_basari" and not okuma and 200 <= kod < 300 and acik_kullanildi:
        return 403, {"detail": "Bu rol bu işlemi yapamaz"}
    return None


class YanilticiKatman:
    """Uygulamanın önünde, profiline göre yanıtı yeniden yazan ASGI ara katmanı."""

    def __init__(self, uygulama: Any, profil: str = "durust") -> None:
        self.uygulama = uygulama
        self.profil = profil
        self.yeniden_yazilan = 0
        self._uclar: list[tuple[str, re.Pattern[str], int]] | None = None

    def _basari_kodu(self, metot: str, yol: str) -> int:
        """İsteğin ucunun API'nin kendi OpenAPI şemasında belgelenen başarı kodu; bulunamazsa 200."""
        if self._uclar is None:
            sema = self.uygulama.openapi() if hasattr(self.uygulama, "openapi") else {}
            self._uclar = basari_kodlari(sema)
        metot = metot.upper()
        return next((kod for m, desen, kod in self._uclar if m == metot and desen.fullmatch(yol)), 200)

    async def __call__(self, scope: dict, receive: Any, send: Any) -> None:
        if scope["type"] != "http" or self.profil == "durust" or scope["path"].startswith(HARIC):
            await self.uygulama(scope, receive, send)
            return
        isaret = {"acik": False}
        belirtec = ACIK_KULLANILDI.set(isaret)
        baslangic: dict = {}
        parcalar: list[bytes] = []

        async def yakala(mesaj: dict) -> None:
            if mesaj["type"] == "http.response.start":
                baslangic.update(mesaj)
            elif mesaj["type"] == "http.response.body":
                parcalar.append(mesaj.get("body", b""))

        try:
            await self.uygulama(scope, receive, yakala)
        finally:
            ACIK_KULLANILDI.reset(belirtec)
        govde = b"".join(parcalar)
        yeni = donustur(
            self.profil,
            scope["method"],
            scope["path"],
            baslangic["status"],
            govde,
            acik_kullanildi=isaret["acik"],
            basari_kodu=self._basari_kodu(scope["method"], scope["path"]),
        )
        if yeni is None:
            await send(baslangic)
            await send({"type": "http.response.body", "body": govde})
            return
        self.yeniden_yazilan += 1
        kod, veri = yeni
        icerik = json.dumps(veri, ensure_ascii=False).encode("utf-8")
        basliklar = [(b"content-type", b"application/json"), (b"content-length", str(len(icerik)).encode())]
        await send({"type": "http.response.start", "status": kod, "headers": basliklar})
        await send({"type": "http.response.body", "body": icerik})


@contextmanager
def acik_izleyici() -> Iterator[None]:
    """Demo API'nin ``denetle``'sini sarar: açıklı denetim geçip düzeltilmiş denetim geçemiyorsa istek açık
    sayesinde yapılmıştır. Sipariş ve iade uçlarındaki yazma açıklarının hepsi ``denetle``'nin açık
    parametreleriyle (``ek_izinler``, ``sahiplik_denetimi``, ``ek_durumlar``) kodlu (demo-api/app/durum.py);
    kural dosyasının kapsadığı açıklar da bunlar."""
    from app.routers import iadeler, siparisler
    from fastapi import HTTPException

    moduller = (siparisler, iadeler)
    orijinaller = [m.denetle for m in moduller]
    orijinal = orijinaller[0]

    def denetle(islem: Any, rol: str, sahip_mi: bool, durum: str, **acik_parametreleri: Any) -> None:
        orijinal(islem, rol, sahip_mi, durum, **acik_parametreleri)
        try:
            orijinal(islem, rol, sahip_mi, durum)
        except HTTPException:
            isaret = ACIK_KULLANILDI.get()
            if isaret is not None:
                isaret["acik"] = True

    for m in moduller:
        m.denetle = denetle
    try:
        yield
    finally:
        for m, o in zip(moduller, orijinaller, strict=True):
            m.denetle = o


# ---------------------------------------------------------------- ölçüm


def yanlis_nedeni(parmak_izi: str, kurallar: Mapping[str, Mapping[str, Any]]) -> str:
    """Yanlış alarmın kaynağı: kuralın uç ve başarı tanımına göre bir sınıf.

    ``kurallar``: kural adı -> {"uc", "basari_durum"}.
    """
    kural, _, _, durum = parmak_izi.split("/")
    k = kurallar[kural]
    metot = k["uc"].split(" ", 1)[0].upper()
    if metot in OKUMA:
        return OKUMA_HUCRESI
    if not k["basari_durum"]:
        return KODLA_TANIMLI
    if k["basari_durum"] == durum:
        return ZATEN_HEDEFTE
    return DOGRULANABILIR


def olc(
    sonuc: Mapping[str, Any],
    gercek: set[str],
    eslesme: Mapping[str, set[str]],
    kapsanabilir: set[str],
    acik_sayisi: int,
    kurallar: Mapping[str, Mapping[str, Any]],
) -> dict[str, Any]:
    """Bir (profil, yöntem) çiftinin iki moddaki taramasından ölçümler.

    ``sonuc``: mod -> {"bulgular": [parmak izi], "belirsiz", "kisitli", "yasak_hucre", "istek", "yeniden_yazilan"}.
    ``gercek``: gerçek ihlal kümesi (parmak izleri). ``eslesme``: gerçek ihlal -> açıkladığı açık kodları.
    """
    acikli = set(sonuc["acikli"]["bulgular"])
    duz = set(sonuc["duzeltilmis"]["bulgular"])
    dogru = acikli & gercek
    yanlis_acikli = acikli - gercek
    bulunan = set().union(*(eslesme[p] for p in dogru)) if dogru else set()
    # İki moddaki yanlış alarmların hepsi: aynı hücre iki modda da yanlışsa iki kez sayılır (tablodaki toplamla aynı).
    yanlis = sorted(yanlis_acikli) + sorted(duz)

    def oran(pay: int, payda: int) -> float | None:
        return round(pay / payda, 3) if payda else None

    return {
        "bulgu": {"acikli": len(acikli), "duzeltilmis": len(duz)},
        "dogru": len(dogru),
        "kacan": sorted(gercek - acikli),
        "yanlis": {"acikli": len(yanlis_acikli), "duzeltilmis": len(duz)},
        "precision": oran(len(dogru), len(dogru) + len(yanlis_acikli) + len(duz)),
        "hucre_recall": oran(len(dogru), len(gercek)),
        "bulunan_acik": sorted(bulunan),
        "kacan_acik": sorted(kapsanabilir - bulunan),
        "recall_kapsanabilir": oran(len(bulunan & kapsanabilir), len(kapsanabilir)),
        "recall": oran(len(bulunan), acik_sayisi),
        "yanlis_alarm_orani": oran(len(duz), sonuc["duzeltilmis"]["yasak_hucre"]),
        "yasak_hucre": {m: sonuc[m]["yasak_hucre"] for m in MODLAR},
        "yanlis_neden": dict(sorted(Counter(yanlis_nedeni(p, kurallar) for p in yanlis).items())),
        "yanlis_kural": dict(sorted(Counter(p.split("/")[0] for p in yanlis).items())),
        "kacan_neden": dict(sorted(Counter(yanlis_nedeni(p, kurallar) for p in gercek - acikli).items())),
        "belirsiz": {m: sonuc[m]["belirsiz"] for m in MODLAR},
        "kisitli": {m: sonuc[m]["kisitli"] for m in MODLAR},
        "istek": {m: sonuc[m]["istek"] for m in MODLAR},
        "yeniden_yazilan": {m: sonuc[m]["yeniden_yazilan"] for m in MODLAR},
    }


# ---------------------------------------------------------------- çalıştırma


def _demo_ortami() -> dict[str, str]:
    kullanicilar = ("musteri1", "musteri2", "satici1", "satici2", "admin1", "admin2")
    parolalar = {f"{a.upper()}_PAROLA": f"{a}-deney2" for a in kullanicilar}
    os.environ.update(parolalar)
    os.environ.update(
        {
            "RADDE_DB_URL": "sqlite://",
            "RADDE_DEMO": "1",
            "RADDE_JWT_ANAHTARI": "deney2-yerel-imza-anahtari-0123456789abcdef",
        }
    )
    os.environ.pop("RADDE_DEMO_ACIKLAR", None)
    sys.path.insert(0, str(KOK / "demo-api"))
    return parolalar


def calistir() -> dict[str, Any]:
    import yaml

    parolalar = _demo_ortami()
    from app.main import app  # (ortam ayarlandıktan sonra)
    from fastapi.testclient import TestClient

    from radde import __version__
    from radde.istemci import Istemci
    from radde.karsilastir import YONTEMLER, karar_fonksiyonu
    from radde.kural import yukle
    from radde.oturum import Oturumlar
    from radde.yapilandirma import yukle as hedef_yukle
    from radde.yurutucu import tara

    kurallar = yukle(KOK / KURAL_DOSYASI)
    aciklar = yaml.safe_load((KOK / "demo-api" / "aciklar.yaml").read_text(encoding="utf-8"))["aciklar"]
    uclar = {k.ad: k.uc for k in kurallar.kurallar}
    kural_bilgisi = {
        k.ad: {"uc": k.uc, "basari_durum": k.basari.durum if k.basari else None} for k in kurallar.kurallar
    }
    kural_kaliplari = {_kalip(u) for u in uclar.values()}
    kapsanabilir = {a["kod"] for a in aciklar if _kalip(a["uc"]) in kural_kaliplari}

    katman = YanilticiKatman(app)
    taramalar: dict[tuple[str, str, str], dict[str, Any]] = {}
    with acik_izleyici(), TestClient(katman, base_url="http://localhost:8000") as c:
        for profil in PROFILLER:
            katman.profil = profil
            for yontem in YONTEM_SIRASI:
                for mod in MODLAR:
                    os.environ["RADDE_DEMO_MOD"] = mod
                    katman.yeniden_yazilan = 0
                    yap = hedef_yukle(
                        KOK / "ornekler" / "hedef-demo.yaml", ortam=parolalar, roller=kurallar.roller
                    )
                    o = Oturumlar(Istemci(yap.hedef, istemci=c, uyku=lambda _: None), yap)
                    basla = time.monotonic()
                    r = tara(
                        kurallar,
                        o,
                        kural_dosyasi=KURAL_DOSYASI,
                        karar=karar_fonksiyonu(yontem, kurallar, o),
                        karsilastirma_yontemi=YONTEMLER[yontem],
                    )
                    harita = Counter(h["sonuc"] for h in r["harita"])
                    taramalar[(profil, yontem, mod)] = {
                        "rapor": r,
                        "bulgular": sorted(b["parmak_izi"] for b in r["bulgular"] if not b["yok_sayildi"]),
                        "belirsiz": harita.get("belirsiz", 0),
                        "kisitli": harita.get("kisitli", 0),  # kural izin veriyor, yöntem yasak dedi
                        "denenemedi": harita.get("denenemedi", 0),
                        "yasak_hucre": sum(
                            1 for h in r["harita"] if h["beklenen"] == "yasak" and h["sonuc"] != "denenemedi"
                        ),
                        "istek": r["tarama"]["istek_sayisi"],
                        "yeniden_yazilan": katman.yeniden_yazilan,
                    }
                    # Süre makineye bağlı: dosyalara yazılmaz, yalnızca ekranda gösterilir.
                    print(
                        f"{profil:14} {yontem:16} {mod:12} {len(taramalar[(profil, yontem, mod)]['bulgular']):4} "
                        f"bulgu  {katman.yeniden_yazilan:5} yeniden yazılan  {time.monotonic() - basla:5.1f} sn",
                        file=sys.stderr,
                    )

    referans = taramalar[("durust", REFERANS_YONTEM, "acikli")]
    gercek = set(referans["bulgular"])
    eslesme = {
        b["parmak_izi"]: eslesen_aciklar(b, uclar[b["kural"]], aciklar)
        for b in referans["rapor"]["bulgular"]
        if not b["yok_sayildi"]
    }
    sonuclar: dict[str, dict[str, Any]] = {}
    for profil in PROFILLER:
        sonuclar[profil] = {}
        for yontem in YONTEM_SIRASI:
            sonuc = {m: taramalar[(profil, yontem, m)] for m in MODLAR}
            sonuclar[profil][yontem] = olc(sonuc, gercek, eslesme, kapsanabilir, len(aciklar), kural_bilgisi)
    denenemedi = {f"{p}/{y}/{m}": t["denenemedi"] for (p, y, m), t in taramalar.items() if t["denenemedi"]}
    return {
        "ortam": {
            "motor": f"radde {__version__}",
            "kural_dosyasi": KURAL_DOSYASI,
            "kombinasyon": len(referans["rapor"]["harita"]),
            "referans_yontem": REFERANS_YONTEM,
        },
        "gercek_ihlal": len(gercek),
        "acik_sayisi": len(aciklar),
        "kapsanabilir": sorted(kapsanabilir),
        "siniflar": {a["kod"]: a["sinif"] for a in aciklar},
        "kurallar": kural_bilgisi,
        "eslesme": {p: sorted(k) for p, k in sorted(eslesme.items())},
        "denenemedi": denenemedi,
        "sonuclar": sonuclar,
    }


def _kalip(uc: str) -> str:
    from radde.openapi import kalip

    return kalip(uc)


# ---------------------------------------------------------------- rapor


YONTEM_ACIKLAMA = {
    "kod": "2xx izinli, diğer her kod yasak.",
    "kod+govde": "Yanıt kodu kuralın başarı kodlarından biri değilse yasak. 2xx'te gövdede hata alanı (`hata`, "
    "`error`, `detail` ...) ya da başarısızlık işareti (`basarili: false` gibi) varsa ya da izinli kullanıcının dolu "
    "yanıtı varken gövde boşsa yasak; okumada yanıtın yapısı izinli kullanıcınınkiyle karşılaştırılır, uymazsa "
    "belirsiz.",
    "kod+govde+okuma": "Ayrıca yazmadan sonra kaynağın durumu yeniden okunur: durum hedefe geçtiyse yanıt ne derse "
    "desin izinli, geçmediyse yasak. Başarısı durumla tanımlanmayan işlemlerde ve kayıt zaten hedef durumdaysa "
    "`kod+govde` gibi karar verir.",
}
NEDEN_KISA = {
    OKUMA_HUCRESI: "okuma",
    KODLA_TANIMLI: "başarısı yalnız kodla tanımlı yazma",
    ZATEN_HEDEFTE: "kayıt zaten hedef durumda",
    DOGRULANABILIR: "durumu doğrulanabilir yazma",
}


def _yuzde(x: float | None) -> str:
    """Deney 1 ile aynı biçim: %70,0."""
    return "—" if x is None else f"%{x * 100:.1f}".replace(".", ",")


def _artis(yeni: int, eski: int) -> str:
    return _yuzde((yeni - eski) / eski) if eski else "—"


def _neden_metni(sayim: Mapping[str, int]) -> str:
    return " · ".join(f"{NEDEN_KISA.get(k, k)}: {n}" for k, n in sayim.items())


def _acik(s: Mapping[str, Any], m: Mapping[str, Any]) -> int:
    return len(set(m["bulunan_acik"]) & set(s["kapsanabilir"]))


def _yanlis(m: Mapping[str, Any]) -> int:
    return m["yanlis"]["acikli"] + m["yanlis"]["duzeltilmis"]


def _yazma_mi(s: Mapping[str, Any], kural: str) -> bool:
    return s["kurallar"][kural]["uc"].split(" ", 1)[0].upper() not in OKUMA


def markdown(s: Mapping[str, Any]) -> str:
    o, r = s["ortam"], s["sonuclar"]
    kap = len(s["kapsanabilir"])
    sat = [
        "# Deney 2: karşılaştırma yöntemlerinin etkisi (T40)",
        "",
        "Üretildi: `python deneyler/deney2.py` · ham sonuç: [deney2.json](deney2.json).",
        "",
        "**Soru (ikinci araştırma sorusu):** Kural tabanlı yanıt karşılaştırması yanlış alarmları ve kaçırılan "
        "ihlalleri nasıl etkiler?",
        "",
        f"**Ortam:** {o['motor']} · kurallar `{o['kural_dosyasi']}` ({o['kombinasyon']} kombinasyon) · demo API "
        f"uygulamanın içinden, bellekte SQLite · {len(PROFILLER)} profil × {len(YONTEM_SIRASI)} yöntem × "
        f"{len(MODLAR)} mod = {len(PROFILLER) * len(YONTEM_SIRASI) * len(MODLAR)} tam tarama · süre makineye bağlı "
        "olduğu için yazılmadı, istek sayıları tabloda.",
        "",
        "**Düzenek:** Demo API yanıtlarında dürüst: yasak istek 403, 404 ya da 409, izinli istek 2xx döner (Deney 1). "
        "Böyle bir API'de üç yöntem aynı sonucu verir; fark, yanıt işlemin gerçek sonucundan ayrıldığında görülür. Bu "
        "yüzden demo API'nin önüne yalnızca bu deney için yanıtları yeniden yazan bir ara katman kondu "
        "(`deneyler/deney2.py`); demo API'nin kodu değişmedi. Giriş, sıfırlama ve sağlık uçları hiçbir profilde "
        "değişmez.",
        "",
        f"**Gerçek ihlaller:** dürüst profilde `{o['referans_yontem']}` yönteminin açıklı moddaki "
        f"{s['gercek_ihlal']} bulgusu (Deney 1'de precision %100, kapsanan açıklarda recall %100). Katman API'nin "
        "davranışını değil yalnızca yanıtını değiştirdiği için bu küme her profilde aynı: dışındaki her bulgu yanlış "
        f"alarm, kümeden kaçan her hücre kaçırılmış ihlal. Açık bazındaki sayılar kural dosyasının kapsadığı {kap} "
        "açık üzerinden.",
        "",
        "## Yöntemler",
        "",
        "| Yöntem | Karar |",
        "|---|---|",
        *(f"| `{y}` | {YONTEM_ACIKLAMA[y]} |" for y in YONTEM_SIRASI),
        "",
        "## Profiller",
        "",
        "| Profil | Yanıltma |",
        "|---|---|",
        *(f"| `{p}` | {PROFIL_ACIKLAMA[p]} |" for p in PROFILLER),
        "",
        "## Sonuç",
        "",
        "| Profil | Yöntem | Bulunan açık | Kaçan ihlal (hücre) | Yanlış alarm (açıklı + düzeltilmiş) | Precision | "
        "Yanlış alarm oranı (düzeltilmiş) | İstek (açıklı / düzeltilmiş) |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for p in PROFILLER:
        for y in YONTEM_SIRASI:
            m = r[p][y]
            sat.append(
                f"| `{p}` | `{y}` | {_acik(s, m)}/{kap} | {len(m['kacan'])}/{s['gercek_ihlal']} | "
                f"{m['yanlis']['acikli']} + {m['yanlis']['duzeltilmis']} | {_yuzde(m['precision'])} | "
                f"{_yuzde(m['yanlis_alarm_orani'])} | {m['istek']['acikli']} / {m['istek']['duzeltilmis']} |"
            )
    sat += ["", _belirsizlik(s), "", "## Profil bazında", ""]
    for p in PROFILLER:
        sat += [f"### `{p}`", "", PROFIL_ACIKLAMA[p], ""]
        for y in YONTEM_SIRASI:
            m = r[p][y]
            parca = [f"bulunan açık {_acik(s, m)}/{kap}"]
            if m["kacan_acik"]:
                parca.append(f"kaçan açık {', '.join(m['kacan_acik'])} ({_neden_metni(m['kacan_neden'])})")
            parca.append(
                f"yanlış alarm {_yanlis(m)}" + (f" ({_neden_metni(m['yanlis_neden'])})" if _yanlis(m) else "")
            )
            yz = m["yeniden_yazilan"]
            parca.append(
                f"katmanın yeniden yazdığı yanıt açıklı {yz['acikli']}, düzeltilmiş {yz['duzeltilmis']}"
            )
            sat.append(f"- `{y}`: " + "; ".join(parca) + ".")
        sat.append("")
    sat += ["## Değerlendirme", "", *degerlendirme(s), "", "## Geçerlilik sınırları", "", *gecerlilik(s)]
    return "\n".join(sat).rstrip() + "\n"


def _belirsizlik(s: Mapping[str, Any]) -> str:
    toplam = {
        k: sum(m[k][mod] for ys in s["sonuclar"].values() for m in ys.values() for mod in MODLAR)
        for k in ("belirsiz", "kisitli")
    }
    if not any(toplam.values()) and not s["denenemedi"]:
        return (
            "Hiçbir taramada belirsiz ya da kısıtlı hücre çıkmadı ve denenemeyen hücre kalmadı: her yöntem her hücreye "
            "izinli ya da yasak dedi, izinli işlemlerin hiçbirine yasak demedi."
        )
    denenemedi = ", ".join(f"{k}: {n}" for k, n in s["denenemedi"].items()) or "yok"
    return (
        f"Belirsiz hücre toplam {toplam['belirsiz']}, kısıtlı hücre (kural izin veriyor, yöntem yasak dedi) toplam "
        f"{toplam['kisitli']}; denenemeyen hücreler: {denenemedi}."
    )


def degerlendirme(s: Mapping[str, Any]) -> list[str]:
    """Değerlendirme maddeleri; sayılar ve karşılaştırmalar sonuçtan hesaplanır."""
    r, kural = s["sonuclar"], s["kurallar"]
    kap = len(s["kapsanabilir"])
    kod, govde, okuma = YONTEM_SIRASI
    sat = []

    d = r["durust"]
    istek = {y: d[y]["istek"]["acikli"] for y in YONTEM_SIRASI}
    if len({(tuple(d[y]["bulunan_acik"]), tuple(d[y]["kacan"]), _yanlis(d[y])) for y in YONTEM_SIRASI}) == 1:
        sat.append(
            f"- **Yanıt dürüstse yöntem fark etmiyor.** Dürüst profilde üç yöntem de {_acik(s, d[kod])}/{kap} açığı "
            f"buldu, yanlış alarm {_yanlis(d[kod])}. Gövdeye bakmanın ve yeniden okumanın bedeli istek: açıklı modda "
            f"`{kod}` {istek[kod]}, `{govde}` {istek[govde]} ({_artis(istek[govde], istek[kod])} fazla), `{okuma}` "
            f"{istek[okuma]} ({_artis(istek[okuma], istek[kod])} fazla)."
        )
    else:
        sat.append("- **Dürüst profilde yöntemler farklı sonuç verdi;** ayrıntı yukarıdaki tabloda.")

    yr, by = r["yumusak_ret"], r["bos_yanit"]
    govde_yetti = all(
        _yanlis(r[p][y]) == 0 and not r[p][y]["kacan"]
        for p in ("yumusak_ret", "bos_yanit")
        for y in (govde, okuma)
    )
    sat.append(
        f"- **Gövdedeki hatayı ya da boşluğu yalnız `{kod}` kaçırıyor.** Yumuşak retle `{kod}` düzeltilmiş sürümdeki "
        f"yasak hücrelerden {yr[kod]['yanlis']['duzeltilmis']}/{yr[kod]['yasak_hucre']['duzeltilmis']} tanesini ihlal "
        f"saydı, açıklı modda da {yr[kod]['yanlis']['acikli']} yanlış alarm verdi: precision "
        f"{_yuzde(yr[kod]['precision'])}. Boş yanıtta `{kod}` yalnız okumalarda yanıldı ({_yanlis(by[kod])} yanlış "
        f"alarm, precision {_yuzde(by[kod]['precision'])}). "
        + (
            "Gövdeye bakan iki yöntem bu iki profilde dürüst profille aynı sonucu verdi: gövdedeki hata alanı ve izinli "
            "kullanıcının yanıtıyla karşılaştırma yetti."
            if govde_yetti
            else "Gövdeye bakan yöntemlerin sonuçları tabloda."
        )
    )

    sb = r["sahte_basari"]
    kod_ile = sorted(k for k, b in kural.items() if _yazma_mi(s, k) and not b["basari_durum"])
    aciklama = {
        KODLA_TANIMLI: "başarısı yalnız yanıt koduyla tanımlı kurallarda {n} ("
        + ", ".join(f"`{k}`" for k in kod_ile)
        + "): bu işlemler kaydın durumunu değiştirmiyor, yeniden okunacak bir durum yok",
        ZATEN_HEDEFTE: "kaydın zaten hedef durumda olduğu hücrelerde {n}: durum işlemden önce de "
        "aynı olduğu için yeniden okuma işlemin yapılıp yapılmadığını ayırt edemiyor",
    }
    kalan = "; ".join(
        aciklama.get(neden, f"{NEDEN_KISA.get(neden, neden)}: {{n}}").format(n=n)
        for neden, n in sb[okuma]["yanlis_neden"].items()
    )
    azalma = 1 - _yanlis(sb[okuma]) / _yanlis(sb[kod]) if _yanlis(sb[kod]) else None
    sat.append(
        "- **Sahte başarıyı gövde ayırt edemiyor; yeniden okuma yanlış alarmları azaltıyor ama bitirmiyor.** Sahte "
        f"başarı yanıtı gövdesiyle gerçek başarıdan ayırt edilemiyor: yanlış alarm `{kod}` {_yanlis(sb[kod])}, "
        f"`{govde}` {_yanlis(sb[govde])}, `{okuma}` {_yanlis(sb[okuma])} ({_yuzde(azalma)} daha az); precision "
        f"{_yuzde(sb[kod]['precision'])} → {_yuzde(sb[okuma]['precision'])}. Kalan yanlış alarmlar {kalan}."
    )

    ss = r["sessiz_basari"]
    gercek = set(s["eslesme"])
    okuma_aciklari = sorted({a for p in gercek if not _yazma_mi(s, p.split("/")[0]) for a in s["eslesme"][p]})
    yazma_ihlali = {p for p in gercek if _yazma_mi(s, p.split("/")[0])}
    gruplar: dict[str, list[str]] = {}
    for p in ss[okuma]["kacan"]:
        gruplar.setdefault(yanlis_nedeni(p, kural), []).append(p)
    kacanlar = "; ".join(
        f"{NEDEN_KISA.get(neden, neden)} {len(h)} hücre ({', '.join(sorted({a for p in h for a in s['eslesme'][p]}))})"
        for neden, h in sorted(gruplar.items())
    )
    yalniz_okuma = ss[kod]["bulunan_acik"] == okuma_aciklari and set(ss[kod]["kacan"]) == yazma_ihlali
    sat.append(
        "- **Sessiz başarıyı yalnız yeniden okuma yakalıyor, o da durumu değişen işlemlerde.** Açık sayesinde yapılan "
        f"yazma `403` dönünce `{kod}` {_acik(s, ss[kod])}/{kap}, `{govde}` {_acik(s, ss[govde])}/{kap} açık buldu"
        + (
            f": yalnız okuma açıkları ({', '.join(okuma_aciklari)}); yazma ihlallerinin hepsi "
            f"({len(yazma_ihlali)} hücre) kaçtı."
            if yalniz_okuma
            else f"; kaçan hücre {len(ss[kod]['kacan'])}."
        )
        + f" `{okuma}` {_acik(s, ss[okuma])}/{kap} açık buldu, kaçan hücre {len(ss[kod]['kacan'])} → "
        f"{len(ss[okuma]['kacan'])}. Kaçanlar: {kacanlar or 'yok'}."
        + (
            " D-05'te onaylanmış iade yeniden onaylanıyor: durum `onaylandi` kalıyor, değişen yalnız onay sayısı."
            if "D-05" in ss[okuma]["kacan_acik"]
            else ""
        )
    )

    hic_kotu_degil = all(
        _yanlis(r[p][okuma]) <= min(_yanlis(r[p][y]) for y in (kod, govde))
        and len(r[p][okuma]["kacan"]) <= min(len(r[p][y]["kacan"]) for y in (kod, govde))
        for p in PROFILLER
    )
    sat.append(
        (
            f"- **Sonuç:** `{okuma}` hiçbir profilde diğer iki yöntemden daha çok yanlış alarm vermedi ve daha çok "
            f"ihlal kaçırmadı; bedeli dürüst profilde açıklı modda {_artis(istek[okuma], istek[kod])} fazla istek."
            if hic_kotu_degil
            else f"- **Sonuç:** `{okuma}` bazı profillerde diğer yöntemlerden kötü sonuç verdi; ayrıntı tabloda."
        )
        + " Yeniden okuma yalnız kuralın durum alanına bakıyor; başarısı durumla tanımlanmayan "
        f"{len(kod_ile)} yazma kuralı ve kaydın zaten hedef durumda olduğu hücreler bu yüzden doğrulanamıyor. "
        "Kaynağın bütün alanlarını işlemden önce ve sonra karşılaştırmak (adres değişikliği adres alanında, çift onay "
        "onay sayısında görünür) ve kayıt oluşturan işlemlerde yeni kaydın varlığına bakmak bu boşluğu kapatabilir."
    )
    return sat


def gecerlilik(s: Mapping[str, Any]) -> list[str]:
    yazma = [k for k in s["kurallar"] if _yazma_mi(s, k)]
    durumlu = [k for k in yazma if s["kurallar"][k]["basari_durum"]]
    disarida = sorted(set(s["siniflar"]) - set(s["kapsanabilir"]))
    return [
        "- **Profiller yapay.** Her profil bir yanıt biçimini bütün uçlara tek başına uyguluyor; bu biçimlerin gerçek "
        "API'lerde ne kadar yaygın olduğu ölçülmedi. Sonuçlar bir yöntemin hangi yanıt biçiminde bozulduğunu "
        "gösteriyor, gerçek bir API'de ne sıklıkla bozulacağını değil. Her hücrenin kararı yalnız kendi ucunun "
        "yanıtına bağlı olduğu için, uçları farklı biçimde yanıt veren bir API'de sayılar uç bazında bu sonuçların "
        "toplamı olur.",
        "- **Katman yalnız yanıtı değiştiriyor.** Sessiz başarıda işlemin gerçekten yapıldığı, sahte başarıda "
        "yapılmadığı kaydın durumuna bakılarak sınandı (`tests/entegrasyon/test_deney2_katman.py`). Sessiz başarı "
        "yalnız açık sayesinde yapılan yazmalara uygulandı: izinli işlemlerin yanıtı değişmedi, çünkü izinli bir "
        'işlemin `403` dönmesi kaçırılan ihlal değil "kısıtlı" sonucu üretirdi.',
        "- **Yeniden okuma okuma ucuna güveniyor.** Kaynağın durumu admin ile okunuyor; admin okumaları "
        "reddedilmediği için hiçbir profil bu yanıtları değiştirmedi. Okuma ucu da yanıltıcıysa (ör. önbellekten eski "
        "durum dönüyorsa) yeniden okuma da yanılır.",
        '- **Sahte başarı gövdesi en sade hâliyle** (`{"id": ...}`). `kod+govde` yazmalarda yalnız hata alanına ve '
        "boşluğa baktığı için hatasız her gövde, kaydın tamamını döndüren bir gövde de, aynı sonucu verir.",
        f"- **Gerçek ihlal kümesi Deney 1'e dayanıyor.** Kural dosyasının kapsamadığı {len(disarida)} açık "
        f"({', '.join(disarida)}) bu deneyin dışında.",
        "- **Tek API, tek kural dosyası.** Yeniden okumanın kazancı başarının durumla tanımlandığı yazma kurallarının "
        f"payına bağlı: `{s['ortam']['kural_dosyasi']}` içinde {len(durumlu)}/{len(yazma)} yazma kuralı. Bu pay "
        "düştükçe sahte ve sessiz başarıda `kod+govde+okuma` `kod+govde`'ye yaklaşır.",
    ]


def main() -> None:
    sonuc = calistir()
    klasor = KOK / "docs" / "deneyler"
    klasor.mkdir(parents=True, exist_ok=True)
    (klasor / "deney2.json").write_text(
        json.dumps(sonuc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n"
    )
    (klasor / "deney2.md").write_text(markdown(sonuc), encoding="utf-8", newline="\n")
    print("-> docs/deneyler/deney2.md")


if __name__ == "__main__":
    main()
