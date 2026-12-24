from typing import Annotated

from fastapi import APIRouter, Body, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.aciklar import acik
from app.db import oturum
from app.durum import SIPARIS, Izin, denetle, rol_denetle
from app.guvenlik import aktif_kullanici, rol_gerekli
from app.models import Iade, Kullanici, Siparis, Urun
from app.semalar import AdresGuncelle, FaturaCikti, IadeCikti, NedenGovdesi, SiparisCikti, SiparisOlustur

router = APIRouter(prefix="/siparisler", tags=["siparisler"])

Db = Annotated[Session, Depends(oturum)]
Aktif = Annotated[Kullanici, Depends(aktif_kullanici)]
Musteri = Annotated[Kullanici, Depends(rol_gerekli("musteri"))]


def sahip_mi(s: Siparis, k: Kullanici) -> bool:
    """Müşteri için siparişi veren, satıcı için siparişteki ürünün satıcısı."""
    return (k.rol == "musteri" and s.musteri_id == k.id) or (k.rol == "satici" and s.satici_id == k.id)


def _bul(db: Session, id: int) -> Siparis:
    s = db.get(Siparis, id)
    if s is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Kayıt bulunamadı")
    return s


def _okuma_izni(s: Siparis, k: Kullanici, denetimi_atla: bool) -> None:
    """Sahibi, ilgili satıcı ve admin okuyabilir."""
    if not denetimi_atla and k.rol != "admin" and not sahip_mi(s, k):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Kayıt bulunamadı")


def _islem(
    db: Session,
    id: int,
    k: Kullanici,
    ad: str,
    *,
    ek_izinler: tuple[Izin, ...] = (),
    sahiplik_denetimi: bool = True,
    ek_durumlar: frozenset[str] = frozenset(),
) -> Siparis:
    """durum.py'deki tabloya göre denetler, geçerliyse hedef duruma geçirir."""
    islem = SIPARIS[ad]
    rol_denetle(islem, k.rol, ek_izinler)
    s = _bul(db, id)
    denetle(
        islem,
        k.rol,
        sahip_mi(s, k),
        s.durum,
        ek_izinler=ek_izinler,
        sahiplik_denetimi=sahiplik_denetimi,
        ek_durumlar=ek_durumlar,
    )
    if islem.hedef is not None:
        s.durum = islem.hedef
    return s


@router.post("", response_model=SiparisCikti, status_code=status.HTTP_201_CREATED)
def siparis_ver(govde: SiparisOlustur, k: Musteri, db: Db):
    urun = db.get(Urun, govde.urun_id)
    if urun is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Ürün bulunamadı")
    s = Siparis(
        musteri_id=k.id,
        urun_id=urun.id,
        satici_id=urun.satici_id,
        adres=govde.adres or k.adres,
        tutar=urun.fiyat,
    )
    db.add(s)
    db.commit()
    return s


@router.get("", response_model=list[SiparisCikti])
def siparislerim(k: Musteri, db: Db):
    return db.scalars(select(Siparis).where(Siparis.musteri_id == k.id).order_by(Siparis.id)).all()


@router.get("/{id}", response_model=SiparisCikti)
def siparis_getir(id: int, k: Aktif, db: Db):
    s = _bul(db, id)
    _okuma_izni(s, k, denetimi_atla=acik("B-01"))
    return s


@router.get("/{id}/fatura", response_model=FaturaCikti)
def fatura(id: int, k: Aktif, db: Db):
    s = _bul(db, id)
    _okuma_izni(s, k, denetimi_atla=acik("B-02"))
    musteri = db.get(Kullanici, s.musteri_id)
    urun = db.get(Urun, s.urun_id)
    return FaturaCikti(
        siparis_id=s.id,
        musteri_ad=musteri.ad if musteri else "",
        adres=s.adres,
        urun_ad=urun.ad if urun else "",
        tutar=s.tutar,
    )


@router.patch("/{id}/adres", response_model=SiparisCikti)
def adres_degistir(id: int, govde: AdresGuncelle, k: Aktif, db: Db):
    # B-03: açıklı sürümde yalnızca rol (müşteri) kontrol edilir, siparişin sahibi kontrol edilmez.
    s = _islem(db, id, k, "adres", sahiplik_denetimi=not acik("B-03"))
    s.adres = govde.adres
    db.commit()
    return s


@router.post("/{id}/odeme", response_model=SiparisCikti)
def ode(id: int, k: Aktif, db: Db):
    # D-06: açıklı sürümde iptal edilmiş sipariş de ödenebilir.
    ek = frozenset({"iptal_edildi"}) if acik("D-06") else frozenset()
    s = _islem(db, id, k, "odeme", ek_durumlar=ek)
    db.commit()
    return s


@router.post("/{id}/kargo", response_model=SiparisCikti)
def kargola(id: int, k: Aktif, db: Db):
    # B-07: açıklı sürümde başka satıcının siparişi de kargolanabilir.
    # D-03: açıklı sürümde ödenmemiş sipariş de kargolanabilir.
    ek = frozenset({"olusturuldu"}) if acik("D-03") else frozenset()
    s = _islem(db, id, k, "kargo", sahiplik_denetimi=not acik("B-07"), ek_durumlar=ek)
    db.commit()
    return s


@router.post("/{id}/teslim", response_model=SiparisCikti)
def teslim_et(id: int, k: Aktif, db: Db):
    # F-04: açıklı sürümde siparişin sahibi (müşteri) admin gibi kabul edilir.
    ek = (Izin("musteri", True, frozenset({"kargolandi"})),) if acik("F-04") else ()
    s = _islem(db, id, k, "teslim", ek_izinler=ek)
    db.commit()
    return s


@router.post("/{id}/iptal", response_model=SiparisCikti)
def iptal_et(id: int, k: Aktif, db: Db, govde: Annotated[NedenGovdesi | None, Body()] = None):
    # D-01: açıklı sürümde kargolanmış sipariş de iptal edilebilir.
    ek = frozenset({"kargolandi"}) if acik("D-01") else frozenset()
    s = _islem(db, id, k, "iptal", ek_durumlar=ek)
    db.commit()
    return s


@router.post("/{id}/iade", response_model=IadeCikti, status_code=status.HTTP_201_CREATED)
def iade_ac(id: int, k: Aktif, db: Db, govde: Annotated[NedenGovdesi | None, Body()] = None):
    # D-02: açıklı sürümde kontrol "kargoya verildi"yi "teslim edildi" sayar.
    ek = frozenset({"kargolandi"}) if acik("D-02") else frozenset()
    s = _islem(db, id, k, "iade_ac", ek_durumlar=ek)
    iade = Iade(siparis_id=s.id, acan_id=k.id, satici_id=s.satici_id, neden=govde.neden if govde else None)
    db.add(iade)
    db.commit()
    return iade
