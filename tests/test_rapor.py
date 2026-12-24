"""T28: JSON rapor üretimi, şema uyumu ve maskeleme."""

import json
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import jsonschema
import pytest

from radde.harita import tum_kombinasyonlar
from radde.kural import yukle
from radde.rapor import (
    MASKE,
    Adim,
    Dogrulama,
    Istek,
    Kanit,
    RaporHatasi,
    Tarama,
    Yanit,
    basliklari_maskele,
    gizli_bilgi_kaldi_mi,
    govde_maskele,
    rapor_olustur,
    token_degiskeni,
    yaz,
)
from radde.yoksay import YoksayKaydi

KOK = Path(__file__).resolve().parents[1]
SEMA = json.loads((KOK / "radde" / "rapor.schema.json").read_text(encoding="utf-8"))
ORNEK = json.loads((KOK / "ornekler" / "rapor-ornek.json").read_text(encoding="utf-8"))
KURALLAR = yukle(KOK / "ornekler" / "kurallar" / "siparis.yaml")
BUGUN = date(2026, 12, 24)
JWT = "eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiIyIiwicm9sIjoibXVzdGVyaSJ9.c2lnbmF0dXJlLWRlZ2VyaQ"
PAROLA = "gizli-Parola-123"


# ---------------------------------------------------------------- örnek rapordan yürütücü çıktısı


def _istek(d):
    return Istek(d["metot"], d["yol"], d["kullanici"], dict(d.get("basliklar", {})), d.get("govde"))


def _kanit(b):
    k = b["kanit"]
    dog = k.get("dogrulama")
    return Kanit(
        istek=_istek(k["istek"]),
        yanit=Yanit(k["yanit"]["kod"], k["yanit"].get("govde")),
        dogrulama=Dogrulama(_istek(dog["istek"]), dog["once"], dog["sonra"]) if dog else None,
        en_kisa_yol=tuple(
            Adim(a["islem"], a["uc"], a["kullanici"], a.get("ihlal", False)) for a in b["en_kisa_yol"]
        ),
        yeniden_uretme=b["yeniden_uretme"],
    )


def ornek_girdiler():
    t = ORNEK["tarama"]
    tarama = Tarama(
        hedef=t["hedef"],
        openapi=t["openapi"],
        kural_dosyasi=t["kural_dosyasi"],
        baslangic=datetime.fromisoformat(t["baslangic"]),
        sure_sn=t["sure_sn"],
        istek_sayisi=t["istek_sayisi"],
        karsilastirma_yontemi=t["karsilastirma_yontemi"],
        kullanicilar=dict(t["kullanicilar"]),
    )
    gercekler = {
        f"{h['kural']}/{h['rol']}/{h['sahip']}/{h['durum']}": (
            None if h["gercek"] is None else h["gercek"] == "izinli"
        )
        for h in ORNEK["harita"]
    }
    kanitlar = {b["parmak_izi"]: _kanit(b) for b in ORNEK["bulgular"]}
    return tarama, gercekler, kanitlar


def ornek_yoksay():
    """Örnek rapordaki yok sayılan bulguların kayıtları (.radde-yoksay.yaml'dan okunmuş gibi)."""
    return [
        YoksayKaydi(
            b["parmak_izi"],
            b["yok_sayma"]["gerekce"],
            b["yok_sayma"]["ekleyen"],
            date.fromisoformat(b["yok_sayma"]["tarih"]),
            date.fromisoformat(b["yok_sayma"]["bitis"]) if "bitis" in b["yok_sayma"] else None,
        )
        for b in ORNEK["bulgular"]
        if b["yok_sayildi"]
    ]


def olustur(**degisiklik):
    tarama, gercekler, kanitlar = ornek_girdiler()
    girdi = {
        "tarama": tarama,
        "gercekler": gercekler,
        "kanitlar": kanitlar,
        "yoksay": ornek_yoksay(),
        "bugun": BUGUN,
        **degisiklik,
    }
    return rapor_olustur(KURALLAR, **girdi)


def bulgu(rapor, parmak_izi):
    return next(b for b in rapor["bulgular"] if b["parmak_izi"] == parmak_izi)


