import { describe, expect, it } from "vitest";

import ornekJson from "../../ornekler/rapor-ornek.json";
import { haritaTablosu, kuralListesi, raporuDogrula } from "./veri";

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
});
