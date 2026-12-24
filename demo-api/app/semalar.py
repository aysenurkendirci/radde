"""İstek ve yanıt şemaları (OpenAPI'de görünür). Alanlar docs/demo-api.md ile aynıdır."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

Rol = Literal["musteri", "satici", "admin"]


class _Kayit(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class GirisIstegi(BaseModel):
    kullanici: str
    parola: str


class GirisYaniti(BaseModel):
    token: str
    kullanici_id: int
    rol: Rol


class KullaniciCikti(_Kayit):
    id: int
    ad: str
    rol: Rol
    adres: str
    telefon: str


class KullaniciGuncelle(BaseModel):
    adres: str | None = Field(default=None, max_length=200)
    telefon: str | None = Field(default=None, max_length=30)


class RolGuncelle(BaseModel):
    rol: Rol


class UrunCikti(_Kayit):
    id: int
    satici_id: int
    ad: str
    fiyat: int


class UrunOlustur(BaseModel):
    ad: str = Field(min_length=1, max_length=100)
    fiyat: int = Field(gt=0)


class UrunGuncelle(BaseModel):
    ad: str | None = Field(default=None, min_length=1, max_length=100)
    fiyat: int | None = Field(default=None, gt=0)


class SiparisCikti(_Kayit):
    id: int
    musteri_id: int
    urun_id: int
    satici_id: int
    durum: str
    adres: str
    tutar: int


class SiparisOlustur(BaseModel):
    urun_id: int
    adres: str | None = Field(default=None, max_length=200)


class AdresGuncelle(BaseModel):
    adres: str = Field(min_length=1, max_length=200)


class NedenGovdesi(BaseModel):
    neden: str | None = Field(default=None, max_length=200)


class FaturaCikti(BaseModel):
    siparis_id: int
    musteri_ad: str
    adres: str
    urun_ad: str
    tutar: int


class IadeCikti(_Kayit):
    id: int
    siparis_id: int
    acan_id: int
    satici_id: int
    durum: str
    neden: str | None


class SaticiSatisi(BaseModel):
    satici_id: int
    siparis_sayisi: int
    toplam_tutar: int


class SatisRaporu(BaseModel):
    siparis_sayisi: int
    toplam_tutar: int
    saticilar: list[SaticiSatisi]


class Saglik(BaseModel):
    durum: Literal["ok"]
