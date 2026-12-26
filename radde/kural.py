"""Kural dosyasının biçimi, yüklenmesi ve doğrulanması.

Bir kural dosyası üç bölümden oluşur:

    roller: [musteri, satici, admin]
    kaynaklar:
      siparis:
        durumlar: [olusturuldu, odendi, kargolandi, teslim_edildi]
    kurallar:
      - kaynak: siparis
        islem: iptal
        izin:                      # tek koşul ya da koşul listesi
          rol: musteri             # bir rol ya da rol listesi
          sahip: kendisi           # kendisi | baskasi | herhangi (varsayılan: herhangi)
          durum: [olusturuldu, odendi]   # yazılmazsa her durum

Bir istek, ``izin`` altındaki koşullardan **en az biri** sağlanıyorsa izinlidir; hiçbiri
sağlanmıyorsa yasaktır (varsayılan ret).

Motorun kaynağı API üzerinden hazırlayabilmesi için isteğe bağlı alanlar (T18, docs/sozlesmeler.md):
kaynakta ``sahipler``, ``olustur``, ``oku``, ``gecisler``; kuralda ``uc``, ``govde``, ``basari``, ``risk``.

``durumlar`` yazılmayan kaynak **durumsuzdur** (#59): tek bir örtük durumu (``-``) vardır. Haritada her rol ve
sahiplik için tek hücre çıkar, parmak izinde durumun yerinde ``-`` durur (``urun.guncelle/satici/baskasi/-``).
Durumsuz kaynakta ``gecisler``, ``oku.durum_alani``, koşulda ``durum`` ve ``basari.durum`` yazılamaz.

``olustur`` yerine ``var_olan`` yazılan kaynak **var olan kaynaktır** (#59 2/3): kayıt API'den oluşturulmaz,
hedefte zaten vardır (seed). ``var_olan: kimlik`` ile kaydın id'si, sahibi olan test kullanıcısının giriş
yanıtındaki ``kimlik``tir; ``var_olan: {rol: [id, ...]}`` ile id'ler rol başına, yapılandırmadaki kullanıcı
sırasıyla verilir. Her rol kendi kaydının sahibidir; ``sahipler`` yazılmaz. Var olan kaynak durumsuzdur.

``kaynak`` yerine ``koleksiyon`` yazılan kural **kaynaksız işlemdir** (#59 3/3): tek bir kayda değil
koleksiyona yapılır (``GET /admin/kullanicilar``, ``POST /urunler``). Hazırlık yoktur, yalnızca rol boyutu
vardır: haritada her rol için tek hücre çıkar, parmak izinde sahip ve durumun yerinde ``-`` durur
(``kullanici.listele/admin/-/-``). Koleksiyon adı ``kaynaklar``da tanımlanmaz; koşulda ``sahip`` ve
``durum``, uçta ``{parametre}`` yazılamaz.
"""

from __future__ import annotations

import re
from collections import deque
from collections.abc import Iterable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

SAHIPLIKLER = ("kendisi", "baskasi", "herhangi")
DURUMSUZ = "-"  # durumsuz kaynağın tek, örtük durumu
SAHIPSIZ = "-"  # kaynaksız işlemin tek, örtük sahipliği
RISKLER = ("yuksek", "orta", "dusuk")
_UC = re.compile(r"^(GET|POST|PUT|PATCH|DELETE) /\S*$")
_KURAL_ALANLARI = {"kaynak", "koleksiyon", "islem", "izin", "uc", "govde", "basari", "risk"}
_AD = re.compile(r"^[a-z][a-z0-9_]*$")
_PARAMETRE = re.compile(r"\{[^}]*\}")
_KAYNAK_ALANLARI = {"durumlar", "sahipler", "olustur", "var_olan", "oku", "gecisler"}
VAR_OLAN_KIMLIK = "kimlik"  # var_olan: kimlik -> kaydın id'si sahibinin giriş kimliği


class KuralHatasi(ValueError):
    """Kural dosyası geçersiz."""


@dataclass(frozen=True)
class Kosul:
    roller: frozenset[str]
    sahip: str
    durumlar: frozenset[str] | None  # None: her durum

    def saglar(self, rol: str, sahip: str, durum: str) -> bool:
        if rol not in self.roller:
            return False
        if self.sahip != "herhangi" and self.sahip != sahip:
            return False
        return self.durumlar is None or durum in self.durumlar


