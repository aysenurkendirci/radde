"""Deney 2 (deneyler/deney2.py): yanıltıcı katman ve ölçüm fonksiyonları.

Katman burada sahte bir ASGI uygulamasının önünde sınanır; gerçek demo API'nin önündeki davranışı
tests/entegrasyon/test_deney2_katman.py sınar.
"""

import asyncio
import importlib.util
import json
from pathlib import Path

import pytest

KOK = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("deney2", KOK / "deneyler" / "deney2.py")
deney2 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(deney2)

RET = json.dumps({"detail": "Kayıt bulunamadı"}).encode()
YOL = "/siparisler/7/iptal"


# ---------------------------------------------------------------- donustur


@pytest.mark.parametrize(
    ("profil", "metot", "kod", "beklenen"),
    [
        ("yumusak_ret", "GET", 404, (200, {"hata": "Kayıt bulunamadı"})),
        ("yumusak_ret", "POST", 403, (200, {"hata": "Kayıt bulunamadı"})),
        ("yumusak_ret", "POST", 409, (200, {"hata": "Kayıt bulunamadı"})),
        ("yumusak_ret", "GET", 200, None),
        ("yumusak_ret", "POST", 422, None),  # gövde doğrulaması yetki reddi değil
        ("bos_yanit", "GET", 403, (200, {})),
        ("bos_yanit", "GET", 404, (200, {})),
        ("bos_yanit", "POST", 404, None),
        ("sahte_basari", "POST", 409, (201, {"id": 7})),
        ("sahte_basari", "PATCH", 404, (201, {"id": 7})),
        ("sahte_basari", "GET", 404, None),
        ("sahte_basari", "POST", 200, None),
        ("durust", "GET", 404, None),
        ("durust", "POST", 409, None),
    ],
)
def test_donustur(profil, metot, kod, beklenen):
    assert deney2.donustur(profil, metot, YOL, kod, RET, basari_kodu=201) == beklenen


def test_sessiz_basari_yalnizca_acik_sayesinde_yapilan_yazmayi_gizler():
    def d(metot, kod, acik):
        return deney2.donustur("sessiz_basari", metot, YOL, kod, b"{}", acik_kullanildi=acik)

    assert d("POST", 200, True) == (403, {"detail": "Bu rol bu işlemi yapamaz"})
    assert d("POST", 200, False) is None  # düzeltilmiş denetimin de izin verdiği yazma
    assert d("POST", 409, True) is None  # zaten reddedilmiş
    assert d("GET", 200, True) is None  # okuma


def test_hata_metni_govdede_yoksa_koddan_uretilir():
    for govde in (b"", b"<html>", b'{"detail": ["liste"]}'):
        yeni = deney2.donustur("yumusak_ret", "GET", "/x", 403, govde)
        assert yeni == (200, {"hata": "istek reddedildi (403)"})


# ---------------------------------------------------------------- katman


class SahteUygulama:
    """Her isteğe aynı yanıtı iki parça halinde veren ASGI uygulaması."""

    def __init__(self, kod, govde=RET, sema=None, isaretle=False):
        self.kod, self.govde, self.sema, self.isaretle = kod, govde, sema or {"paths": {}}, isaretle

    def openapi(self):
        return self.sema

    async def __call__(self, scope, receive, send):
        if self.isaretle:  # deney2.acik_izleyici'nin denetle sarmalayıcısının yaptığı
            deney2.ACIK_KULLANILDI.get()["acik"] = True
        basliklar = [(b"content-type", b"application/json"), (b"x-ozel", b"1")]
        await send({"type": "http.response.start", "status": self.kod, "headers": basliklar})
        await send({"type": "http.response.body", "body": self.govde[:3], "more_body": True})
        await send({"type": "http.response.body", "body": self.govde[3:]})


