"""Komut satırı: ``dogrula``, ``harita``, ``uclar``, ``tara``, ``kesif`` ve ``yoksay``."""

from __future__ import annotations

import argparse
import json
import sys
from datetime import date
from pathlib import Path

from radde import __version__
from radde import cikti as cikti_modulu
from radde import rapor as rapor_modulu
from radde.harita import tablo, tum_kombinasyonlar
from radde.kural import KuralHatasi, eksik_uclar, yukle
from radde.openapi import OpenAPIHatasi
from radde.openapi import tablo as uc_tablosu
from radde.openapi import yukle as openapi_yukle
from radde.yapilandirma import YapilandirmaHatasi
from radde.yapilandirma import yukle as hedef_yukle
from radde.yoksay import VARSAYILAN_DOSYA, YoksayHatasi, git_kullanicisi, kayit_ekle, parmak_izi_sorunu


def _dogrula(args: argparse.Namespace) -> int:
    kurallar = yukle(args.dosya)
    toplam = len(tum_kombinasyonlar(kurallar))
    print(
        f"Geçerli: {len(kurallar.kurallar)} kural, {len(kurallar.roller)} rol, "
        f"{toplam} test kombinasyonu ({args.dosya})"
    )
    if args.openapi:
        eksikler = eksik_uclar(kurallar, (u.ad for u in openapi_yukle(args.openapi)))
        if eksikler:
            print(f"Hata: OpenAPI şemasında bulunmayan uç(lar) ({args.openapi}):", file=sys.stderr)
            for e in eksikler:
                print(f"  - {e}", file=sys.stderr)
            return 1
        print(f"Tüm uçlar OpenAPI şemasında var ({args.openapi})")
    return 0


def _uclar(args: argparse.Namespace) -> int:
    uclar = openapi_yukle(args.openapi)
    print(uc_tablosu(uclar))
    print(f"\n{len(uclar)} uç ({args.openapi})")
    return 0


def _baglan(hedef: str, roller, yikici_izin: bool):
    from radde.istemci import Istemci
    from radde.oturum import Oturumlar

    yapilandirma = hedef_yukle(hedef, roller=roller)
    return Oturumlar(Istemci(yapilandirma.hedef, yikici_izin=yikici_izin), yapilandirma)


def _tara(args: argparse.Namespace) -> int:
    from radde import yoksay
    from radde.karsilastir import YONTEMLER, karar_fonksiyonu
    from radde.yurutucu import tara

    kurallar = yukle(args.kurallar)
    yoksay_kayitlari = yoksay.yukle(args.yoksay)  # hatalı dosyada taramadan önce dur
    oturumlar = _baglan(args.hedef, kurallar.roller, args.yikici_izin)

    def ilerleme(sira, toplam, k):
        if sira == 1 or sira % 20 == 0 or sira == toplam:
            print(f"  [{sira}/{toplam}] {k.kural} {k.rol}/{k.sahip}/{k.durum}", file=sys.stderr)

    rapor = tara(
        kurallar,
        oturumlar,
        kural_dosyasi=args.kurallar,
        karar=karar_fonksiyonu(args.yontem, kurallar, oturumlar),
        karsilastirma_yontemi=YONTEMLER[args.yontem],
        ilerleme=ilerleme,
    )
    eslesme = yoksay.uygula(rapor, yoksay_kayitlari)
    for k in eslesme.suresi_dolan:
        uyari = f"yok sayma süresi {k.bitis} tarihinde doldu, bulgu yeniden raporlandı: {k.parmak_izi}"
        print(f"Uyarı: {uyari}", file=sys.stderr)
    if eslesme.kullanilmayan:
        adlar = ", ".join(k.parmak_izi for k in eslesme.kullanilmayan)
        print(
            f"Bilgi: bu taramada bulgusu olmayan yok sayma kayıtları (silinebilir): {adlar}", file=sys.stderr
        )
    yollar = cikti_modulu.yaz(rapor, args.cikti)
    o = cikti_modulu.ozet(rapor)
    print(
        f"{o['kombinasyon']} kombinasyon: "
        + ", ".join(f"{v} {k}" for k, v in sorted(o["sonuclar"].items()))
        + f" · {o['bulgu']} bulgu ({o['yok_sayilan']} yok sayıldı) · {rapor['tarama']['istek_sayisi']} istek"
        + f" · {yollar['json']}"
    )
    return 0


