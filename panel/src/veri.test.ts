import { describe, expect, it } from "vitest";

import ornekJson from "../../ornekler/rapor-ornek.json";
import { hashCoz, hashUret } from "./durum";
import { _sozlukler } from "./dil";
import { dosyaDenetle, ozet, raporuAyristir, raporuDogrula, RaporHatasi } from "./veri";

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

describe("doğrulama ayrıntıları", () => {
  it("hata İngilizce metni de taşır", () => {
    try {
      raporuAyristir('{"sema_surumu": 2}');
    } catch (e) {
      expect((e as RaporHatasi).en).toBe("sema_surumu: expected 1, got 2.");
    }
  });

  it("kanıtı eksik bulguyu yakalar", () => {
    const r = structuredClone(ornekJson) as unknown as { bulgular: Record<string, unknown>[] };
    delete r.bulgular[0].kanit;
    expect(() => raporuDogrula(r)).toThrow("bulgular[0].kanit");
  });

  it("dosya denetimi: uzantı, boş, boyut", () => {
    expect(dosyaDenetle("rapor.json", 10)).toBeNull();
    expect(dosyaDenetle("rapor.yaml", 10)?.anahtar).toBe("yukle.hataUzanti");
    expect(dosyaDenetle("rapor.json", 0)?.anahtar).toBe("yukle.hataBos");
    expect(dosyaDenetle("RAPOR.JSON", 51 * 1024 * 1024)?.anahtar).toBe("yukle.hataBoyut");
  });

  it("iki dilin sözlüğü aynı anahtarlara sahip, değerler boş değil", () => {
    const { tr, en } = _sozlukler;
    expect(Object.keys(en).sort()).toEqual(Object.keys(tr).sort());
    for (const v of [...Object.values(tr), ...Object.values(en)]) expect(v.trim()).not.toBe("");
  });

  it("harita yolu kural parametresini taşır", () => {
    expect(hashCoz(hashUret({ ad: "harita", kural: "siparis.iptal" }))).toEqual({ ad: "harita", kural: "siparis.iptal" });
  });
});
