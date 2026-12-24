"""CI kapısı kararı ve çıkış kodları (T37).

Radde'nin çıkış kodu tüm komutlarda aynı anlamı taşır; CI kapısı (T38) buna bakar:

====  ==========================================================================
Kod   Anlamı
====  ==========================================================================
0     Kapıyı kapatan bulgu yok
1     Yok sayılmamış (eşiğin üstünde, gerekiyorsa yeni) bulgu var
2     Yapılandırma ya da girdi hatası (kural, hedef, yok sayma dosyası, rapor)
3     Hedefe ulaşılamadı ya da hiçbir hücre denenemedi
====  ==========================================================================

Her bulgu tek bir gruba girer; ilk eşleşen yazılır:

1. ``yok_sayilan``: ``.radde-yoksay.yaml``'da geçerli kaydı var (K-04: kapıyı etkilemez).
2. ``esik_alti``: riski ``--esik`` seviyesinin altında.
3. ``onceden_var``: ``--yalniz-yeni`` ile verilen eski raporda aynı parmak izi var.
4. ``sayilan``: kapıyı kapatır.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from typing import Any

CIKIS_TEMIZ = 0
CIKIS_BULGU = 1
CIKIS_AYAR = 2
CIKIS_ULASILAMADI = 3

RISK_SIRASI = ("dusuk", "orta", "yuksek")  # küçükten büyüğe
VARSAYILAN_ESIK = "dusuk"  # hepsi sayılır


@dataclass(frozen=True)
class KapiSonucu:
    esik: str
    yalniz_yeni: bool
    sayilan: tuple[str, ...]  # parmak izleri, rapordaki sırayla
    yok_sayilan: tuple[str, ...]
    esik_alti: tuple[str, ...]
    onceden_var: tuple[str, ...]

    @property
    def kapali(self) -> bool:
        return bool(self.sayilan)

    @property
    def cikis_kodu(self) -> int:
        return CIKIS_BULGU if self.kapali else CIKIS_TEMIZ

    def ozet(self) -> str:
        """Komut satırı için tek satır, ör. ``Kapı kapalı: 2 bulgu (eşik: orta; 1 yok sayıldı ...)``."""
        ayrinti = [f"eşik: {self.esik}"]
        if self.yalniz_yeni:
            ayrinti.append("yalnızca yeni bulgular")
        for ad, liste in (
            ("yok sayıldı", self.yok_sayilan),
            ("eşiğin altında", self.esik_alti),
            ("eski raporda da var", self.onceden_var),
        ):
            if liste:
                ayrinti.append(f"{len(liste)} {ad}")
        durum = f"Kapı kapalı: {len(self.sayilan)} bulgu" if self.kapali else "Kapı açık: kapatan bulgu yok"
        return f"{durum} ({'; '.join(ayrinti)})"


def esik_dogrula(esik: str) -> str:
    if esik not in RISK_SIRASI:
        raise ValueError(f"Geçersiz eşik: {esik!r} (seçenekler: {', '.join(reversed(RISK_SIRASI))})")
    return esik


def esigi_gecer_mi(risk: str, esik: str) -> bool:
    """``risk`` seviyesi ``esik`` ya da üstünde mi? (``orta`` eşiğinde ``orta`` ve ``yuksek`` geçer)."""
    return RISK_SIRASI.index(risk) >= RISK_SIRASI.index(esik_dogrula(esik))


def parmak_izleri(rapor: Mapping[str, Any]) -> set[str]:
    """Rapordaki tüm bulguların parmak izleri (yok sayılanlar dahil)."""
    return {b["parmak_izi"] for b in rapor["bulgular"]}


def kapi(
    rapor: Mapping[str, Any], esik: str = VARSAYILAN_ESIK, eski: Mapping[str, Any] | None = None
) -> KapiSonucu:
    """Raporun kapı kararı.

    ``eski`` verilirse (``--yalniz-yeni``) eski raporda **herhangi bir biçimde** (yok sayılmış olsa da)
    bulunan parmak izleri yeni sayılmaz: amaç, var olan borcu değil yeni çıkan açığı yakalamaktır.
    """
    esik_dogrula(esik)
    eskiler = parmak_izleri(eski) if eski is not None else set()
    gruplar: dict[str, list[str]] = {"sayilan": [], "yok_sayilan": [], "esik_alti": [], "onceden_var": []}
    for b in rapor["bulgular"]:
        pi = b["parmak_izi"]
        if b["yok_sayildi"]:
            gruplar["yok_sayilan"].append(pi)
        elif not esigi_gecer_mi(b["risk"], esik):
            gruplar["esik_alti"].append(pi)
        elif pi in eskiler:
            gruplar["onceden_var"].append(pi)
        else:
            gruplar["sayilan"].append(pi)
    return KapiSonucu(esik=esik, yalniz_yeni=eski is not None, **{k: tuple(v) for k, v in gruplar.items()})


def denenen_hucre_sayisi(harita: Iterable[Mapping[str, Any]]) -> int:
    """``denenemedi`` olmayan hücrelerin sayısı."""
    return sum(1 for h in harita if h["sonuc"] != "denenemedi")


def denenme_orani(harita: Iterable[Mapping[str, Any]]) -> float:
    """Denenen hücrelerin yüzdesi (0–100). Boş haritada 100: denenecek bir şey yoktu."""
    harita = list(harita)
    return 100.0 if not harita else 100.0 * denenen_hucre_sayisi(harita) / len(harita)


def hic_denenmedi_mi(rapor: Mapping[str, Any]) -> bool:
    """Haritada hücre var ama hiçbiri denenemediyse ``True``.

    Bu durumda "0 bulgu" bir sonuç değildir: hedef sıfırlanamamış, kaynak hazırlanamamış ya da
    kullanıcılar giriş yapamamış olabilir. Kapı yeşil yanmamalı (çıkış kodu 3).
    """
    harita = rapor["harita"]
    return bool(harita) and denenen_hucre_sayisi(harita) == 0
