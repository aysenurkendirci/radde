"""Test yürütücü (T21): ``radde tara``.

Her kombinasyon (kural × rol × sahiplik × durum) için: sıfırla → hazırla → işlemi dene → kaydet.
Bu aşamada izinli/yasak kararı yanıt koduna göre verilir (2xx = izinli); yeniden okuma ile
doğrulama F3'te ``karar`` parametresiyle eklenir. Çıktı radde/rapor.schema.json'a uyar.
"""

from __future__ import annotations

import time
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

import httpx

from radde import __version__
from radde.bulgu import parmak_izi, risk, siniflandir
from radde.harita import Kombinasyon, tum_kombinasyonlar
from radde.hazirlayici import Adim, HazirlamaHatasi, Hazirlayici, Hazirlik, yol_doldur
from radde.istemci import GuvenlikHatasi, Yanit
from radde.kural import DURUMSUZ, SAHIPSIZ, Kural, KuralSeti
from radde.oturum import OturumHatasi, Oturumlar

OKUMA = {"GET", "HEAD"}


class TaramaKesildi(RuntimeError):
    """Tarama ortasında hedefe ulaşılamadı (T37).

    ``rapor`` o ana kadarki sonuçları içerir; kalan hücreler ``denenemedi`` ve nedenlidir. Komut satırı
    raporu yine yazar (CI'da bakılacak bir şey kalsın) ve 3 ile çıkar.
    """

    def __init__(self, rapor: dict, neden: Exception):
        super().__init__(f"tarama kesildi: hedefe ulaşılamadı ({neden})")
        self.rapor = rapor
        self.neden = neden


@dataclass
class Deneme:
    """Bir kombinasyonun sonucu; karar fonksiyonu bunu ``izinli`` ya da ``yasak`` diye yorumlar."""

    kombinasyon: Kombinasyon
    kural: Kural
    hazirlik: Hazirlik
    kullanici: str
    yanit: Yanit


# Karar: (gercek, dogrulama, gerekce). gercek: "izinli" | "yasak" | "belirsiz" (radde/karsilastir.py)
Karar = Callable[[Deneme, Hazirlayici], tuple[str, dict | None, str]]


def durum_kodu_karari(deneme: Deneme, _: Hazirlayici) -> tuple[str, dict | None, str]:
    return ("izinli" if deneme.yanit.basarili else "yasak"), None, f"yanıt kodu {deneme.yanit.kod}"


def deneyecek_kullanici(kurallar: KuralSeti, oturumlar: Oturumlar, h: Hazirlik, rol: str, sahip: str) -> str:
    """T20: ``kendisi`` için kaynağın o roldeki sahibi, ``baskasi`` için aynı rolden diğer kullanıcı.
    Sahipliği olmayan rol (ör. admin) ve kaynaksız işlem (sahip ``-``) için rolün ilk kullanıcısıdır."""
    adaylar = [k.ad for k in oturumlar.yapilandirma.rolun_kullanicilari(rol)]
    if not adaylar:
        raise HazirlamaHatasi(f"'{rol}' rolünde test kullanıcısı yok")
    if sahip == SAHIPSIZ or rol not in kurallar.tanimlar[h.kaynak].sahipler:
        return adaylar[0]
    sahibi = h.sahipler.get(rol)
    if sahip == "kendisi":
        if sahibi is None:
            raise HazirlamaHatasi(f"{h.kaynak}: '{rol}' rolünde kaynağın sahibi bir test kullanıcısı değil")
        return sahibi
    baska = [a for a in adaylar if a != sahibi]
    if not baska:
        raise HazirlamaHatasi(f"'{rol}' rolünde ikinci test kullanıcısı yok")
    return baska[0]


def _istek_raporu(kayit) -> dict:
    d: dict[str, Any] = {"metot": kayit.metot, "yol": kayit.yol, "kullanici": kayit.kullanici}
    if "Authorization" in kayit.istek_basliklari:
        d["basliklar"] = {"Authorization": kayit.istek_basliklari["Authorization"]}
    if kayit.istek_govdesi is not None:
        d["govde"] = kayit.istek_govdesi
    return d