PI = "siparis.iptal/musteri/baskasi/kargolandi"


# ---------------------------------------------------------------- şema ve örnekle birebir uyum


def test_uretilen_rapor_semaya_uyar():
    jsonschema.validate(olustur(), SEMA)


def test_ornek_rapor_parcalarindan_birebir_yeniden_uretilir():
    """Örnek rapor (168 hücre, 8 bulgu, biri yok sayılmış, bir hücre denenemedi) birebir üretilir."""
    assert ornek_yoksay() and any(h["sonuc"] == "denenemedi" for h in ORNEK["harita"])
    rapor = olustur()
    assert rapor["sema_surumu"] == ORNEK["sema_surumu"]
    assert rapor["tarama"] == ORNEK["tarama"]
    assert rapor["harita"] == ORNEK["harita"]
    uretilen = {b["parmak_izi"]: b for b in rapor["bulgular"]}
    ornek = {b["parmak_izi"]: b for b in ORNEK["bulgular"]}
    assert uretilen.keys() == ornek.keys()
    for pi in ornek:
        assert uretilen[pi] == ornek[pi], pi


def test_bulgular_harita_sirasiyla():
    rapor = olustur()
    ihlal_sirasi = [
        f"{h['kural']}/{h['rol']}/{h['sahip']}/{h['durum']}" for h in rapor["harita"] if h["sonuc"] == "ihlal"
    ]
    assert [b["parmak_izi"] for b in rapor["bulgular"]] == ihlal_sirasi


def test_harita_her_kombinasyonu_icerir():
    assert len(olustur()["harita"]) == len(tum_kombinasyonlar(KURALLAR)) == len(ORNEK["harita"])


def test_api_kurala_tam_uyarsa_bulgu_yok():
    tarama, _, _ = ornek_girdiler()
    gercekler = {
        f"{k.kural}/{k.rol}/{k.sahip}/{k.durum}": k.beklenen_izinli for k in tum_kombinasyonlar(KURALLAR)
    }
    rapor = rapor_olustur(KURALLAR, tarama, gercekler, {}, bugun=BUGUN)
    assert rapor["bulgular"] == []
    assert {h["sonuc"] for h in rapor["harita"]} == {"uyumlu"}
    jsonschema.validate(rapor, SEMA)


def test_denenemeyen_hucre():
    _, gercekler, _ = ornek_girdiler()
    gercekler["siparis.iptal/musteri/kendisi/teslim_edildi"] = None
    rapor = olustur(gercekler=gercekler)
    [h] = [
        h
        for h in rapor["harita"]
        if (h["kural"], h["rol"], h["sahip"], h["durum"])
        == ("siparis.iptal", "musteri", "kendisi", "teslim_edildi")
    ]
    assert (h["gercek"], h["sonuc"]) == (None, "denenemedi")
    jsonschema.validate(rapor, SEMA)


def test_motor_surumu_ve_saat_dilimi():
    t = olustur()["tarama"]
    assert t["motor_surumu"].startswith("radde ")
    assert t["baslangic"].endswith("+03:00")


def _hucre(rapor, pi):
    kural, rol, sahip, durum = pi.split("/")
    return next(
        h
        for h in rapor["harita"]
        if (h["kural"], h["rol"], h["sahip"], h["durum"]) == (kural, rol, sahip, durum)
    )


def test_fazla_kisitlama_kisitli_hucre_olur_bulgu_degil():
    """#26 kararı: kural izinli, API reddetti -> 'kisitli'; bulgu listesine girmez."""
    pi = "siparis.iptal/musteri/kendisi/odendi"  # kurala göre izinli
    _, gercekler, _ = ornek_girdiler()
    gercekler[pi] = False
    rapor = olustur(gercekler=gercekler)
    h = _hucre(rapor, pi)
    assert (h["beklenen"], h["gercek"], h["sonuc"]) == ("izinli", "yasak", "kisitli")
    assert pi not in {b["parmak_izi"] for b in rapor["bulgular"]}
    assert len(rapor["bulgular"]) == len(ORNEK["bulgular"])
    jsonschema.validate(rapor, SEMA)


