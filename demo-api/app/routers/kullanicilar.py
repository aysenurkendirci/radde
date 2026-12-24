from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.aciklar import acik
from app.db import oturum
from app.guvenlik import aktif_kullanici
from app.models import Kullanici
from app.semalar import KullaniciCikti, KullaniciGuncelle

router = APIRouter(prefix="/kullanicilar", tags=["kullanicilar"])

Db = Annotated[Session, Depends(oturum)]
Aktif = Annotated[Kullanici, Depends(aktif_kullanici)]


def _bul(db: Session, id: int) -> Kullanici:
    hedef = db.get(Kullanici, id)
    if hedef is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Kayıt bulunamadı")
    return hedef


def _kendisi_ya_da_admin(k: Kullanici, id: int) -> bool:
    return k.id == id or k.rol == "admin"


@router.get("/{id}", response_model=KullaniciCikti)
def kullanici_getir(id: int, k: Aktif, db: Db):
    hedef = _bul(db, id)
    if not acik("B-05") and not _kendisi_ya_da_admin(k, id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Kayıt bulunamadı")
    return hedef


@router.patch("/{id}", response_model=KullaniciCikti)
def kullanici_guncelle(id: int, govde: KullaniciGuncelle, k: Aktif, db: Db):
    hedef = _bul(db, id)
    if not acik("B-08") and not _kendisi_ya_da_admin(k, id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Kayıt bulunamadı")
    for alan, deger in govde.model_dump(exclude_none=True).items():
        setattr(hedef, alan, deger)
    db.commit()
    return hedef
