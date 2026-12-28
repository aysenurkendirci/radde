"""Deney 4 ölçüm fonksiyonu (deneyler/deney4.py)."""

import importlib.util
from pathlib import Path

YOL = Path(__file__).resolve().parents[1] / "deneyler" / "deney4.py"
_spec = importlib.util.spec_from_file_location("deney4", YOL)
deney4 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(deney4)

ACIKLAR = [
    {"kod": "A-1", "ad": "a", "sinif": "BOLA", "kural": "k.oku", "duzeltilmis": False},
    {"kod": "A-2", "ad": "b", "sinif": "BFLA", "kural": "k.liste", "duzeltilmis": True},
    {"kod": "A-3", "ad": "c", "sinif": "BOLA", "kural": "k.yaz", "duzeltilmis": False},
    {"kod": "A-4", "ad": "d", "sinif": "BFLA", "kural": None, "duzeltilmis": False, "neden": "biçim"},
]


def hucre(kural, beklenen, sonuc, rol="diger", sahip="kendisi", durum="success"):
    return {"kural": kural, "beklenen": beklenen, "sonuc": sonuc, "rol": rol, "sahip": sahip, "durum": durum}


def rapor(*hucreler, siniflar=None):
    """``siniflar``: kural -> raporlanan sınıf; her ihlal hücresi için o sınıfta bir bulgu yazılır."""
    siniflar = siniflar or {}
    bulgular = [
        {"kural": h["kural"], "sinif": siniflar.get(h["kural"], "BOLA")}
        for h in hucreler
        if h["sonuc"] == "ihlal"
    ]
    return {"harita": list(hucreler), "bulgular": bulgular}


def test_recall_ve_yanlis_alarm():
    acikli = rapor(
        hucre("k.oku", "yasak", "ihlal"),
        hucre("k.oku", "izinli", "uyumlu"),
        hucre("k.liste", "yasak", "ihlal"),
        hucre("k.yaz", "yasak", "uyumlu"),  # A-3 kaçırıldı
    )
    duzeltilmis = rapor(
        hucre("k.oku", "yasak", "uyumlu"),
        hucre("k.liste", "yasak", "ihlal"),  # açık bu modda da var: yanlış alarm değil
        hucre("k.yaz", "yasak", "ihlal"),  # yanlış alarm
        hucre("k.yaz", "yasak", "denenemedi"),  # paydaya girmez
        hucre("k.sil", "yasak", "ihlal"),  # kontrol kuralı: yanlış alarm
        hucre("k.sil", "izinli", "uyumlu"),  # izinli hücre paydaya girmez
    )
    s = deney4.olc(acikli, duzeltilmis, ACIKLAR, ["k.sil"])
    assert (s["belgelenen"], s["kural_yazilabilen"], s["bulunan"]) == (4, 3, ["A-1", "A-2"])
    assert (s["recall_kapsanan"], s["recall_hepsi"]) == (0.667, 0.5)
    ya = s["yanlis_alarm"]
    assert (ya["hucre"], ya["denenen_yasak_hucre"], ya["oran"]) == (2, 3, 0.667)
    assert ya["kurallar"] == ["k.sil", "k.yaz"]
    assert s["denenemedi"] == {"acikli": 0, "duzeltilmis": 1}
    satir = {a["kod"]: a for a in s["aciklar"]}
    assert satir["A-2"]["duzeltilmis_ihlal"] == 1 and satir["A-4"]["kapsam"] == "kural yazılamadı"
    assert satir["A-4"]["neden"] == "biçim" and "acikli_ihlal" not in satir["A-4"]
    # A-3 açıklı modda kaçırıldı, düzeltilmiş modda ihlal verdi: kuralı iki modu ayırt etmiyor.
    assert s["ayirt_edilemeyen"] == ["A-3"] and satir["A-3"]["kapsam"] == "ayırt edilemedi"
    assert s["yanlis_sinif"] == ["A-2"]  # BFLA belgelenmiş, BOLA raporlandı


def test_iki_modda_ayni_ihlali_veren_acik_bulunan_sayilmaz():
    """VAmPI V-02 durumu: kural düzeltilmiş modda da aynı ihlali veriyor, açıklı moddaki ihlal kanıt değil."""
    iki_hucre = [hucre("k.oku", "yasak", "ihlal", sahip=s) for s in ("kendisi", "baskasi")]
    s = deney4.olc(rapor(*iki_hucre), rapor(*iki_hucre), ACIKLAR[:1], [])
    assert s["bulunan"] == [] and s["ayirt_edilemeyen"] == ["A-1"]
    assert (s["recall_kapsanan"], s["recall_hepsi"]) == (0.0, 0.0)
    a = s["aciklar"][0]
    assert (a["acikli_ihlal"], a["acikli_ihlal_tekil"], a["duzeltilmis_ihlal_tekil"]) == (2, 1, 1)
    ya = s["yanlis_alarm"]  # kendisi/baskasi aynı kullanıcı: iki hücre, tek (rol, durum)
    assert (ya["hucre"], ya["hucre_tekil"], ya["denenen_yasak_hucre_tekil"]) == (2, 1, 1)


def test_dogru_sinif_ve_bayraga_bagli_olmayan_acik():
    acikli = rapor(
        hucre("k.oku", "yasak", "ihlal"), hucre("k.liste", "yasak", "ihlal"), siniflar={"k.liste": "BFLA"}
    )
    duzeltilmis = rapor(hucre("k.oku", "yasak", "uyumlu"), hucre("k.liste", "yasak", "ihlal"))
    s = deney4.olc(acikli, duzeltilmis, ACIKLAR[:2], [])
    assert s["bulunan"] == ["A-1", "A-2"] and s["ayirt_edilemeyen"] == [] and s["yanlis_sinif"] == []
    assert s["yanlis_alarm"]["hucre"] == 0  # A-2 düzeltilmiş modda da var: doğru bulgu