def test_belirsiz_hucre_bulgu_degildir():
    """#21: karşılaştırıcı karar veremezse hücre 'belirsiz' (gercek null), nedeni aciklama'da."""
    pi = PI  # örnekte ihlal
    _, gercekler, _ = ornek_girdiler()
    gercekler[pi] = "belirsiz"
    rapor = olustur(gercekler=gercekler, aciklamalar={pi: "200 ama gövde yapısı izinli yanıttan farklı"})
    h = _hucre(rapor, pi)
    assert (h["gercek"], h["sonuc"], h["aciklama"]) == (
        None,
        "belirsiz",
        "200 ama gövde yapısı izinli yanıttan farklı",
    )
    assert pi not in {b["parmak_izi"] for b in rapor["bulgular"]}
    jsonschema.validate(rapor, SEMA)
    gercekler[pi] = "emin_degilim"
    with pytest.raises(RaporHatasi, match="'belirsiz' olmalı"):
        olustur(gercekler=gercekler)


def test_hucre_aciklamasi():
    pi = "iade.onayla/admin/baskasi/reddedildi"  # örnekte denenemedi
    rapor = olustur(aciklamalar={pi: "iade reddedildi aşamasına getirilemedi"})
    assert _hucre(rapor, pi)["aciklama"] == "iade reddedildi aşamasına getirilemedi"
    assert sum("aciklama" in h for h in rapor["harita"]) == 1
    jsonschema.validate(rapor, SEMA)
    with pytest.raises(RaporHatasi, match="aciklamalar: kural setinde olmayan"):
        olustur(aciklamalar={"siparis.uc/musteri/kendisi/odendi": "x"})


def test_okuma_bulgusunun_riski_yanittaki_kisisel_veriye_bagli():
    """K-04: siparis.goruntule BOLA'sı yanıtta adres olduğu için yüksek; adres yoksa orta."""
    pi = "siparis.goruntule/musteri/baskasi/odendi"
    assert bulgu(olustur(), pi)["risk"] == "yuksek"
    _, _, kanitlar = ornek_girdiler()
    k = kanitlar[pi]
    govde = {a: v for a, v in k.yanit.govde.items() if a != "adres"}
    kanitlar[pi] = Kanit(k.istek, Yanit(k.yanit.kod, govde), k.en_kisa_yol, k.yeniden_uretme, k.dogrulama)
    assert bulgu(olustur(kanitlar=kanitlar), pi)["risk"] == "orta"


# ---------------------------------------------------------------- yok sayma


def test_aktif_yok_sayma_rapora_islenir():
    kayit = YoksayKaydi(PI, "Destek ekibi iptal edebiliyor.", "aysenur", BUGUN, date(2027, 3, 1))
    rapor = olustur(yoksay=[kayit])
    b = bulgu(rapor, PI)
    assert b["yok_sayildi"] is True
    assert b["yok_sayma"] == {
        "gerekce": "Destek ekibi iptal edebiliyor.",
        "ekleyen": "aysenur",
        "tarih": "2026-12-24",
        "bitis": "2027-03-01",
    }
    assert sum(x["yok_sayildi"] for x in rapor["bulgular"]) == 1
    jsonschema.validate(rapor, SEMA)


def test_suresi_dolan_yok_sayma_islenmez():
    kayit = YoksayKaydi(PI, "neden", "aysenur", date(2026, 12, 1), bitis=date(2026, 12, 23))
    b = bulgu(olustur(yoksay=[kayit]), PI)
    assert b["yok_sayildi"] is False
    assert "yok_sayma" not in b


# ---------------------------------------------------------------- maskeleme


def test_token_degiskeni():
    assert token_degiskeni("musteri1") == "TOKEN_MUSTERI1"
    assert token_degiskeni("admin-2") == "TOKEN_ADMIN_2"
    assert token_degiskeni("test.kullanici") == "TOKEN_TEST_KULLANICI"


def test_basliklar():
    cikti = basliklari_maskele(
        {
            "authorization": f"Bearer {JWT}",
            "Cookie": "oturum=abc",
            "Set-Cookie": "x=y",
            "Accept": "application/json",
        },
        "musteri2",
    )
    assert cikti == {
        "Authorization": "Bearer $TOKEN_MUSTERI2",
        "Cookie": MASKE,
        "Set-Cookie": MASKE,
        "Accept": "application/json",
    }


