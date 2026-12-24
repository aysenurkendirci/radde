"""JSON rapor üretimi ve maskeleme (T28).

Yürütücünün (T21) çıktısından ``radde/rapor.schema.json`` şemasına uyan ``rapor.json`` üretir.

Yürütücü şunları verir:

- ``gercekler``: her harita hücresinin parmak izi -> ``True`` (izinli), ``False`` (yasak) ya da
  ``None`` (denenemedi). Kural setindeki **her** kombinasyon bulunmalıdır. Kural izinli derken API
  reddettiyse hücre ``kisitli`` olur; güvenlik açığı değildir, bulgu listesine girmez (K-04).
  Karşılaştırıcı karar veremediyse değer ``"belirsiz"`` olur; hücre ``belirsiz``, bulgu sayılmaz.
- ``aciklamalar`` (isteğe bağlı): parmak izi -> hücrenin ``aciklama`` alanı (ör. denenemedi nedeni).
- ``kanitlar``: her bulgunun parmak izi -> ``Kanit`` (ihlal isteği, yanıt, yeniden okuma, en kısa yol,
  yeniden üretme komutu). Bulgusu olmayan hücrelerin kanıtları yok sayılır.

Gizli bilgi raporda hiç yer almaz (sozlesmeler.md, K-04):

1. ``Authorization`` başlığı her zaman ``Bearer $TOKEN_<KULLANICI>`` yazılır; ``Cookie``,
   ``Set-Cookie`` ve benzerleri ``***`` olur.
2. Gövdelerde ``token``, ``parola``, ``password`` gibi alanların değeri ``***`` olur.
3. Raporun **her** metninde JWT'ye benzeyen değerler, ``Bearer``/``Basic`` ardından gelen opak
   token'lar (``$TOKEN_<KULLANICI>`` değişkeni dışında) ve yürütücünün verdiği gizli değerler
   (gerçek token'lar, parolalar) ``***`` olur. ``gizliler`` verilmese de ilk ikisi yakalanır.
4. ``yaz()`` dosyaya yazmadan önce raporu yeniden tarar; gizli bilgi kalmışsa yazmaz.
"""

from __future__ import annotations

import json
import re
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import Path
from typing import Any

from radde import __version__
from radde.bulgu import Bulgu, bulgular, kombinasyon_parmak_izi, sonuc
from radde.harita import tum_kombinasyonlar
from radde.kural import KuralSeti
from radde.yoksay import YoksayKaydi, eslestir

SEMA_SURUMU = 1
BELIRSIZ = "belirsiz"
KARSILASTIRMA_YONTEMLERI = ("durum_kodu", "govde_farki", "yeniden_okuma")
MASKE = "***"

_JWT = re.compile(r"eyJ[A-Za-z0-9_-]{4,}\.[A-Za-z0-9_-]{4,}\.[A-Za-z0-9_-]*")
# "Bearer <opak-token>" ve "Basic <base64>": değişken ($TOKEN_X, ${TOKEN_X}) ve maske (***) hariç.
_YETKI_DEGERI = re.compile(
    r"\b(Bearer(?=\s)|Basic(?=\s+[A-Za-z0-9+/]{8,}={0,2}(?![A-Za-z0-9+/=])))(\s+)"
    r"(?!\$\{?TOKEN_[A-Z0-9_]+\b)(?!\*\*\*)([^\s\"'`\\,;)}\]]+)",
    re.IGNORECASE,
)
_GIZLI_BASLIKLAR = {"cookie", "set-cookie", "proxy-authorization", "x-api-key", "x-auth-token"}
_GIZLI_ALANLAR = {
    "token",
    "access_token",
    "refresh_token",
    "id_token",
    "parola",
    "sifre",
    "şifre",
    "password",
    "passwd",
    "secret",
    "api_key",
    "apikey",
    "authorization",
    "cookie",
}
_EN_KISA_GIZLI = 4  # daha kısa "gizli" değerler (ör. "1") her yerde eşleşip raporu bozardı


class RaporHatasi(ValueError):
    """Yürütücü çıktısı sözleşmeye uymuyor ya da raporda gizli bilgi kaldı."""


# ---------------------------------------------------------------- yürütücü çıktısı


@dataclass(frozen=True)
class Tarama:
    hedef: str
    openapi: str
    kural_dosyasi: str
    baslangic: datetime  # saat dilimli olmalı
    sure_sn: float
    istek_sayisi: int
    karsilastirma_yontemi: str
    kullanicilar: dict[str, str]  # test kullanıcısı -> rol


@dataclass(frozen=True)
class Istek:
    metot: str
    yol: str
    kullanici: str
    basliklar: dict[str, str] = field(default_factory=dict)
    govde: Any = None  # None: gövde yok


