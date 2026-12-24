from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.aciklar import acik
from app.db import oturum
from app.guvenlik import aktif_kullanici
from app.models import Iade, Kullanici, Siparis, Urun
from app.semalar import KullaniciCikti, RolGuncelle, SaticiSatisi, SatisRaporu

router = APIRouter(prefix="/admin", tags=["admin"])

Db = Annotated[Session, Depends(oturum)]
Aktif = Annotated[Kullanici, Depends(aktif_kullanici)]


def _yasak() -> HTTPException:
    return HTTPException(status.HTTP_403_FORBIDDEN, "Bu rol bu işlemi yapamaz")


@router.get("/kullanicilar", response_model=list[KullaniciCikti])
def kullanicilari_listele(k: Aktif, db: Db):
    # F-01: açıklı sürümde yalnızca giriş yapılmış olması yeterli sayılır.
    if not acik("F-01") and k.rol != "admin":
        raise _yasak()
    return db.scalars(select(Kullanici).order_by(Kullanici.id)).all()


@router.delete("/kullanicilar/{id}", status_code=status.HTTP_204_NO_CONTENT)
def kullanici_sil(id: int, k: Aktif, db: Db):
    # F-02: açıklı sürümde izinli roller listesine yanlışlıkla satıcı eklenmiş.
    izinli = ("admin", "satici") if acik("F-02") else ("admin",)
    if k.rol not in izinli:
        raise _yasak()
    hedef = db.get(Kullanici, id)
    if hedef is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Kayıt bulunamadı")
    bagli = (
        db.scalar(select(Siparis.id).where(or_(Siparis.musteri_id == id, Siparis.satici_id == id)).limit(1))
        or db.scalar(select(Urun.id).where(Urun.satici_id == id).limit(1))
        or db.scalar(select(Iade.id).where(or_(Iade.acan_id == id, Iade.satici_id == id)).limit(1))
    )
    if bagli is not None:
        raise HTTPException(status.HTTP_409_CONFLICT, "Kullanıcının siparişi, ürünü ya da iadesi var")
    db.delete(hedef)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.patch("/kullanicilar/{id}/rol", response_model=KullaniciCikti)
def rol_degistir(id: int, govde: RolGuncelle, k: Aktif, db: Db):
    # F-05: açıklı sürümde "kendi kaydı mı" kontrolü admin kontrolünün yerine geçmiş.
    if k.rol != "admin" and not (acik("F-05") and k.id == id):
        raise _yasak()
    hedef = db.get(Kullanici, id)
    if hedef is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Kayıt bulunamadı")
    hedef.rol = govde.rol
    db.commit()
    return hedef


@router.get("/raporlar/satis", response_model=SatisRaporu)
def satis_raporu(k: Aktif, db: Db):
    # F-06: açıklı sürümde satıcı da tüm satış raporunu görebilir.
    izinli = ("admin", "satici") if acik("F-06") else ("admin",)
    if k.rol not in izinli:
        raise _yasak()
    satirlar = db.execute(
        select(Siparis.satici_id, func.count(Siparis.id), func.coalesce(func.sum(Siparis.tutar), 0))
        .where(Siparis.durum != "iptal_edildi")
        .group_by(Siparis.satici_id)
        .order_by(Siparis.satici_id)
    ).all()
    saticilar = [SaticiSatisi(satici_id=s, siparis_sayisi=n, toplam_tutar=t) for s, n, t in satirlar]
    return SatisRaporu(
        siparis_sayisi=sum(x.siparis_sayisi for x in saticilar),
        toplam_tutar=sum(x.toplam_tutar for x in saticilar),
        saticilar=saticilar,
    )
