"""Hedef yapılandırması ve test kullanıcı profilleri (T15).

Örnek: ``ornekler/hedef-demo.yaml``. ``${DEGISKEN}`` değerleri ortamdan okunur; parola ve token
dosyada açık yazılmaz. Araç yalnızca ``izinli_hostlar`` listesindeki adreslere istek atar
(bkz. SECURITY.md); liste boşsa yapılandırma reddedilir.
"""

from __future__ import annotations

import os
import re
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

import yaml

_DEGISKEN = re.compile(r"\$\{([A-Za-z_][A-Za-z0-9_]*)\}")
_UC = re.compile(r"^(GET|POST|PUT|PATCH|DELETE) /\S*$")


class YapilandirmaHatasi(ValueError):
    """Yapılandırma dosyası geçersiz."""


@dataclass(frozen=True)
class Giris:
    uc: str
    govde: dict[str, Any]
    token: str  # yanıtta token'ın JSON yolu, ör. "$.token"
    kimlik: str | None = None  # yanıtta kullanıcının id'sinin JSON yolu (sahiplik eşleştirmesi)


@dataclass(frozen=True)
class TestKullanicisi:
    ad: str
    rol: str
    giris: Giris


@dataclass(frozen=True)
class Hedef:
    adres: str
    openapi: str
    izinli_hostlar: tuple[str, ...]
    saniyede_istek: float
    sifirla: str | None


@dataclass(frozen=True)
class Yapilandirma:
    hedef: Hedef
    kullanicilar: dict[str, TestKullanicisi]

    def rolun_kullanicilari(self, rol: str) -> list[TestKullanicisi]:
        return [k for k in self.kullanicilar.values() if k.rol == rol]

    @property
    def openapi_adresi(self) -> str:
        """Göreli ``openapi`` yolu hedef adresine eklenir."""
        if self.hedef.openapi.startswith(("http://", "https://")):
            return self.hedef.openapi
        return self.hedef.adres.rstrip("/") + "/" + self.hedef.openapi.lstrip("/")


def izinli_mi(adres: str, izinli_hostlar: Iterable[str]) -> bool:
    return (urlsplit(adres).hostname or "") in set(izinli_hostlar)


def _genislet(deger: Any, ortam: Mapping[str, str], yer: str) -> Any:
    if isinstance(deger, str):

        def degistir(m: re.Match) -> str:
            ad = m.group(1)
            if ad not in ortam:
                raise YapilandirmaHatasi(f"{yer}: ortam değişkeni tanımlı değil: {ad}")
            return ortam[ad]

        return _DEGISKEN.sub(degistir, deger)
    if isinstance(deger, dict):
        return {k: _genislet(v, ortam, f"{yer}.{k}") for k, v in deger.items()}
    if isinstance(deger, list):
        return [_genislet(v, ortam, f"{yer}[{i}]") for i, v in enumerate(deger)]
    return deger


def _hedef(ham: Any) -> Hedef:
    if not isinstance(ham, dict):
        raise YapilandirmaHatasi("'hedef' bölümü bir sözlük olmalı")
    for alan in ("adres", "openapi"):
        if not isinstance(ham.get(alan), str) or not ham[alan]:
            raise YapilandirmaHatasi(f"hedef.{alan} zorunlu")
    adres = ham["adres"]
    if urlsplit(adres).scheme not in ("http", "https") or not urlsplit(adres).hostname:
        raise YapilandirmaHatasi(f"hedef.adres http(s) adresi olmalı: {adres}")

    hostlar = ham.get("izinli_hostlar")
    if not isinstance(hostlar, list) or not hostlar or not all(isinstance(h, str) and h for h in hostlar):
        raise YapilandirmaHatasi(
            "hedef.izinli_hostlar boş olamaz: Radde yalnızca listedeki hostlara istek atar (SECURITY.md)"
        )
    if not izinli_mi(adres, hostlar):
        raise YapilandirmaHatasi(f"hedef.adres izinli hostlar arasında değil: {urlsplit(adres).hostname}")
    openapi = ham["openapi"]
    if openapi.startswith(("http://", "https://")) and not izinli_mi(openapi, hostlar):
        raise YapilandirmaHatasi(f"hedef.openapi izinli hostlar arasında değil: {urlsplit(openapi).hostname}")

    hiz = ham.get("saniyede_istek", 10)
    if isinstance(hiz, bool) or not isinstance(hiz, int | float) or not 0 < hiz <= 100:
        raise YapilandirmaHatasi("hedef.saniyede_istek 0 ile 100 arasında bir sayı olmalı")

    sifirla = ham.get("sifirla")
    if sifirla is not None and (not isinstance(sifirla, str) or not _UC.match(sifirla)):
        raise YapilandirmaHatasi('hedef.sifirla "METOT /yol" biçiminde olmalı')

    return Hedef(
        adres=adres,
        openapi=openapi,
        izinli_hostlar=tuple(hostlar),
        saniyede_istek=float(hiz),
        sifirla=sifirla,
    )