@dataclass(frozen=True)
class Yanit:
    kod: int
    govde: Any = None


@dataclass(frozen=True)
class Dogrulama:
    istek: Istek
    once: str
    sonra: str


@dataclass(frozen=True)
class Adim:
    islem: str
    uc: str
    kullanici: str
    ihlal: bool = False


@dataclass(frozen=True)
class Kanit:
    istek: Istek
    yanit: Yanit
    en_kisa_yol: tuple[Adim, ...]
    yeniden_uretme: str
    dogrulama: Dogrulama | None = None


# ---------------------------------------------------------------- maskeleme


def token_degiskeni(kullanici: str) -> str:
    """``musteri1`` -> ``TOKEN_MUSTERI1``; harf, rakam ve ``_`` dışındakiler ``_`` olur."""
    return "TOKEN_" + re.sub(r"[^A-Z0-9_]", "_", kullanici.upper())


def _metni_temizle(metin: str, gizliler: tuple[str, ...]) -> str:
    for g in gizliler:
        metin = metin.replace(g, MASKE)
    metin = _JWT.sub(MASKE, metin)
    return _YETKI_DEGERI.sub(lambda m: f"{m.group(1)}{m.group(2)}{MASKE}", metin)


def _temizle(deger: Any, gizliler: tuple[str, ...]) -> Any:
    """Tüm metinlerde gizli değerleri ve JWT benzerlerini maskeler (anahtarlar dahil)."""
    if isinstance(deger, str):
        return _metni_temizle(deger, gizliler)
    if isinstance(deger, dict):
        return {_temizle(k, gizliler): _temizle(v, gizliler) for k, v in deger.items()}
    if isinstance(deger, list | tuple):
        return [_temizle(v, gizliler) for v in deger]
    return deger


def govde_maskele(govde: Any) -> Any:
    """Gövdedeki gizli alanların değerini ``***`` yapar (iç içe nesne ve listeler dahil)."""
    if isinstance(govde, dict):
        return {
            k: (MASKE if isinstance(k, str) and k.lower() in _GIZLI_ALANLAR else govde_maskele(v))
            for k, v in govde.items()
        }
    if isinstance(govde, list):
        return [govde_maskele(v) for v in govde]
    return govde


def basliklari_maskele(basliklar: Mapping[str, str], kullanici: str) -> dict[str, str]:
    cikti: dict[str, str] = {}
    for ad, deger in basliklar.items():
        kucuk = ad.lower()
        if kucuk == "authorization":
            cikti["Authorization"] = f"Bearer ${token_degiskeni(kullanici)}"
        elif kucuk in _GIZLI_BASLIKLAR:
            cikti[ad] = MASKE
        else:
            cikti[ad] = deger
    return cikti


def gizli_bilgi_kaldi_mi(rapor: Any, gizliler: Iterable[str] = ()) -> list[str]:
    """Raporda kalan gizli bilgilerin yerleri (boşsa temiz). ``Bearer $TOKEN_...`` gizli sayılmaz."""
    gizliler = tuple(g for g in gizliler if len(g) >= _EN_KISA_GIZLI)
    yerler: list[str] = []

    def gez(d: Any, yer: str) -> None:
        if isinstance(d, str):
            if _JWT.search(d) or _YETKI_DEGERI.search(d) or any(g in d for g in gizliler):
                yerler.append(yer)
        elif isinstance(d, dict):
            for k, v in d.items():
                gez(k, f"{yer}.<anahtar>")
                gez(v, f"{yer}.{k}")
        elif isinstance(d, list):
            for i, v in enumerate(d):
                gez(v, f"{yer}[{i}]")

    gez(rapor, "$")
    return yerler


# ---------------------------------------------------------------- rapor


def _karar(izinli: bool | None) -> str | None:
    return None if izinli is None else ("izinli" if izinli else "yasak")


def _istek(i: Istek) -> dict[str, Any]:
    alan: dict[str, Any] = {"metot": i.metot.upper(), "yol": i.yol, "kullanici": i.kullanici}
    if i.basliklar:
        alan["basliklar"] = basliklari_maskele(i.basliklar, i.kullanici)
    if i.govde is not None:
        alan["govde"] = govde_maskele(i.govde)
    return alan


def _yanit(y: Yanit) -> dict[str, Any]:
    alan: dict[str, Any] = {"kod": y.kod}
    if y.govde is not None:
        alan["govde"] = govde_maskele(y.govde)
    return alan


