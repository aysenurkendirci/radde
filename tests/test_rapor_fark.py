"""T28 (JSON rapor ve maskeleme), T29 (Markdown/HTML), T34 (sürüm farkı)."""

import copy
import json
import re
from html.parser import HTMLParser
from pathlib import Path

import pytest

from radde import cikti, fark
from radde.cli import main

ORNEK_YOLU = Path(__file__).resolve().parents[1] / "ornekler" / "rapor-ornek.json"
ORNEK = json.loads(ORNEK_YOLU.read_text(encoding="utf-8"))


def test_ornek_rapor_dogrulanir():
    cikti.dogrula(ORNEK)
    o = cikti.ozet(ORNEK)
    assert (o["bulgu"], o["yok_sayilan"]) == (7, 1)
    assert o["sinif"] == {"BOLA": 4, "BFLA": 2, "DURUM": 1}


@pytest.mark.parametrize(
    ("yol", "deger"),
    [
        (("bulgular", 0, "kanit", "yanit", "govde"), {"token": "eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiIxIn0.imza"}),
        (("bulgular", 0, "yeniden_uretme"), 'curl -H "Authorization: Bearer gercek-token-degeri"'),
    ],
)
def test_maskelenmemis_token_reddedilir(yol, deger):
    bozuk = copy.deepcopy(ORNEK)
    hedef = bozuk
    for p in yol[:-1]:
        hedef = hedef[p]
    hedef[yol[-1]] = deger
    with pytest.raises(cikti.RaporHatasi, match="maskelenmemiş"):
        cikti.dogrula(bozuk)


def test_semaya_uymayan_rapor_yazilmaz(tmp_path):
    bozuk = copy.deepcopy(ORNEK)
    bozuk["bulgular"][0]["sinif"] = "XSS"
    with pytest.raises(cikti.RaporHatasi, match="şemaya uymuyor"):
        cikti.yaz(bozuk, tmp_path)
    assert list(tmp_path.iterdir()) == []


class _Denetci(HTMLParser):
    def __init__(self):
        super().__init__()
        self.dis = []

    def handle_starttag(self, tag, attrs):
        for ad, deger in attrs:
            if ad in ("src", "href") and deger and re.match(r"https?://", deger):
                self.dis.append(deger)
        if tag in ("script", "link", "img", "iframe"):
            self.dis.append(tag)


def test_markdown_ve_html_ornekten_uretilir(tmp_path):
    yollar = cikti.yaz(ORNEK, tmp_path)
    md = yollar["md"].read_text(encoding="utf-8")
    assert "**7 bulgu** (+1 yok sayıldı)" in md
    assert "| `kargolandi` | Yasak → İzinli 🔴 | Yasak → İzinli 🔴 |" in md
    assert "## Yok sayılanlar" in md and "siparis.odeme/musteri/kendisi/iptal_edildi" in md
    h = yollar["html"].read_text(encoding="utf-8")
    d = _Denetci()
    d.feed(h)
    assert d.dis == [], "HTML rapor tek dosyalık olmalı, dış bağlantı içermemeli"
    assert h.count("class='bulgu'") == 7 and "prefers-color-scheme:dark" in h
    assert json.loads(yollar["json"].read_text(encoding="utf-8")) == ORNEK


def test_html_kacis():
    r = copy.deepcopy(ORNEK)
    r["bulgular"][0]["kanit"]["istek"]["yol"] = "/siparisler/<script>alert(1)</script>"
    assert "<script>alert" not in cikti.html_rapor(r)


def _duzeltilmis_surum():
    """Örneğin "düzeltilmiş" hali: ihlaller uyumlu, bulgu yok."""
    r = copy.deepcopy(ORNEK)
    for h in r["harita"]:
        if h["sonuc"] == "ihlal":
            h["gercek"], h["sonuc"] = h["beklenen"], "uyumlu"
    r["bulgular"] = []
    return r


def test_fark_yeni_kapanan_suren():
    eski = _duzeltilmis_surum()
    f = fark.fark(eski, ORNEK)
    assert len(f["yeni_bulgular"]) == 7 and f["kapanan"] == [] and f["suren"] == []  # yok sayılan sayılmaz
    dun = [h for h in f["degisen_hucreler"] if h["tur"] == "yeni_ihlal"]
    assert len(dun) == 8 and all((h["eski"], h["yeni"]) == ("yasak", "izinli") for h in dun)
    geri = fark.fark(ORNEK, eski)
    assert len(geri["kapanan"]) == 7 and {h["tur"] for h in geri["degisen_hucreler"]} == {"kapandi"}
    ayni = fark.fark(ORNEK, ORNEK)
    assert len(ayni["suren"]) == 7 and ayni["degisen_hucreler"] == []
    assert "Dün yasaktı, bugün izinli" in fark.markdown(f)


def test_cli_rapor_ve_fark(tmp_path, capsys):
    eski = tmp_path / "eski.json"
    eski.write_text(json.dumps(_duzeltilmis_surum(), ensure_ascii=False), encoding="utf-8")
    assert main(["fark", str(eski), str(ORNEK_YOLU), "--cikti", str(tmp_path / "f")]) == 0
    assert "7 yeni · 0 kapanan · 0 süren" in capsys.readouterr().out
    assert main(["rapor", str(ORNEK_YOLU), "--cikti", str(tmp_path / "r")]) == 0
    assert (tmp_path / "r" / "rapor.html").exists()
    (tmp_path / "bozuk.json").write_text("{", encoding="utf-8")
    assert main(["rapor", str(tmp_path / "bozuk.json")]) == 1
