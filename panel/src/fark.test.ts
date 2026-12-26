import { describe, expect, it } from "vitest";

import ornekJson from "../../ornekler/rapor-ornek.json";
import { fark, hucreFarki, tersSirada } from "./fark";
import type { Hucre, Rapor } from "./tipler";
import { raporuDogrula } from "./veri";

const ornek = raporuDogrula(ornekJson);

/** Örneğin "düzeltilmiş" hali: ihlaller uyumlu, bulgu yok. */
function duzeltilmis(): Rapor {
  const r = structuredClone(ornek);
  r.harita.forEach((h) => {
    if (h.sonuc === "ihlal") Object.assign(h, { gercek: h.beklenen, sonuc: "uyumlu" });
  });
  r.bulgular = [];
  return r;
}

describe("sürüm farkı (radde fark ile aynı)", () => {
  it("düzeltilmiş -> açıklı: yeni çıkanlar ve dün yasaktı bugün izinli hücreleri", () => {
    const f = fark(duzeltilmis(), ornek);
    expect(f.yeniCikan).toHaveLength(7); // yok sayılan sayılmaz
    expect(f.kapanan).toHaveLength(0);
    expect(f.hucreler.filter((h) => h.tur === "yeni_ihlal")).toHaveLength(8);
  });

  it("açıklı -> düzeltilmiş: kapananlar; aynı rapor: hepsi süren", () => {
    expect(fark(ornek, duzeltilmis()).kapanan).toHaveLength(7);
    const ayni = fark(ornek, ornek);
    expect(ayni.suren).toHaveLength(7);
    expect(ayni.hucreler.every((h) => h.tur === "ayni")).toBe(true);
  });

  it("hücre değişim türleri", () => {
    const h = (gercek: Hucre["gercek"], sonuc: Hucre["sonuc"]) => ({ ...ornek.harita[0], gercek, sonuc });
    expect(hucreFarki(h("yasak", "uyumlu"), h("izinli", "ihlal"))).toBe("yeni_ihlal");
    expect(hucreFarki(h("izinli", "ihlal"), h("yasak", "uyumlu"))).toBe("kapandi");
    expect(hucreFarki(h("yasak", "uyumlu"), h(null, "denenemedi"))).toBe("degisti");
    expect(hucreFarki(undefined, h("izinli", "ihlal"))).toBe("ayni");
  });
});

describe("rapor sırası", () => {
  it("eski rapor yenisinden sonra alınmışsa ters sırada sayılır", () => {
    const sonra = structuredClone(ornek);
    sonra.tarama.baslangic = "2099-01-01T00:00:00Z";
    expect(tersSirada(sonra, ornek)).toBe(true);
    expect(tersSirada(ornek, sonra)).toBe(false);
    expect(tersSirada(ornek, ornek)).toBe(false);
  });
});
