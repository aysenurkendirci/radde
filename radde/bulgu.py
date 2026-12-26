"""Bulgu sınıflandırma, risk seviyesi ve parmak izi (T26, K-04).

Haritanın bir hücresinde kural **yasak** derken API **izin verdiyse** bulgu oluşur. Tersi (kural
izinli, API reddetti) güvenlik açığı değildir: hücre ``kisitli`` olur, bulgu listesine girmez.

Sınıf önceliği (K-04): ilk eşleşen yazılır.

1. Rol bu işlemi kaynağın hiçbir durumunda, hiçbir sahiplikle yapamıyorsa ``BFLA``.
2. Rol izinli ama sahip ``baskasi`` ve rol başkasının kaydında hiçbir durumda izinli değilse ``BOLA``.
3. Rol ve sahiplik izinli ama bu durumda yasaksa ``DURUM``.

Risk (K-04): kuralda ``risk:`` yazılıysa o; yoksa yazma işlemi ``yuksek``, kişisel veri döndüren
okuma ``yuksek`` (kişisel veri ifşası okumadan önce gelir), diğer okuma ``orta``.

Parmak izi (K-04): ``<kaynak>.<islem>/<rol>/<sahip>/<durum>``; taramalar arasında değişmez, sürüm
farkı ve yok sayma bu anahtarla eşleşir.
"""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass
from typing import Any

from radde.harita import Kombinasyon, sahiplikler
from radde.kural import Kural, KuralSeti

SINIFLAR = ("BFLA", "BOLA", "DURUM")
RISKLER = ("yuksek", "orta", "dusuk")
SONUCLAR = ("uyumlu", "ihlal", "kisitli", "denenemedi")
KISISEL_ALANLAR = {"ad", "soyad", "adres", "telefon", "eposta", "email", "tc", "tckn", "dogum_tarihi"}
OKUMA_METOTLARI = {"GET", "HEAD"}

_AD = r"[a-z][a-z0-9_]*"
# Durum yerinde "-": durumsuz kaynağın tek durumu (radde/kural.py, DURUMSUZ). Sahip yerinde "-": kaynaksız
# işlem (#59 3/3, SAHIPSIZ); o zaman durum da "-".
_PARMAK_IZI = re.compile(rf"^({_AD})\.({_AD})/({_AD})/(?:(kendisi|baskasi)/({_AD}|-)|(-)/(-))$")


class BulguHatasi(ValueError):
    """Bulgu üretilemedi: kombinasyon kural setiyle uyuşmuyor ya da parmak izi geçersiz."""


# ---- Parmak izi ----


@dataclass(frozen=True)
class ParmakIzi:
    kaynak: str
    islem: str
    rol: str
    sahip: str
    durum: str

    @property
    def kural(self) -> str:
        return f"{self.kaynak}.{self.islem}"

    def __str__(self) -> str:
        return f"{self.kural}/{self.rol}/{self.sahip}/{self.durum}"


def parmak_izi(kural: str, rol: str, sahip: str, durum: str) -> str:
    """K-04 parmak izi. Geçersiz bir parça varsa ``BulguHatasi``."""
    metin = f"{kural}/{rol}/{sahip}/{durum}"
    parmak_izi_coz(metin)
    return metin


def parmak_izi_coz(metin: str) -> ParmakIzi:
    """``"siparis.iptal/musteri/baskasi/kargolandi"`` -> ``ParmakIzi``."""
    m = _PARMAK_IZI.match(metin) if isinstance(metin, str) else None
    if not m:
        raise BulguHatasi(
            f"Geçersiz parmak izi: {metin!r}. Biçim: <kaynak>.<islem>/<rol>/<kendisi|baskasi>/<durum> "
            "(kaynaksız işlemde <koleksiyon>.<islem>/<rol>/-/-)"
        )
    kaynak, islem, rol, sahip, durum, sahipsiz, durumsuz = m.groups()
    return ParmakIzi(kaynak, islem, rol, sahip or sahipsiz, durum or durumsuz)


def kombinasyon_parmak_izi(k: Kombinasyon) -> str:
    return parmak_izi(k.kural, k.rol, k.sahip, k.durum)


# ---- Hücre sonucu ----


def sonuc(beklenen_izinli: bool, gercek_izinli: bool | None) -> str:
    """Harita hücresinin sonucu: ``uyumlu``, ``ihlal`` (bulgu), ``kisitli`` (bulgu değil) ya da
    ``denenemedi`` (``gercek_izinli=None``: kaynak o aşamaya getirilemedi)."""
    if gercek_izinli is None:
        return "denenemedi"
    if gercek_izinli == beklenen_izinli:
        return "uyumlu"
    return "ihlal" if gercek_izinli else "kisitli"


# ---- Sınıf ----


def siniflandir(kurallar: KuralSeti, kural: Kural, rol: str, sahip: str) -> str:
    """K-04 sınıf önceliği: BFLA -> BOLA -> DURUM.

    Sınıf yalnızca rol ve sahipliğe bağlıdır: aynı rol ve sahiplikteki tüm aşamalar aynı sınıfı alır.
    """
    if rol not in kurallar.roller:
        raise BulguHatasi(f"{kural.ad}: tanımsız rol '{rol}'")
    if sahip not in sahiplikler(kural):
        raise BulguHatasi(f"{kural.ad}: sahip şunlardan biri olmalı: {', '.join(sahiplikler(kural))}")
    durumlar = kurallar.durumlari(kural)
    if not any(kural.izinli_mi(rol, s, d) for s in sahiplikler(kural) for d in durumlar):
        return "BFLA"
    if sahip == "baskasi" and not any(kural.izinli_mi(rol, "baskasi", d) for d in durumlar):
        return "BOLA"
    return "DURUM"


