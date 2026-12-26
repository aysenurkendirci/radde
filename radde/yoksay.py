"""False-positive yönetimi: ``.radde-yoksay.yaml`` (T27, K-04).

Dosya, yok sayılan bulguların listesidir::

    - parmak_izi: siparis.iptal/musteri/baskasi/kargolandi
      gerekce: "Destek ekibi bu kurulumda iptal edebiliyor; kural güncellenecek."
      ekleyen: aysenur
      tarih: 2026-12-24
      bitis: 2027-03-01      # isteğe bağlı

- ``gerekce`` ve ``ekleyen`` zorunludur, boş olamaz.
- ``bitis`` günü dahil kayıt geçerlidir; ertesi gün bulgu yeniden raporlanır.
- Yok sayılan bulgu raporda kalır (``yok_sayildi: true``) ama CI kapısını etkilemez (T37).
"""

from __future__ import annotations

import subprocess
from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Any

import yaml

from radde.bulgu import BulguHatasi, parmak_izi_coz
from radde.harita import sahiplikler
from radde.kural import KuralSeti

VARSAYILAN_DOSYA = ".radde-yoksay.yaml"
_ALANLAR = {"parmak_izi", "gerekce", "ekleyen", "tarih", "bitis"}
_ZORUNLU = ("parmak_izi", "gerekce", "ekleyen", "tarih")
_BASLIK = (
    "# Radde yok sayma listesi (K-04, T27). Her kayıt için gerekçe zorunludur.\n"
    '# Ekleme: radde yoksay <parmak-izi> --gerekce "..."\n'
)


class YoksayHatasi(ValueError):
    """Yok sayma dosyası ya da yeni kayıt geçersiz."""


@dataclass(frozen=True)
class YoksayKaydi:
    parmak_izi: str
    gerekce: str
    ekleyen: str
    tarih: date
    bitis: date | None = None

    def aktif_mi(self, bugun: date) -> bool:
        return self.bitis is None or bugun <= self.bitis

    def rapor_alani(self) -> dict[str, str]:
        """Rapordaki ``bulgular[].yok_sayma`` alanı (rapor.schema.json)."""
        alan = {"gerekce": self.gerekce, "ekleyen": self.ekleyen, "tarih": self.tarih.isoformat()}
        if self.bitis is not None:
            alan["bitis"] = self.bitis.isoformat()
        return alan


def _tarih(deger: Any, yer: str) -> date:
    if isinstance(deger, date):  # YAML tırnaksız tarihi date olarak okur
        return deger
    if isinstance(deger, str):
        try:
            return date.fromisoformat(deger.strip())
        except ValueError:
            pass
    raise YoksayHatasi(f"{yer}: tarih YYYY-AA-GG biçiminde olmalı (verilen: {deger!r})")


def _metin(deger: Any, alan: str, yer: str) -> str:
    if not isinstance(deger, str) or not deger.strip():
        raise YoksayHatasi(f"{yer}: '{alan}' zorunlu ve boş olamaz")
    return deger.strip()


def _kayit(ham: Any, yer: str) -> YoksayKaydi:
    if not isinstance(ham, dict):
        raise YoksayHatasi(f"{yer}: kayıt bir sözlük olmalı")
    bilinmeyen = set(ham) - _ALANLAR
    if bilinmeyen:
        raise YoksayHatasi(f"{yer}: bilinmeyen alan(lar): {', '.join(sorted(bilinmeyen))}")
    for alan in _ZORUNLU:
        if alan not in ham:
            raise YoksayHatasi(f"{yer}: '{alan}' zorunlu")
    try:
        parmak_izi = str(parmak_izi_coz(ham["parmak_izi"]))
    except BulguHatasi as e:
        raise YoksayHatasi(f"{yer}: {e}") from None
    tarih = _tarih(ham["tarih"], f"{yer}.tarih")
    bitis = _tarih(ham["bitis"], f"{yer}.bitis") if ham.get("bitis") is not None else None
    if bitis is not None and bitis < tarih:
        raise YoksayHatasi(f"{yer}: bitiş tarihi ({bitis}) ekleme tarihinden ({tarih}) önce olamaz")
    return YoksayKaydi(
        parmak_izi=parmak_izi,
        gerekce=_metin(ham["gerekce"], "gerekce", yer),
        ekleyen=_metin(ham["ekleyen"], "ekleyen", yer),
        tarih=tarih,
        bitis=bitis,
    )


def kayit_olustur(ham: Any, yer: str = "kayit") -> YoksayKaydi:
    """Tek bir kaydı doğrular (ör. komut satırından ya da testlerden gelen sözlük)."""
    return _kayit(ham, yer)


