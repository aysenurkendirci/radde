"""Yalnızca demo ortamında (``RADDE_DEMO=1``) çalışan uçlar. OpenAPI şemasında görünmez."""

import os

from fastapi import APIRouter, HTTPException, status

from app.aciklar import acik_olanlar, mod
from app.db import sifirla

router = APIRouter(prefix="/test", tags=["test"], include_in_schema=False)


def _demo_mu() -> None:
    if os.environ.get("RADDE_DEMO") != "1":
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Not Found")


@router.post("/sifirla")
def veritabanini_sifirla():
    _demo_mu()
    sifirla()
    return {"durum": "sifirlandi"}


@router.get("/aciklar")
def aciklari_listele():
    _demo_mu()
    return {"mod": mod(), "aciklar": acik_olanlar()}
