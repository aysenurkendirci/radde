"""Kimlik doğrulama: parola özeti, JWT ve FastAPI bağımlılıkları.

İmza anahtarı ``RADDE_JWT_ANAHTARI`` ortam değişkenindedir. Token'da kullanıcı id'si ve rol
bulunur; yetki kararları ise her istekte veritabanındaki güncel rolle verilir.
"""

from __future__ import annotations

import hashlib
import hmac
import os
import secrets
from datetime import UTC, datetime, timedelta
from typing import Annotated

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.db import oturum

_YINELEME = 20_000
_bearer = HTTPBearer(auto_error=False, description="POST /auth/giris ile alınan token")


def parola_ozeti(parola: str) -> str:
    tuz = secrets.token_hex(8)
    ozet = hashlib.pbkdf2_hmac("sha256", parola.encode(), tuz.encode(), _YINELEME).hex()
    return f"{tuz}${ozet}"


def parola_dogru(parola: str, kayit: str) -> bool:
    tuz, ozet = kayit.split("$", 1)
    aday = hashlib.pbkdf2_hmac("sha256", parola.encode(), tuz.encode(), _YINELEME).hex()
    return hmac.compare_digest(aday, ozet)


def _anahtar() -> str:
    anahtar = os.environ.get("RADDE_JWT_ANAHTARI")
    if not anahtar:
        raise RuntimeError("RADDE_JWT_ANAHTARI ortam değişkeni tanımlı değil (bkz. .env.example)")
    return anahtar


def token_uret(kullanici_id: int, rol: str) -> str:
    yuk = {"sub": str(kullanici_id), "rol": rol, "exp": datetime.now(UTC) + timedelta(hours=8)}
    return jwt.encode(yuk, _anahtar(), algorithm="HS256")


def _yetkisiz() -> HTTPException:
    return HTTPException(status.HTTP_401_UNAUTHORIZED, "Kimlik doğrulanamadı", {"WWW-Authenticate": "Bearer"})


def aktif_kullanici(
    kimlik: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
    db: Annotated[Session, Depends(oturum)],
):
    from app.models import Kullanici

    if kimlik is None:
        raise _yetkisiz()
    try:
        yuk = jwt.decode(kimlik.credentials, _anahtar(), algorithms=["HS256"])
        kullanici = db.get(Kullanici, int(yuk["sub"]))
    except (jwt.PyJWTError, KeyError, ValueError):
        raise _yetkisiz() from None
    if kullanici is None:
        raise _yetkisiz()
    return kullanici


def rol_gerekli(*roller: str):
    """Yalnızca verilen rollerin geçebildiği bağımlılık; diğerleri 403 alır."""

    def denetle(kullanici=Depends(aktif_kullanici)):
        if kullanici.rol not in roller:
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Bu rol bu işlemi yapamaz")
        return kullanici

    return denetle
