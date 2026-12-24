"""T16 ve T17: istemcinin güvenlik sınırları ve oturumlar (sahte HTTP katmanıyla)."""

import json

import httpx
import pytest

from radde.istemci import GuvenlikHatasi, Istemci, IzinsizHostHatasi, YikiciIslemHatasi
from radde.oturum import OturumHatasi, Oturumlar
from radde.yapilandirma import ayristir

HEDEF = {
    "adres": "http://localhost:8000",
    "openapi": "/openapi.json",
    "izinli_hostlar": ["localhost"],
    "saniyede_istek": 2,
}


def yapilandirma(**hedef):
    giris = {"uc": "POST /auth/giris", "token": "$.token", "kimlik": "$.id"}
    return ayristir(
        {
            "hedef": {**HEDEF, **hedef},
            "kullanicilar": {
                ad: {"rol": "musteri", "giris": {**giris, "govde": {"kullanici": ad, "parola": "p"}}}
                for ad in ("m1", "m2")
            },
        },
        ortam={},
    )


class SahteSaat:
    def __init__(self):
        self.t = 100.0
        self.uykular = []

    def __call__(self):
        return self.t

    def uyu(self, s):
        self.uykular.append(round(s, 3))
        self.t += s


def istemci(isleyici, **kw):
    saat = SahteSaat()
    i = Istemci(
        yapilandirma().hedef,
        istemci=httpx.Client(transport=httpx.MockTransport(isleyici)),
        saat=saat,
        uyku=saat.uyu,
        **kw,
    )
    return i, saat


def tamam(istek):
    return httpx.Response(200, json={"ok": True})


def test_izin_listesi_disindaki_adrese_istek_atilmaz():
    atilan = []
    i, _ = istemci(lambda r: atilan.append(r) or httpx.Response(200))
    with pytest.raises(IzinsizHostHatasi):
        i.istek("GET", "http://ornek.com/x")
    with pytest.raises(IzinsizHostHatasi):
        i.istek("GET", "http://localhost.ornek.com/x")
    assert atilan == [] and i.istek_sayisi == 0


def test_baska_hosta_yonlendirme_izlenmez():
    def isle(r):
        if r.url.path == "/a":
            return httpx.Response(302, headers={"Location": "http://kotu.site/b"})
        return httpx.Response(200)

    i, _ = istemci(isle)
    with pytest.raises(IzinsizHostHatasi):
        i.istek("GET", "/a")
    assert [k.kod for k in i.kayitlar] == [302]


def test_ayni_hosta_yonlendirme_izlenir_ve_sinirli():
    i, _ = istemci(
        lambda r: httpx.Response(307, headers={"Location": "/b"}) if r.url.path == "/a" else tamam(r)
    )
    assert i.istek("GET", "/a").kod == 200
    dongu, _ = istemci(lambda r: httpx.Response(302, headers={"Location": "/a"}))
    with pytest.raises(GuvenlikHatasi, match="yönlendirme"):
        dongu.istek("GET", "/a")


def test_hiz_siniri():
    i, saat = istemci(tamam)  # saniyede 2 istek -> 0.5 sn aralık
    for _ in range(3):
        i.istek("GET", "/x")
    assert saat.uykular == [0.5, 0.5]


def test_yikici_islem_izin_ister():
    i, _ = istemci(tamam)
    with pytest.raises(YikiciIslemHatasi):
        i.istek("DELETE", "/kullanicilar/1")
    with pytest.raises(YikiciIslemHatasi):
        i.istek("POST", "/sifirla", yikici=True)
    izinli, _ = istemci(tamam, yikici_izin=True)
    assert izinli.istek("DELETE", "/kullanicilar/1").kod == 200


def test_kayitlarda_gizli_bilgi_maskelenir():
    def isle(r):
        return httpx.Response(
            200,
            json={"token": "eyJgizli", "ic": {"parola": "x"}, "ad": "a"},
            headers={"Set-Cookie": "oturum=gizli"},
        )

    i, _ = istemci(isle)
    y = i.istek(
        "POST", "/auth/giris", token="eyJgizli-token", kullanici="musteri1", json_govde={"parola": "gizli"}
    )
    k = y.kayit
    assert k.istek_basliklari["Authorization"] == "Bearer $TOKEN_MUSTERI1"
    assert k.istek_govdesi == {"parola": "***"}
    assert k.yanit_govdesi == {"token": "***", "ic": {"parola": "***"}, "ad": "a"}
    assert k.yanit_basliklari["set-cookie"] == "***"
    assert "gizli" not in repr(i.kayitlar)
    assert y.govde["token"] == "eyJgizli"  # çağırana gerçek yanıt döner


# ---- T17: oturumlar ----


def giris_sunucusu(gecersiz=frozenset()):
    sayac = {"giris": 0}

    def isle(r):
        if r.url.path == "/auth/giris":
            sayac["giris"] += 1
            veri = json.loads(r.content)
            if veri["parola"] != "p":
                return httpx.Response(401)
            return httpx.Response(200, json={"token": f"t-{veri['kullanici']}-{sayac['giris']}", "id": 7})
        if r.headers.get("authorization", "").split()[-1] in gecersiz:
            return httpx.Response(401)
        return httpx.Response(200, json={"yetki": r.headers.get("authorization")})

    return isle, sayac


def test_oturum_token_onbellek_ve_yeniden_giris():
    isle, sayac = giris_sunucusu(gecersiz={"t-m1-1"})
    i, _ = istemci(isle)
    o = Oturumlar(i, yapilandirma())
    assert o.kimlik("m1") == 7
    y = o.istek("m1", "GET", "/siparisler")  # ilk token geçersiz sayılıyor -> yeniden giriş
    assert y.kod == 200 and y.govde["yetki"] == "Bearer t-m1-2"
    o.istek("m1", "GET", "/siparisler")
    assert sayac["giris"] == 2


def test_yanlis_parolada_anlasilir_hata():
    isle, _ = giris_sunucusu()
    y = yapilandirma()
    y.kullanicilar["m2"].giris.govde["parola"] = "yanlis"
    o = Oturumlar(istemci(isle)[0], y)
    with pytest.raises(OturumHatasi, match="m2 giriş yapamadı: POST /auth/giris 401"):
        o.token("m2")
    with pytest.raises(OturumHatasi, match="Tanımsız"):
        o.token("yok")