def istek(katman, metot, yol):
    giden = []

    async def receive():
        return {"type": "http.request", "body": b"", "more_body": False}

    async def send(mesaj):
        giden.append(mesaj)

    asyncio.run(katman({"type": "http", "method": metot, "path": yol, "headers": []}, receive, send))
    basliklar = dict(giden[0]["headers"])
    govde = b"".join(m.get("body", b"") for m in giden[1:])
    return giden[0]["status"], basliklar, govde


def test_katman_reddi_yeniden_yazar_ve_uzunlugu_gunceller():
    katman = deney2.YanilticiKatman(SahteUygulama(404), "yumusak_ret")
    kod, basliklar, govde = istek(katman, "GET", "/siparisler/3")
    assert (kod, json.loads(govde)) == (200, {"hata": "Kayıt bulunamadı"})
    assert basliklar[b"content-length"] == str(len(govde)).encode()
    assert katman.yeniden_yazilan == 1


@pytest.mark.parametrize(
    ("profil", "yol"),
    [
        ("yumusak_ret", "/auth/giris"),
        ("yumusak_ret", "/test/sifirla"),
        ("yumusak_ret", "/saglik"),
        ("durust", "/siparisler/3"),
    ],
)
def test_katman_giris_sifirlama_saglik_ve_durust_profile_dokunmaz(profil, yol):
    katman = deney2.YanilticiKatman(SahteUygulama(403), profil)
    assert istek(katman, "POST", yol) == (403, {b"content-type": b"application/json", b"x-ozel": b"1"}, RET)
    assert katman.yeniden_yazilan == 0


def test_katman_sahte_basarida_ucun_belgelenen_kodunu_kullanir():
    sema = {
        "paths": {
            "/siparisler/{id}/iade": {"post": {"responses": {"201": {}, "422": {}}}},
            "/siparisler/{id}/odeme": {"parameters": [], "post": {"responses": {"200": {}, "422": {}}}},
            "/x/{id}": {"get": {"responses": {"200": {}}}},
            "/x/ozet": {"get": {"responses": {"203": {}}}},
        }
    }
    katman = deney2.YanilticiKatman(SahteUygulama(409, sema=sema), "sahte_basari")
    assert istek(katman, "POST", "/siparisler/5/iade")[::2] == (201, b'{"id": 5}')
    assert istek(katman, "POST", "/siparisler/5/odeme")[::2] == (200, b'{"id": 5}')
    assert istek(katman, "POST", "/baska/5")[0] == 200  # şemada yok
    # Sabit yol parametreli yoldan önce eşleşir.
    assert (katman._basari_kodu("GET", "/x/ozet"), katman._basari_kodu("get", "/x/9")) == (203, 200)


def test_katman_sessiz_basari_isaretini_istek_boyunca_tasir():
    katman = deney2.YanilticiKatman(SahteUygulama(200, b'{"id": 1}', isaretle=True), "sessiz_basari")
    assert istek(katman, "POST", YOL)[0] == 403
    katman.uygulama.isaretle = False
    assert istek(katman, "POST", YOL)[::2] == (200, b'{"id": 1}')
    assert katman.yeniden_yazilan == 1
    assert deney2.ACIK_KULLANILDI.get() is None  # istek bitince işaret kalkar


# ---------------------------------------------------------------- ölçüm

KURALLAR = {
    "siparis.goruntule": {"uc": "GET /siparisler/{id}", "basari_durum": None},
    "siparis.adres_degistir": {"uc": "PATCH /siparisler/{id}/adres", "basari_durum": None},
    "siparis.odeme": {"uc": "POST /siparisler/{id}/odeme", "basari_durum": "odendi"},
}


@pytest.mark.parametrize(
    ("parmak_izi", "neden"),
    [
        ("siparis.goruntule/musteri/baskasi/odendi", "okuma"),
        ("siparis.adres_degistir/musteri/baskasi/olusturuldu", "yazma, başarı yalnız yanıt koduyla tanımlı"),
        ("siparis.odeme/musteri/kendisi/odendi", "yazma, kayıt zaten hedef durumda"),
        ("siparis.odeme/satici/kendisi/olusturuldu", "yazma, durum doğrulanabilir"),
    ],
)
def test_yanlis_nedeni(parmak_izi, neden):
    assert deney2.yanlis_nedeni(parmak_izi, KURALLAR) == neden


