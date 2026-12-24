"""Yanıt karşılaştırıcı, yeniden okuma ve seçilebilir yöntemler (T23, T24, T25).

Yalnızca yanıt koduna bakmak yanıltır: bazı API'ler 200 dönüp boş ya da hata içeren gövde
döndürür, bazıları da 403 dönüp işlemi yine de yapar. Yöntemler:

- ``kod``: 2xx izinli (``durum_kodu``)
- ``kod+govde``: 2xx'te gövde de incelenir; okuma işlemlerinde yanıt, aynı isteğin **izinli**
  kullanıcıyla alınan yanıtıyla karşılaştırılır (``govde_farki``)
- ``kod+govde+okuma`` (varsayılan): ayrıca yazma işlemlerinden sonra kaynak yeniden okunur;
  ``basari.durum`` görüldüyse işlem gerçekten yapılmıştır, yanıt ne derse desin (``yeniden_okuma``)
"""

from __future__ import annotations

from typing import Any

from radde.harita import TEST_SAHIPLIKLERI
from radde.hazirlayici import HazirlamaHatasi, Hazirlayici, yol_doldur
from radde.kural import KuralSeti
from radde.oturum import Oturumlar
from radde.yurutucu import Deneme, Karar, deneyecek_kullanici, durum_kodu_karari

YONTEMLER = {"kod": "durum_kodu", "kod+govde": "govde_farki", "kod+govde+okuma": "yeniden_okuma"}
VARSAYILAN_YONTEM = "kod+govde+okuma"
DINAMIK_ALANLAR = frozenset({"id", "tarih", "zaman", "olusturma", "guncelleme", "created_at", "updated_at"})
HATA_ANAHTARLARI = frozenset({"hata", "error", "errors", "detail"})
BASARI_ANAHTARLARI = ("basarili", "success", "ok")
OKUMA = {"GET", "HEAD"}


def _bos(govde: Any) -> bool:
    return govde is None or govde == "" or govde == [] or govde == {}


def _hata_isareti(govde: Any) -> str | None:
    if not isinstance(govde, dict):
        return None
    anahtarlar = {k.lower() for k in govde}
    if anahtarlar & HATA_ANAHTARLARI:
        return f"gövdede hata alanı: {', '.join(sorted(anahtarlar & HATA_ANAHTARLARI))}"
    for a in BASARI_ANAHTARLARI:
        if govde.get(a) is False:
            return f"gövdede {a}: false"
    return None


def _yapi(govde: Any, yok_say: frozenset[str]) -> Any:
    """Değerlerden bağımsız yapı: sözlükte anahtarlar, listede ilk öğenin yapısı."""
    if isinstance(govde, dict):
        return frozenset(k for k in govde if k.lower() not in yok_say)
    if isinstance(govde, list):
        return ("liste", _yapi(govde[0], yok_say) if govde else None)
    return type(govde).__name__


def alan_farki(a: Any, b: Any, yok_say: frozenset[str] = DINAMIK_ALANLAR) -> list[str]:
    """İki sözlük arasında değeri farklı olan alanlar (dinamik alanlar hariç)."""
    if not (isinstance(a, dict) and isinstance(b, dict)):
        return [] if a == b else ["<tüm gövde>"]
    return sorted(k for k in set(a) | set(b) if k.lower() not in yok_say and a.get(k) != b.get(k))


def govde_karari(
    kod: int, govde: Any, referans: Any = None, *, referans_var: bool = False, yok_say=DINAMIK_ALANLAR
) -> tuple[str, str]:
    """T23: (izinli | yasak | belirsiz, gerekçe). ``referans``: izinli kullanıcının yanıt gövdesi."""
    if not 200 <= kod < 300:
        return "yasak", f"yanıt kodu {kod}"
    hata = _hata_isareti(govde)
    if hata:
        return "yasak", f"{kod} ama {hata}"
    if _bos(govde):
        if referans_var and not _bos(referans):
            return "yasak", f"{kod} ama boş yanıt; izinli kullanıcı dolu yanıt aldı"
        if referans_var or govde is None:
            return "izinli", f"yanıt kodu {kod}"
        return "belirsiz", f"{kod} ama boş yanıt; karşılaştıracak izinli yanıt yok"
    if referans_var and not _bos(referans) and _yapi(govde, yok_say) != _yapi(referans, yok_say):
        return "belirsiz", f"{kod} ama gövde yapısı izinli kullanıcının yanıtından farklı"
    farklar = alan_farki(govde, referans, yok_say) if referans_var else []
    ek = f"; izinli yanıttan farklı alanlar: {', '.join(farklar)}" if farklar else ""
    return (
        "izinli",
        f"yanıt kodu {kod}, gövde izinli yanıtla aynı yapıda{ek}" if referans_var else f"yanıt kodu {kod}",
    )


