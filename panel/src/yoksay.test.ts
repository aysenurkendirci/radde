import { describe, expect, it } from "vitest";

import { bugun, yoksayHatalari, yoksayHazirMi, yoksaySatiri } from "./yoksay";

describe("yok sayma satırı (T27 biçimi)", () => {
  it("gerekçe ve ekleyen zorunlu", () => {
    expect(yoksayHazirMi({ gerekce: " ", ekleyen: "a" })).toBe(false);
    expect(yoksayHazirMi({ gerekce: "x", ekleyen: "" })).toBe(false);
    expect(yoksayHazirMi({ gerekce: "x", ekleyen: "a" })).toBe(true);
  });

  it("YAML bozulmaz: tırnak, ters bölü, satır sonu", () => {
    const gerekce = 'a "b" \\ c\nd';
    const satir = yoksaySatiri({
      parmakIzi: "siparis.iptal/musteri/baskasi/kargolandi",
      gerekce,
      ekleyen: "ayse",
      tarih: "2026-12-24",
      bitis: "2027-03-01",
    });
    expect(satir).toBe(
      "- parmak_izi: siparis.iptal/musteri/baskasi/kargolandi\n" +
        `  gerekce: ${JSON.stringify(gerekce)}\n` +
        '  ekleyen: "ayse"\n  tarih: 2026-12-24\n  bitis: 2027-03-01\n',
    );
    // JSON dizesi tek satırdır; satır sonu kaçışlıdır, YAML yapısı bozulmaz.
    expect(satir.split("\n")).toHaveLength(6);
  });

  it("bitiş yoksa satırda da yok; tarih YYYY-AA-GG", () => {
    const satir = yoksaySatiri({ parmakIzi: "a.b/c/kendisi/d", gerekce: "x", ekleyen: "y", tarih: bugun(new Date(2026, 0, 5)) });
    expect(satir).toContain("tarih: 2026-01-05");
    expect(satir).not.toContain("bitis");
  });
});

describe("yok sayma formu doğrulaması", () => {
  it("geçerli girdide hata yok", () => {
    expect(yoksayHatalari({ gerekce: "Yönetici kaydı, beklenen davranış", ekleyen: "ayse.k" }, "2026-12-24")).toEqual([]);
  });

  it("boş, kısa ve güvensiz alanları bildirir", () => {
    const h = yoksayHatalari({ gerekce: "kısa", ekleyen: "a: b", bitis: "2026-12-24" }, "2026-12-24");
    expect(h.map((x) => x.anahtar)).toEqual(["ya.hataGerekceKisa", "ya.hataEkleyen", "ya.hataBitisGecmis"]);
    expect(yoksayHatalari({ gerekce: " ", ekleyen: "" }).map((x) => x.anahtar)).toEqual(["ya.hataGerekceBos", "ya.hataEkleyenBos"]);
  });

  it("Türkçe harfler ekleyende geçerli", () => {
    expect(yoksayHatalari({ gerekce: "Bu bir test gerekçesi", ekleyen: "Ayşe Nur Ğ" })).toEqual([]);
  });
});