def test_duzeltilmis_mod_yoksa_yanlis_alarm_olculmez():
    s = deney4.olc(rapor(hucre("k.oku", "yasak", "ihlal")), None, ACIKLAR[:1], [])
    assert s["bulunan"] == ["A-1"] and "yanlis_alarm" not in s
    assert s["denenemedi"] == {"acikli": 0} and "duzeltilmis_ihlal" not in s["aciklar"][0]


def test_markdown_kural_yazilamayani_ve_bulgulari_gosterir():
    acikli = rapor(hucre("k.oku", "yasak", "ihlal"))
    s = deney4.olc(acikli, rapor(hucre("k.oku", "yasak", "uyumlu")), [ACIKLAR[0], ACIKLAR[3]], [])
    s.update(
        radde="0.1.0", imaj="x@sha256:0", kurallar="k.yaml", kural_sayisi=1, kombinasyon=1, yontem="kod",
        calisma={m: {"istek": 1, "tarama_denemesi": 1} for m in ("acikli", "duzeltilmis")},
        yetki_disi=["SQLi"], kontrol_kurallari=[],
        bulgular={"acikli": ["k.oku/diger/kendisi/success"], "duzeltilmis": []},
        siniflar={"acikli": {"BFLA": 1}, "duzeltilmis": {}},
    )  # fmt: skip
    md = deney4.markdown(s)
    assert "| A-4 | d | BFLA | — | yazılamadı |" in md and "- **A-4:** biçim" in md
    assert "| A-1 | a | BOLA | BOLA | `k.oku` | 1 (1) | 0 (0) | bulundu |" in md
    assert "- `k.oku/diger/kendisi/success`" in md and "Düzeltilmiş (vulnerable=0): yok" in md
    assert md.endswith("\n") and "\r" not in md


def test_vampi_dosyalari_motorla_yuklenir():
    """Kural ve hedef dosyası motoru değiştirmeden geçerli kalmalı (T42: yalnızca dosya yazılır)."""
    from radde.harita import kombinasyonlar
    from radde.kural import yukle
    from radde.yapilandirma import yukle as hedef_yukle

    klasor = YOL.parents[1] / "ornekler" / "deney4"
    kurallar = yukle(klasor / "vampi.yaml")
    ortam = {d: "deneme" for d in deney4.VAMPI_PAROLALARI}
    yap = hedef_yukle(klasor / "hedef-vampi.yaml", ortam=ortam, roller=kurallar.roller)
    assert yap.hedef.adres == deney4.VAMPI_ADRES and yap.hedef.sifirla == "GET /createdb"
    assert {k.ad for k in kurallar.kurallar} == {
        a["kural"] for a in deney4.VAMPI_ACIKLARI if a["kural"]
    } | set(deney4.VAMPI_KONTROL_KURALLARI)
    assert sum(len(kombinasyonlar(kurallar, k)) for k in kurallar.kurallar) == 24


def test_crapi_dosyalari_yerel_ve_salt_okunur_kapsamda_yuklenir():
    from radde.harita import kombinasyonlar
    from radde.kural import yukle
    from radde.yapilandirma import yukle as hedef_yukle

    klasor = YOL.parents[1] / "ornekler" / "deney4"
    kurallar = yukle(klasor / "crapi.yaml")
    salt_okunur = deney4._crapi_okuma_kurallari(kurallar)
    ortam = {ad: "deneme" for ad in deney4.CRAPI_PAROLALARI}
    hedef = hedef_yukle(klasor / "hedef-crapi.yaml", ortam=ortam, roller=kurallar.roller)

    assert hedef.hedef.adres == deney4.CRAPI_ADRES
    assert hedef.hedef.sifirla is None
    assert {k.ad for k in salt_okunur.kurallar} == set(deney4.CRAPI_OKUMA_KURALLARI)
    assert all(k.uc and k.uc.startswith("GET ") for k in salt_okunur.kurallar)
    assert sum(len(kombinasyonlar(salt_okunur, k)) for k in salt_okunur.kurallar) == 12


def test_crapi_parolasi_eksikse_istek_atmadan_durur(monkeypatch):
    import pytest

    for ad in deney4.CRAPI_PAROLALARI:
        monkeypatch.delenv(ad, raising=False)
    with pytest.raises(SystemExit, match="CRAPI_KULLANICI1_PAROLA"):
        deney4.crapi_calistir()


def test_crapi_hedefi_uzak_adres_olamaz():
    import pytest

    with pytest.raises(RuntimeError, match="yalnızca"):
        deney4._crapi_adresini_dogrula("http://example.com")


def test_crapi_raporu_kural_suresini_ve_duzeltilmis_tekrari_gosterir():
    import json

    rapor_yolu = YOL.parents[1] / "docs" / "deneyler" / "deney4-crapi.json"
    s = json.loads(rapor_yolu.read_text(encoding="utf-8"))

    md = deney4.crapi_markdown(s)
    assert "**1 saat 20 dakika**" in md
    assert "Aktif kural yazım süresi ayrıca ölçülmedi" in md
    assert s["duzeltilmis_tekrar"] == {"istek": 38, "bulgu": 0, "crapi_commit": "285ccc3"}
    assert (
        "Düzeltilmiş crAPI (yerel imaj, `285ccc3`) ile tekrar ölçüldü: 38 istek, 0 bulgu (yanlış alarm yok)."
        in md
    )
    assert "Bu ölçüm betikle üretilmedi" in md