@dataclass(frozen=True)
class Basari:
    """İşlemin gerçekleştiğinin işareti: yeniden okumada ``durum`` ya da yanıt ``kodlar``ı."""

    durum: str | None = None
    kodlar: tuple[int, ...] | None = None


@dataclass(frozen=True)
class Kural:
    kaynak: str
    islem: str
    kosullar: tuple[Kosul, ...]
    uc: str | None = None
    govde: dict | None = None
    basari: Basari | None = None
    risk: str | None = None
    kaynaksiz: bool = False  # koleksiyon işlemi (#59 3/3): ``kaynak`` koleksiyonun adıdır

    @property
    def ad(self) -> str:
        return f"{self.kaynak}.{self.islem}"

    def izinli_mi(self, rol: str, sahip: str, durum: str) -> bool:
        return any(k.saglar(rol, sahip, durum) for k in self.kosullar)


@dataclass(frozen=True)
class Once:
    """Kaynak oluşturulmadan önce hazırlanacak üst kaynak (ör. iade için teslim edilmiş sipariş)."""

    kaynak: str
    durum: str
    parametre: str  # üst kaynağın id'sinin yoldaki adı


@dataclass(frozen=True)
class Olustur:
    uc: str
    rol: str
    id: str  # yanıtta kaynak id'sinin JSON yolu
    govde: dict | None = None
    once: Once | None = None


@dataclass(frozen=True)
class VarOlan:
    """Hedefte zaten var olan kayıt (#59 2/3). ``kimlikler`` yoksa id, sahibinin giriş kimliğidir."""

    kimlikler: dict[str, tuple[Any, ...]] | None = None  # rol -> id'ler (yapılandırmadaki kullanıcı sırası)

    def kayit_id(self, rol: str, sira: int) -> Any:
        """``rol``ün ``sira``ıncı kullanıcısının kaydının id'si; ``kimlik`` kipinde ``None``."""
        if self.kimlikler is None:
            return None
        ids = self.kimlikler.get(rol, ())
        return ids[sira] if sira < len(ids) else None


@dataclass(frozen=True)
class Oku:
    uc: str
    rol: str
    durum_alani: str | None = None  # durumsuz kaynakta yok: okuma yalnızca kaydın varlığını doğrular


@dataclass(frozen=True)
class Gecis:
    hedef: str
    onceki: str
    uc: str
    rol: str
    sahip: str = "herhangi"


@dataclass(frozen=True)
class KaynakTanimi:
    durumlar: tuple[str, ...]
    sahipler: dict[str, str] = field(default_factory=dict)  # rol -> sahip id'sinin JSON yolu
    olustur: Olustur | None = None
    oku: Oku | None = None
    gecisler: dict[str, Gecis] = field(default_factory=dict)  # hedef durum -> geçiş
    var_olan: VarOlan | None = None  # olustur yerine: kayıt hedefte zaten var

    @property
    def durumsuz(self) -> bool:
        return self.durumlar == (DURUMSUZ,)


@dataclass(frozen=True)
class KuralSeti:
    roller: tuple[str, ...]
    kaynaklar: dict[str, tuple[str, ...]]  # kaynak -> durumlar (sıralı)
    kurallar: tuple[Kural, ...]
    tanimlar: dict[str, KaynakTanimi] = field(default_factory=dict)

    def durumlari(self, kural: Kural) -> tuple[str, ...]:
        """Kuralın haritadaki durumları; kaynaksız işlemde ve durumsuz kaynakta ``("-",)``."""
        return (DURUMSUZ,) if kural.kaynaksiz else self.kaynaklar[kural.kaynak]

    def kural(self, ad: str) -> Kural:
        for k in self.kurallar:
            if k.ad == ad:
                return k
        raise KeyError(ad)


def _liste(deger: Any, alan: str, yer: str) -> list[str]:
    if isinstance(deger, str):
        return [deger]
    if isinstance(deger, list) and deger and all(isinstance(x, str) for x in deger):
        return deger
    raise KuralHatasi(f"{yer}: '{alan}' bir ad ya da boş olmayan ad listesi olmalı")


