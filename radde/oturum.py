"""Kullanıcı oturumları (T17): profillerle giriş, token önbelleği, süresi dolunca yeniden giriş."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from radde import jsonyol
from radde.istemci import Istemci, Yanit
from radde.yapilandirma import TestKullanicisi, Yapilandirma


class OturumHatasi(RuntimeError):
    """Test kullanıcısı giriş yapamadı."""


@dataclass
class Oturumlar:
    istemci: Istemci
    yapilandirma: Yapilandirma
    _tokenlar: dict[str, str] = field(default_factory=dict, init=False)
    _kimlikler: dict[str, Any] = field(default_factory=dict, init=False)

    def kullanici(self, ad: str) -> TestKullanicisi:
        try:
            return self.yapilandirma.kullanicilar[ad]
        except KeyError:
            raise OturumHatasi(f"Tanımsız test kullanıcısı: {ad}") from None

    def giris(self, ad: str) -> str:
        k = self.kullanici(ad)
        metot, yol = k.giris.uc.split(" ", 1)
        y = self.istemci.istek(metot, yol, json_govde=k.giris.govde, kullanici=ad)
        if not y.basarili:
            raise OturumHatasi(
                f"{ad} giriş yapamadı: {k.giris.uc} {y.kod} döndü (parolayı ve .env'i kontrol et)"
            )
        try:
            token = jsonyol.oku(y.govde, k.giris.token)
            if k.giris.kimlik:
                self._kimlikler[ad] = jsonyol.oku(y.govde, k.giris.kimlik)
        except jsonyol.JsonYoluHatasi as e:
            raise OturumHatasi(f"{ad} giriş yanıtı beklenen biçimde değil: {e}") from None
        self._tokenlar[ad] = str(token)
        return self._tokenlar[ad]

    def hepsi_giris(self) -> None:
        """Tüm test kullanıcılarını giriş yaptırır (tarama öncesi denetim, T37).

        Bir kullanıcı giriş yapamazsa tarama her hücreyi ``denenemedi`` yazıp 0 bulguyla bitmesin ve
        CI kapısı yanlışlıkla yeşil yanmasın diye en başta ``OturumHatasi`` verir.
        """
        for ad in self.yapilandirma.kullanicilar:
            self.giris(ad)

    def token(self, ad: str) -> str:
        return self._tokenlar.get(ad) or self.giris(ad)

    def kimlik(self, ad: str) -> Any:
        """Kullanıcının hedefteki id'si (yapılandırmada ``giris.kimlik`` verildiyse)."""
        if ad not in self._kimlikler:
            self.giris(ad)
        return self._kimlikler.get(ad)

    def kimlikten_kullanici(self, kimlik: Any, rol: str) -> str | None:
        for k in self.yapilandirma.rolun_kullanicilari(rol):
            if str(self.kimlik(k.ad)) == str(kimlik):
                return k.ad
        return None

    def istek(self, ad: str, metot: str, yol: str, json_govde: Any = None, yikici: bool = False) -> Yanit:
        """``ad`` kullanıcısının token'ıyla istek; 401 gelirse bir kez yeniden giriş yapılır."""
        y = self.istemci.istek(
            metot, yol, token=self.token(ad), kullanici=ad, json_govde=json_govde, yikici=yikici
        )
        if y.kod == 401:
            self._tokenlar.pop(ad, None)
            y = self.istemci.istek(
                metot, yol, token=self.token(ad), kullanici=ad, json_govde=json_govde, yikici=yikici
            )
        return y
