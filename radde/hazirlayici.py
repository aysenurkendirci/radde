"""Durum hazırlayıcı ve sahiplik takibi (T19, T20).

Kaynak ``olustur`` ile yaratılır, geçiş grafiğinde başlangıçtan hedef duruma **en kısa yol** (BFS)
sırayla doğru kullanıcılarla uygulanır ve her adımdan sonra ``oku`` ile durum doğrulanır.

Sahiplik, kaynak oluşturulduktan sonra okunarak belirlenir: kural dosyasındaki ``sahipler``
(rol -> JSON yolu) kaynağın o roldeki sahibinin id'sini verir; id, test kullanıcısının giriş
yanıtındaki ``kimlik`` ile eşleştirilir. Böylece satıcının sahipliği siparişteki ürünün
satıcısından, müşterinin sahipliği siparişi verenden gelir.

Durumsuz kaynakta (#59, ``durumlar`` yok) yalnızca ``olustur`` çağrılır; geçiş ve durum doğrulaması yoktur.
``oku`` verilmişse kaydın okunabildiği doğrulanır ve sahiplik okuma yanıtından, verilmemişse oluşturma
yanıtından çıkarılır.

Var olan kaynakta (#59 2/3, ``var_olan``) hiçbir şey oluşturulmaz: denenen rolün ilk test kullanıcısı kaydın
sahibidir; kaydın id'si onun giriş kimliği (``var_olan: kimlik``) ya da kural dosyasında o kullanıcıya verilen
id'dir. ``kendisi`` hücresinde işlemi sahibi, ``baskasi`` hücresinde aynı rolün diğer kullanıcısı dener.
"""

from __future__ import annotations

import re
from collections import deque
from dataclasses import dataclass, field
from typing import Any

from radde import jsonyol
from radde.kural import DURUMSUZ, Gecis, KuralSeti
from radde.oturum import Oturumlar

_PARAMETRE = re.compile(r"\{([A-Za-z_][A-Za-z0-9_]*)\}")


class HazirlamaHatasi(RuntimeError):
    """Kaynak istenen duruma getirilemedi. Bulgu sayılmaz; hücre 'denenemedi' olur."""


@dataclass
class Adim:
    sira: int
    islem: str
    uc: str  # şablon: "POST /siparisler/{id}/odeme"
    kullanici: str
    kaynak: str
    kod: int | None = None
    govde: Any = None
    id_yolu: str | None = None  # oluşturma adımında yanıttaki id'nin yolu
    ihlal: bool = False

    def rapor(self) -> dict:
        d = {"sira": self.sira, "islem": self.islem, "uc": self.uc, "kullanici": self.kullanici}
        if self.ihlal:
            d["ihlal"] = True
        return d


@dataclass
class Hazirlik:
    kaynak: str
    durum: str
    id: Any
    parametreler: dict[str, Any]  # yoldaki {ad} -> değer; "id" dahil
    sahipler: dict[str, str]  # rol -> kaynağın o roldeki sahibi olan test kullanıcısı
    adimlar: list[Adim] = field(default_factory=list)


def yol_doldur(uc: str, parametreler: dict[str, Any]) -> tuple[str, str]:
    """``"POST /a/{id}"`` -> ``("POST", "/a/42")``."""
    metot, yol = uc.split(" ", 1)

    def degistir(m: re.Match) -> str:
        if m.group(1) not in parametreler:
            raise HazirlamaHatasi(f"{uc}: '{m.group(1)}' parametresinin değeri yok")
        return str(parametreler[m.group(1)])

    return metot, _PARAMETRE.sub(degistir, yol)


