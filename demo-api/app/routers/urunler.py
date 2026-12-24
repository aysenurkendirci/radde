from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.aciklar import acik
from app.db import oturum
from app.guvenlik import aktif_kullanici
from app.models import Kullanici, Urun
from app.semalar import UrunCikti, UrunGuncelle, UrunOlustur

router = APIRouter(prefix="/urunler", tags=["urunler"])

Db = Annotated[Session, Depends(oturum)]
Aktif = Annotated[Kullanici, Depends(aktif_kullanici)]


def _bul(db: Session, id: int) -> Urun:
    urun = db.get(Urun, id)
    if urun is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Kayıt bulunamadı")
    return urun


@router.get("", response_model=list[UrunCikti])
def urunleri_listele(db: Db):
    return db.scalars(select(Urun).order_by(Urun.id)).all()


@router.get("/{id}", response_model=UrunCikti)
def urun_getir(id: int, db: Db):
    return _bul(db, id)


@router.post("", response_model=UrunCikti, status_code=status.HTTP_201_CREATED)
def urun_ekle(govde: UrunOlustur, k: Aktif, db: Db):
    if not acik("F-03") and k.rol != "satici":
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Bu rol bu işlemi yapamaz")
    urun = Urun(satici_id=k.id, ad=govde.ad, fiyat=govde.fiyat)
    db.add(urun)
    db.commit()
    return urun


@router.patch("/{id}", response_model=UrunCikti)
def urun_guncelle(id: int, govde: UrunGuncelle, k: Aktif, db: Db):
    if k.rol != "satici":
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Bu rol bu işlemi yapamaz")
    urun = _bul(db, id)
    # B-06: açıklı sürümde yalnızca "satıcı mı" bakılır, ürünün satıcısı olup olmadığına bakılmaz.
    if not acik("B-06") and urun.satici_id != k.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Kayıt bulunamadı")
    for alan, deger in govde.model_dump(exclude_none=True).items():
        setattr(urun, alan, deger)
    db.commit()
    return urun