# ---- Risk ----


def kisisel_veri_var(govde: Any) -> bool:
    """Yanıt gövdesinde (iç içe dahil) kişisel veri alanı var mı?"""
    if isinstance(govde, dict):
        return any(str(k).lower() in KISISEL_ALANLAR or kisisel_veri_var(v) for k, v in govde.items())
    if isinstance(govde, list):
        return any(kisisel_veri_var(v) for v in govde)
    return False


def risk(kural: Kural, metot: str, yanit_govdesi: Any) -> str:
    """K-04 risk seviyesi.

    - Kuralda ``risk:`` yazılıysa o kullanılır.
    - Yazma işlemi (``GET``/``HEAD`` dışı) ``yuksek``.
    - Okuma: yanıtta kişisel veri varsa ``yuksek``, yoksa ``orta``.
    """
    if kural.risk:
        return kural.risk
    if metot.upper() not in OKUMA_METOTLARI:
        return "yuksek"
    return "yuksek" if kisisel_veri_var(yanit_govdesi) else "orta"


def risk_hesapla(kural: Kural, yanit_govdesi: Any = None) -> str:
    """``risk`` ile aynı; metot kuralın ucundan alınır. Uç yoksa güvenli tarafta kalınır: ``yuksek``."""
    metot = kural.uc.split(" ", 1)[0] if kural.uc else "POST"
    return risk(kural, metot, yanit_govdesi)


# ---- Bulgu ----


@dataclass(frozen=True)
class Bulgu:
    """Kural yasak derken API'nin izin verdiği bir hücre (güvenlik açığı)."""

    parmak_izi: str
    sinif: str
    risk: str
    kural: str
    rol: str
    sahip: str
    durum: str


def bulgu_olustur(
    kurallar: KuralSeti, k: Kombinasyon, gercek_izinli: bool | None, yanit_govdesi: Any = None
) -> Bulgu | None:
    """Hücre ``ihlal`` ise ``Bulgu``, değilse (``uyumlu``, ``kisitli``, ``denenemedi``) ``None``."""
    try:
        kural = kurallar.kural(k.kural)
    except KeyError:
        raise BulguHatasi(f"Kural setinde olmayan kural: {k.kural}") from None
    if k.durum not in kurallar.durumlari(kural):
        raise BulguHatasi(f"{k.kural}: kaynakta tanımsız durum '{k.durum}'")
    if k.sahip not in sahiplikler(kural):
        raise BulguHatasi(f"{k.kural}: sahip şunlardan biri olmalı: {', '.join(sahiplikler(kural))}")
    beklenen = kural.izinli_mi(k.rol, k.sahip, k.durum)
    if beklenen != k.beklenen_izinli:
        raise BulguHatasi(
            f"{kombinasyon_parmak_izi(k)}: kombinasyondaki beklenen değer kural dosyasıyla uyuşmuyor"
        )
    if sonuc(beklenen, gercek_izinli) != "ihlal":
        return None
    return Bulgu(
        parmak_izi=kombinasyon_parmak_izi(k),
        sinif=siniflandir(kurallar, kural, k.rol, k.sahip),
        risk=risk_hesapla(kural, yanit_govdesi),
        kural=k.kural,
        rol=k.rol,
        sahip=k.sahip,
        durum=k.durum,
    )


def bulgular(
    kurallar: KuralSeti, sonuclar: Iterable[tuple[Kombinasyon, bool | None]] | Iterable[tuple]
) -> list[Bulgu]:
    """Hücre sonuçlarından bulgu listesi, girdi sırasıyla.

    Her öğe ``(kombinasyon, gercek_izinli)`` ya da ``(kombinasyon, gercek_izinli, yanit_govdesi)``.
    Aynı parmak izi iki kez gelirse hata.
    """
    cikti: list[Bulgu] = []
    gorulen: set[str] = set()
    for k, gercek, *govde in sonuclar:
        pi = kombinasyon_parmak_izi(k)
        if pi in gorulen:
            raise BulguHatasi(f"Aynı kombinasyon iki kez: {pi}")
        gorulen.add(pi)
        b = bulgu_olustur(kurallar, k, gercek, govde[0] if govde else None)
        if b is not None:
            cikti.append(b)
    return cikti


@dataclass(frozen=True)
class Ozet:
    toplam: int
    sinif: dict[str, int]  # her sınıf, sıfır olsa da
    risk: dict[str, int]  # her risk seviyesi, sıfır olsa da
    kural: dict[str, int]  # yalnızca bulgusu olan kurallar, ilk görülme sırasıyla


def ozetle(liste: Iterable[Bulgu]) -> Ozet:
    """Panel ve raporlar için sayımlar (kural başına ihlal, sınıf ve risk dağılımı)."""
    liste = list(liste)
    sinif = Counter(b.sinif for b in liste)
    risk_sayisi = Counter(b.risk for b in liste)
    kural: dict[str, int] = {}
    for b in liste:
        kural[b.kural] = kural.get(b.kural, 0) + 1
    return Ozet(
        toplam=len(liste),
        sinif={s: sinif.get(s, 0) for s in SINIFLAR},
        risk={r: risk_sayisi.get(r, 0) for r in RISKLER},
        kural=kural,
    )
