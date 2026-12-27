"""Deney 3 (T41): ölçeklenme ve CI süresi.

Soru: tarama süresi ve istek sayısı rol, kural (uç) ve durum sayısıyla nasıl büyür; CI'da kaç dakika sürer?

Demo API uygulamanın içinden (ağ olmadan, bellekte SQLite) **düzeltilmiş** modda çalıştırılır ve
``ornekler/deney3/demo-tam.yaml`` (ölçümün yapıldığı, #59 öncesi tam kural seti) ile taranır. İstek
sayıları her çalıştırmada aynıdır; süreler makineye bağlı olduğu için JSON'a yazılmaz. CI süresi,
``radde kapısı`` işinin GitHub'daki ölçülen adım sürelerinden (``CI_OLCUMLERI``) kurulan modelle hesaplanır.

- **Kural sayısı:** her kural tek başına taranır; toplamın tam taramayla aynı olduğu (toplanabilirlik) denetlenir.
- **Rol sayısı:** demo API'nin üç rolü de durum makinesinde gerekli (müşteri oluşturur, satıcı kargolar, admin
  okur ve teslim eder), bu yüzden rol çıkarılamaz. Rol sayısı **sanal rollerle** artırılır: var olan bir rolün
  hesaplarıyla giriş yapan, izinleri de o rolünkiyle aynı olan ek rol. Demo API onu gerçek rol gibi görür;
  düzeltilmiş modda bulgu çıkmaması dönüşümün doğru olduğunu gösterir.

Kullanım (repo kökünden, demo-api bağımlılıkları kurulu):

    python deneyler/deney3.py            # docs/deneyler/deney3.json ve deney3.md'yi yazar

Saf fonksiyonlar (``sanal_rollerle``, ``dogru_uydur``, ``ci_suresi``, ``en_fazla_istek``, ``kapasite``)
tests/test_deney3.py'de.
"""

from __future__ import annotations

import copy
import json
import os
import sys
import time
from collections import Counter
from collections.abc import Mapping
from pathlib import Path
from typing import Any

KOK = Path(__file__).resolve().parents[1]
KURAL_DOSYASI = "ornekler/deney3/demo-tam.yaml"  # #59 öncesi demo-tam.yaml, 294 kombinasyon
HEDEF_DOSYASI = "ornekler/hedef-demo.yaml"
SANAL_KAYNAKLAR = ("musteri", "satici", "admin")  # sırayla kopyalanan roller
ROL_SAYILARI = (3, 4, 5, 6)
# docs/gereksinim-analizi/README.md: "10 dakikalık tarama" hedefi (taslak, ekipçe kesinleşecek).
CI_SINIRI_SN = 600

# GitHub'da "radde kapısı" işinin ölçülen adım süreleri (ubuntu-latest, düzeltilmiş demo API,
# ornekler/kurallar/siparis.yaml: 168 kombinasyon, 1.370 istek, saniyede_istek: 10).
# Kaynak: gh api repos/<repo>/actions/runs/<id>/jobs. "sabit": tarama dışındaki adımların toplamı.
CI_OLCUMLERI: list[dict[str, Any]] = [
    {"calistirma": 51633498751, "olay": "PR #51", "is_sn": 183, "tara_sn": 140},
    {"calistirma": 51634918765, "olay": "PR #51", "is_sn": 182, "tara_sn": 138},
    {"calistirma": 51634150540, "olay": "PR #52 (kırmızı)", "is_sn": 191, "tara_sn": 142},
    {"calistirma": 51643142687, "olay": "main push", "is_sn": 178, "tara_sn": 138},
    {"calistirma": 51645545406, "olay": "PR #58", "is_sn": 185, "tara_sn": 138},
]
CI_ISTEK = 1370
GIRIS = ("POST", "/auth/giris")  # hedef-demo.yaml: kullanıcıların giriş ucu
CI_HIZ = 10

# Yüksek hızlarda CI kapasitesi: .github/workflows/deney3-ci.yml (#62), çalıştırma 51652766010. Kapıyla aynı
# ortam, düzeltilmiş demo API, ornekler/deney3/demo-tam.yaml, --en-az-denenen 100 (üçünde de çıkış 0, 0 bulgu).
# "istek_sn": motorun rapordaki süresiyle gerçek istek/sn; "tara_sn" ve "is_sn" GitHub'ın adım süreleri.
CI_HIZ_OLCUMLERI: list[dict[str, Any]] = [
    {"hiz": 10, "istek": 2530, "tara_sn": 254, "is_sn": 300, "istek_sn": 10.0},
    {"hiz": 50, "istek": 2530, "tara_sn": 58, "is_sn": 102, "istek_sn": 44.5},
    {"hiz": 100, "istek": 2530, "tara_sn": 35, "is_sn": 77, "istek_sn": 74.5},
]
CI_HIZ_CALISTIRMA = 51652766010