def _kosul(ham: Any, roller: set[str], durumlar: set[str], yer: str) -> Kosul:
    """``durumlar``: kaynağın durumları; durumsuz kaynakta ``{DURUMSUZ}`` ve koşulda ``durum`` yazılamaz."""
    if not isinstance(ham, dict):
        raise KuralHatasi(f"{yer}: koşul bir sözlük olmalı")
    bilinmeyen = set(ham) - {"rol", "sahip", "durum"}
    if bilinmeyen:
        raise KuralHatasi(f"{yer}: bilinmeyen alan(lar): {', '.join(sorted(bilinmeyen))}")
    if "rol" not in ham:
        raise KuralHatasi(f"{yer}: 'rol' zorunlu")

    kosul_rolleri = _liste(ham["rol"], "rol", yer)
    for r in kosul_rolleri:
        if r not in roller:
            raise KuralHatasi(f"{yer}: tanımsız rol '{r}'")

    sahip = ham.get("sahip", "herhangi")
    if sahip not in SAHIPLIKLER:
        raise KuralHatasi(f"{yer}: 'sahip' şunlardan biri olmalı: {', '.join(SAHIPLIKLER)}")

    kosul_durumlari = None
    if "durum" in ham:
        if durumlar == {DURUMSUZ}:
            raise KuralHatasi(f"{yer}: kaynak durumsuz ('durumlar' yok); koşulda 'durum' yazılamaz")
        kosul_durumlari = _liste(ham["durum"], "durum", yer)
        for d in kosul_durumlari:
            if d not in durumlar:
                raise KuralHatasi(f"{yer}: kaynakta tanımsız durum '{d}'")

    return Kosul(
        roller=frozenset(kosul_rolleri),
        sahip=sahip,
        durumlar=frozenset(kosul_durumlari) if kosul_durumlari is not None else None,
    )


def _uc(deger: Any, yer: str) -> str:
    if not isinstance(deger, str) or not _UC.match(deger.strip()):
        raise KuralHatasi(f'{yer}: uç "METOT /yol" biçiminde olmalı, ör. "POST /siparisler/{{id}}/iptal"')
    return deger.strip()


def _json_yolu(deger: Any, yer: str) -> str:
    if not isinstance(deger, str) or not deger.startswith("$"):
        raise KuralHatasi(f'{yer}: yanıttaki JSON yolu olmalı, ör. "$.id"')
    return deger


def _rol(deger: Any, roller: set[str], yer: str) -> str:
    if deger not in roller:
        raise KuralHatasi(f"{yer}: tanımsız rol '{deger}'")
    return deger


def _sozluk(deger: Any, izinli: set[str], zorunlu: Iterable[str], yer: str) -> dict:
    if not isinstance(deger, dict):
        raise KuralHatasi(f"{yer}: bir sözlük olmalı")
    bilinmeyen = set(deger) - izinli
    if bilinmeyen:
        raise KuralHatasi(f"{yer}: bilinmeyen alan(lar): {', '.join(sorted(bilinmeyen))}")
    for alan in zorunlu:
        if alan not in deger:
            raise KuralHatasi(f"{yer}: '{alan}' zorunlu")
    return deger


def _govde(deger: Any, yer: str) -> dict | None:
    if deger is not None and not isinstance(deger, dict):
        raise KuralHatasi(f"{yer}: 'govde' bir sözlük olmalı")
    return deger


