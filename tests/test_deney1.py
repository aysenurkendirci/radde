"""Deney 1 ölçüm fonksiyonları (deneyler/deney1.py)."""

import importlib.util
from pathlib import Path

import pytest

YOL = Path(__file__).resolve().parents[1] / "deneyler" / "deney1.py"
_spec = importlib.util.spec_from_file_location("deney1", YOL)
deney1 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(deney1)


def acik(kod, sinif, uc, rol, sahip="*", durum="*"):
    return {"kod": kod, "sinif": sinif, "uc": uc, "rol": rol, "sahip": sahip, "durum": durum}


ACIKLAR = [
    acik("B-01", "BOLA", "GET /siparisler/{id}", "musteri", "baskasi"),
    acik("F-01", "BFLA", "GET /admin/kullanicilar", "musteri"),
    acik("D-01", "DURUM", "POST /siparisler/{id}/iptal", "musteri", "kendisi", "kargolandi"),
    acik("F-03", "BFLA", "POST /urunler", "musteri"),
]
UCLAR = {"siparis.goruntule": "GET /siparisler/{id}", "siparis.iptal": "POST /siparisler/{iptal_id}/iptal"}


def bulgu(kural, rol, sahip, durum, yok=False):
    return {"parmak_izi": f"{kural}/{rol}/{sahip}/{durum}", "kural": kural, "rol": rol, "sahip": sahip,
            "durum": durum, "yok_sayildi": yok}  # fmt: skip


def rapor(bulgular, harita=()):
    return {"bulgular": list(bulgular), "harita": list(harita)}


@pytest.mark.parametrize(
    ("b", "beklenen"),
    [
        (bulgu("siparis.goruntule", "satici", "baskasi", "odendi"), {"B-01"}),  # BOLA: başka rol de olur
        (bulgu("siparis.goruntule", "musteri", "kendisi", "odendi"), set()),  # kendi kaydı BOLA değil
        (bulgu("siparis.iptal", "admin", "kendisi", "kargolandi"), {"D-01"}),  # DURUM: aşamada eşleşir
        (bulgu("siparis.iptal", "musteri", "kendisi", "teslim_edildi"), set()),  # başka aşama
    ],
)
def test_eslesen_aciklar(b, beklenen):
    assert deney1.eslesen_aciklar(b, UCLAR[b["kural"]], ACIKLAR) == beklenen


def test_olc_recall_precision_ve_yanlis_alarm():
    acikli = rapor(
        [
            bulgu("siparis.goruntule", "musteri", "baskasi", "odendi"),
            bulgu("siparis.iptal", "musteri", "kendisi", "kargolandi"),
            bulgu("siparis.goruntule", "musteri", "kendisi", "odendi"),  # açıklanamayan: yanlış alarm
            bulgu("siparis.iptal", "musteri", "baskasi", "kargolandi", yok=True),  # yok sayılan: sayılmaz
        ]
    )
    harita = [{"beklenen": "yasak", "sonuc": "uyumlu"}] * 9 + [{"beklenen": "yasak", "sonuc": "ihlal"}]
    harita += [{"beklenen": "yasak", "sonuc": "denenemedi"}, {"beklenen": "izinli", "sonuc": "uyumlu"}]
    duzeltilmis = rapor([bulgu("siparis.goruntule", "satici", "kendisi", "odendi")], harita)
    s = deney1.olc(acikli, duzeltilmis, ACIKLAR, UCLAR, kesif={"F-01"}, kapsanabilir={"B-01", "D-01"})
    assert s["bulunan"] == ["B-01", "D-01", "F-01"] and s["bulunamayan"] == ["F-03"]
    assert s["recall"] == 0.75 and s["recall_yalniz_kural"] == 0.5 and s["recall_kapsanabilir"] == 1.0
    assert s["yalniz_kesifle_bulunan"] == ["F-01"]
    assert s["dogru_bulgu"] == 2 and s["precision"] == 0.5  # 2 doğru, 1 açıklıda + 1 düzeltilmişte yanlış
    assert s["yanlis_alarm_orani"] == 0.1  # 1 / 10 denenen yasak hücre (denenemeyen sayılmaz)
    assert s["sinif"]["BFLA"] == {"toplam": 2, "bulunan": 1, "recall": 0.5}


