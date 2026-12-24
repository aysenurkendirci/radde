from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import oturum
from app.guvenlik import parola_dogru, token_uret
from app.models import Kullanici
from app.semalar import GirisIstegi, GirisYaniti

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/giris", response_model=GirisYaniti)
def giris(istek: GirisIstegi, db: Annotated[Session, Depends(oturum)]):
    kullanici = db.scalar(select(Kullanici).where(Kullanici.ad == istek.kullanici))
    if kullanici is None or not parola_dogru(istek.parola, kullanici.parola_ozeti):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Kullanıcı adı ya da parola hatalı")
    return GirisYaniti(
        token=token_uret(kullanici.id, kullanici.rol), kullanici_id=kullanici.id, rol=kullanici.rol
    )