def _kaynak_tanimi(
    ad: str, ham: dict, roller: set[str], durum_listeleri: dict[str, tuple[str, ...]]
) -> KaynakTanimi:
    yer = f"kaynaklar.{ad}"
    durumlar = durum_listeleri[ad]
    durumsuz = durumlar == (DURUMSUZ,)

    sahipler: dict[str, str] = {}
    if "sahipler" in ham:
        if not isinstance(ham["sahipler"], dict):
            raise KuralHatasi(f"{yer}.sahipler: rol -> JSON yolu sözlüğü olmalı")
        for rol, yol in ham["sahipler"].items():
            sahipler[_rol(rol, roller, f"{yer}.sahipler")] = _json_yolu(yol, f"{yer}.sahipler.{rol}")

    var_olan = None
    if "var_olan" in ham:
        var_olan = _var_olan(ham, yer, roller, durumsuz)
        sahipler = {rol: VAR_OLAN_KIMLIK for rol in sorted(roller)}  # her rol kendi kaydının sahibi

    olustur = None
    if "olustur" in ham:
        o = _sozluk(
            ham["olustur"], {"uc", "rol", "id", "govde", "once"}, ("uc", "rol", "id"), f"{yer}.olustur"
        )
        once = None
        if "once" in o:
            oy = f"{yer}.olustur.once"
            on = _sozluk(o["once"], {"kaynak", "durum", "parametre"}, ("kaynak", "parametre"), oy)
            if on["kaynak"] not in durum_listeleri or on["kaynak"] == ad:
                raise KuralHatasi(f"{oy}: tanımsız ya da kendisi olan kaynak '{on['kaynak']}'")
            ust_durumsuz = durum_listeleri[on["kaynak"]] == (DURUMSUZ,)
            if ust_durumsuz and "durum" in on:
                raise KuralHatasi(f"{oy}: '{on['kaynak']}' kaynağı durumsuz; 'durum' yazılamaz")
            if not ust_durumsuz and "durum" not in on:
                raise KuralHatasi(f"{oy}: 'durum' zorunlu")
            if not ust_durumsuz and on["durum"] not in durum_listeleri[on["kaynak"]]:
                raise KuralHatasi(f"{oy}: '{on['kaynak']}' kaynağında tanımsız durum '{on['durum']}'")
            if f"{{{on['parametre']}}}" not in str(o["uc"]):
                raise KuralHatasi(f"{oy}: '{{{on['parametre']}}}' olustur.uc içinde geçmeli")
            once = Once(kaynak=on["kaynak"], durum=on.get("durum", DURUMSUZ), parametre=on["parametre"])
        olustur = Olustur(
            uc=_uc(o["uc"], f"{yer}.olustur"),
            rol=_rol(o["rol"], roller, f"{yer}.olustur"),
            id=_json_yolu(o["id"], f"{yer}.olustur.id"),
            govde=_govde(o.get("govde"), f"{yer}.olustur"),
            once=once,
        )

    oku = None
    if "oku" in ham:
        o = _sozluk(ham["oku"], {"uc", "rol", "durum_alani"}, ("uc", "rol"), f"{yer}.oku")
        if durumsuz and "durum_alani" in o:
            raise KuralHatasi(f"{yer}.oku: kaynak durumsuz ('durumlar' yok); 'durum_alani' yazılamaz")
        if not durumsuz and "durum_alani" not in o:
            raise KuralHatasi(f"{yer}.oku: 'durum_alani' zorunlu")
        oku = Oku(
            uc=_uc(o["uc"], f"{yer}.oku"),
            rol=_rol(o["rol"], roller, f"{yer}.oku"),
            durum_alani=_json_yolu(o["durum_alani"], f"{yer}.oku.durum_alani") if not durumsuz else None,
        )

    gecisler: dict[str, Gecis] = {}
    if "gecisler" in ham and durumsuz:
        raise KuralHatasi(f"{yer}: kaynak durumsuz ('durumlar' yok); 'gecisler' yazılamaz")
    if "gecisler" in ham:
        if not isinstance(ham["gecisler"], dict):
            raise KuralHatasi(f"{yer}.gecisler: hedef durum -> geçiş sözlüğü olmalı")
        for hedef, g in ham["gecisler"].items():
            gy = f"{yer}.gecisler.{hedef}"
            g = _sozluk(g, {"onceki", "uc", "rol", "sahip"}, ("onceki", "uc", "rol"), gy)
            if hedef not in durumlar:
                raise KuralHatasi(f"{gy}: kaynakta tanımsız durum '{hedef}'")
            if g["onceki"] not in durumlar:
                raise KuralHatasi(f"{gy}: kaynakta tanımsız durum '{g['onceki']}'")
            sahip = g.get("sahip", "herhangi")
            if sahip not in SAHIPLIKLER:
                raise KuralHatasi(f"{gy}: 'sahip' şunlardan biri olmalı: {', '.join(SAHIPLIKLER)}")
            if sahip != "herhangi" and sahipler and g["rol"] not in sahipler:
                raise KuralHatasi(
                    f"{gy}: '{g['rol']}' rolünün bu kaynakta sahipliği yok; 'sahip' yazılmamalı"
                )
            gecisler[hedef] = Gecis(
                hedef=hedef,
                onceki=g["onceki"],
                uc=_uc(g["uc"], gy),
                rol=_rol(g["rol"], roller, gy),
                sahip=sahip,
            )
        # Her durum başlangıç durumundan (ilk durum) geçişlerle ulaşılabilir olmalı.
        ulasilan = {durumlar[0]}
        kuyruk = deque([durumlar[0]])
        while kuyruk:
            d = kuyruk.popleft()
            for g in gecisler.values():
                if g.onceki == d and g.hedef not in ulasilan:
                    ulasilan.add(g.hedef)
                    kuyruk.append(g.hedef)
        ulasilamayan = [d for d in durumlar if d not in ulasilan]
        if ulasilamayan:
            eksik = ", ".join(ulasilamayan)
            raise KuralHatasi(f"{yer}.gecisler: '{durumlar[0]}' durumundan ulaşılamayan durum(lar): {eksik}")

    return KaynakTanimi(
        durumlar=durumlar, sahipler=sahipler, olustur=olustur, oku=oku, gecisler=gecisler, var_olan=var_olan
    )