def tara(
    kurallar: KuralSeti,
    oturumlar: Oturumlar,
    *,
    kural_dosyasi: str = "",
    karar: Karar = durum_kodu_karari,
    karsilastirma_yontemi: str = "durum_kodu",
    ilerleme: Callable[[int, int, Kombinasyon], None] | None = None,
) -> dict:
    from radde.yeniden import komutlar

    istemci = oturumlar.istemci
    yapilandirma = oturumlar.yapilandirma
    hazirlayici = Hazirlayici(kurallar, oturumlar)
    baslangic = datetime.now(UTC)
    saat = time.monotonic()
    harita: list[dict] = []
    bulgular: list[dict] = []
    kombinasyonlar = tum_kombinasyonlar(kurallar)

    def rapor() -> dict:
        return {
            "sema_surumu": 1,
            "tarama": {
                "hedef": yapilandirma.hedef.adres,
                "openapi": yapilandirma.openapi_adresi,
                "kural_dosyasi": kural_dosyasi,
                "baslangic": baslangic.isoformat(timespec="seconds"),
                "sure_sn": round(time.monotonic() - saat, 2),
                "istek_sayisi": istemci.istek_sayisi,
                "motor_surumu": f"radde {__version__}",
                "karsilastirma_yontemi": karsilastirma_yontemi,
                "kullanicilar": {k.ad: k.rol for k in yapilandirma.kullanicilar.values()},
            },
            "harita": harita,
            "bulgular": bulgular,
        }

    for sira, k in enumerate(kombinasyonlar, start=1):
        if ilerleme:
            ilerleme(sira, len(kombinasyonlar), k)
        kural = kurallar.kural(k.kural)
        beklenen = "izinli" if k.beklenen_izinli else "yasak"
        hucre = {"kural": k.kural, "rol": k.rol, "sahip": k.sahip, "durum": k.durum, "beklenen": beklenen}
        try:
            if kural.uc is None:
                raise HazirlamaHatasi(f"{k.kural}: kuralda 'uc' yok")
            var_olan = not kural.kaynaksiz and kurallar.tanimlar[kural.kaynak].var_olan is not None
            if var_olan and kural.uc.split(" ", 1)[0] not in OKUMA and not yapilandirma.hedef.sifirla:
                # Var olan kayıt değişir (silme, rol değiştirme); sonraki hücreler bozuk veriyle başlamasın.
                raise HazirlamaHatasi(
                    f"{k.kural}: var olan kaydı değiştiriyor; geri almak için hedefte 'sifirla' gerekli"
                )
            if yapilandirma.hedef.sifirla:
                metot, yol = yapilandirma.hedef.sifirla.split(" ", 1)
                if not istemci.istek(metot, yol).basarili:
                    raise HazirlamaHatasi(f"Hedef sıfırlanamadı: {yapilandirma.hedef.sifirla}")
            if kural.kaynaksiz:  # koleksiyon işlemi: hazırlanacak kayıt yok
                h = Hazirlik(kural.kaynak, DURUMSUZ, None, {}, {})
            else:
                h = hazirlayici.hazirla(kural.kaynak, k.durum, rol=k.rol)
            kim = deneyecek_kullanici(kurallar, oturumlar, h, k.rol, k.sahip)
            metot, yol = yol_doldur(kural.uc, h.parametreler)
            y = oturumlar.istek(kim, metot, yol, json_govde=kural.govde)
            gercek, dogrulama, gerekce = karar(Deneme(k, kural, h, kim, y), hazirlayici)
        except (HazirlamaHatasi, GuvenlikHatasi, OturumHatasi) as e:
            harita.append({**hucre, "gercek": None, "sonuc": "denenemedi", "aciklama": str(e)})
            continue
        except httpx.TransportError as e:
            # Hedef gitti: kalan hücreleri denemeden kapat, eldekiyle raporu ver.
            kesinti = TaramaKesildi({}, e)
            for kalan in kombinasyonlar[sira - 1 :]:
                harita.append(
                    {
                        "kural": kalan.kural, "rol": kalan.rol, "sahip": kalan.sahip, "durum": kalan.durum,
                        "beklenen": "izinli" if kalan.beklenen_izinli else "yasak",
                        "gercek": None, "sonuc": "denenemedi", "aciklama": str(kesinti),
                    }
                )  # fmt: skip
            kesinti.rapor = rapor()
            raise kesinti from e

        if gercek == "belirsiz":
            harita.append({**hucre, "gercek": None, "sonuc": "belirsiz", "aciklama": gerekce})
            continue
        if gercek == beklenen:
            sonuc = "uyumlu"
        elif beklenen == "yasak":
            sonuc = "ihlal"
        else:
            sonuc = "kisitli"  # kural izin veriyor ama API reddetti: güvenlik bulgusu değil
        harita.append({**hucre, "gercek": gercek, "sonuc": sonuc})
        if sonuc != "ihlal":
            continue

        ihlal = Adim(
            len(h.adimlar) + 1, f"{kural.islem}", kural.uc, kim, kural.kaynak, y.kod, govde=kural.govde
        )
        ihlal.ihlal = True
        yol_adimlari = [*h.adimlar, ihlal]
        kanit: dict[str, Any] = {
            "istek": _istek_raporu(y.kayit),
            "yanit": {"kod": y.kod, "govde": y.kayit.yanit_govdesi},
        }
        if dogrulama:
            kanit["dogrulama"] = dogrulama
        bulgular.append(
            {
                "parmak_izi": parmak_izi(k.kural, k.rol, k.sahip, k.durum),
                "sinif": siniflandir(kurallar, kural, k.rol, k.sahip),
                "risk": risk(kural, metot, y.govde),
                "kural": k.kural, "rol": k.rol, "sahip": k.sahip, "durum": k.durum,
                "beklenen": beklenen, "gercek": gercek,
                "kanit": kanit,
                "en_kisa_yol": [a.rapor() for a in yol_adimlari],
                "yeniden_uretme": komutlar(
                    yol_adimlari, degiskenler={f"{kural.kaynak.upper()}_ID": h.id} if var_olan else None
                ),
                "yok_sayildi": False,
            }
        )  # fmt: skip

    return rapor()