def ayristir(veri: Any) -> list[YoksayKaydi]:
    """YAML'dan okunmuş veriyi doğrular. Boş dosya boş listedir."""
    if veri is None:
        return []
    if not isinstance(veri, list):
        raise YoksayHatasi("Yok sayma dosyası bir liste olmalı (her öğe bir kayıt)")
    kayitlar: list[YoksayKaydi] = []
    gorulen: dict[str, int] = {}
    for i, ham in enumerate(veri, start=1):
        k = _kayit(ham, f"kayit[{i}]")
        if k.parmak_izi in gorulen:
            raise YoksayHatasi(
                f"kayit[{i}]: '{k.parmak_izi}' zaten kayit[{gorulen[k.parmak_izi]}] olarak var"
            )
        gorulen[k.parmak_izi] = i
        kayitlar.append(k)
    return kayitlar


def yukle(yol: str | Path = VARSAYILAN_DOSYA) -> list[YoksayKaydi]:
    """Dosyayı okur ve doğrular. Dosya yoksa hiçbir bulgu yok sayılmaz (boş liste)."""
    yol = Path(yol)
    if not yol.exists():
        return []
    try:
        veri = yaml.safe_load(yol.read_text(encoding="utf-8"))
    except yaml.YAMLError as e:
        raise YoksayHatasi(f"{yol}: YAML okunamadı: {e}") from e
    try:
        return ayristir(veri)
    except YoksayHatasi as e:
        raise YoksayHatasi(f"{yol}: {e}") from None


def parmak_izi_sorunu(parmak_izi: str, kurallar: KuralSeti) -> str | None:
    """Parmak izi bu kural setinde bir hücreye karşılık gelmiyorsa nedeni; geliyorsa ``None``."""
    try:
        pi = parmak_izi_coz(parmak_izi)
    except BulguHatasi as e:
        return str(e)
    try:
        kural = kurallar.kural(pi.kural)
    except KeyError:
        return f"{parmak_izi}: tanımsız kural '{pi.kural}'"
    if pi.rol not in kurallar.roller:
        return f"{parmak_izi}: tanımsız rol '{pi.rol}'"
    if pi.sahip not in sahiplikler(kural):
        if kural.kaynaksiz:
            return f"{parmak_izi}: '{kural.ad}' kaynaksız işlem; sahip ve durum '-' olmalı"
        return f"{parmak_izi}: '{kural.ad}' kaynağa bağlı; sahip 'kendisi' ya da 'baskasi' olmalı"
    if pi.durum not in kurallar.durumlari(kural):
        return f"{parmak_izi}: '{kural.kaynak}' kaynağında tanımsız durum '{pi.durum}'"
    return None


def kurallarla_dogrula(kayitlar: Iterable[YoksayKaydi], kurallar: KuralSeti) -> list[str]:
    """Kural setinde karşılığı olmayan kayıtlar (yazım hatası ya da silinmiş kural). Boşsa sorun yok."""
    return [s for k in kayitlar if (s := parmak_izi_sorunu(k.parmak_izi, kurallar))]


@dataclass
class Eslesme:
    aktif: dict[str, YoksayKaydi] = field(default_factory=dict)  # parmak izi -> geçerli kayıt
    suresi_dolan: list[YoksayKaydi] = field(default_factory=list)  # bulgu yeniden raporlanır
    kullanilmayan: list[YoksayKaydi] = field(default_factory=list)  # bulgusu yok: silinebilir


def eslestir(parmak_izleri: Iterable[str], kayitlar: Iterable[YoksayKaydi], bugun: date) -> Eslesme:
    """Bu taramanın bulgularını kayıtlarla eşleştirir."""
    bulunan = set(parmak_izleri)
    sonuc = Eslesme()
    for k in kayitlar:
        if k.parmak_izi not in bulunan:
            sonuc.kullanilmayan.append(k)
        elif k.aktif_mi(bugun):
            sonuc.aktif[k.parmak_izi] = k
        else:
            sonuc.suresi_dolan.append(k)
    return sonuc


def uygula(rapor: dict, kayitlar: Iterable[YoksayKaydi], bugun: date | None = None) -> Eslesme:
    """Rapordaki bulgulara geçerli kayıtları işler: ``yok_sayildi`` ve ``yok_sayma`` alanları.

    Süresi dolan kaydın bulgusu yeniden raporlanır (``yok_sayildi: false``). Eşleşmeyi döndürür;
    komut satırı süresi dolan ve kullanılmayan kayıtları buradan bildirir.
    """
    eslesme = eslestir((b["parmak_izi"] for b in rapor["bulgular"]), kayitlar, bugun or date.today())
    for b in rapor["bulgular"]:
        k = eslesme.aktif.get(b["parmak_izi"])
        b["yok_sayildi"] = k is not None
        if k is not None:
            b["yok_sayma"] = k.rapor_alani()
        else:
            b.pop("yok_sayma", None)
    return eslesme


