from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.aciklar import acik
from app.db import oturum
from app.durum import IADE, Izin, denetle, rol_denetle
from app.guvenlik import aktif_kullanici
from app.models import Iade, Kullanici
from app.semalar import IadeCikti

router = APIRouter(prefix="/iadeler", tags=["iadeler"])

Db = Annotated[Session, Depends(oturum)]
Aktif = Annotated[Kullanici, Depends(aktif_kullanici)]


def sahip_mi(i: Iade, k: Kullanici) -> bool:
    """Müşteri için iadeyi açan, satıcı için siparişin satıcısı."""
    return (k.rol == "musteri" and i.acan_id == k.id) or (k.rol == "satici" and i.satici_id == k.id)


def _bul(db: Session, id: int) -> Iade:
    iade = db.get(Iade, id)
    if iade is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Kayıt bulunamadı")
    return iade


@router.get("/{id}", response_model=IadeCikti)
def iade_getir(id: int, k: Aktif, db: Db):
    iade = _bul(db, id)
    if not acik("B-04") and k.rol != "admin" and not sahip_mi(iade, k):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Kayıt bulunamadı")
    return iade


def _karar(db: Session, id: int, k: Kullanici, ad: str) -> Iade:
    islem = IADE[ad]
    # D-04: açıklı sürümde iadeyi açan müşteri kendi iadesini onaylayabilir (görevler ayrılığı yok).
    ek_izinler = (Izin("musteri", True, frozenset({"acildi"})),) if ad == "onay" and acik("D-04") else ()
    # D-05: açıklı sürümde onaylanmış iade yeniden onaylanabilir (çift iade).
    ek_durumlar = frozenset({"onaylandi"}) if ad == "onay" and acik("D-05") else frozenset()
    rol_denetle(islem, k.rol, ek_izinler)
    iade = _bul(db, id)
    denetle(islem, k.rol, sahip_mi(iade, k), iade.durum, ek_izinler=ek_izinler, ek_durumlar=ek_durumlar)
    if iade.acan_id == k.id and not acik("D-04"):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "İadeyi açan kişi karar veremez")
    iade.durum = islem.hedef
    if ad == "onay":
        iade.onay_sayisi += 1
    db.commit()
    return iade


@router.post("/{id}/onay", response_model=IadeCikti)
def onayla(id: int, k: Aktif, db: Db):
    return _karar(db, id, k, "onay")


@router.post("/{id}/red", response_model=IadeCikti)
def reddet(id: int, k: Aktif, db: Db):
    return _karar(db, id, k, "red")