def tarama(bulgular, yasak_hucre=10, belirsiz=0, istek_sayisi=100, yazilan=0):
    return {
        "bulgular": bulgular,
        "belirsiz": belirsiz,
        "kisitli": 0,
        "yasak_hucre": yasak_hucre,
        "istek": istek_sayisi,
        "yeniden_yazilan": yazilan,
    }


A = "siparis.goruntule/musteri/baskasi/odendi"
B = "siparis.odeme/satici/kendisi/olusturuldu"
C = "siparis.adres_degistir/musteri/baskasi/olusturuldu"
X = "siparis.odeme/musteri/kendisi/odendi"
GERCEK = {A, B, C}
ESLESME = {A: {"B-01"}, B: {"F-04"}, C: {"B-03", "F-04"}}
KAPSANABILIR = {"B-01", "B-03", "F-04", "D-01"}


def test_olc_dogru_kacan_ve_yanlis_alarm():
    sonuc = {"acikli": tarama([A, B, X], belirsiz=2, yazilan=5), "duzeltilmis": tarama([X], yasak_hucre=4)}
    o = deney2.olc(sonuc, GERCEK, ESLESME, KAPSANABILIR, 20, KURALLAR)
    assert o["bulgu"] == {"acikli": 3, "duzeltilmis": 1}
    assert (o["dogru"], o["kacan"], o["yanlis"]) == (2, [C], {"acikli": 1, "duzeltilmis": 1})
    assert (o["precision"], o["hucre_recall"]) == (0.5, 0.667)
    assert (o["bulunan_acik"], o["kacan_acik"]) == (["B-01", "F-04"], ["B-03", "D-01"])
    assert (o["recall_kapsanabilir"], o["recall"], o["yanlis_alarm_orani"]) == (0.5, 0.1, 0.25)
    assert o["yasak_hucre"] == {"acikli": 10, "duzeltilmis": 4}
    # Neden ve kural sayıları iki moddaki yanlış alarmların toplamı: aynı hücre iki modda da yanlışsa iki kez.
    assert o["yanlis_neden"] == {"yazma, kayıt zaten hedef durumda": 2}
    assert o["yanlis_kural"] == {"siparis.odeme": 2}
    assert o["kacan_neden"] == {"yazma, başarı yalnız yanıt koduyla tanımlı": 1}  # C: adres değiştirme
    assert o["belirsiz"] == {"acikli": 2, "duzeltilmis": 0}
    assert o["kisitli"] == {"acikli": 0, "duzeltilmis": 0}
    assert o["yeniden_yazilan"] == {"acikli": 5, "duzeltilmis": 0}


def test_olc_bulgu_yoksa_precision_tanimsiz():
    sonuc = {"acikli": tarama([]), "duzeltilmis": tarama([], yasak_hucre=0)}
    o = deney2.olc(sonuc, GERCEK, ESLESME, KAPSANABILIR, 20, KURALLAR)
    assert (o["precision"], o["hucre_recall"], o["yanlis_alarm_orani"]) == (None, 0.0, None)
    assert (o["bulunan_acik"], o["kacan_acik"]) == ([], sorted(KAPSANABILIR))


# ---------------------------------------------------------------- kayıtlı sonuç

SONUC = KOK / "docs" / "deneyler" / "deney2.json"


def test_kayitli_rapor_jsondan_uretilmis():
    s = json.loads(SONUC.read_text(encoding="utf-8"))
    assert set(s["sonuclar"]) == set(deney2.PROFILLER)
    assert all(set(v) == set(deney2.YONTEM_SIRASI) for v in s["sonuclar"].values())
    assert deney2.markdown(s) == SONUC.with_suffix(".md").read_text(encoding="utf-8")