def _kullanici(ad: str, ham: Any) -> TestKullanicisi:
    yer = f"kullanicilar.{ad}"
    if not isinstance(ham, dict):
        raise YapilandirmaHatasi(f"{yer} bir sözlük olmalı")
    if not isinstance(ham.get("rol"), str):
        raise YapilandirmaHatasi(f"{yer}.rol zorunlu")
    giris = ham.get("giris")
    if not isinstance(giris, dict):
        raise YapilandirmaHatasi(f"{yer}.giris zorunlu")
    if not isinstance(giris.get("uc"), str) or not _UC.match(giris["uc"]):
        raise YapilandirmaHatasi(f'{yer}.giris.uc "METOT /yol" biçiminde olmalı')
    if not isinstance(giris.get("token"), str) or not giris["token"].startswith("$"):
        raise YapilandirmaHatasi(f'{yer}.giris.token yanıttaki JSON yolu olmalı, ör. "$.token"')
    govde = giris.get("govde", {})
    if not isinstance(govde, dict):
        raise YapilandirmaHatasi(f"{yer}.giris.govde bir sözlük olmalı")
    kimlik = giris.get("kimlik")
    if kimlik is not None and (not isinstance(kimlik, str) or not kimlik.startswith("$")):
        raise YapilandirmaHatasi(f'{yer}.giris.kimlik yanıttaki JSON yolu olmalı, ör. "$.kullanici_id"')
    return TestKullanicisi(
        ad=ad,
        rol=ham["rol"],
        giris=Giris(uc=giris["uc"], govde=govde, token=giris["token"], kimlik=kimlik),
    )


def ayristir(
    veri: Any, ortam: Mapping[str, str] | None = None, roller: Iterable[str] | None = None
) -> Yapilandirma:
    """Yapılandırmayı doğrular. ``roller`` verilirse (kural dosyasındaki roller) her rol için
    en az iki kullanıcı istenir ve tanımsız rol reddedilir."""
    if not isinstance(veri, dict):
        raise YapilandirmaHatasi("Yapılandırma dosyası bir sözlük olmalı")
    for alan in ("hedef", "kullanicilar"):
        if alan not in veri:
            raise YapilandirmaHatasi(f"'{alan}' bölümü eksik")
    veri = _genislet(veri, os.environ if ortam is None else ortam, "")

    hedef = _hedef(veri["hedef"])
    if not isinstance(veri["kullanicilar"], dict) or not veri["kullanicilar"]:
        raise YapilandirmaHatasi("'kullanicilar' boş olmayan bir sözlük olmalı")
    kullanicilar = {ad: _kullanici(ad, ham) for ad, ham in veri["kullanicilar"].items()}

    kullanici_rolleri = {k.rol for k in kullanicilar.values()}
    if roller is not None:
        roller = set(roller)
        tanimsiz = kullanici_rolleri - roller
        if tanimsiz:
            raise YapilandirmaHatasi(f"Kural dosyasında tanımsız rol(ler): {', '.join(sorted(tanimsiz))}")
        kullanici_rolleri |= roller
    for rol in sorted(kullanici_rolleri):
        sayi = sum(1 for k in kullanicilar.values() if k.rol == rol)
        if sayi < 2:
            raise YapilandirmaHatasi(
                f"'{rol}' rolü için en az iki test kullanıcısı gerekli (sahiplik testi için), {sayi} tane var"
            )
    return Yapilandirma(hedef=hedef, kullanicilar=kullanicilar)


def yukle(
    yol: str | Path, ortam: Mapping[str, str] | None = None, roller: Iterable[str] | None = None
) -> Yapilandirma:
    with open(yol, encoding="utf-8") as f:
        try:
            veri = yaml.safe_load(f)
        except yaml.YAMLError as e:
            raise YapilandirmaHatasi(f"YAML okunamadı: {e}") from e
    return ayristir(veri, ortam, roller)
