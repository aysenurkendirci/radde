"""Seed verisi: docs/demo-api.md'deki kullanıcılar ve ürünler.

Parolalar ``<KULLANICI>_PAROLA`` ortam değişkenlerinden okunur (ör. ``MUSTERI1_PAROLA``).
Repoda parola yoktur; örnek değerler kökteki ``.env.example`` dosyasındadır.
"""

from __future__ import annotations

import os

from sqlalchemy.orm import Session

from app.guvenlik import parola_ozeti
from app.models import Kullanici, Urun

KULLANICILAR = [
    # (id, ad, rol, adres, telefon)
    (1, "musteri1", "musteri", "Örnek Mah. 1, Ankara", "0500 000 00 01"),
    (2, "musteri2", "musteri", "Örnek Mah. 2, İzmir", "0500 000 00 02"),
    (3, "satici1", "satici", "Depo 1, İstanbul", "0500 000 00 03"),
    (4, "satici2", "satici", "Depo 2, Bursa", "0500 000 00 04"),
    (5, "admin1", "admin", "", ""),
    (6, "admin2", "admin", "", ""),
]

URUNLER = [
    # (id, satici_id, ad, fiyat)
    (1, 3, "Kulaklık", 450),
    (2, 4, "Klavye", 900),
]


class SeedHatasi(RuntimeError):
    pass


def parola(ad: str) -> str:
    degisken = f"{ad.upper()}_PAROLA"
    deger = os.environ.get(degisken)
    if not deger:
        raise SeedHatasi(f"{degisken} ortam değişkeni tanımlı değil (bkz. .env.example)")
    return deger


def seed_yukle(s: Session) -> None:
    """Tablolar yeni kurulmuşken çağrılır. Id'ler veritabanına bırakılır (PostgreSQL'de sayaç
    ilerlesin diye); sırayla eklendikleri için belgedeki id'leri alırlar, bu da denetlenir."""
    for id_, ad, rol, adres, telefon in KULLANICILAR:
        k = Kullanici(ad=ad, rol=rol, parola_ozeti=parola_ozeti(parola(ad)), adres=adres, telefon=telefon)
        s.add(k)
        s.flush()
        if k.id != id_:
            raise SeedHatasi(f"{ad} için id {id_} bekleniyordu, {k.id} verildi; tablolar boş değil mi?")
    for id_, satici_id, ad, fiyat in URUNLER:
        u = Urun(satici_id=satici_id, ad=ad, fiyat=fiyat)
        s.add(u)
        s.flush()
        if u.id != id_:
            raise SeedHatasi(f"Ürün '{ad}' için id {id_} bekleniyordu, {u.id} verildi")