def test_govde_ic_ice_gizli_alanlar():
    govde = {
        "kullanici": "musteri1",
        "Parola": "x",
        "veri": {"access_token": "y", "liste": [{"token": "z", "ad": "a"}]},
        "sayi": 3,
    }
    assert govde_maskele(govde) == {
        "kullanici": "musteri1",
        "Parola": MASKE,
        "veri": {"access_token": MASKE, "liste": [{"token": MASKE, "ad": "a"}]},
        "sayi": 3,
    }


def _sizdiran_kanitlar():
    """Yürütücü yanlışlıkla gerçek token ve parolayı her yere koymuş gibi."""
    tarama, gercekler, kanitlar = ornek_girdiler()
    k = kanitlar[PI]
    kanitlar[PI] = Kanit(
        istek=Istek(
            "POST",
            k.istek.yol,
            "musteri2",
            {"Authorization": f"Bearer {JWT}", "Cookie": f"oturum={JWT}"},
            {"neden": f"test {PAROLA}"},
        ),
        yanit=Yanit(200, {"id": 41, "durum": "iptal_edildi", "token": JWT, "mesaj": f"parola: {PAROLA}"}),
        dogrulama=Dogrulama(
            Istek("GET", "/siparisler/41", "admin1", {"Authorization": f"Bearer {JWT}"}),
            "kargolandi",
            "iptal_edildi",
        ),
        en_kisa_yol=k.en_kisa_yol,
        yeniden_uretme=f'curl -H "Authorization: Bearer {JWT}" "$HEDEF/siparisler/41/iptal"  # {PAROLA}',
    )
    return tarama, gercekler, kanitlar


def test_gercek_token_ve_parola_rapora_sizmaz():
    tarama, gercekler, kanitlar = _sizdiran_kanitlar()
    rapor = rapor_olustur(KURALLAR, tarama, gercekler, kanitlar, bugun=BUGUN, gizliler=[JWT, PAROLA])
    metin = json.dumps(rapor, ensure_ascii=False)
    assert JWT not in metin and PAROLA not in metin and "eyJ" not in metin
    b = bulgu(rapor, PI)
    assert b["kanit"]["istek"]["basliklar"] == {"Authorization": "Bearer $TOKEN_MUSTERI2", "Cookie": MASKE}
    assert b["kanit"]["dogrulama"]["istek"]["basliklar"]["Authorization"] == "Bearer $TOKEN_ADMIN1"
    assert b["kanit"]["yanit"]["govde"]["token"] == MASKE
    assert b["kanit"]["yanit"]["govde"]["mesaj"] == f"parola: {MASKE}"
    assert b["kanit"]["istek"]["govde"] == {"neden": f"test {MASKE}"}
    assert (
        b["yeniden_uretme"]
        == f'curl -H "Authorization: Bearer {MASKE}" "$HEDEF/siparisler/41/iptal"  # {MASKE}'
    )
    assert gizli_bilgi_kaldi_mi(rapor, [JWT, PAROLA]) == []
    jsonschema.validate(rapor, SEMA)


def test_gizliler_verilmese_de_jwt_maskelenir():
    tarama, gercekler, kanitlar = _sizdiran_kanitlar()
    rapor = rapor_olustur(KURALLAR, tarama, gercekler, kanitlar, bugun=BUGUN)
    assert "eyJ" not in json.dumps(rapor)
    # Parola JWT'ye benzemez ve alan adı da gizli değil: gizliler verilmezse yakalanamaz.
    assert PAROLA in json.dumps(rapor, ensure_ascii=False)


OPAK = "8f3a9c2e7b1d4f6a"