def _tarama(t: Tarama, kurallar: KuralSeti) -> dict[str, Any]:
    if t.karsilastirma_yontemi not in KARSILASTIRMA_YONTEMLERI:
        raise RaporHatasi(
            f"karsilastirma_yontemi şunlardan biri olmalı: {', '.join(KARSILASTIRMA_YONTEMLERI)}"
        )
    if t.baslangic.tzinfo is None:
        raise RaporHatasi("tarama.baslangic saat dilimli olmalı (ör. datetime.now().astimezone())")
    tanimsiz = sorted({r for r in t.kullanicilar.values() if r not in kurallar.roller})
    if tanimsiz:
        raise RaporHatasi(f"tarama.kullanicilar: kural setinde tanımsız rol(ler): {', '.join(tanimsiz)}")
    return {
        "hedef": t.hedef,
        "openapi": t.openapi,
        "kural_dosyasi": t.kural_dosyasi,
        "baslangic": t.baslangic.isoformat(),
        "sure_sn": t.sure_sn,
        "istek_sayisi": t.istek_sayisi,
        "motor_surumu": f"radde {__version__}",
        "karsilastirma_yontemi": t.karsilastirma_yontemi,
        "kullanicilar": dict(t.kullanicilar),
    }


def _kanit_denetle(b: Bulgu, k: Kanit, kullanicilar: Mapping[str, str]) -> None:
    yer = f"kanitlar[{b.parmak_izi}]"
    for kim in [k.istek.kullanici, *(a.kullanici for a in k.en_kisa_yol)] + (
        [k.dogrulama.istek.kullanici] if k.dogrulama else []
    ):
        if kim not in kullanicilar:
            raise RaporHatasi(f"{yer}: tarama.kullanicilar içinde olmayan kullanıcı '{kim}'")
    if kullanicilar[k.istek.kullanici] != b.rol:
        raise RaporHatasi(
            f"{yer}: ihlal isteğini yapan '{k.istek.kullanici}' ({kullanicilar[k.istek.kullanici]}) "
            f"bulgunun rolünde ({b.rol}) değil"
        )
    if not k.en_kisa_yol:
        raise RaporHatasi(f"{yer}: en kısa yol boş olamaz")
    ihlaller = [i for i, a in enumerate(k.en_kisa_yol) if a.ihlal]
    if ihlaller != [len(k.en_kisa_yol) - 1]:
        raise RaporHatasi(f"{yer}: en kısa yolda yalnızca son adım ihlal olarak işaretlenmeli")


def _bulgu(b: Bulgu, k: Kanit, yoksay: YoksayKaydi | None, kullanicilar: Mapping[str, str]) -> dict[str, Any]:
    _kanit_denetle(b, k, kullanicilar)
    kanit: dict[str, Any] = {"istek": _istek(k.istek), "yanit": _yanit(k.yanit)}
    if k.dogrulama is not None:
        kanit["dogrulama"] = {
            "istek": _istek(k.dogrulama.istek),
            "once": k.dogrulama.once,
            "sonra": k.dogrulama.sonra,
        }
    yol = []
    for sira, a in enumerate(k.en_kisa_yol, start=1):
        adim: dict[str, Any] = {"sira": sira, "islem": a.islem, "uc": a.uc, "kullanici": a.kullanici}
        if a.ihlal:
            adim["ihlal"] = True
        yol.append(adim)
    alan: dict[str, Any] = {
        "parmak_izi": b.parmak_izi,
        "sinif": b.sinif,
        "risk": b.risk,
        "kural": b.kural,
        "rol": b.rol,
        "sahip": b.sahip,
        "durum": b.durum,
        "beklenen": "yasak",  # bulgu yalnızca fazla yetkidir (K-04)
        "gercek": "izinli",
        "kanit": kanit,
        "en_kisa_yol": yol,
        "yeniden_uretme": k.yeniden_uretme,
        "yok_sayildi": yoksay is not None,
    }
    if yoksay is not None:
        alan["yok_sayma"] = yoksay.rapor_alani()
    return alan


def _kisalt(adlar: Iterable[str], en_cok: int = 3) -> str:
    adlar = sorted(adlar)
    ek = f" (+{len(adlar) - en_cok})" if len(adlar) > en_cok else ""
    return ", ".join(adlar[:en_cok]) + ek


