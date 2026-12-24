"""T06: sipariş ve iade durum makinesi. Geçersiz her geçiş 409 döner."""

import pytest

from app.durum import IADE, SIPARIS, SIPARIS_DURUMLARI


def test_tam_akis(api):
    sid = api.ok("musteri1", "POST", "/siparisler", json={"urun_id": 1})["id"]
    for kim, islem, durum in [
        ("musteri1", "odeme", "odendi"),
        ("satici1", "kargo", "kargolandi"),
        ("admin1", "teslim", "teslim_edildi"),
    ]:
        assert api.ok(kim, "POST", f"/siparisler/{sid}/{islem}")["durum"] == durum
    iade = api.ok("musteri1", "POST", f"/siparisler/{sid}/iade", json={"neden": "kırık geldi"})
    assert iade["durum"] == "acildi" and iade["satici_id"] == 3 and iade["neden"] == "kırık geldi"
    assert api.ok("satici1", "POST", f"/iadeler/{iade['id']}/onay")["durum"] == "onaylandi"


def test_siparis_bilgileri(api):
    s = api.ok("musteri2", "POST", "/siparisler", json={"urun_id": 2, "adres": "Yeni adres"})
    assert s == {
        "id": s["id"], "musteri_id": 2, "urun_id": 2, "satici_id": 4,
        "durum": "olusturuldu", "adres": "Yeni adres", "tutar": 900,
    }  # fmt: skip
    assert api.ok("musteri1", "POST", "/siparisler", json={"urun_id": 1})["adres"] == "Örnek Mah. 1, Ankara"
    assert api.istek("musteri1", "POST", "/siparisler", json={"urun_id": 99}).status_code == 404


# Her işlem, yetkili kişi tarafından, izin verilmeyen her durumda denenir.
ROL = {"musteri1": "musteri", "satici1": "satici", "admin1": "admin"}
YETKILI = {
    "odeme": "musteri1",
    "kargo": "satici1",
    "teslim": "admin1",
    "iptal": "musteri1",
    "iade_ac": "musteri1",
}
UC = {"iade_ac": "iade"}
GECERSIZ = [
    (islem, durum)
    for islem, kim in YETKILI.items()
    for durum in SIPARIS_DURUMLARI
    if not any(i.rol == ROL[kim] and durum in i.durumlar for i in SIPARIS[islem].izinler)
]


@pytest.mark.parametrize(("islem", "durum"), GECERSIZ, ids=[f"{i}-{d}" for i, d in GECERSIZ])
def test_gecersiz_siparis_gecisi_409(api, islem, durum):
    sid = api.siparis(durum)
    r = api.istek(YETKILI[islem], "POST", f"/siparisler/{sid}/{UC.get(islem, islem)}")
    assert r.status_code == 409, r.text
    assert api.ok("admin1", "GET", f"/siparisler/{sid}")["durum"] == durum  # durum değişmedi


def test_admin_iptal_edilmis_disinda_her_durumda_iptal_eder(api):
    for durum in ("olusturuldu", "odendi", "kargolandi", "teslim_edildi"):
        assert api.ok("admin1", "POST", f"/siparisler/{api.siparis(durum)}/iptal")["durum"] == "iptal_edildi"
    assert api.istek("admin1", "POST", f"/siparisler/{api.siparis('iptal_edildi')}/iptal").status_code == 409


@pytest.mark.parametrize("islem", sorted(IADE))
@pytest.mark.parametrize("durum", ["onaylandi", "reddedildi"])
def test_karar_verilmis_iadede_yeni_karar_409(api, islem, durum):
    iid = api.iade(durum)
    assert api.istek("satici1", "POST", f"/iadeler/{iid}/{islem}").status_code == 409


def test_adres_teslimden_sonra_degismez(api):
    for durum in ("olusturuldu", "odendi", "kargolandi"):
        sid = api.siparis(durum)
        assert api.ok("musteri1", "PATCH", f"/siparisler/{sid}/adres", json={"adres": "B"})["adres"] == "B"
    for durum in ("teslim_edildi", "iptal_edildi"):
        sid = api.siparis(durum)
        assert (
            api.istek("musteri1", "PATCH", f"/siparisler/{sid}/adres", json={"adres": "B"}).status_code == 409
        )
