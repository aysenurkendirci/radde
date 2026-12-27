"""Deney 5: Hadrian sonuçlarının değerlendirmesi (deneyler/deney5.py)."""

import importlib.util
import json
import re
from pathlib import Path

import pytest

KOK = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("deney5", KOK / "deneyler" / "deney5.py")
d5 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(d5)


def test_ciftler_hadrian_sirasiyla():
    assert d5.ciftler() == [
        ("musteri2", "satici2"),
        ("musteri2", "musteri1"),
        ("musteri2", "satici1"),
        ("musteri2", "admin1"),
        ("satici2", "musteri1"),
        ("satici2", "satici1"),
        ("satici2", "admin1"),
        ("musteri1", "satici1"),
        ("musteri1", "admin1"),
        ("satici1", "admin1"),
    ]


def test_ciftler_roles_yaml_ile_ayni():
    import yaml

    roller = yaml.safe_load((KOK / "ornekler" / "deney5" / "roles.yaml").read_text(encoding="utf-8"))["roles"]
    assert tuple((r["name"], r["level"]) for r in roller) == d5.ROLLER
    for r in roller:
        if r["name"] in d5.KULLANICILAR:
            assert int(r["id"]) == d5.KULLANICILAR[r["name"]][1]


def test_kalip_ve_gunluk():
    assert d5.kalip("/siparisler/1/iptal") == "/siparisler/{id}/iptal"
    assert d5.kalip("/kullanicilar/12") == "/kullanicilar/{id}"
    metin = (
        '2026-12-24T20:52:47Z INFO:     172.18.0.1:1 - "GET /siparisler/1?x=1 HTTP/1.1" 200 OK\n'
        "2026-12-24T20:52:47Z INFO:     Application startup complete.\n"
        '2026-12-24T20:52:48Z INFO:     172.18.0.1:1 - "POST /siparisler/1/iptal HTTP/1.1" 409 Conflict\n'
    )
    assert d5.gunluk_oku(metin) == [("GET", "/siparisler/1", 200), ("POST", "/siparisler/1/iptal", 409)]


def test_sahiplik():
    assert d5.sahiplik("/siparisler/{id}", "musteri1") == "kendisi"
    assert d5.sahiplik("/siparisler/{id}", "musteri2") == "baskasi"
    assert d5.sahiplik("/siparisler/{id}/kargo", "satici1") == "kendisi"
    assert d5.sahiplik("/urunler/{id}", "satici2") == "baskasi"
    assert d5.sahiplik("/admin/kullanicilar/{id}/rol", "musteri1") == "kendisi"
    assert d5.sahiplik("/siparisler", "musteri1") is None


def _blok(metot, yol, kodlar):
    return [(metot, yol, k) for k in kodlar]


def test_istekleri_coz_durum_ve_saldirgan():
    # POST iptal: 06 ve 07 şablonları (10'ar çift) + 04 (anonim, 1): 04 dosya sırasıyla 06'dan önce.
    iptal = [403] * 7 + [200, 409, 403]  # 06: yalnız musteri1'in ilk isteği başarılı
    blok = _blok("POST", "/siparisler/1/iptal", [401] + iptal + [422] * 10)
    odeme = _blok("POST", "/siparisler/1/odeme", [401] + [404] * 7 + [200, 409, 403] + [422] * 10)
    kimlikli = {("POST", "/siparisler/{id}/iptal"), ("POST", "/siparisler/{id}/odeme")}
    istekler = d5.istekleri_coz(blok + [("GET", "/saglik", 200)] + odeme, kimlikli)
    assert len(istekler) == 42
    assert istekler[0]["saldirgan"] is None and istekler[0]["sablon"].startswith("04")
    basarili = istekler[8]
    assert (basarili["sablon"][:2], basarili["saldirgan"], basarili["kurban"]) == (
        "06",
        "musteri1",
        "satici1",
    )
    assert (basarili["durum"], basarili["sahip"]) == ("odendi", "kendisi")
    assert istekler[9]["durum"] == "iptal_edildi"  # kendi iptali sonraki isteğin durumunu değiştirdi
    odeme_basarili = istekler[21 + 8]
    assert (odeme_basarili["saldirgan"], odeme_basarili["durum"], odeme_basarili["kod"]) == (
        "musteri1",
        "iptal_edildi",
        200,
    )
    assert istekler[21 + 9]["durum"] == "odendi"


