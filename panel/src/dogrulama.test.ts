import { describe, expect, it } from "vitest";

import ornekJson from "../../ornekler/rapor-ornek.json";
import type { Rapor } from "./tipler";
import { bulguUyarilari, parmakIziGecerliMi, raporAdresiDenetle, raporuDogrula, raporUyarilari, RaporHatasi } from "./veri";
import { yoksayHatalari } from "./yoksay";

type Ham = Record<string, any>; // eslint-disable-line @typescript-eslint/no-explicit-any
const kopya = (): Ham => structuredClone(ornekJson) as Ham;
const hatasi = (r: unknown) => {
  try {
    raporuDogrula(r);
  } catch (e) {
    return e as RaporHatasi;
  }
  return null;
};

describe("şema denetimi (rapor.schema.json ile aynı)", () => {
  it("örnek rapor geçer ve uyarı üretmez", () => {
    const r = raporuDogrula(ornekJson);
    expect(raporUyarilari(r)).toEqual([]);
  });

  it.each([
    ["risk", (r: Ham) => (r.bulgular[0].risk = "kritik"), "bulgular[0].risk"],
    ["karşılaştırma yöntemi", (r: Ham) => (r.tarama.karsilastirma_yontemi = "tahmin"), "tarama.karsilastirma_yontemi"],
    ["kural adı biçimi", (r: Ham) => (r.harita[0].kural = "Siparis-Iptal"), "harita[0].kural"],
    ["sahiplik", (r: Ham) => (r.harita[0].sahip = "herkes"), "harita[0].sahip"],
    ["beklenen karar", (r: Ham) => (r.harita[0].beklenen = "belki"), "harita[0].beklenen"],
    ["HTTP metodu", (r: Ham) => (r.bulgular[0].kanit.istek.metot = "TRACE"), "bulgular[0].kanit.istek.metot"],
    ["yanıt kodu", (r: Ham) => (r.bulgular[0].kanit.yanit.kod = 42), "bulgular[0].kanit.yanit.kod"],
    ["boş en kısa yol", (r: Ham) => (r.bulgular[0].en_kisa_yol = []), "bulgular[0].en_kisa_yol"],
    ["uç biçimi", (r: Ham) => (r.bulgular[0].en_kisa_yol[0].uc = "/siparisler"), "bulgular[0].en_kisa_yol[0].uc"],
    ["tarih-saat", (r: Ham) => (r.tarama.baslangic = "dün"), "tarama.baslangic"],
    ["negatif süre", (r: Ham) => (r.tarama.sure_sn = -1), "tarama.sure_sn"],
  ])("geçersiz %s alanın yoluyla bildirilir", (_ad, boz, yol) => {
    const r = kopya();
    boz(r);
    const h = hatasi(r);
    expect(h).toBeInstanceOf(RaporHatasi);
    expect(h!.message.startsWith(`${yol}:`)).toBe(true);
    expect(h!.en.startsWith(`${yol}:`)).toBe(true);
  });

  it("aynı hücre ve aynı bulgu iki kez olamaz", () => {
    const r = kopya();
    r.harita.push(structuredClone(r.harita[0]));
    expect(hatasi(r)?.message).toMatch(/aynı hücre iki kez/);
    const r2 = kopya();
    r2.bulgular.push(structuredClone(r2.bulgular[0]));
    expect(hatasi(r2)?.message).toMatch(/aynı bulgu iki kez/);
  });

  it("parmak izi alanlarla uyuşmalı", () => {
    const r = kopya();
    r.bulgular[0].rol = "satici";
    expect(hatasi(r)?.message).toMatch(/^bulgular\[0\]\.parmak_izi: .*uyuşmuyor/);
  });

  it("kaynaksız işlemde aşama da '-' olmalı", () => {
    const r = kopya();
    Object.assign(r.harita[0], { sahip: "-", durum: "odendi" });
    expect(hatasi(r)?.message).toMatch(/^harita\[0\]\.durum: kaynaksız/);
  });

  it("durumsuz ve kaynaksız hücreler geçerli (#59)", () => {
    const r = kopya();
    r.harita.push({ kural: "urun.ekle", rol: "musteri", sahip: "-", durum: "-", beklenen: "yasak", gercek: "yasak", sonuc: "uyumlu" });
    r.harita.push({ kural: "urun.guncelle", rol: "satici", sahip: "baskasi", durum: "-", beklenen: "yasak", gercek: "yasak", sonuc: "uyumlu" });
    expect(hatasi(r)).toBeNull();
  });
});

