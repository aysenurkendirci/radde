import { describe, expect, it } from "vitest";

import { REHBER_ROL, rehberOrnekleri } from "./ornek";
import { parmakIzi } from "./veri";

// Rehber uydurma veri göstermez; örnek rapor değişirse gösterimlerin bozulmadığını bu testler yakalar.
describe("rehber gösterimleri örnek rapordan gelir", () => {
  const { numara, matris, siniflar } = rehberOrnekleri();

  it("her bulgu sınıfı için delil numaralı bir örnek var", () => {
    expect(siniflar.map((s) => s.sinif)).toEqual(["BOLA", "BFLA", "DURUM"]);
    expect(siniflar.every((s) => s.n > 0)).toBe(true);
  });

  it("harita örneğinde ilk kırılma ve numaralı ihlal hücreleri var", () => {
    expect(matris.roller).toContain(REHBER_ROL);
    expect(matris.rolIlkKirilma(REHBER_ROL)).toBeTruthy();
    const ihlaller = matris.durumlar
      .flatMap((d) => matris.sahiplikler.map((s) => matris.bul(REHBER_ROL, d, s)))
      .filter((h) => h?.sonuc === "ihlal");
    expect(ihlaller.length).toBeGreaterThan(0);
    expect(ihlaller.every((h) => h && numara.has(parmakIzi(h)))).toBe(true);
  });
});