def test_istekleri_coz_blok_tutmazsa_durur():
    with pytest.raises(SystemExit, match="Hadrian'ın sırasına göre 21"):
        d5.istekleri_coz(
            _blok("POST", "/siparisler/1/iptal", [403] * 20), {("POST", "/siparisler/{id}/iptal")}
        )


def test_eslesen_aciklar_hucrenin_tamamina_bakar():
    aciklar = [
        {
            "kod": "D-06",
            "uc": "POST /siparisler/{id}/odeme",
            "rol": "musteri",
            "sahip": "kendisi",
            "durum": "iptal_edildi",
        },
        {"kod": "B-01", "uc": "GET /siparisler/{id}", "rol": "musteri", "sahip": "baskasi", "durum": "*"},
    ]
    istek = {"metot": "POST", "uc": "/siparisler/{id}/odeme", "saldirgan": "musteri1", "sahip": "kendisi"}
    assert d5.eslesen_aciklar({**istek, "durum": "iptal_edildi"}, aciklar) == {"D-06"}
    assert d5.eslesen_aciklar({**istek, "durum": "odendi"}, aciklar) == set()
    oku = {"metot": "GET", "uc": "/siparisler/{id}", "durum": "odendi"}
    assert d5.eslesen_aciklar({**oku, "saldirgan": "musteri2", "sahip": "baskasi"}, aciklar) == {"B-01"}
    assert d5.eslesen_aciklar({**oku, "saldirgan": "musteri1", "sahip": "kendisi"}, aciklar) == set()
    assert d5.eslesen_aciklar({**oku, "saldirgan": "satici2", "sahip": "baskasi"}, aciklar) == set()


def test_gecisler_durum_tablosuyla_ayni():
    metin = (KOK / "demo-api" / "app" / "durum.py").read_text(encoding="utf-8")
    hedefler = dict(re.findall(r'"(\w+)": Islem\(\s*"(\w+)"', metin))
    for (_, uc), hedef in d5.GECISLER.items():
        assert hedefler[uc.rsplit("/", 1)[1]] == hedef


def test_kayitli_veriyle_sonuc():
    """Repodaki Hadrian çıktısı: her bulgu bir isteğe bağlanıyor ve rapor güncel."""
    s = d5.calistir()
    assert s["hadrian"]["bulunan"] == [
        "B-01",
        "B-02",
        "B-04",
        "B-05",
        "B-06",
        "B-08",
        "D-04",
        "D-05",
        "D-06",
        "F-01",
        "F-06",
    ]
    # #59 ile B-05, B-06, B-08'in kuralı yazıldı: Hadrian'ın bulup Radde'nin bulmadığı açık kalmadı.
    assert s["karsilastirma"]["yalniz_hadrian"] == []
    assert s["hadrian"]["kesinlik_tum"]["bulgu"] == {"acikli": 179, "duzeltilmis": 50}
    # Keşfin bulduğu F-01 ve F-06'nın kuralı da artık var: kural + keşif ile yalnız kural aynı.
    assert len(s["radde"]["bulunan"]) == len(s["radde"]["kuralla_bulunan"]) == 19
    assert s["karsilastirma"]["birlesim_recall"] == s["karsilastirma"]["birlesim_recall_yalniz_kural"] == 0.95
    kayitli = json.loads((KOK / "docs" / "deneyler" / "deney5.json").read_text(encoding="utf-8"))
    assert kayitli == json.loads(json.dumps(s, ensure_ascii=False))


def test_ham_ciktilarda_gizli_deger_yok():
    # Ham çıktılar repoda kalıcı. Deney 5 yeniden koşulup dosyalar değişirse sızan bir token CI'da yakalansın
    # (#66'daki yükleme öncesi denetimin ikinci katmanı).
    desen = re.compile(r"eyJ[\w-]+\.[\w-]+\.|[Bb]earer [\w.-]{20,}")
    dosyalar = sorted(d5.VERI.iterdir())
    assert dosyalar
    for dosya in dosyalar:
        assert not desen.search(dosya.read_text(encoding="utf-8", errors="replace")), dosya.name
