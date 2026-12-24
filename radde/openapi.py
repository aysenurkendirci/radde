"""OpenAPI / Swagger şemasından uç listesi (T14).

OpenAPI 3.0 ve 3.1 desteklenir; Swagger 2.0 temel düzeyde (yol, parametre, gövde, güvenlik).
Yalnızca belge içi ``$ref`` (``#/...``) çözülür; dış dosyaya ``$ref`` hata verir.
"""

from __future__ import annotations

import json
import re
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

METOTLAR = ("get", "post", "put", "patch", "delete")
_YOL_PARAMETRESI = re.compile(r"\{[^}]+\}")


class OpenAPIHatasi(ValueError):
    """Şema okunamadı ya da desteklenmiyor."""


class OpenAPIUlasilamadi(OpenAPIHatasi):
    """Şema adresinden hiç yanıt gelmedi (bağlantı, zaman aşımı, DNS); HTTP hata kodu bu değildir."""


@dataclass(frozen=True)
class Uc:
    metot: str  # büyük harf: GET, POST, ...
    yol: str
    yol_parametreleri: tuple[str, ...]
    sorgu_parametreleri: tuple[str, ...]
    govde_semasi: dict | None
    guvenlik: tuple[str, ...]  # güvenlik şeması adları; boşsa kimlik gerekmez

    @property
    def ad(self) -> str:
        return f"{self.metot} {self.yol}"


def kalip(uc: str) -> str:
    """``"POST /siparisler/{siparis_id}/iade"`` -> ``"POST /siparisler/{}/iade"``.

    Kural dosyası ile şemadaki parametre adları farklı olabilir; karşılaştırma bu kalıpla yapılır.
    """
    metot, _, yol = uc.strip().partition(" ")
    return f"{metot.upper()} {_YOL_PARAMETRESI.sub('{}', yol.strip())}"


def _isaretci(kok: Any, ref: str) -> Any:
    if not ref.startswith("#/"):
        raise OpenAPIHatasi(f"Yalnızca belge içi $ref destekleniyor: {ref}")
    dugum = kok
    for parca in ref[2:].split("/"):
        parca = parca.replace("~1", "/").replace("~0", "~")
        if not isinstance(dugum, dict) or parca not in dugum:
            raise OpenAPIHatasi(f"Çözülemeyen $ref: {ref}")
        dugum = dugum[parca]
    return dugum


def _coz(kok: Any, dugum: Any, yol: tuple[str, ...] = ()) -> Any:
    """``$ref``leri yerine koyar. Döngüsel başvuruda döngü yerinde ``{"$ref": ...}`` bırakılır."""
    if isinstance(dugum, dict):
        if "$ref" in dugum and isinstance(dugum["$ref"], str):
            ref = dugum["$ref"]
            if ref in yol:
                return {"$ref": ref}
            hedef = _coz(kok, _isaretci(kok, ref), (*yol, ref))
            kardesler = {k: _coz(kok, v, yol) for k, v in dugum.items() if k != "$ref"}  # 3.1: $ref + kardeş
            return {**hedef, **kardesler} if isinstance(hedef, dict) else hedef
        return {k: _coz(kok, v, yol) for k, v in dugum.items()}
    if isinstance(dugum, list):
        return [_coz(kok, v, yol) for v in dugum]
    return dugum


def _surum(veri: dict) -> str:
    if isinstance(veri.get("openapi"), str):
        s = veri["openapi"]
        if s.startswith(("3.0", "3.1")):
            return "3"
        raise OpenAPIHatasi(f"Desteklenmeyen OpenAPI sürümü: {s}")
    if str(veri.get("swagger")) == "2.0":
        return "2"
    raise OpenAPIHatasi("'openapi' (3.0/3.1) ya da 'swagger: \"2.0\"' alanı bulunamadı")