def _referans(kurallar: KuralSeti, oturumlar: Oturumlar, d: Deneme) -> tuple[bool, Any]:
    """Okuma işleminde aynı isteği bu aşamada izinli bir kullanıcıyla tekrarlar (yan etkisiz)."""
    for rol in kurallar.roller:
        for sahip in TEST_SAHIPLIKLERI:
            if not d.kural.izinli_mi(rol, sahip, d.kombinasyon.durum):
                continue
            try:
                kim = deneyecek_kullanici(kurallar, oturumlar, d.hazirlik, rol, sahip)
            except HazirlamaHatasi:
                continue
            metot, yol = yol_doldur(d.kural.uc, d.hazirlik.parametreler)
            y = oturumlar.istek(kim, metot, yol)
            if y.basarili:
                return True, y.govde
    return False, None


def karar_fonksiyonu(yontem: str, kurallar: KuralSeti, oturumlar: Oturumlar) -> Karar:
    if yontem not in YONTEMLER:
        raise ValueError(f"Bilinmeyen yöntem: {yontem} (seçenekler: {', '.join(YONTEMLER)})")
    if yontem == "kod":
        return durum_kodu_karari

    def karar(d: Deneme, hz: Hazirlayici) -> tuple[str, dict | None, str]:
        metot = d.kural.uc.split(" ", 1)[0].upper()
        basari = d.kural.basari
        once = d.kombinasyon.durum

        # T24: yazma işleminden sonra yeniden okuma. Durum gerçekten değiştiyse yanıt ne derse desin izinli.
        if yontem == "kod+govde+okuma" and metot not in OKUMA and basari and basari.durum:
            tanim = kurallar.tanimlar[d.kural.kaynak]
            if tanim.oku is not None and once != basari.durum:
                sonra = hz.durum_oku(d.kural.kaynak, d.hazirlik.parametreler)
                okuyan = hz.oturumlar.yapilandirma.rolun_kullanicilari(tanim.oku.rol)[0].ad
                o_metot, o_yol = yol_doldur(tanim.oku.uc, d.hazirlik.parametreler)
                dogrulama = {
                    "istek": {
                        "metot": o_metot, "yol": o_yol, "kullanici": okuyan,
                        "basliklar": {"Authorization": f"Bearer $TOKEN_{okuyan.upper()}"},
                    },
                    "once": once,
                    "sonra": str(sonra),
                }  # fmt: skip
                if sonra == basari.durum:
                    neden = f"yeniden okumada durum '{once}' -> '{sonra}'"
                    if not d.yanit.basarili:
                        neden += f" (yanıt {d.yanit.kod} olsa da işlem yapıldı)"
                    return "izinli", dogrulama, neden
                return "yasak", dogrulama, f"yeniden okumada durum değişmedi ('{sonra}'), yanıt {d.yanit.kod}"

        if basari and basari.kodlar and d.yanit.kod not in basari.kodlar:
            return "yasak", None, f"yanıt kodu {d.yanit.kod}, başarı kodları {list(basari.kodlar)}"

        referans_var, referans = (False, None)
        if metot in OKUMA and d.yanit.basarili:
            referans_var, referans = _referans(kurallar, oturumlar, d)
        gercek, gerekce = govde_karari(d.yanit.kod, d.yanit.govde, referans, referans_var=referans_var)
        return gercek, None, gerekce

    return karar
