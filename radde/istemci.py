"""HTTP istemcisi ve güvenlik sınırları (T16).

- **İzin listesi:** ``izinli_hostlar`` dışındaki adreslere istek atılmaz; yönlendirmeler de denetlenir.
- **Hız sınırı:** ``saniyede_istek`` uygulanır.
- **Yıkıcı işlem:** ``DELETE`` ve yıkıcı işaretli istekler ``yikici_izin`` olmadan atılmaz.
- **Maskeleme:** kayıtlarda ``Authorization``, ``Cookie``, ``Set-Cookie`` ve gövdedeki token/parola
  alanları maskelenir. Token yerine ``$TOKEN_<KULLANICI>`` yazılır (K-04).
"""

from __future__ import annotations

import json
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any
from urllib.parse import urljoin, urlsplit

import httpx

from radde.yapilandirma import Hedef, izinli_mi

GIZLI_BASLIKLAR = {"authorization", "cookie", "set-cookie", "proxy-authorization", "x-api-key"}
GIZLI_ALANLAR = {"token", "access_token", "refresh_token", "parola", "password", "sifre", "secret"}
MASKE = "***"
EN_FAZLA_YONLENDIRME = 5


class GuvenlikHatasi(RuntimeError):
    """İstek güvenlik sınırına takıldı; atılmadı."""


class IzinsizHostHatasi(GuvenlikHatasi):
    pass


class YikiciIslemHatasi(GuvenlikHatasi):
    pass


def govdeyi_maskele(deger: Any) -> Any:
    if isinstance(deger, dict):
        return {k: (MASKE if k.lower() in GIZLI_ALANLAR else govdeyi_maskele(v)) for k, v in deger.items()}
    if isinstance(deger, list):
        return [govdeyi_maskele(v) for v in deger]
    return deger


def basliklari_maskele(basliklar: dict[str, str], kullanici: str | None) -> dict[str, str]:
    sonuc = {}
    for ad, deger in basliklar.items():
        if ad.lower() == "authorization" and kullanici and deger.lower().startswith("bearer "):
            sonuc["Authorization"] = f"Bearer $TOKEN_{kullanici.upper()}"
        elif ad.lower() in GIZLI_BASLIKLAR:
            sonuc[ad] = MASKE
        else:
            sonuc[ad] = deger
    return sonuc


@dataclass
class Kayit:
    """Bir istek ve yanıtı; gizli bilgiler maskelenmiş."""

    metot: str
    adres: str
    yol: str
    kullanici: str | None
    istek_basliklari: dict[str, str]
    istek_govdesi: Any
    kod: int
    yanit_basliklari: dict[str, str]
    yanit_govdesi: Any
    sure_sn: float


@dataclass
class Yanit:
    kod: int
    govde: Any  # JSON çözülebildiyse nesne, değilse metin
    basliklar: dict[str, str]
    kayit: Kayit

    @property
    def basarili(self) -> bool:
        return 200 <= self.kod < 300


def _govde(r: httpx.Response) -> Any:
    if not r.content:
        return None
    try:
        return r.json()
    except (json.JSONDecodeError, UnicodeDecodeError):
        return r.text


@dataclass
class Istemci:
    hedef: Hedef
    yikici_izin: bool = False
    istemci: httpx.Client | None = None  # testlerde demo API'nin TestClient'ı verilir
    saat: Callable[[], float] = time.monotonic
    uyku: Callable[[float], None] = time.sleep
    zaman_asimi: float = 10.0
    kayitlar: list[Kayit] = field(default_factory=list)
    _son_istek: float | None = field(default=None, init=False)

    def __post_init__(self) -> None:
        if self.istemci is None:
            self.istemci = httpx.Client(timeout=self.zaman_asimi, follow_redirects=False)

    @property
    def istek_sayisi(self) -> int:
        return len(self.kayitlar)

    def adres(self, yol: str) -> str:
        if yol.startswith(("http://", "https://")):
            return yol
        return self.hedef.adres.rstrip("/") + "/" + yol.lstrip("/")

    def _izin_denetle(self, adres: str) -> None:
        if not izinli_mi(adres, self.hedef.izinli_hostlar):
            raise IzinsizHostHatasi(f"İzin listesinde olmayan host: {urlsplit(adres).hostname} ({adres})")

    def _bekle(self) -> None:
        aralik = 1.0 / self.hedef.saniyede_istek
        simdi = self.saat()
        if self._son_istek is not None:
            kalan = self._son_istek + aralik - simdi
            if kalan > 0:
                self.uyku(kalan)
                simdi = self.saat()
        self._son_istek = simdi

    def istek(
        self,
        metot: str,
        yol: str,
        *,
        token: str | None = None,
        kullanici: str | None = None,
        json_govde: Any = None,
        yikici: bool = False,
    ) -> Yanit:
        metot = metot.upper()
        if (metot == "DELETE" or yikici) and not self.yikici_izin:
            raise YikiciIslemHatasi(f"{metot} {yol}: yıkıcı işlem; denemek için --yikici-izin gerekli")
        adres = self.adres(yol)
        basliklar = {"Accept": "application/json"}
        if token:
            basliklar["Authorization"] = f"Bearer {token}"

        for _ in range(EN_FAZLA_YONLENDIRME + 1):
            self._izin_denetle(adres)
            self._bekle()
            basla = self.saat()
            r = self.istemci.request(metot, adres, headers=basliklar, json=json_govde)
            sure = self.saat() - basla
            kayit = Kayit(
                metot=metot,
                adres=adres,
                yol=urlsplit(adres).path,
                kullanici=kullanici,
                istek_basliklari=basliklari_maskele(basliklar, kullanici),
                istek_govdesi=govdeyi_maskele(json_govde),
                kod=r.status_code,
                yanit_basliklari=basliklari_maskele(dict(r.headers), None),
                yanit_govdesi=govdeyi_maskele(_govde(r)),
                sure_sn=round(sure, 4),
            )
            self.kayitlar.append(kayit)
            if r.status_code in (301, 302, 303, 307, 308) and "location" in r.headers:
                adres = urljoin(adres, r.headers["location"])  # bir sonraki turda izin denetlenir
                if r.status_code == 303:
                    metot, json_govde = "GET", None
                continue
            return Yanit(kod=r.status_code, govde=_govde(r), basliklar=dict(r.headers), kayit=kayit)
        raise GuvenlikHatasi(f"{EN_FAZLA_YONLENDIRME} yönlendirmeden fazlası: {adres}")