def _guvenlik(islem: dict, kok: dict) -> tuple[str, ...]:
    kayitlar = islem["security"] if "security" in islem else kok.get("security", [])
    adlar: list[str] = []
    for kayit in kayitlar or []:
        for ad in kayit:
            if ad not in adlar:
                adlar.append(ad)
    return tuple(adlar)


def ayristir(veri: Any) -> list[Uc]:
    """Okunmuş şemadan uç listesi; yol ve metot sırasına göre."""
    if not isinstance(veri, dict):
        raise OpenAPIHatasi("Şema bir sözlük (JSON nesnesi) olmalı")
    surum = _surum(veri)
    yollar = veri.get("paths")
    if not isinstance(yollar, dict):
        raise OpenAPIHatasi("'paths' bölümü eksik")

    uclar: list[Uc] = []
    for yol, yol_ogesi in yollar.items():
        yol_ogesi = _coz(veri, yol_ogesi)
        ortak = yol_ogesi.get("parameters", [])
        for metot in METOTLAR:
            islem = yol_ogesi.get(metot)
            if not isinstance(islem, dict):
                continue
            # İşlem düzeyindeki parametre aynı ad+yerdeki yol düzeyi parametreyi ezer.
            parametreler = {(p.get("name"), p.get("in")): p for p in [*ortak, *islem.get("parameters", [])]}
            yol_p = tuple(n for (n, y) in parametreler if y == "path")
            sorgu_p = tuple(n for (n, y) in parametreler if y == "query")
            govde = None
            if surum == "3":
                icerik = (islem.get("requestBody") or {}).get("content", {})
                govde = (icerik.get("application/json") or next(iter(icerik.values()), {})).get("schema")
            else:
                govde = next((p.get("schema") for p in parametreler.values() if p.get("in") == "body"), None)
            uclar.append(
                Uc(
                    metot=metot.upper(),
                    yol=yol,
                    yol_parametreleri=yol_p,
                    sorgu_parametreleri=sorgu_p,
                    govde_semasi=govde,
                    guvenlik=_guvenlik(islem, veri),
                )
            )
    return uclar


def oku(kaynak: str | Path, zaman_asimi: float = 10.0) -> Any:
    """Dosya yolundan ya da http(s) adresinden JSON/YAML şemayı okur."""
    metin: str
    if isinstance(kaynak, str) and kaynak.startswith(("http://", "https://")):
        try:
            with urllib.request.urlopen(kaynak, timeout=zaman_asimi) as yanit:  # yalnızca http/https
                metin = yanit.read().decode("utf-8")
        except urllib.error.HTTPError as e:  # sunucu yanıt verdi: adres ya da yol yanlış
            raise OpenAPIHatasi(f"Şema indirilemedi ({kaynak}): {e}") from e
        except OSError as e:
            raise OpenAPIUlasilamadi(f"Şema adresine ulaşılamadı ({kaynak}): {e}") from e
    else:
        try:
            metin = Path(kaynak).read_text(encoding="utf-8")
        except OSError as e:
            raise OpenAPIHatasi(f"Şema okunamadı ({kaynak}): {e}") from e
    try:
        return json.loads(metin)
    except json.JSONDecodeError:
        try:
            return yaml.safe_load(metin)
        except yaml.YAMLError as e:
            raise OpenAPIHatasi(f"Şema JSON ya da YAML değil: {e}") from e


def yukle(kaynak: str | Path) -> list[Uc]:
    return ayristir(oku(kaynak))


def tablo(uclar: list[Uc]) -> str:
    satirlar = ["| Metot | Yol | Parametreler | Gövde | Güvenlik |", "|---|---|---|---|---|"]
    for u in uclar:
        parametreler = ", ".join([*u.yol_parametreleri, *(f"?{p}" for p in u.sorgu_parametreleri)]) or "–"
        govde = "var" if u.govde_semasi else "–"
        satirlar.append(
            f"| {u.metot} | `{u.yol}` | {parametreler} | {govde} | {', '.join(u.guvenlik) or '–'} |"
        )
    return "\n".join(satirlar)
