"""Veri modelleri. Alan adları docs/demo-api.md'deki şemalarla aynıdır."""

from __future__ import annotations

from sqlalchemy import ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Taban


class Kullanici(Taban):
    __tablename__ = "kullanicilar"

    id: Mapped[int] = mapped_column(primary_key=True)
    ad: Mapped[str] = mapped_column(String(50), unique=True)
    rol: Mapped[str] = mapped_column(String(20))
    parola_ozeti: Mapped[str] = mapped_column(String(200))
    adres: Mapped[str] = mapped_column(String(200), default="")
    telefon: Mapped[str] = mapped_column(String(30), default="")


class Urun(Taban):
    __tablename__ = "urunler"

    id: Mapped[int] = mapped_column(primary_key=True)
    satici_id: Mapped[int] = mapped_column(ForeignKey("kullanicilar.id"))
    ad: Mapped[str] = mapped_column(String(100))
    fiyat: Mapped[int]


class Siparis(Taban):
    __tablename__ = "siparisler"

    id: Mapped[int] = mapped_column(primary_key=True)
    musteri_id: Mapped[int] = mapped_column(ForeignKey("kullanicilar.id"))
    urun_id: Mapped[int] = mapped_column(ForeignKey("urunler.id"))
    satici_id: Mapped[int] = mapped_column(ForeignKey("kullanicilar.id"))
    durum: Mapped[str] = mapped_column(String(20), default="olusturuldu")
    adres: Mapped[str] = mapped_column(String(200))
    tutar: Mapped[int]


class Iade(Taban):
    __tablename__ = "iadeler"

    id: Mapped[int] = mapped_column(primary_key=True)
    siparis_id: Mapped[int] = mapped_column(ForeignKey("siparisler.id"))
    acan_id: Mapped[int] = mapped_column(ForeignKey("kullanicilar.id"))
    satici_id: Mapped[int] = mapped_column(ForeignKey("kullanicilar.id"))
    durum: Mapped[str] = mapped_column(String(20), default="acildi")
    neden: Mapped[str | None] = mapped_column(String(200), default=None)
    onay_sayisi: Mapped[int] = mapped_column(default=0)  # D-05 (çift iade) bu sayaçla gözlenir
