"""Durum makinesi ve işlem yetkileri (T06).

Bir işlemin hangi durumdan hangi duruma, kimin tarafından yapılabileceği **yalnızca burada**
tanımlıdır; düzeltilmiş sürümün doğruluğu bu tabloya dayanır. Yanıt kodları (K-05):

- rol işlemi hiçbir koşulda yapamıyorsa ``403``
- kaynak başkasına aitse ``404`` (varlığı sızdırılmaz)
- durum izin vermiyorsa ``409``
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass

from fastapi import HTTPException, status


@dataclass(frozen=True)
class Izin:
    rol: str
    sahip: bool  # True: işlemi yalnızca kaynağın (o roldeki) sahibi yapabilir
    durumlar: frozenset[str]


@dataclass(frozen=True)
class Islem:
    hedef: str | None  # işlem sonrası durum; None: durum değişmez
    izinler: tuple[Izin, ...]


def _i(rol: str, sahip: bool, *durumlar: str) -> Izin:
    return Izin(rol, sahip, frozenset(durumlar))


SIPARIS_DURUMLARI = ("olusturuldu", "odendi", "kargolandi", "teslim_edildi", "iptal_edildi")
IADE_DURUMLARI = ("acildi", "onaylandi", "reddedildi")

SIPARIS: dict[str, Islem] = {
    "odeme": Islem("odendi", (_i("musteri", True, "olusturuldu"),)),
    "kargo": Islem("kargolandi", (_i("satici", True, "odendi"),)),
    "teslim": Islem("teslim_edildi", (_i("admin", False, "kargolandi"),)),
    "iptal": Islem(
        "iptal_edildi",
        (
            _i("musteri", True, "olusturuldu", "odendi"),
            _i("admin", False, "olusturuldu", "odendi", "kargolandi", "teslim_edildi"),
        ),
    ),
    "iade_ac": Islem(None, (_i("musteri", True, "teslim_edildi"),)),
    "adres": Islem(None, (_i("musteri", True, "olusturuldu", "odendi", "kargolandi"),)),
}

IADE: dict[str, Islem] = {
    "onay": Islem("onaylandi", (_i("satici", True, "acildi"), _i("admin", False, "acildi"))),
    "red": Islem("reddedildi", (_i("satici", True, "acildi"), _i("admin", False, "acildi"))),
}


def rol_denetle(islem: Islem, rol: str, ek_izinler: Iterable[Izin] = ()) -> None:
    """Kaynak yüklenmeden önce: rol bu işlemi hiçbir koşulda yapamıyorsa 403."""
    if not any(i.rol == rol for i in (*islem.izinler, *ek_izinler)):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Bu rol bu işlemi yapamaz")


def denetle(
    islem: Islem,
    rol: str,
    sahip_mi: bool,
    durum: str,
    *,
    ek_izinler: Iterable[Izin] = (),
    sahiplik_denetimi: bool = True,
    ek_durumlar: Iterable[str] = (),
) -> None:
    """Rol, sahiplik ve durum denetimi; geçemezse uygun HTTP hatasını fırlatır.

    ``ek_izinler``, ``sahiplik_denetimi=False`` ve ``ek_durumlar`` yalnızca açıkları
    (``acik("...")``) kodlamak içindir; düzeltilmiş sürümde varsayılan değerleriyle çağrılır.
    """
    ek_izinler = tuple(ek_izinler)
    rol_denetle(islem, rol, ek_izinler)
    adaylar = [i for i in (*islem.izinler, *ek_izinler) if i.rol == rol]
    if sahiplik_denetimi:
        adaylar = [i for i in adaylar if not i.sahip or sahip_mi]
        if not adaylar:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Kayıt bulunamadı")
    ek = frozenset(ek_durumlar)
    if not any(durum in (i.durumlar | ek) for i in adaylar):
        raise HTTPException(status.HTTP_409_CONFLICT, f"'{durum}' durumunda bu işlem yapılamaz")