@dataclass
class Hazirlayici:
    kurallar: KuralSeti
    oturumlar: Oturumlar

    def _ilk(self, rol: str) -> str:
        kullanicilar = self.oturumlar.yapilandirma.rolun_kullanicilari(rol)
        if not kullanicilar:
            raise HazirlamaHatasi(f"'{rol}' rolünde test kullanıcısı yok")
        return kullanicilar[0].ad

    def en_kisa_yol(self, kaynak: str, hedef: str) -> list[Gecis]:
        tanim = self.kurallar.tanimlar[kaynak]
        baslangic = tanim.durumlar[0]
        onceki: dict[str, Gecis | None] = {baslangic: None}
        kuyruk = deque([baslangic])
        while kuyruk:
            d = kuyruk.popleft()
            if d == hedef:
                break
            for g in tanim.gecisler.values():
                if g.onceki == d and g.hedef not in onceki:
                    onceki[g.hedef] = g
                    kuyruk.append(g.hedef)
        if hedef not in onceki:
            raise HazirlamaHatasi(f"{kaynak}: '{baslangic}' durumundan '{hedef}' durumuna geçiş yolu yok")
        yol: list[Gecis] = []
        d = hedef
        while onceki[d] is not None:
            yol.append(onceki[d])
            d = onceki[d].onceki
        return list(reversed(yol))

    def _kayit_oku(self, kaynak: str, parametreler: dict[str, Any]) -> Any:
        oku = self.kurallar.tanimlar[kaynak].oku
        metot, yol = yol_doldur(oku.uc, parametreler)
        y = self.oturumlar.istek(self._ilk(oku.rol), metot, yol)
        if not y.basarili:
            raise HazirlamaHatasi(f"{kaynak} okunamadı: {oku.uc} {y.kod}")
        return y.govde

    def _durum_oku(self, kaynak: str, parametreler: dict[str, Any]) -> tuple[Any, Any]:
        oku = self.kurallar.tanimlar[kaynak].oku
        if oku.durum_alani is None:
            raise HazirlamaHatasi(f"{kaynak}: kaynak durumsuz, durumu okunamaz")
        govde = self._kayit_oku(kaynak, parametreler)
        try:
            return jsonyol.oku(govde, oku.durum_alani), govde
        except jsonyol.JsonYoluHatasi as e:
            raise HazirlamaHatasi(f"{kaynak} okuma yanıtında durum yok: {e}") from None

    def durum_oku(self, kaynak: str, parametreler: dict[str, Any]) -> Any:
        return self._durum_oku(kaynak, parametreler)[0]

    def _var_olan(self, kaynak: str, rol: str | None) -> Hazirlik:
        tanim = self.kurallar.tanimlar[kaynak]
        if rol is None:
            raise HazirlamaHatasi(f"{kaynak}: var olan kaynak için denenen rol gerekli")
        kullanicilar = self.oturumlar.yapilandirma.rolun_kullanicilari(rol)
        if not kullanicilar:
            raise HazirlamaHatasi(f"'{rol}' rolünde test kullanıcısı yok")
        sahibi = kullanicilar[0].ad
        if tanim.var_olan.kimlikler is None:
            kayit_id = self.oturumlar.kimlik(sahibi)
            if kayit_id is None:
                raise HazirlamaHatasi(
                    f"{kaynak}: var olan kayıt sahibinin kimliğiyle bulunur; "
                    f"{sahibi} için 'giris.kimlik' tanımlı değil"
                )
        else:
            kayit_id = tanim.var_olan.kayit_id(rol, 0)
        parametreler: dict[str, Any] = {"id": kayit_id}
        adimlar: list[Adim] = []
        if tanim.oku:
            okuyan = self._ilk(tanim.oku.rol)
            metot, yol = yol_doldur(tanim.oku.uc, parametreler)
            y = self.oturumlar.istek(okuyan, metot, yol)
            adimlar.append(Adim(1, f"{kaynak} oku", tanim.oku.uc, okuyan, kaynak, y.kod))
            if not y.basarili:
                raise HazirlamaHatasi(f"{kaynak} {kayit_id} okunamadı: {tanim.oku.uc} {y.kod}")
        return Hazirlik(kaynak, DURUMSUZ, kayit_id, parametreler, {rol: sahibi}, adimlar)

    def hazirla(self, kaynak: str, durum: str, rol: str | None = None) -> Hazirlik:
        """``rol``: hücrede denenen rol; yalnızca var olan kaynakta kaydı seçmek için kullanılır."""
        tanim = self.kurallar.tanimlar.get(kaynak)
        if tanim is not None and tanim.var_olan is not None:
            return self._var_olan(kaynak, rol)
        if tanim is None or tanim.olustur is None:
            raise HazirlamaHatasi(f"{kaynak}: kural dosyasında 'olustur' ya da 'var_olan' tanımlı değil")
        if tanim.oku is None and not tanim.durumsuz:
            raise HazirlamaHatasi(f"{kaynak}: kural dosyasında 'oku' tanımlı değil")
        adimlar: list[Adim] = []
        parametreler: dict[str, Any] = {}

        if tanim.olustur.once:
            once = tanim.olustur.once
            ust = self.hazirla(once.kaynak, once.durum)
            adimlar.extend(ust.adimlar)
            parametreler[once.parametre] = ust.id

        olusturan = self._ilk(tanim.olustur.rol)
        metot, yol = yol_doldur(tanim.olustur.uc, parametreler)
        y = self.oturumlar.istek(olusturan, metot, yol, json_govde=tanim.olustur.govde)
        adimlar.append(
            Adim(
                len(adimlar) + 1, f"{kaynak} oluştur", tanim.olustur.uc, olusturan, kaynak, y.kod,
                govde=tanim.olustur.govde, id_yolu=tanim.olustur.id,
            )
        )  # fmt: skip
        if not y.basarili:
            raise HazirlamaHatasi(f"{kaynak} oluşturulamadı: {tanim.olustur.uc} {y.kod}")
        try:
            kaynak_id = jsonyol.oku(y.govde, tanim.olustur.id)
        except jsonyol.JsonYoluHatasi as e:
            raise HazirlamaHatasi(f"{kaynak} oluşturma yanıtında id yok: {e}") from None
        parametreler["id"] = kaynak_id

        if tanim.durumsuz:
            mevcut = DURUMSUZ
            govde = self._kayit_oku(kaynak, parametreler) if tanim.oku else y.govde
        else:
            mevcut, govde = self._durum_oku(kaynak, parametreler)
        sahipler: dict[str, str] = {}
        for rol, yol_ifadesi in tanim.sahipler.items():
            try:
                ad = self.oturumlar.kimlikten_kullanici(jsonyol.oku(govde, yol_ifadesi), rol)
            except jsonyol.JsonYoluHatasi:
                ad = None
            if ad:
                sahipler[rol] = ad

        for g in self.en_kisa_yol(kaynak, durum):
            if g.sahip == "kendisi":
                if g.rol not in sahipler:
                    raise HazirlamaHatasi(
                        f"{kaynak}: '{g.rol}' rolünde kaynağın sahibi test kullanıcısı değil"
                    )
                yapan = sahipler[g.rol]
            elif g.sahip == "baskasi":
                yapan = next(
                    (
                        k.ad
                        for k in self.oturumlar.yapilandirma.rolun_kullanicilari(g.rol)
                        if k.ad != sahipler.get(g.rol)
                    ),
                    None,
                )
                if yapan is None:
                    raise HazirlamaHatasi(f"{kaynak}: '{g.rol}' rolünde ikinci kullanıcı yok")
            else:
                yapan = self._ilk(g.rol)
            metot, yol = yol_doldur(g.uc, parametreler)
            y = self.oturumlar.istek(yapan, metot, yol)
            adimlar.append(Adim(len(adimlar) + 1, f"{g.hedef} yap", g.uc, yapan, kaynak, y.kod))
            if not y.basarili:
                raise HazirlamaHatasi(f"{kaynak} '{g.hedef}' durumuna geçirilemedi: {g.uc} ({yapan}) {y.kod}")
            mevcut = self.durum_oku(kaynak, parametreler)
            if mevcut != g.hedef:
                raise HazirlamaHatasi(f"{kaynak}: {g.uc} sonrası durum '{mevcut}', beklenen '{g.hedef}'")

        if mevcut != durum:
            raise HazirlamaHatasi(f"{kaynak}: durum '{mevcut}', beklenen '{durum}'")
        return Hazirlik(kaynak, durum, kaynak_id, parametreler, sahipler, adimlar)