def _var_olan(ham: dict, yer: str, roller: set[str], durumsuz: bool) -> VarOlan:
    vy = f"{yer}.var_olan"
    if "olustur" in ham:
        raise KuralHatasi(f"{yer}: 'olustur' ile 'var_olan' birlikte yazılamaz")
    if not durumsuz:
        raise KuralHatasi(f"{yer}: var olan kaynak durumsuz olmalı; 'durumlar' yazılmaz")
    if "sahipler" in ham:
        raise KuralHatasi(f"{yer}: var olan kaynakta her rol kendi kaydının sahibidir; 'sahipler' yazılmaz")
    deger = ham["var_olan"]
    if deger == VAR_OLAN_KIMLIK:
        return VarOlan()
    if not isinstance(deger, dict) or not deger:
        raise KuralHatasi(f"{vy}: '{VAR_OLAN_KIMLIK}' ya da rol -> kayıt id'leri sözlüğü olmalı")
    kimlikler: dict[str, tuple[Any, ...]] = {}
    for rol, ids in deger.items():
        r = _rol(rol, roller, vy)
        if (
            not isinstance(ids, list)
            or not ids
            or not all(isinstance(i, int | str) and not isinstance(i, bool) for i in ids)
        ):
            raise KuralHatasi(f"{vy}.{rol}: kayıt id'lerinin boş olmayan listesi olmalı")
        kimlikler[r] = tuple(ids)
    eksik = sorted(roller - set(kimlikler))
    if eksik:
        raise KuralHatasi(f"{vy}: her rol için kayıt id'si verilmeli; eksik: {', '.join(eksik)}")
    return VarOlan(kimlikler=kimlikler)


def _basari(ham: Any, yer: str) -> Basari:
    b = _sozluk(ham, {"durum", "kod"}, (), f"{yer} basari")
    if ("durum" in b) == ("kod" in b):
        raise KuralHatasi(f"{yer} basari: 'durum' ya da 'kod' alanlarından tam olarak biri olmalı")
    if "durum" in b:
        if not isinstance(b["durum"], str) or not b["durum"]:
            raise KuralHatasi(f"{yer} basari: 'durum' bir durum adı olmalı")
        return Basari(durum=b["durum"])
    kodlar = b["kod"] if isinstance(b["kod"], list) else [b["kod"]]
    if not kodlar or not all(
        isinstance(k, int) and not isinstance(k, bool) and 100 <= k <= 599 for k in kodlar
    ):
        raise KuralHatasi(f"{yer} basari: 'kod' HTTP yanıt kodu ya da listesi olmalı")
    return Basari(kodlar=tuple(kodlar))