describe("uyarılar (raporu açmayı engellemez)", () => {
  const uyarilar = (boz: (r: Ham) => void) => {
    const r = kopya();
    boz(r);
    return raporUyarilari(raporuDogrula(r) as Rapor);
  };

  it("gerçek token, JWT ve çerez başlığı yakalanır", () => {
    const u = uyarilar((r) => {
      r.bulgular[0].kanit.istek.basliklar.Authorization = "Bearer abc123gercektoken";
      r.bulgular[1].yeniden_uretme += "\n# eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiIxIn0.c2lnbmF0dXJl";
      r.bulgular[2].kanit.istek.basliklar.Cookie = "oturum=gizli";
    });
    expect(u.map((x) => x.yer)).toEqual([
      "bulgular[0].kanit.istek.basliklar.Authorization",
      "bulgular[1].yeniden_uretme",
      "bulgular[2].kanit.istek.basliklar.Cookie",
    ]);
    expect(u[0].tr).toMatch(/paylaşmayın/);
    expect(u.every((x) => x.tur === "gizli")).toBe(true);
  });

  it("değişkenli token ve maske gizli sayılmaz", () => {
    expect(uyarilar((r) => (r.bulgular[0].kanit.istek.basliklar.Cookie = "***"))).toEqual([]);
  });

  it("tutarsızlıklar: bilinmeyen kullanıcı, rol uyuşmazlığı, yanlış işaretli adım, haritada olmayan bulgu", () => {
    const u = uyarilar((r) => {
      r.bulgular[0].en_kisa_yol[0].kullanici = "hayalet";
      r.bulgular[1].kanit.istek.kullanici = "satici1";
      r.bulgular[2].en_kisa_yol[0].ihlal = true;
      const h = r.harita.find((x: Ham) => `${x.kural}/${x.rol}/${x.sahip}/${x.durum}` === r.bulgular[3].parmak_izi);
      h.sonuc = "uyumlu";
    });
    const metinler = u.map((x) => `${x.yer} ${x.tr}`);
    expect(metinler.some((m) => m.startsWith("bulgular[0]") && m.includes("hayalet"))).toBe(true);
    expect(metinler.some((m) => m.startsWith("bulgular[1]") && m.includes("rolünde"))).toBe(true);
    expect(metinler.some((m) => m.startsWith("bulgular[2].en_kisa_yol"))).toBe(true);
    expect(metinler.some((m) => m.startsWith("bulgular[3]") && m.includes("ihlal hücresi yok"))).toBe(true);
    expect(u.every((x) => x.tur === "tutarsiz")).toBe(true);
  });

  it("bulguya ait uyarılar: bulgular[1] süzgeci bulgular[10]'u almaz", () => {
    const u = ["bulgular[1]", "bulgular[1].kanit.istek.basliklar.Cookie", "bulgular[1].en_kisa_yol", "bulgular[10]", "bulgular[10].en_kisa_yol", "bulgular[2]"].map(
      (yer) => ({ tur: "tutarsiz" as const, yer, tr: "", en: "" }),
    );
    expect(bulguUyarilari(u, 1).map((x) => x.yer)).toEqual(["bulgular[1]", "bulgular[1].kanit.istek.basliklar.Cookie", "bulgular[1].en_kisa_yol"]);
    expect(bulguUyarilari(u, 10).map((x) => x.yer)).toEqual(["bulgular[10]", "bulgular[10].en_kisa_yol"]);
    expect(bulguUyarilari(u, 3)).toEqual([]);
  });
});

describe("adres ve parmak izi", () => {
  const taban = "https://ornek.test/panel/index.html";
  it.each([
    ["raporlar/rapor.json", null],
    ["/raporlar/RAPOR.JSON", null],
    ["https://ornek.test/x/rapor.json", null],
    ["https://baska.test/rapor.json", "yukle.hataAdresDis"],
    ["//baska.test/rapor.json", "yukle.hataAdresDis"],
    ["javascript:alert(1)", "yukle.hataAdresDis"],
    ["raporlar/rapor.yaml", "yukle.hataAdresUzanti"],
  ])("%s → %s", (adres, beklenen) => {
    expect(raporAdresiDenetle(adres, taban)).toBe(beklenen);
  });

  it("parmak izi biçimi", () => {
    expect(parmakIziGecerliMi("siparis.iptal/musteri/baskasi/kargolandi")).toBe(true);
    expect(parmakIziGecerliMi("urun.ekle/musteri/-/-")).toBe(true);
    expect(parmakIziGecerliMi("urun.guncelle/satici/baskasi/-")).toBe(true);
    expect(parmakIziGecerliMi("siparis.iptal/musteri")).toBe(false);
    expect(parmakIziGecerliMi("<script>/a/b/c")).toBe(false);
  });
});

describe("yok sayma formu sınırları", () => {
  it("gerekçe ve ekleyen için üst sınır", () => {
    const h = yoksayHatalari({ gerekce: "a".repeat(501), ekleyen: "b".repeat(65) }, "2026-12-24");
    expect(h.map((x) => x.anahtar)).toEqual(["ya.hataGerekceUzun", "ya.hataEkleyenUzun"]);
    expect(yoksayHatalari({ gerekce: "a".repeat(500), ekleyen: "b".repeat(64) }, "2026-12-24")).toEqual([]);
  });
});