def test_opak_token_gizliler_verilmese_de_yakalanir():
    """#28 incelemesi: JWT olmayan token son denetimden kaçıyordu."""
    assert gizli_bilgi_kaldi_mi({"k": f'curl -H "Authorization: Bearer {OPAK}"'}) == ["$.k"]
    assert gizli_bilgi_kaldi_mi({"k": "Authorization: Basic dXNlcjpwYXNzd29yZA=="}) == ["$.k"]
    temiz = {
        "a": 'curl -H "Authorization: Bearer $TOKEN_MUSTERI1"',
        "b": "Bearer ${TOKEN_ADMIN1}",
        "c": "Bearer ***",
        "d": "basic plan seçildi",
    }
    assert gizli_bilgi_kaldi_mi(temiz) == []

    tarama, gercekler, kanitlar = ornek_girdiler()
    k = kanitlar[PI]
    kanitlar[PI] = Kanit(
        k.istek,
        Yanit(200, {"id": 41, "mesaj": f"yeni oturum: bearer {OPAK}"}),
        k.en_kisa_yol,
        f'curl -H "Authorization: Bearer {OPAK}" "$HEDEF/siparisler/41/iptal"',
        k.dogrulama,
    )
    rapor = rapor_olustur(KURALLAR, tarama, gercekler, kanitlar, bugun=BUGUN)  # gizliler verilmedi
    assert OPAK not in json.dumps(rapor)
    b = bulgu(rapor, PI)
    assert b["yeniden_uretme"] == f'curl -H "Authorization: Bearer {MASKE}" "$HEDEF/siparisler/41/iptal"'
    assert b["kanit"]["yanit"]["govde"]["mesaj"] == f"yeni oturum: bearer {MASKE}"


def test_yaz_opak_token_varsa_dosya_olusmaz(tmp_path):
    yol = tmp_path / "rapor.json"
    rapor = olustur()
    rapor["bulgular"][0]["yeniden_uretme"] = f"curl -H 'Authorization: Bearer {OPAK}'"
    with pytest.raises(RaporHatasi, match="gizli bilgi var"):
        yaz(rapor, yol)
    assert not yol.exists()


def test_ada_gomulu_gizli_deger_reddedilir():
    with pytest.raises(RaporHatasi, match="ad\\(lar\\)ın içinde geçiyor: admin, admin1"):
        olustur(gizliler=["admin"])


def test_cok_kisa_gizli_deger_dikkate_alinmaz():
    rapor = olustur(gizliler=["1", "ab"])  # "1" her yerde eşleşip raporu bozardı
    assert rapor["harita"] == ORNEK["harita"]


def test_gizli_bilgi_kaldi_mi_yerleri_gosterir():
    yerler = gizli_bilgi_kaldi_mi({"a": [{"b": f"Bearer {JWT}"}], JWT: 1, "c": "temiz $TOKEN_X"})
    assert sorted(yerler) == ["$.<anahtar>", "$.a[0].b"]


# ---------------------------------------------------------------- sözleşme denetimleri


def test_eksik_hucre():
    _, gercekler, _ = ornek_girdiler()
    del gercekler["siparis.iptal/musteri/kendisi/odendi"]
    with pytest.raises(RaporHatasi, match="1 hücrenin sonucu yok: siparis.iptal/musteri/kendisi/odendi"):
        olustur(gercekler=gercekler)


def test_fazla_hucre():
    _, gercekler, _ = ornek_girdiler()
    gercekler["siparis.sil/admin/kendisi/odendi"] = True
    with pytest.raises(RaporHatasi, match="kural setinde olmayan hücre"):
        olustur(gercekler=gercekler)


def test_gercek_degeri_bool_olmali():
    _, gercekler, _ = ornek_girdiler()
    gercekler["siparis.iptal/musteri/kendisi/odendi"] = 1
    with pytest.raises(RaporHatasi, match="True, False, None ya da"):
        olustur(gercekler=gercekler)


def test_kanitsiz_bulgu():
    _, _, kanitlar = ornek_girdiler()
    del kanitlar[PI]
    with pytest.raises(RaporHatasi, match="1 bulgunun kanıtı yok"):
        olustur(kanitlar=kanitlar)


def test_bulgusuz_hucrenin_kaniti_yok_sayilir():
    _, _, kanitlar = ornek_girdiler()
    kanitlar["siparis.iptal/musteri/kendisi/odendi"] = kanitlar[PI]
    assert len(olustur(kanitlar=kanitlar)["bulgular"]) == len(ORNEK["bulgular"])