def _sahiplik_tanimli_mi(tanim: KaynakTanimi, kosullar: tuple[Kosul, ...], yer: str) -> None:
    """``sahipler`` tanımlıysa, listede olmayan rol için ``sahip: kendisi/baskasi`` yazılamaz
    (docs/sozlesmeler.md, "Sahipliği olmayan roller")."""
    if not tanim.sahipler:
        return
    for i, k in enumerate(kosullar, start=1):
        if k.sahip == "herhangi":
            continue
        sahipsiz = sorted(k.roller - set(tanim.sahipler))
        if sahipsiz:
            raise KuralHatasi(
                f"{yer} izin[{i}]: '{', '.join(sahipsiz)}' rolünün bu kaynakta sahipliği yok "
                f"('sahipler'de değil); 'sahip' yazılmamalı"
            )


def tum_uclar(ks: KuralSeti) -> list[tuple[str, str]]:
    """Kural setindeki tüm uçlar: (yer, uç)."""
    uclar: list[tuple[str, str]] = []
    for ad, t in ks.tanimlar.items():
        if t.olustur:
            uclar.append((f"kaynaklar.{ad}.olustur", t.olustur.uc))
        if t.oku:
            uclar.append((f"kaynaklar.{ad}.oku", t.oku.uc))
        uclar += [(f"kaynaklar.{ad}.gecisler.{h}", g.uc) for h, g in t.gecisler.items()]
    uclar += [(k.ad, k.uc) for k in ks.kurallar if k.uc]
    return uclar


def eksik_uclar(ks: KuralSeti, sema_uclari: Iterable[str]) -> list[str]:
    """Kural setinde olup OpenAPI şemasında bulunmayan uçlar (parametre adlarından bağımsız)."""
    from radde.openapi import kalip

    var = {kalip(u) for u in sema_uclari}
    return [f"{yer}: {uc}" for yer, uc in tum_uclar(ks) if kalip(uc) not in var]


