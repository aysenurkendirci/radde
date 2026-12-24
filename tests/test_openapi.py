"""T14: OpenAPI / Swagger ayrıştırıcı."""

from pathlib import Path

import pytest

from radde.cli import main
from radde.openapi import OpenAPIHatasi, ayristir, kalip, yukle

VERI = Path(__file__).parent / "veri"


def uc(uclar, ad):
    return next(u for u in uclar if u.ad == ad)


def test_openapi_30_ref_parametre_ve_guvenlik():
    uclar = yukle(VERI / "kucuk-3.0.yaml")
    assert [u.ad for u in uclar] == ["GET /kitaplar/{kitap_id}", "PUT /kitaplar/{kitap_id}", "GET /saglik"]
    getir = uc(uclar, "GET /kitaplar/{kitap_id}")
    assert getir.yol_parametreleri == ("kitap_id",)  # yol düzeyi $ref parametre
    assert getir.sorgu_parametreleri == ("alanlar",)
    assert getir.guvenlik == ("anahtar",)  # kök düzeyi güvenlik
    assert uc(uclar, "GET /saglik").guvenlik == ()  # işlem düzeyinde boş: kimlik gerekmez


def test_dongusel_ref_sonsuz_donmez():
    govde = uc(yukle(VERI / "kucuk-3.0.yaml"), "PUT /kitaplar/{kitap_id}").govde_semasi
    yazar = govde["properties"]["yazar"]
    assert yazar["properties"]["ad"] == {"type": "string"}
    assert yazar["properties"]["kitaplari"]["items"] == {"$ref": "#/components/schemas/Kitap"}


def test_openapi_31_ref_kardes_alanlari():
    (not_ekle,) = yukle(VERI / "kucuk-3.1.json")
    assert not_ekle.ad == "POST /notlar" and not_ekle.guvenlik == ("jwt",)
    assert not_ekle.govde_semasi["description"] == "kardeş alan"
    assert not_ekle.govde_semasi["properties"]["metin"] == {"type": "string"}


def test_swagger_20():
    uclar = yukle(VERI / "swagger-2.0.json")
    guncelle = uc(uclar, "PATCH /kullanicilar/{ad}")
    assert guncelle.yol_parametreleri == ("ad",)
    assert guncelle.govde_semasi["properties"]["eposta"] == {"type": "string"}
    assert uc(uclar, "DELETE /kullanicilar/{ad}").guvenlik == ("jeton",)


def test_demo_api_semasi():
    uclar = yukle(VERI / "demo-api-openapi.json")
    adlar = {u.ad for u in uclar}
    assert len(uclar) == 25
    assert {"POST /siparisler/{id}/iptal", "GET /admin/raporlar/satis", "POST /auth/giris"} <= adlar
    assert not any(a.split()[1].startswith("/test") for a in adlar)
    assert uc(uclar, "POST /siparisler/{id}/iptal").guvenlik == ("HTTPBearer",)
    assert uc(uclar, "GET /urunler").guvenlik == ()
    siparis_ver = uc(uclar, "POST /siparisler")
    assert set(siparis_ver.govde_semasi["properties"]) == {"urun_id", "adres"}


@pytest.mark.parametrize(
    ("veri", "mesaj"),
    [
        ({"openapi": "2.5.0", "paths": {}}, "Desteklenmeyen"),
        ({"info": {}}, "bulunamadı"),
        ({"openapi": "3.0.0"}, "paths"),
        ({"openapi": "3.0.0", "paths": {"/a": {"get": {"parameters": [{"$ref": "#/yok"}]}}}}, "Çözülemeyen"),
        ({"openapi": "3.0.0", "paths": {"/a": {"$ref": "dis.yaml#/a"}}}, "belge içi"),
        ([], "sözlük"),
    ],
)
def test_gecersiz_sema(veri, mesaj):
    with pytest.raises(OpenAPIHatasi, match=mesaj):
        ayristir(veri)


def test_okunamayan_dosya(tmp_path):
    with pytest.raises(OpenAPIHatasi, match="okunamadı"):
        yukle(tmp_path / "yok.json")
    bozuk = tmp_path / "bozuk.json"
    bozuk.write_text("{: [", encoding="utf-8")
    with pytest.raises(OpenAPIHatasi):
        yukle(bozuk)


@pytest.mark.parametrize(
    ("girdi", "beklenen"),
    [
        ("POST /siparisler/{siparis_id}/iade", "POST /siparisler/{}/iade"),
        ("get  /a/{x}/b/{y}", "GET /a/{}/b/{}"),
    ],
)
def test_kalip(girdi, beklenen):
    assert kalip(girdi) == beklenen


def test_cli_uclar(capsys):
    assert main(["uclar", str(VERI / "kucuk-3.0.yaml")]) == 0
    cikti = capsys.readouterr().out
    assert "| PUT | `/kitaplar/{kitap_id}` | kitap_id | var | anahtar |" in cikti
    assert "3 uç" in cikti
    assert main(["uclar", str(VERI / "yok.json")]) == 2
