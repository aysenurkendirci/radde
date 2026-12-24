import { describe, expect, it } from "vitest";

import ornekJson from "../../ornekler/rapor-ornek.json";
import { hashCoz, hashUret } from "./durum";
import { ozet, raporuAyristir, raporuDogrula, RaporHatasi } from "./veri";

const ornek = raporuDogrula(ornekJson);

describe("rapor okuma", () => {
  it("örnek raporu doğrular ve özetler", () => {
    const o = ozet(ornek);
    expect(o.bulgu).toBe(7);
    expect(o.yokSayilan).toBe(1);
    expect(o.sinif).toEqual({ BOLA: 4, BFLA: 2, DURUM: 1 });
    expect(o.kuralSayisi).toBe(6);
  });

  it.each([
    ["{", "JSON okunamadı"],
    ['{"sema_surumu": 2}', "sema_surumu"],
    ['{"sema_surumu": 1, "tarama": {}}', "tarama.hedef"],
  ])("hatalı dosyada anlaşılır hata: %s", (metin, mesaj) => {
    expect(() => raporuAyristir(metin)).toThrow(RaporHatasi);
    expect(() => raporuAyristir(metin)).toThrow(mesaj);
  });

  it("sınıfı eksik bulguyu alan adıyla bildirir", () => {
    const r = structuredClone(ornekJson) as unknown as { bulgular: Record<string, unknown>[] };
    delete r.bulgular[2].sinif;
    expect(() => raporuDogrula(r)).toThrow("bulgular[2].sinif");
  });
});

describe("yönlendirme", () => {
  it("hash gidiş-dönüş", () => {
    expect(hashCoz(hashUret({ ad: "harita" }))).toEqual({ ad: "harita" });
    const pi = "siparis.iptal/musteri/baskasi/kargolandi";
    expect(hashCoz(hashUret({ ad: "bulgu", parmakIzi: pi }))).toEqual({ ad: "bulgu", parmakIzi: pi, eski: false });
    expect(hashCoz(hashUret({ ad: "bulgu", parmakIzi: pi, eski: true }))).toEqual({ ad: "bulgu", parmakIzi: pi, eski: true });
    expect(hashCoz("#/bilinmeyen")).toEqual({ ad: "yukle" });
  });
});