def ayristir(veri: Any) -> KuralSeti:
    """YAML'dan okunmuş veriyi doğrulayıp ``KuralSeti``ne çevirir."""
    if not isinstance(veri, dict):
        raise KuralHatasi("Kural dosyası bir sözlük olmalı")
    for alan in ("roller", "kaynaklar", "kurallar"):
        if alan not in veri:
            raise KuralHatasi(f"'{alan}' bölümü eksik")

    roller = _liste(veri["roller"], "roller", "roller")

    if not isinstance(veri["kaynaklar"], dict):
        raise KuralHatasi("'kaynaklar' bir sözlük olmalı (kaynaksız işlemlerden oluşan dosyada boş: {})")
    kaynaklar: dict[str, tuple[str, ...]] = {}
    for ad, tanim in veri["kaynaklar"].items():
        if not isinstance(tanim, dict):
            raise KuralHatasi(f"kaynaklar.{ad}: bir sözlük olmalı ('durumlar' yazılmazsa kaynak durumsuzdur)")
        bilinmeyen = set(tanim) - _KAYNAK_ALANLARI
        if bilinmeyen:
            raise KuralHatasi(f"kaynaklar.{ad}: bilinmeyen alan(lar): {', '.join(sorted(bilinmeyen))}")
        if "durumlar" not in tanim:
            kaynaklar[ad] = (DURUMSUZ,)
            continue
        durumlar = _liste(tanim["durumlar"], "durumlar", f"kaynaklar.{ad}")
        if DURUMSUZ in durumlar:
            raise KuralHatasi(
                f"kaynaklar.{ad}: '{DURUMSUZ}' durum adı olamaz (durumsuz kaynağa ayrılmış); "
                "durumsuz kaynak için 'durumlar' yazılmaz"
            )
        kaynaklar[ad] = tuple(durumlar)
    tanimlar = {
        ad: _kaynak_tanimi(ad, tanim, set(roller), kaynaklar) for ad, tanim in veri["kaynaklar"].items()
    }
    for ad, t in tanimlar.items():
        if t.olustur and t.olustur.once and tanimlar[t.olustur.once.kaynak].var_olan:
            raise KuralHatasi(
                f"kaynaklar.{ad}.olustur.once: var olan kaynak ('{t.olustur.once.kaynak}') üst kaynak olamaz"
            )

    if not isinstance(veri["kurallar"], list) or not veri["kurallar"]:
        raise KuralHatasi("'kurallar' boş olmayan bir liste olmalı")
    kurallar: list[Kural] = []
    gorulen: set[str] = set()
    for i, ham in enumerate(veri["kurallar"], start=1):
        yer = f"kurallar[{i}]"
        if not isinstance(ham, dict):
            raise KuralHatasi(f"{yer}: kural bir sözlük olmalı")
        for alan in ("islem", "izin"):
            if alan not in ham:
                raise KuralHatasi(f"{yer}: '{alan}' zorunlu")
        if ("kaynak" in ham) == ("koleksiyon" in ham):
            raise KuralHatasi(
                f"{yer}: 'kaynak' ya da 'koleksiyon' (kaynaksız işlem) alanlarından tam olarak biri olmalı"
            )
        bilinmeyen = set(ham) - _KURAL_ALANLARI
        if bilinmeyen:
            raise KuralHatasi(f"{yer}: bilinmeyen alan(lar): {', '.join(sorted(bilinmeyen))}")
        kaynaksiz = "koleksiyon" in ham
        kaynak = ham["koleksiyon"] if kaynaksiz else ham["kaynak"]
        if kaynaksiz and not (isinstance(kaynak, str) and _AD.match(kaynak)):
            raise KuralHatasi(f"{yer}: 'koleksiyon' küçük harf, rakam ve '_' içeren bir ad olmalı")
        if not kaynaksiz and kaynak not in kaynaklar:
            raise KuralHatasi(f"{yer}: tanımsız kaynak '{kaynak}'")
        yer = f"{yer} ({kaynak}.{ham['islem']})"
        if f"{kaynak}.{ham['islem']}" in gorulen:
            raise KuralHatasi(
                f"{yer}: aynı kaynak ve işlem için ikinci kural; koşulları tek kuralda birleştir"
            )
        gorulen.add(f"{kaynak}.{ham['islem']}")

        izin = ham["izin"]
        ham_kosullar = izin if isinstance(izin, list) else [izin]
        if not ham_kosullar:
            raise KuralHatasi(f"{yer}: 'izin' en az bir koşul içermeli")
        if kaynaksiz:
            for j, k in enumerate(ham_kosullar, start=1):
                if isinstance(k, dict) and {"sahip", "durum"} & set(k):
                    raise KuralHatasi(f"{yer} izin[{j}]: kaynaksız işlemde 'sahip' ve 'durum' yazılmaz")
        kosullar = tuple(
            _kosul(k, set(roller), {DURUMSUZ} if kaynaksiz else set(kaynaklar[kaynak]), f"{yer} izin[{j}]")
            for j, k in enumerate(ham_kosullar, start=1)
        )
        if not kaynaksiz:
            _sahiplik_tanimli_mi(tanimlar[kaynak], kosullar, yer)
        basari = _basari(ham["basari"], yer) if "basari" in ham else None
        if basari and basari.durum and (kaynaksiz or tanimlar[kaynak].durumsuz):
            neden = "işlem kaynaksız" if kaynaksiz else "kaynak durumsuz"
            raise KuralHatasi(f"{yer} basari: {neden}; başarı yalnızca 'kod' ile tanımlanabilir")
        uc = _uc(ham["uc"], yer) if "uc" in ham else None
        if kaynaksiz and uc and _PARAMETRE.search(uc):
            raise KuralHatasi(
                f"{yer}: kaynaksız işlemin ucunda parametre olamaz ({uc}); kayda bağlıysa 'kaynak' kullan"
            )
        risk = ham.get("risk")
        if risk is not None and risk not in RISKLER:
            raise KuralHatasi(f"{yer}: 'risk' şunlardan biri olmalı: {', '.join(RISKLER)}")
        kurallar.append(
            Kural(
                kaynak=kaynak,
                islem=str(ham["islem"]),
                kosullar=kosullar,
                uc=uc,
                govde=_govde(ham.get("govde"), yer),
                basari=basari,
                risk=risk,
                kaynaksiz=kaynaksiz,
            )
        )

    return KuralSeti(roller=tuple(roller), kaynaklar=kaynaklar, kurallar=tuple(kurallar), tanimlar=tanimlar)


def yukle(yol: str | Path) -> KuralSeti:
    """Bir kural dosyasını okur ve doğrular."""
    with open(yol, encoding="utf-8") as f:
        try:
            veri = yaml.safe_load(f)
        except yaml.YAMLError as e:
            raise KuralHatasi(f"YAML okunamadı: {e}") from e
    return ayristir(veri)