def _kanit_degistir(**alanlar):
    _, _, kanitlar = ornek_girdiler()
    k = kanitlar[PI]
    kanitlar[PI] = Kanit(**{**k.__dict__, **alanlar})
    return kanitlar


@pytest.mark.parametrize(
    ("yol", "mesaj"),
    [
        ((), "boş olamaz"),
        ((Adim("sipariş ver", "POST /siparisler", "musteri1"),), "yalnızca son adım"),
        (
            (
                Adim("sipariş ver", "POST /siparisler", "musteri1", ihlal=True),
                Adim("iptal et", "POST /siparisler/{id}/iptal", "musteri2", ihlal=True),
            ),
            "yalnızca son adım",
        ),
    ],
)
def test_en_kisa_yol_denetimi(yol, mesaj):
    with pytest.raises(RaporHatasi, match=mesaj):
        olustur(kanitlar=_kanit_degistir(en_kisa_yol=yol))


def test_tanimsiz_kullanici():
    k = ornek_girdiler()[2][PI]
    istek = Istek("POST", k.istek.yol, "musteri9")
    with pytest.raises(RaporHatasi, match="olmayan kullanıcı 'musteri9'"):
        olustur(kanitlar=_kanit_degistir(istek=istek))


def test_ihlal_istegini_yapan_bulgunun_rolunde_olmali():
    k = ornek_girdiler()[2][PI]
    istek = Istek("POST", k.istek.yol, "satici1")  # bulgu musteri rolünde
    with pytest.raises(RaporHatasi, match="bulgunun rolünde"):
        olustur(kanitlar=_kanit_degistir(istek=istek))


def test_gecersiz_karsilastirma_yontemi():
    tarama, _, _ = ornek_girdiler()
    with pytest.raises(RaporHatasi, match="karsilastirma_yontemi"):
        olustur(tarama=Tarama(**{**tarama.__dict__, "karsilastirma_yontemi": "tahmin"}))


def test_saat_dilimsiz_baslangic():
    tarama, _, _ = ornek_girdiler()
    with pytest.raises(RaporHatasi, match="saat dilimli"):
        olustur(tarama=Tarama(**{**tarama.__dict__, "baslangic": datetime(2026, 12, 24, 11, 42)}))


def test_utc_baslangic_semaya_uyar():
    tarama, _, _ = ornek_girdiler()
    baslangic = datetime(2026, 12, 24, 8, 42, tzinfo=timezone(timedelta(0)))
    rapor = olustur(tarama=Tarama(**{**tarama.__dict__, "baslangic": baslangic}))
    assert rapor["tarama"]["baslangic"] == "2026-12-24T08:42:00+00:00"


def test_kullanicilarda_tanimsiz_rol():
    tarama, _, _ = ornek_girdiler()
    with pytest.raises(RaporHatasi, match="tanımsız rol"):
        olustur(tarama=Tarama(**{**tarama.__dict__, "kullanicilar": {**tarama.kullanicilar, "k1": "kurye"}}))


# ---------------------------------------------------------------- dosyaya yazma


def test_yaz(tmp_path):
    yol = yaz(olustur(), tmp_path / "raporlar" / "rapor.json")
    metin = yol.read_text(encoding="utf-8")
    assert "\\u" not in metin  # Türkçe karakterler kaçırılmadan
    assert "sipariş ver" in metin
    assert json.loads(metin)["sema_surumu"] == 1


def test_yaz_gizli_bilgi_varsa_dosya_olusmaz(tmp_path):
    rapor = olustur()
    rapor["bulgular"][0]["yeniden_uretme"] = f"curl -H 'Authorization: Bearer {JWT}'"
    yol = tmp_path / "rapor.json"
    with pytest.raises(RaporHatasi, match="gizli bilgi var"):
        yaz(rapor, yol)
    assert not yol.exists()


def test_yaz_verilen_gizliyi_de_arar(tmp_path):
    rapor = olustur()
    rapor["tarama"]["hedef"] = f"http://localhost:8000/?p={PAROLA}"
    with pytest.raises(RaporHatasi):
        yaz(rapor, tmp_path / "rapor.json", gizliler=[PAROLA])