def _rapor(args: argparse.Namespace) -> int:
    rapor = cikti_modulu.oku(args.rapor)
    yollar = cikti_modulu.yaz(rapor, args.cikti or Path(args.rapor).parent)
    print(f"Yazıldı: {yollar['md']}, {yollar['html']}")
    return 0


def _fark(args: argparse.Namespace) -> int:
    from radde import fark as fark_modulu

    f = fark_modulu.fark(cikti_modulu.oku(args.eski), cikti_modulu.oku(args.yeni))
    cikti = Path(args.cikti)
    cikti.mkdir(parents=True, exist_ok=True)
    (cikti / "fark.json").write_text(json.dumps(f, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (cikti / "fark.md").write_text(fark_modulu.markdown(f) + "\n", encoding="utf-8")
    print(
        f"{len(f['yeni_bulgular'])} yeni · {len(f['kapanan'])} kapanan · {len(f['suren'])} süren bulgu"
        f" · {cikti / 'fark.json'}"
    )
    return 0


def _kesif(args: argparse.Namespace) -> int:
    import yaml

    from radde.kesif import kesfet

    yapilandirma = hedef_yukle(args.hedef)
    oturumlar = _baglan(args.hedef, None, args.yikici_izin)
    uclar = openapi_yukle(args.openapi or yapilandirma.openapi_adresi)
    roller = sorted({k.rol for k in yapilandirma.kullanicilar.values()})
    taslak = kesfet(uclar, oturumlar, roller, tum_metotlar=args.tum_metotlar)
    Path(args.cikti).parent.mkdir(parents=True, exist_ok=True)
    Path(args.cikti).write_text(yaml.safe_dump(taslak, allow_unicode=True, sort_keys=False), encoding="utf-8")
    print(f"{len(uclar)} uç, {len(roller)} rol denendi: {args.cikti}")
    return 0


def _tarih(metin: str) -> date:
    try:
        return date.fromisoformat(metin)
    except ValueError:
        raise argparse.ArgumentTypeError(f"tarih YYYY-AA-GG biçiminde olmalı: {metin}") from None


def _yoksay(args: argparse.Namespace) -> int:
    ekleyen = args.ekleyen or git_kullanicisi()
    if not ekleyen:
        print("Hata: --ekleyen verilmedi ve 'git config user.name' tanımlı değil", file=sys.stderr)
        return 1
    if args.kurallar:
        sorun = parmak_izi_sorunu(args.parmak_izi, yukle(args.kurallar))
        if sorun:
            print(f"Hata: {sorun} ({args.kurallar})", file=sys.stderr)
            return 1
    yeni = kayit_ekle(
        args.dosya, args.parmak_izi, args.gerekce, ekleyen, bitis=args.bitis, yenile=args.yenile
    )
    print(f"{'Yenilendi' if args.yenile else 'Eklendi'}: {yeni.parmak_izi} ({args.dosya})")
    return 0


def _harita(args: argparse.Namespace) -> int:
    kurallar = yukle(args.dosya)
    if args.rol and args.rol not in kurallar.roller:
        print(f"Hata: tanımsız rol '{args.rol}'", file=sys.stderr)
        return 2
    secilen = kurallar.kurallar
    if args.kural:
        try:
            secilen = (kurallar.kural(args.kural),)
        except KeyError:
            print(f"Hata: tanımsız kural '{args.kural}'", file=sys.stderr)
            return 2
    roller = [args.rol] if args.rol else list(kurallar.roller)
    print("\n\n".join(tablo(kurallar, k, r) for k in secilen for r in roller))
    return 0


def main(argv: list[str] | None = None) -> int:
    # Windows konsolunda Türkçe karakterler bozulmasın.
    for akis in (sys.stdout, sys.stderr):
        if hasattr(akis, "reconfigure"):
            akis.reconfigure(encoding="utf-8")
    ana = argparse.ArgumentParser(prog="radde", description="Duruma bağlı yetki testi")
    ana.add_argument("--version", action="version", version=f"radde {__version__}")
    alt = ana.add_subparsers(dest="komut", required=True)

    p = alt.add_parser("dogrula", help="Kural dosyasını doğrular")
    p.add_argument("dosya")
    p.add_argument("--openapi", help="Kuraldaki uçları bu şemayla karşılaştır (dosya ya da URL)")
    p.set_defaults(isle=_dogrula)

    p = alt.add_parser("harita", help="Beklenen Radde Haritasını yazdırır")
    p.add_argument("dosya")
    p.add_argument("--rol", help="Yalnızca bu rol")
    p.add_argument("--kural", help="Yalnızca bu kural, örn. siparis.iptal")
    p.set_defaults(isle=_harita)

    p = alt.add_parser("uclar", help="OpenAPI/Swagger şemasındaki uçları listeler")
    p.add_argument("openapi", help="Dosya yolu ya da http(s) adresi")
    p.set_defaults(isle=_uclar)

    p = alt.add_parser("tara", help="Hedef API'yi kurallara göre tarar, rapor.json yazar")
    p.add_argument("--hedef", required=True, help="Hedef yapılandırması, ör. ornekler/hedef-demo.yaml")
    p.add_argument("--kurallar", required=True, help="Kural dosyası")
    p.add_argument("--cikti", default="raporlar", help="Çıktı klasörü (varsayılan: raporlar)")
    p.add_argument("--yikici-izin", action="store_true", help="DELETE ve yıkıcı işlemleri dene")
    p.add_argument(
        "--yontem",
        choices=["kod", "kod+govde", "kod+govde+okuma"],
        default="kod+govde+okuma",
        help="Karar yöntemi (varsayılan: kod+govde+okuma)",
    )
    p.add_argument("--yoksay", default=VARSAYILAN_DOSYA, help="Yok sayma dosyası (varsa)")
    p.set_defaults(isle=_tara)

    p = alt.add_parser("rapor", help="rapor.json'dan rapor.md ve rapor.html üretir")
    p.add_argument("rapor")
    p.add_argument("--cikti", help="Varsayılan: rapor.json'un klasörü")
    p.set_defaults(isle=_rapor)

    p = alt.add_parser("fark", help="İki raporu karşılaştırır: yeni, kapanan, süren bulgular")
    p.add_argument("eski")
    p.add_argument("yeni")
    p.add_argument("--cikti", default="raporlar")
    p.set_defaults(isle=_fark)

    p = alt.add_parser("kesif", help="Her ucu her rolle dener, yetki matrisi taslağı yazar")
    p.add_argument("--hedef", required=True)
    p.add_argument("--openapi", help="Şema (verilmezse hedefin openapi adresi)")
    p.add_argument("--cikti", default="raporlar/yetki-matrisi-taslak.yaml")
    p.add_argument("--tum-metotlar", action="store_true", help="POST/PUT/PATCH'i de dene")
    p.add_argument("--yikici-izin", action="store_true", help="DELETE'i de dene")
    p.set_defaults(isle=_kesif)

    p = alt.add_parser("yoksay", help="Bir bulguyu gerekçesiyle yok sayma dosyasına ekler")
    p.add_argument("parmak_izi", help="ör. siparis.iptal/musteri/baskasi/kargolandi")
    p.add_argument("--gerekce", required=True, help="Neden yanlış alarm? (zorunlu)")
    p.add_argument("--ekleyen", help="Varsayılan: git config user.name")
    p.add_argument("--bitis", type=_tarih, help="YYYY-AA-GG; bu tarihten sonra bulgu yeniden raporlanır")
    p.add_argument("--dosya", default=VARSAYILAN_DOSYA, help=f"Varsayılan: {VARSAYILAN_DOSYA}")
    p.add_argument("--kurallar", help="Parmak izini bu kural dosyasıyla da denetle")
    p.add_argument(
        "--yenile", action="store_true", help="Süresi dolmuş aynı parmak izli kaydı yenisiyle değiştir"
    )
    p.set_defaults(isle=_yoksay)

    args = ana.parse_args(argv)
    try:
        return args.isle(args)
    except (
        KuralHatasi,
        OpenAPIHatasi,
        YapilandirmaHatasi,
        YoksayHatasi,
        rapor_modulu.RaporHatasi,
        OSError,
    ) as e:
        print(f"Hata: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
