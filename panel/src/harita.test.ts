import { describe, expect, it } from "vitest";

import ornekJson from "../../ornekler/rapor-ornek.json";
import type { Hucre } from "./tipler";
import { asamaAdi, delilNumaralari, haritaTablosu, kuralListesi, kuralMatrisi, raporuDogrula, sahipAdi, sahipBasligi, sahiplikler } from "./veri";

const ornek = raporuDogrula(ornekJson);

describe("Radde Haritası", () => {
  it("ihlal içeren kurallar önce, ihlal sayısına göre", () => {
    const liste = kuralListesi(ornek);
    expect(liste[0]).toEqual({ kural: "siparis.iptal", ihlal: 3, yokSayilan: 0 });
    expect(liste.find((k) => k.kural === "siparis.odeme")).toEqual({ kural: "siparis.odeme", ihlal: 0, yokSayilan: 1 });
  });

  it("README'deki örnek harita: kendi siparişi, iptal", () => {
    const t = haritaTablosu(ornek, "siparis.iptal", "musteri");
    expect(t.durumlar).toEqual(["olusturuldu", "odendi", "kargolandi", "teslim_edildi", "iptal_edildi"]);
    const kendi = t.durumlar.map((d) => [t.bul(d, "kendisi")?.beklenen, t.bul(d, "kendisi")?.gercek]);
    expect(kendi).toEqual([
      ["izinli", "izinli"],
      ["izinli", "izinli"],
      ["yasak", "izinli"],
      ["yasak", "yasak"],
      ["yasak", "yasak"],
    ]);
    expect(t.ilkKirilma).toBe("kargolandi");
  });

  it("ihlalsiz tabloda ilk kırılma yok", () => {
    expect(haritaTablosu(ornek, "iade.onayla", "admin").ilkKirilma).toBeUndefined();
  });

  it("durumsuz kaynakta tek aşama, ilk kırılma yok", () => {
    // #59: durumsuz kaynağın tek durumu "-"; ihlal olsa da "ilk kırılma" gösterilmez.
    const hucre = { kural: "urun.guncelle", rol: "satici", durum: "-" };
    const harita: Hucre[] = [
      { ...hucre, sahip: "kendisi", beklenen: "izinli", gercek: "izinli", sonuc: "uyumlu" },
      { ...hucre, sahip: "baskasi", beklenen: "yasak", gercek: "izinli", sonuc: "ihlal" },
    ];
    const r = { ...ornek, harita };
    const t = haritaTablosu(r, "urun.guncelle", "satici");
    expect(t.durumlar).toEqual(["-"]);
    expect(t.durumsuz).toBe(true);
    expect(t.bul("-", "baskasi")?.sonuc).toBe("ihlal");
    expect(t.ilkKirilma).toBeUndefined();
    expect(haritaTablosu(ornek, "siparis.iptal", "musteri").durumsuz).toBe(false);
  });

  it("aşama adı: durumsuz kaynakta açıklama", () => {
    expect(asamaAdi("-")).toBe("durumsuz kaynak");
    expect(asamaAdi("kargolandi")).toBe("kargolandi");
  });

  it("kaynaksız işlemde tek sütun, tek hücre", () => {
    // #59 3/3: koleksiyon işleminde sahip ve durum "-".
    const harita: Hucre[] = ["musteri", "admin"].map((rol) => ({
      kural: "kullanici.listele", rol, sahip: "-", durum: "-", beklenen: rol === "admin" ? "izinli" : "yasak",
      gercek: "izinli", sonuc: rol === "admin" ? "uyumlu" : "ihlal",
    }));
    const t = haritaTablosu({ ...ornek, harita }, "kullanici.listele", "musteri");
    expect(t.sahiplikler).toEqual(["-"]);
    expect(t.kaynaksiz).toBe(true);
    expect(t.bul("-", "-")?.sonuc).toBe("ihlal");
    expect(t.ilkKirilma).toBeUndefined();
    expect(haritaTablosu(ornek, "siparis.iptal", "musteri").sahiplikler).toEqual(["kendisi", "baskasi"]);
  });

  it("sahiplik ve aşama adları", () => {
    expect(sahiplikler(["-", "-"])).toEqual(["-"]);
    expect(sahiplikler(["kendisi"])).toEqual(["kendisi", "baskasi"]);
    expect(sahiplikler([])).toEqual(["kendisi", "baskasi"]);
    expect(asamaAdi("-", "-")).toBe("kaynaksız işlem");
    expect(asamaAdi("-", "baskasi")).toBe("durumsuz kaynak");
    expect(sahipAdi("baskasi")).toBe("başkasının kaydı");
    expect(sahipBasligi("-")).toBe("Koleksiyon");
    expect(sahipBasligi("kendisi")).toBe("Kendi kaydı");
  });
});

describe("kuralMatrisi ve delil numaraları", () => {
  it("tüm rolleri tek matriste verir, ilk kırılmayı bulur", () => {
    const m = kuralMatrisi(ornek, "siparis.iptal");
    expect(m.roller).toEqual(expect.arrayContaining(["musteri", "satici", "admin"]));
    expect(m.sahiplikler).toEqual(["kendisi", "baskasi"]);
    expect(m.ilkKirilma).toBe("kargolandi");
    expect(m.rolIlkKirilma("musteri")).toBe("kargolandi");
    expect(m.rolIlkKirilma("admin")).toBeUndefined();
  });

  it("delil numarası yalnız açık bulgulara, rapor sırasıyla verilir", () => {
    const n = delilNumaralari(ornek);
    expect(n.get("siparis.iptal/musteri/baskasi/kargolandi")).toBe(1);
    expect([...n.values()]).toEqual([1, 2, 3, 4, 5, 6, 7]);
    expect(n.has("siparis.odeme/musteri/kendisi/iptal_edildi")).toBe(false);
  });
});