# ---------------------------------------------------------------- saf fonksiyonlar


def sanal_ad(kaynak: str, sira: int) -> str:
    return f"{kaynak}_{sira}"


def sanal_rollerle(kural_verisi: Mapping[str, Any], hedef_verisi: Mapping[str, Any], n: int):
    """Rol sayısını ``n``'e çıkaran (kural, hedef) kopyaları.

    Her sanal rol bir kaynak rolün (``SANAL_KAYNAKLAR`` sırasıyla) kopyasıdır: kaynak rolün geçtiği her izin
    koşuluna ve ``sahipler`` eşlemesine eklenir; hedefte kaynak rolün kullanıcılarıyla aynı hesaba giriş yapan
    kullanıcılar alır. Hazırlık (``olustur``, ``oku``, ``gecisler``) kaynak rollerle kalır.
    """
    kural = copy.deepcopy(dict(kural_verisi))
    hedef = copy.deepcopy(dict(hedef_verisi))
    gercek = list(kural["roller"])
    if n < len(gercek):
        raise ValueError(f"rol sayısı {len(gercek)}'ten az olamaz (durum makinesi bu rolleri kullanıyor)")
    eklenecek = []
    for i in range(n - len(gercek)):
        kaynak = SANAL_KAYNAKLAR[i % len(SANAL_KAYNAKLAR)]
        eklenecek.append((kaynak, sanal_ad(kaynak, 2 + i // len(SANAL_KAYNAKLAR))))

    for kaynak, sanal in eklenecek:
        if kaynak not in gercek:
            raise ValueError(f"kural dosyasında '{kaynak}' rolü yok")
        kural["roller"].append(sanal)
        for tanim in kural["kaynaklar"].values():
            if kaynak in tanim.get("sahipler", {}):
                tanim["sahipler"][sanal] = tanim["sahipler"][kaynak]
        for k in kural["kurallar"]:
            kosullar = k["izin"] if isinstance(k["izin"], list) else [k["izin"]]
            for kosul in kosullar:
                roller = kosul["rol"] if isinstance(kosul["rol"], list) else [kosul["rol"]]
                if kaynak in roller:
                    kosul["rol"] = [*roller, sanal]
        for ad, kullanici in list(hedef["kullanicilar"].items()):
            if kullanici["rol"] == kaynak:
                hedef["kullanicilar"][f"{ad}-{sanal}"] = {**copy.deepcopy(kullanici), "rol": sanal}
    return kural, hedef


def dogru_uydur(xs: list[float], ys: list[float]) -> tuple[float, float, float]:
    """En küçük kareler doğrusu ``y = a·x + b``; (a, b, en büyük mutlak artık)."""
    n = len(xs)
    if n < 2:
        raise ValueError("en az iki nokta gerekli")
    ox, oy = sum(xs) / n, sum(ys) / n
    sxx = sum((x - ox) ** 2 for x in xs)
    if sxx == 0:
        raise ValueError("x değerleri aynı")
    a = sum((x - ox) * (y - oy) for x, y in zip(xs, ys, strict=True)) / sxx
    b = oy - a * ox
    return a, b, max(abs(y - (a * x + b)) for x, y in zip(xs, ys, strict=True))


def ci_sabiti(olcumler: list[Mapping[str, Any]]) -> dict[str, float]:
    """CI ölçümlerinden: tarama dışı sabit süre ve hız sınırlı rejimde istek başına süre."""
    sabitler = [o["is_sn"] - o["tara_sn"] for o in olcumler]
    istek_basi = [o["tara_sn"] / CI_ISTEK for o in olcumler]
    return {
        "sabit_sn": round(max(sabitler)),  # en kötü durum: kapının süresini düşük göstermesin
        "sabit_sn_ort": round(sum(sabitler) / len(sabitler), 1),
        "istek_basi_sn": round(max(istek_basi), 4),
        "hiz_sinirli_istek_basi_sn": 1 / CI_HIZ,
    }


def ci_suresi(istek: int, sabit_sn: float, istek_basi_sn: float) -> float:
    """``radde kapısı`` işinin süresi (sn): tarama dışı adımlar + istek × istek başına süre."""
    return sabit_sn + istek * istek_basi_sn


def kapasite(olcumler: list[Mapping[str, Any]], sabit_sn: float, sinir_sn: float) -> list[dict[str, Any]]:
    """Her hız için gerçek istek/sn ile sınırda sığan en çok istek ve hız sınırına göre verim (%)."""
    return [
        {
            **o,
            "verim": round(100 * o["istek_sn"] / o["hiz"]),
            "en_fazla_istek": en_fazla_istek(sinir_sn, sabit_sn, 1 / o["istek_sn"]),
        }
        for o in olcumler
    ]


def en_fazla_istek(sinir_sn: float, sabit_sn: float, istek_basi_sn: float) -> int:
    """İşin ``sinir_sn`` içinde bitmesi için taramanın atabileceği en çok istek."""
    return max(0, int((sinir_sn - sabit_sn) / istek_basi_sn))


# ---------------------------------------------------------------- çalıştırma


def _demo_ortami() -> dict[str, str]:
    kullanicilar = ("musteri1", "musteri2", "satici1", "satici2", "admin1", "admin2")
    parolalar = {f"{a.upper()}_PAROLA": f"{a}-deney3" for a in kullanicilar}
    os.environ.update(parolalar)
    os.environ.update(
        {
            "RADDE_DB_URL": "sqlite://",
            "RADDE_DEMO": "1",
            "RADDE_DEMO_MOD": "duzeltilmis",
            "RADDE_JWT_ANAHTARI": "deney3-yerel-imza-anahtari-0123456789abcdef",
        }
    )
    os.environ.pop("RADDE_DEMO_ACIKLAR", None)
    sys.path.insert(0, str(KOK / "demo-api"))
    return parolalar


def _ozet(r: Mapping[str, Any], sure: float) -> dict[str, Any]:
    sonuclar = Counter(h["sonuc"] for h in r["harita"])
    return {
        "kombinasyon": len(r["harita"]),
        "istek": r["tarama"]["istek_sayisi"],
        "bulgu": len(r["bulgular"]),
        "denenemedi": sonuclar.get("denenemedi", 0),
        "uyumlu": sonuclar.get("uyumlu", 0),
        "_sure": sure,  # yalnızca ekran çıktısı için; JSON'a yazılmaz
    }


def calistir() -> dict[str, Any]:
    import yaml

    parolalar = _demo_ortami()
    from app.main import app  # (ortam ayarlandıktan sonra)
    from fastapi.testclient import TestClient

    from radde import __version__
    from radde.istemci import Istemci
    from radde.karsilastir import VARSAYILAN_YONTEM, YONTEMLER, karar_fonksiyonu
    from radde.kural import ayristir as kural_ayristir
    from radde.oturum import Oturumlar
    from radde.yapilandirma import ayristir as hedef_ayristir
    from radde.yurutucu import tara

    kural_verisi = yaml.safe_load((KOK / KURAL_DOSYASI).read_text(encoding="utf-8"))
    hedef_verisi = yaml.safe_load((KOK / HEDEF_DOSYASI).read_text(encoding="utf-8"))

    with TestClient(app, base_url="http://localhost:8000") as c:

        def tarama(kv: Mapping[str, Any], hv: Mapping[str, Any]) -> dict[str, Any]:
            kurallar = kural_ayristir(kv)
            yap = hedef_ayristir(hv, ortam=parolalar, roller=kurallar.roller)
            o = Oturumlar(Istemci(yap.hedef, istemci=c, uyku=lambda _: None), yap)
            basla = time.monotonic()
            r = tara(
                kurallar,
                o,
                kural_dosyasi=KURAL_DOSYASI,
                karar=karar_fonksiyonu(VARSAYILAN_YONTEM, kurallar, o),
                karsilastirma_yontemi=YONTEMLER[VARSAYILAN_YONTEM],
            )
            s = _ozet(r, time.monotonic() - basla)
            s["giris"] = sum(1 for k in o.istemci.kayitlar if (k.metot, k.yol) == GIRIS)
            print(f"  {s['kombinasyon']} kombinasyon, {s['istek']} istek, {s['bulgu']} bulgu", flush=True)
            return s

        print("Rol sayısı:", flush=True)
        roller = []
        for n in ROL_SAYILARI:
            kv, hv = sanal_rollerle(kural_verisi, hedef_verisi, n)
            roller.append({"rol": n, "roller": list(kv["roller"]), **tarama(kv, hv)})

        print("Kural başına:", flush=True)
        kurallar = []
        for k in kural_verisi["kurallar"]:
            kv = {**copy.deepcopy(kural_verisi), "kurallar": [copy.deepcopy(k)]}
            durum = len(kural_verisi["kaynaklar"][k["kaynak"]]["durumlar"])
            kurallar.append(
                {
                    "kural": f"{k['kaynak']}.{k['islem']}",
                    "uc": k["uc"],
                    "durum": durum,
                    **tarama(kv, hedef_verisi),
                }
            )

    tam = roller[0]
    toplam_istek = sum(k["istek"] - k["giris"] for k in kurallar) + tam["giris"]
    a, b, artik = dogru_uydur([r["kombinasyon"] for r in roller], [r["istek"] for r in roller])
    ci = ci_sabiti(CI_OLCUMLERI)
    sonuc = {
        "radde": __version__,
        "kurallar": KURAL_DOSYASI,
        "mod": "duzeltilmis",
        "yontem": VARSAYILAN_YONTEM,
        "rol_sayisi": [{k: v for k, v in r.items() if not k.startswith("_")} for r in roller],
        "kural_basina": [{k: v for k, v in r.items() if not k.startswith("_")} for r in kurallar],
        "toplanabilirlik": {
            "kural_basina_toplam_istek": toplam_istek,
            "tam_tarama_istek": tam["istek"],
            "esit": toplam_istek == tam["istek"],
        },
        "dogru": {"istek_kombinasyon": round(a, 3), "sabit": round(b, 1), "en_buyuk_artik": round(artik, 1)},
        "ci": {
            **ci,
            "olcumler": CI_OLCUMLERI,
            "istek": CI_ISTEK,
            "hiz": CI_HIZ,
            "sinir_sn": CI_SINIRI_SN,
            "en_fazla_istek": en_fazla_istek(CI_SINIRI_SN, ci["sabit_sn"], ci["istek_basi_sn"]),
            "hiz_calistirma": CI_HIZ_CALISTIRMA,
            "kapasite": kapasite(CI_HIZ_OLCUMLERI, ci["sabit_sn"], CI_SINIRI_SN),
        },
    }
    print("Süreler (uygulamanın içinden, bu makine; JSON'a yazılmaz):")
    for r in roller:
        print(f"  {r['rol']} rol: {r['_sure']:.1f} sn, {r['istek'] / r['_sure']:.0f} istek/sn")
    return sonuc


# ---------------------------------------------------------------- rapor


def _sayi(x: float) -> str:
    return f"{x:,.0f}".replace(",", ".")


def _ondalik(x: float, basamak: int = 1) -> str:
    """Türkçe ondalık: virgülle (binlik ayırıcı nokta olduğu için "8.60" 860 diye okunmasın)."""
    return f"{x:.{basamak}f}".replace(".", ",")


def _dk(sn: float) -> str:
    return f"{int(sn // 60)} dk {int(round(sn % 60)):02d} sn"


def markdown(s: Mapping[str, Any]) -> str:
    ci = s["ci"]
    sabit, ib = ci["sabit_sn"], ci["istek_basi_sn"]
    d = s["dogru"]
    tam = s["rol_sayisi"][0]
    rol_basi_komb = s["rol_sayisi"][1]["kombinasyon"] - tam["kombinasyon"]
    satirlar = [
        "# Deney 3: ölçeklenme ve CI süresi (T41)",
        "",
        "> `python deneyler/deney3.py` ile üretildi; elle düzenlemeyin.",
        "",
        f"**Ortam:** radde {s['radde']} · kurallar `{s['kurallar']}` · demo API düzeltilmiş mod, uygulamanın içinden "
        f"(bellekte SQLite) · yöntem `{s['yontem']}` · istek sayıları her çalıştırmada aynı · CI süreleri "
        "GitHub'da ölçülen `radde kapısı` adımlarından.",
        "",
        "## Sonuç",
        "",
        f"- İstek sayısı kombinasyon sayısıyla **doğrusal**: kombinasyon başına **{_ondalik(d['istek_kombinasyon'], 2)}** istek "
        f"(rol serisinde en büyük artık {_ondalik(d['en_buyuk_artik'])} istek). Kombinasyon = Σ kural × rol × 2 sahiplik × "
        "kaynağın durum sayısı.",
        f"- Bu kural dosyasında her rol **{rol_basi_komb}** kombinasyon, yaklaşık "
        f"**{_sayi(rol_basi_komb * d['istek_kombinasyon'])}** istek ekliyor.",
        f"- CI'da hız sınırı (`saniyede_istek: {ci['hiz']}`) belirleyici: tarama süresi ≈ istek / {ci['hiz']}. "
        f"`radde kapısı` işi = {sabit} sn sabit + istek × {_ondalik(ib, 3)} sn.",
        f"- 10 dakika sınırında tarama en çok **{_sayi(ci['en_fazla_istek'])}** istek atabilir "
        f"(≈ {_sayi(ci['en_fazla_istek'] / d['istek_kombinasyon'])} kombinasyon).",
        f"- Hız sınırı {max(ci['kapasite'], key=lambda k: k['hiz'])['hiz']}'e çıkarılınca CI'daki gerçek hız "
        f"{_ondalik(max(ci['kapasite'], key=lambda k: k['hiz'])['istek_sn'])} istek/sn'de kalıyor (motor ve demo API "
        f"aynı runner'da); tam kural dosyasının kapı işi {_dk(max(ci['kapasite'], key=lambda k: k['hiz'])['is_sn'])}.",
        "",
        "## Rol sayısı",
        "",
        "Demo API'nin üç rolü de durum makinesinde gerekli (müşteri oluşturur, satıcı kargolar, admin okur ve teslim "
        "eder), bu yüzden 2 rollü tarama demo API'de kurulamaz; 2 rol satırı doğrudan **hesaplanmıştır**. 4–6 rol, "
        "var olan bir rolün hesaplarıyla giriş yapan ve izinleri o rolle aynı olan **sanal rollerle** ölçüldü. "
        "Düzeltilmiş modda 0 bulgu ve 0 denenemeyen hücre, sanal rollerin doğru kurulduğunu gösterir.",
        "",
        "Her rol aynı sayıda kombinasyon ekliyor ama istek artışı role göre biraz değişiyor. Varsayılan yöntemde "
        "okuma işleminin başarılı yanıtı, aynı isteğin izinli bir kullanıcıdaki yanıtıyla karşılaştırılır (bir ek "
        "istek); admin daha çok kaydı okuyabildiği için bu karşılaştırmadan daha çok yapar.",
        "",
        "| Rol | Roller | Kombinasyon | İstek | Bir önceki satırdan fark | Bulgu | Denenemedi | CI işi (tahmin) |",
        "|---|---|---|---|---|---|---|---|",
    ]
    iki_komb = tam["kombinasyon"] - rol_basi_komb
    iki_istek = d["istek_kombinasyon"] * iki_komb + d["sabit"]
    satirlar.append(
        f"| 2 (hesap) | — | {iki_komb} | ≈ {_sayi(iki_istek)} | — | — | — | {_dk(ci_suresi(iki_istek, sabit, ib))} |"
    )
    onceki = None
    for r in s["rol_sayisi"]:
        fark = "—" if onceki is None else f"+{_sayi(r['istek'] - onceki)}"
        onceki = r["istek"]
        satirlar.append(
            f"| {r['rol']} | {', '.join(r['roller'])} | {r['kombinasyon']} | {_sayi(r['istek'])} | {fark} | "
            f"{r['bulgu']} | {r['denenemedi']} | {_dk(ci_suresi(r['istek'], sabit, ib))} |"
        )
    t = s["toplanabilirlik"]
    satirlar += [
        "",
        "## Kural (uç) sayısı",
        "",
        "Bu kural dosyasında her kural ayrı bir uçtur; uç sayısı kural sayısına eşit. Her kural **tek başına** "
        "tarandı. Hücreler birbirinden bağımsız (her hücreden önce sıfırlama), bu yüzden süre kurallar üzerinden "
        "toplanır: kural başına istek toplamı (girişler bir kez sayılarak) "
        f"**{_sayi(t['kural_basina_toplam_istek'])}**, tam tarama **{_sayi(t['tam_tarama_istek'])}**"
        f" ({'eşit' if t['esit'] else 'farklı'}).",
        "",
        "Kuralın maliyetini uç sayısından çok **kaynağın durum sayısı** ve durumun **hazırlık derinliği** belirler: "
        "her hücrede kaynak sıfırdan oluşturulup istenen duruma getirilir (her geçiş bir istek ve bir doğrulama "
        "okuması). İade kuralları siparişi önce teslim edilmiş duruma getirdiği için en pahalılarıdır.",
        "",
        "| Kural | Uç | Durum | Kombinasyon | İstek | İstek / kombinasyon | Birikimli istek |",
        "|---|---|---|---|---|---|---|",
    ]
    birikimli = 0
    for i, k in enumerate(s["kural_basina"]):
        birikimli += k["istek"] - (k["giris"] if i else 0)
        satirlar.append(
            f"| `{k['kural']}` | `{k['uc']}` | {k['durum']} | {k['kombinasyon']} | {_sayi(k['istek'])} | "
            f"{_ondalik(k['istek'] / k['kombinasyon'])} | {_sayi(birikimli)} |"
        )
    satirlar += [
        "",
        "## CI süresi",
        "",
        f"`radde kapısı` işinin ölçülen adım süreleri (`ornekler/kurallar/siparis.yaml`, {_sayi(ci['istek'])} istek, "
        f"`saniyede_istek: {ci['hiz']}`, `ubuntu-latest`):",
        "",
        "| Çalıştırma | Olay | Tarama | İş toplamı | Tarama dışı |",
        "|---|---|---|---|---|",
    ]
    for o in ci["olcumler"]:
        satirlar.append(
            f"| {o['calistirma']} | {o['olay']} | {o['tara_sn']} sn | {o['is_sn']} sn | {o['is_sn'] - o['tara_sn']} sn |"
        )
    satirlar += [
        "",
        f"Tarama {_sayi(ci['istek'])} istekte {min(o['tara_sn'] for o in ci['olcumler'])}–"
        f"{max(o['tara_sn'] for o in ci['olcumler'])} sn sürüyor: hız sınırının verdiği "
        f"{_sayi(ci['istek'] / ci['hiz'])} sn'nin hemen üstünde, yani CI'da süreyi motor ya da demo API değil "
        f"**hız sınırı** belirliyor. Model: iş = {sabit} sn (tarama dışı adımların en kötüsü; ortalama "
        f"{_ondalik(ci['sabit_sn_ort'])} sn) + istek × {_ondalik(ib, 4)} sn (ölçülen en yavaş istek başı süre).",
        "",
        "### Yüksek hızlarda CI kapasitesi",
        "",
        f"Tam kural dosyası CI'da üç hız sınırında tarandı (`.github/workflows/deney3-ci.yml`, çalıştırma "
        f"{ci['hiz_calistirma']}; düzeltilmiş demo API, `--en-az-denenen 100`, üçünde de çıkış `0`):",
        "",
        "| `saniyede_istek` | İstek | Gerçek istek/sn | Verim | Tarama | İş toplamı | 10 dakikada en çok istek |",
        "|---|---|---|---|---|---|---|",
    ]
    for k in ci["kapasite"]:
        satirlar.append(
            f"| {k['hiz']} | {_sayi(k['istek'])} | {_ondalik(k['istek_sn'])} | %{k['verim']} | {k['tara_sn']} sn | "
            f"{_dk(k['is_sn'])} | {_sayi(k['en_fazla_istek'])} |"
        )
    on = next(k for k in ci["kapasite"] if k["hiz"] == ci["hiz"])
    yuz = max(ci["kapasite"], key=lambda k: k["hiz"])
    tahmin = ci_suresi(on["istek"], sabit, ib)
    sigan = [r for r in s["rol_sayisi"] if ci_suresi(r["istek"], sabit, ib) <= ci["sinir_sn"]]
    en_buyuk = max(sigan, key=lambda r: r["rol"], default=None)
    if en_buyuk:
        pay = round(ci["sinir_sn"] - ci_suresi(en_buyuk["istek"], sabit, ib))
        sigma = f"{en_buyuk['rol']} role kadar sığıyor ({en_buyuk['rol']} rolde pay {pay} sn)"
    else:
        sigma = "ölçülen hiçbir rol sayısıyla sığmıyor"
    satirlar += [
        "",
        f"Sınır sütunu her hızın kendi gerçek istek/sn'sinden ve {sabit} sn sabitten hesaplandı. Özetteki "
        f"{_sayi(ci['en_fazla_istek'])} istek ise kapının beş çalıştırmasının en yavaş istek başı süresinden "
        "(ihtiyatlı) geliyor.",
        "",
        f"- **Model doğrulandı:** {ci['hiz']} istek/sn'de {_sayi(on['istek'])} istek için model {_dk(tahmin)} "
        f"diyor, ölçülen iş {_dk(on['is_sn'])} (model {round(tahmin - on['is_sn'])} sn ihtiyatlı).",
        f"- **Yüksek hızda sınırı motor ve demo API koyuyor:** {yuz['hiz']} istek/sn istendiğinde gerçek hız "
        f"{_ondalik(yuz['istek_sn'])} istek/sn (%{yuz['verim']}). İkisi aynı runner'da çalışıyor; her istek "
        "sırayla atılıyor.",
        "",
        "## Tartışma: 10 dakika kabul edilebilir mi?",
        "",
        f"- Ölçüm sırasında kapı `siparis.yaml` ile {_sayi(ci['istek'])} istek atıyordu, işi en çok "
        f"{_dk(max(o['is_sn'] for o in ci['olcumler']))} sürdü; tam kural dosyası "
        f"({_sayi(tam['istek'])} istek) **{_dk(ci_suresi(tam['istek'], sabit, ib))}**. İkisi de sınırın içinde.",
        f"- Sınır, hız {ci['hiz']} istek/sn'de **{_sayi(ci['en_fazla_istek'])}** istek. Bu kural dosyasıyla "
        f"{sigma}; daha büyük API'lerde kural sayısı ve durum derinliği büyüdükçe sınır aşılır.",
        f"- En büyük kaldıraç `saniyede_istek`: {ci['hiz']} → {yuz['hiz']} tam kural dosyasının kapı işini "
        f"{_dk(on['is_sn'])}'den **{_dk(yuz['is_sn'])}**'ye indiriyor; 10 dakikaya sığan istek "
        f"{_sayi(on['en_fazla_istek'])}'den **{_sayi(yuz['en_fazla_istek'])}**'e çıkıyor. Bu yalnızca hedef "
        "CI'daki yerel demo API olduğunda yapılmalı; gerçek (paylaşılan) ortamlarda hız düşük tutulur ve süre "
        "hız sınırıyla belirlenir.",
        "- Kombinasyon sayısı kural, rol, sahiplik ve durum sayılarının çarpımı olduğu için, sınıra yaklaşan "
        "projelerde PR'da yalnızca değişen kaynağın kurallarını, `main`'de tam dosyayı taramak (ve `--yalniz-yeni` ile eski bulguları ayırmak) "
        "makul bir bölüştürme.",
        "",
        "## Geçerlilik sınırları",
        "",
        "- Sanal roller kopyaladıkları rolle aynı izinlere sahip. Kararın istek sayısı izinlere bağlı: yazma "
        "işlemlerinde durum her seferinde yeniden okunur, okuma işlemlerinde başarılı yanıt izinli bir kullanıcının "
        "yanıtıyla karşılaştırılır. Farklı izinleri olan gerçek bir rol bu yüzden birkaç istek farklı ekleyebilir; "
        "kombinasyon başına istek bir **ortalama**dır.",
        "- İstek sayıları uygulamanın içinden ölçüldü. `radde tara` komutu taramadan önce bütün kullanıcıları giriş "
        "yaptırdığı için (T37) ağ üzerinden bir giriş isteği fazla atar (CI'da 2.530, burada 2.529); süre farkı "
        "ihmal edilebilir.",
        "- CI süreleri tek bir runner türünden (`ubuntu-latest`), her hız için tek çalıştırmadan; runner'lar "
        "arasında birkaç saniyelik oynama var (kapının beş çalıştırmasında tarama 138–142 sn).",
    ]
    return "\n".join(satirlar) + "\n"


def main() -> None:
    sonuc = calistir()
    klasor = KOK / "docs" / "deneyler"
    klasor.mkdir(parents=True, exist_ok=True)
    (klasor / "deney3.json").write_text(
        json.dumps(sonuc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n"
    )
    (klasor / "deney3.md").write_text(markdown(sonuc), encoding="utf-8", newline="\n")
    print("-> docs/deneyler/deney3.md")


if __name__ == "__main__":
    main()