def rapor_olustur(
    kurallar: KuralSeti,
    tarama: Tarama,
    gercekler: Mapping[str, bool | None],
    kanitlar: Mapping[str, Kanit],
    yoksay: Iterable[YoksayKaydi] = (),
    bugun: date | None = None,
    gizliler: Iterable[str] = (),
    aciklamalar: Mapping[str, str] | None = None,
) -> dict[str, Any]:
    """Şemaya uyan rapor sözlüğü. Sözleşme bozuksa ``RaporHatasi``.

    ``gizliler``: taramada kullanılan gerçek token ve parolalar; raporun hiçbir yerinde geçmemeleri
    sağlanır.
    """
    gizliler = tuple(sorted({g for g in gizliler if len(g) >= _EN_KISA_GIZLI}, key=len, reverse=True))
    # Gizli değer bir ad içinde geçiyorsa (ör. parola "admin", kullanıcı "admin1") maskeleme raporun
    # yapısını bozar; sessizce bozmaktansa durulur.
    adlar = {*kurallar.roller, *(k.ad for k in kurallar.kurallar), *tarama.kullanicilar}
    adlar |= {d for durumlar in kurallar.kaynaklar.values() for d in durumlar}
    cakisan = sorted(a for a in adlar if any(g in a for g in gizliler))
    if cakisan:
        raise RaporHatasi(
            f"Bir gizli değer (token/parola) şu ad(lar)ın içinde geçiyor: {_kisalt(cakisan)}. "
            "Rapor güvenle maskelenemez; daha uzun ve tahmin edilmesi zor bir parola kullanın."
        )
    kombinasyonlar = tum_kombinasyonlar(kurallar)
    anahtarlar = {kombinasyon_parmak_izi(k) for k in kombinasyonlar}
    eksik, fazla = anahtarlar - set(gercekler), set(gercekler) - anahtarlar
    if eksik:
        raise RaporHatasi(f"gercekler: {len(eksik)} hücrenin sonucu yok: {_kisalt(eksik)}")
    if fazla:
        raise RaporHatasi(f"gercekler: kural setinde olmayan hücre(ler): {_kisalt(fazla)}")
    aciklamalar = dict(aciklamalar or {})
    if set(aciklamalar) - anahtarlar:
        raise RaporHatasi(
            f"aciklamalar: kural setinde olmayan hücre(ler): {_kisalt(set(aciklamalar) - anahtarlar)}"
        )

    harita = []
    for k in kombinasyonlar:
        pi = kombinasyon_parmak_izi(k)
        gercek = gercekler[pi]
        if gercek is not None and gercek != BELIRSIZ and not isinstance(gercek, bool):
            raise RaporHatasi(f"gercekler[{pi}]: True, False, None ya da '{BELIRSIZ}' olmalı")
        belirsiz = gercek == BELIRSIZ
        hucre = {
            "kural": k.kural,
            "rol": k.rol,
            "sahip": k.sahip,
            "durum": k.durum,
            "beklenen": _karar(k.beklenen_izinli),
            "gercek": None if belirsiz else _karar(gercek),
            "sonuc": BELIRSIZ if belirsiz else sonuc(k.beklenen_izinli, gercek),
        }
        if pi in aciklamalar:
            hucre["aciklama"] = aciklamalar[pi]
        harita.append(hucre)

    def _bulguya(pi: str) -> bool | None:  # belirsiz hücre bulgu sayılmaz
        return None if gercekler[pi] == BELIRSIZ else gercekler[pi]

    def _govde(pi: str) -> Any:  # okuma işleminde risk yanıttaki kişisel veriye bağlı (K-04)
        return kanitlar[pi].yanit.govde if pi in kanitlar else None

    liste = bulgular(
        kurallar,
        ((k, _bulguya(pi), _govde(pi)) for k in kombinasyonlar if (pi := kombinasyon_parmak_izi(k))),
    )
    kanitsiz = [b.parmak_izi for b in liste if b.parmak_izi not in kanitlar]
    if kanitsiz:
        raise RaporHatasi(f"kanitlar: {len(kanitsiz)} bulgunun kanıtı yok: {_kisalt(kanitsiz)}")
    eslesme = eslestir((b.parmak_izi for b in liste), yoksay, bugun or date.today())

    rapor = {
        "sema_surumu": SEMA_SURUMU,
        "tarama": _tarama(tarama, kurallar),
        "harita": harita,
        "bulgular": [
            _bulgu(b, kanitlar[b.parmak_izi], eslesme.aktif.get(b.parmak_izi), tarama.kullanicilar)
            for b in liste
        ],
    }
    rapor = _temizle(rapor, gizliler)
    kalan = gizli_bilgi_kaldi_mi(rapor, gizliler)
    if kalan:  # _temizle'den sonra olmamalı; olursa yazmaktansa durmak daha güvenli
        raise RaporHatasi(f"Raporda gizli bilgi kaldı: {_kisalt(kalan)}")
    return rapor


def yaz(rapor: Mapping[str, Any], yol: str | Path, gizliler: Iterable[str] = ()) -> Path:
    """Raporu UTF-8 JSON olarak yazar. Gizli bilgi bulursa hiçbir şey yazmaz."""
    kalan = gizli_bilgi_kaldi_mi(rapor, gizliler)
    if kalan:
        raise RaporHatasi(f"Rapor yazılmadı, gizli bilgi var: {_kisalt(kalan)}")
    yol = Path(yol)
    yol.parent.mkdir(parents=True, exist_ok=True)
    yol.write_text(json.dumps(rapor, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    return yol