def test_olc_bos_raporlar():
    s = deney1.olc(rapor([]), rapor([]), ACIKLAR, UCLAR)
    assert s["recall"] == 0.0 and s["precision"] is None and s["yanlis_alarm_orani"] is None


def test_kesif_yalnizca_iki_modda_farkli_karari_sayar():
    def taslak(karar):
        return {"uclar": [{"uc": "GET /admin/kullanicilar", "roller": {"musteri": {"karar": karar}}}]}

    assert deney1.kesif_aciklari(taslak("izinli"), taslak("yasak"), ACIKLAR) == {"F-01"}
    assert deney1.kesif_aciklari(taslak("izinli"), taslak("izinli"), ACIKLAR) == set()  # ayırt edici değil


def test_neden_metni():
    acik = {"kod": "F-03", "uc": "POST /urunler"}
    assert "Ürün ucu" in deney1.neden(acik, False) and "gövde doğrulamasına" in deney1.neden(acik, False)
    assert "incelenmeli" in deney1.neden(acik, True)
    admin = {"kod": "F-02", "uc": "DELETE /admin/kullanicilar/{id}"}
    assert deney1.neden(admin, False).startswith("Admin ucu")
    assert "roller arası erişim" in deney1.neden(admin, False)  # bilerek yazılmayan kuralın nedeni
    assert "kural yok" in deney1.neden(acik, False)


def test_ablasyon_nedensel_ve_bilesik_bulgu():
    goruntule = bulgu("siparis.goruntule", "musteri", "baskasi", "odendi")
    iptal = bulgu("siparis.iptal", "musteri", "kendisi", "kargolandi")
    bilesik = {**bulgu("siparis.iptal", "satici", "baskasi", "kargolandi"), "sinif": "BOLA"}
    tekil = {"B-01": rapor([goruntule]), "D-01": rapor([iptal, {**iptal, "yok_sayildi": True}])}
    sonuc = deney1.ablasyon_ozeti(tekil, rapor([goruntule, iptal, bilesik]), ACIKLAR, UCLAR)
    assert sonuc["aciklar"] == {
        "B-01": {"bulgu": 1, "kendisine": 1, "baska_ya_da_coklu": 0},
        "D-01": {"bulgu": 1, "kendisine": 1, "baska_ya_da_coklu": 0},
    }
    assert (sonuc["tekil_birlesim"], sonuc["hepsi_acik"], sonuc["yalniz_tekilde"]) == (2, 3, [])
    assert sonuc["bilesik"] == [
        {"parmak_izi": bilesik["parmak_izi"], "kural": "siparis.iptal", "sinif": "BOLA", "eslesen": ["D-01"]}
    ]
    assert sonuc["nedensel"]


def test_ablasyon_bulgusuz_ya_da_baskasina_eslesen_acik_nedensel_degil():
    baskasinin = bulgu("siparis.goruntule", "musteri", "baskasi", "odendi")  # B-01'e eşleşir
    tekil = {"D-01": rapor([baskasinin]), "B-01": rapor([])}
    sonuc = deney1.ablasyon_ozeti(tekil, rapor([]), ACIKLAR, UCLAR)
    assert sonuc["aciklar"]["D-01"] == {"bulgu": 1, "kendisine": 0, "baska_ya_da_coklu": 1}
    assert sonuc["aciklar"]["B-01"]["bulgu"] == 0
    assert sonuc["yalniz_tekilde"] == [baskasinin["parmak_izi"]] and not sonuc["nedensel"]


@pytest.mark.parametrize(
    ("rol", "beklenen"),
    [("musteri", {"F-03"}), ("admin", {"F-03"}), ("satici", set())],  # temsilci rol, EK_ROLLER, izinli rol
)
def test_bfla_ek_rollerle_eslesir(rol, beklenen):
    b = bulgu("urun.ekle", rol, "-", "-")
    assert deney1.eslesen_aciklar(b, "POST /urunler", ACIKLAR) == beklenen
