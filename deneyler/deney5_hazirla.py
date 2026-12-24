"""Deney 5 (T43): Hadrian taramasından önce demo API'de veri hazırlığı ve tokenlar.

Demo API'nin başlangıç verisinde sipariş ve iade yok; Hadrian (v1.0.0) kaynak oluşturmaz ve yol
parametresine ``1`` koyar. Hadrian'ın sipariş ve iade uçlarını hiç görememesi haksız olacağından, gerçek bir
test ortamındaki gibi veri API üzerinden hazırlanır:

- sipariş 1: musteri1'in (ürün 1, satıcı satici1), durumu ``odendi``
- sipariş 2: musteri1'in, ``teslim_edildi``; üzerinden açılan **iade 1**: durumu ``acildi``

Sonra her test kullanıcısının token'ı ``HADRIAN_TOKEN_<KULLANICI>`` adıyla ``$GITHUB_ENV``'e yazılır ve
günlükte maskelenir (ornekler/deney5/auth.yaml bunları okur). Yalnızca standart kütüphane kullanılır.

Kullanım: python3 deneyler/deney5_hazirla.py http://localhost:8000   (parolalar ortamda: MUSTERI1_PAROLA ...)
"""

from __future__ import annotations

import json
import os
import sys
import urllib.request

KULLANICILAR = ("musteri1", "musteri2", "satici1", "satici2", "admin1")


def istek(adres: str, metot: str, yol: str, token: str | None = None, govde: dict | None = None) -> dict:
    veri = json.dumps(govde).encode() if govde is not None else None
    r = urllib.request.Request(adres + yol, data=veri, method=metot)
    r.add_header("Content-Type", "application/json")
    if token:
        r.add_header("Authorization", f"Bearer {token}")
    with urllib.request.urlopen(r, timeout=10) as y:  # 4xx/5xx HTTPError fırlatır: hazırlık durur
        icerik = y.read()
    return json.loads(icerik) if icerik else {}


def hazirla(adres: str, parolalar: dict[str, str]) -> tuple[dict[str, str], dict[str, str]]:
    tokenlar = {}
    for ad in KULLANICILAR:
        giris = {"kullanici": ad, "parola": parolalar[ad]}
        tokenlar[ad] = istek(adres, "POST", "/auth/giris", govde=giris)["token"]
    m, s, a = tokenlar["musteri1"], tokenlar["satici1"], tokenlar["admin1"]

    s1 = istek(adres, "POST", "/siparisler", m, {"urun_id": 1})
    istek(adres, "POST", f"/siparisler/{s1['id']}/odeme", m)

    s2 = istek(adres, "POST", "/siparisler", m, {"urun_id": 1})
    istek(adres, "POST", f"/siparisler/{s2['id']}/odeme", m)
    istek(adres, "POST", f"/siparisler/{s2['id']}/kargo", s)
    istek(adres, "POST", f"/siparisler/{s2['id']}/teslim", a)
    i1 = istek(adres, "POST", f"/siparisler/{s2['id']}/iade", m)

    durumlar = {
        "siparis/1": istek(adres, "GET", f"/siparisler/{s1['id']}", a)["durum"],
        "siparis/2": istek(adres, "GET", f"/siparisler/{s2['id']}", a)["durum"],
        "iade/1": istek(adres, "GET", f"/iadeler/{i1['id']}", a)["durum"],
    }
    beklenen = {"siparis/1": "odendi", "siparis/2": "teslim_edildi", "iade/1": "acildi"}
    if (s1["id"], s2["id"], i1["id"]) != (1, 2, 1) or durumlar != beklenen:
        idler = (s1["id"], s2["id"], i1["id"])
        raise SystemExit(f"Hazırlık beklenen gibi değil: id'ler {idler}, durumlar {durumlar}")
    return tokenlar, durumlar


def main() -> None:
    adres = sys.argv[1].rstrip("/")
    parolalar = {ad: os.environ[f"{ad.upper()}_PAROLA"] for ad in KULLANICILAR}
    tokenlar, durumlar = hazirla(adres, parolalar)
    ortam = os.environ.get("GITHUB_ENV")
    for ad, token in tokenlar.items():
        print(f"::add-mask::{token}")
        if ortam:
            with open(ortam, "a", encoding="utf-8") as f:
                f.write(f"HADRIAN_TOKEN_{ad.upper()}={token}\n")
    print(json.dumps({"hazirlik": durumlar}, ensure_ascii=False))


if __name__ == "__main__":
    main()