def git_kullanicisi() -> str | None:
    """``git config user.name``; bulunamazsa ``None``."""
    try:
        cikti = subprocess.run(
            ["git", "config", "user.name"], capture_output=True, text=True, timeout=5, check=False
        )
    except (OSError, subprocess.SubprocessError):
        return None
    ad = cikti.stdout.strip()
    return ad or None


def _yaml_alani(k: YoksayKaydi) -> dict[str, Any]:
    return {
        "parmak_izi": k.parmak_izi,
        "gerekce": k.gerekce,
        "ekleyen": k.ekleyen,
        "tarih": k.tarih,
        **({"bitis": k.bitis} if k.bitis else {}),
    }


def _blok(kayitlar: Iterable[YoksayKaydi]) -> str:
    # safe_dump tırnak, iki nokta ve satır sonu içeren gerekçeyi doğru kaçırır.
    return yaml.safe_dump([_yaml_alani(k) for k in kayitlar], allow_unicode=True, sort_keys=False, width=1000)


def _bastaki_yorumlar(metin: str) -> str:
    """Dosyanın başındaki yorum ve boş satırlar (baştan yazarken korunur)."""
    satirlar = []
    for satir in metin.splitlines(keepends=True):
        if satir.strip() and not satir.lstrip().startswith("#"):
            break
        satirlar.append(satir)
    return "".join(satirlar)


def _metin_kayitlari(metin: str) -> list[YoksayKaydi] | None:
    """Metin geçerli bir yok sayma dosyasıysa kayıtları, değilse ``None``."""
    try:
        return ayristir(yaml.safe_load(metin))
    except (yaml.YAMLError, YoksayHatasi):
        return None


def kayit_ekle(
    yol: str | Path,
    parmak_izi: str,
    gerekce: str,
    ekleyen: str,
    bitis: date | None = None,
    bugun: date | None = None,
    yenile: bool = False,
) -> YoksayKaydi:
    """Dosyaya yeni kayıt ekler; dosya yoksa oluşturulur.

    - Kayıt sona eklenir, mevcut içerik ve yorumlar korunur. Dosya akış biçimindeyse (ör. ``[]``)
      sona eklemek geçersiz YAML üretir; o zaman dosya blok biçiminde baştan yazılır (baştaki
      yorumlar korunur). Yazılacak metin her durumda önce yeniden okunup denetlenir.
    - Parmak izi zaten varsa reddedilir. ``yenile=True`` ise yalnızca **süresi dolmuş** kayıt yenisiyle
      değiştirilir; geçerli bir kayıt sessizce ezilmez.
    - Mevcut dosya geçersizse ya da bitiş tarihi geçmişse hiçbir şey yazılmaz.
    """
    yol = Path(yol)
    bugun = bugun or date.today()
    if bitis is not None and bitis < bugun:
        raise YoksayHatasi(f"Bitiş tarihi ({bitis}) geçmişte; kayıt hemen geçersiz olurdu")
    ham = {"parmak_izi": parmak_izi, "gerekce": gerekce, "ekleyen": ekleyen, "tarih": bugun}
    if bitis is not None:
        ham["bitis"] = bitis
    yeni = _kayit(ham, "yeni kayıt")

    mevcut = yukle(yol)
    eski = next((k for k in mevcut if k.parmak_izi == yeni.parmak_izi), None)
    if eski is not None:
        if eski.aktif_mi(bugun):
            sure = f" ({eski.bitis} tarihine kadar)" if eski.bitis else ""
            raise YoksayHatasi(f"'{yeni.parmak_izi}' zaten yok sayılıyor{sure} ({yol})")
        if not yenile:
            raise YoksayHatasi(
                f"'{yeni.parmak_izi}' için süresi {eski.bitis} tarihinde dolmuş bir kayıt var ({yol}); "
                "yeni gerekçeyle uzatmak için --yenile kullan"
            )
    hedef = [yeni if k is eski else k for k in mevcut] + ([] if eski else [yeni])

    onceki = yol.read_text(encoding="utf-8") if yol.exists() else _BASLIK
    if onceki and not onceki.endswith("\n"):
        onceki += "\n"
    metin = onceki + _blok([yeni])
    if eski is not None or _metin_kayitlari(metin) != hedef:
        metin = (_bastaki_yorumlar(onceki) or _BASLIK) + _blok(hedef)
    if _metin_kayitlari(metin) != hedef:  # olmaması gerekir; yine de dosyayı bozma
        raise YoksayHatasi(f"{yol}: kayıt eklenince dosya geçersiz olacaktı; hiçbir şey yazılmadı")
    with open(yol, "w", encoding="utf-8", newline="\n") as f:
        f.write(metin)
    return yeni
