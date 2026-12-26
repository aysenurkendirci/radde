// Rapor okuma, temel doğrulama ve özet. Tam şema doğrulaması motorda (radde/rapor.py) yapılır;
// panel, yanlış dosyada anlaşılır bir hata verecek kadar denetler.

import type { Bulgu, Hucre, Rapor, Sinif } from "./tipler";

export class RaporHatasi extends Error {}

const SINIFLAR = new Set(["BOLA", "BFLA", "DURUM"]);
const SONUCLAR = new Set(["uyumlu", "ihlal", "kisitli", "belirsiz", "denenemedi"]);

function nesne(d: unknown): d is Record<string, unknown> {
  return typeof d === "object" && d !== null && !Array.isArray(d);
}

export function raporuDogrula(veri: unknown): Rapor {
  if (!nesne(veri)) throw new RaporHatasi("Dosya bir JSON nesnesi değil.");
  if (veri.sema_surumu !== 1)
    throw new RaporHatasi(`sema_surumu: 1 bekleniyordu, ${JSON.stringify(veri.sema_surumu)} geldi.`);
  if (!nesne(veri.tarama)) throw new RaporHatasi("tarama: zorunlu alan eksik.");
  for (const alan of ["hedef", "baslangic", "motor_surumu", "karsilastirma_yontemi"]) {
    if (typeof veri.tarama[alan] !== "string") throw new RaporHatasi(`tarama.${alan}: zorunlu alan eksik.`);
  }
  if (!Array.isArray(veri.harita)) throw new RaporHatasi("harita: liste olmalı.");
  if (!Array.isArray(veri.bulgular)) throw new RaporHatasi("bulgular: liste olmalı.");
  veri.harita.forEach((h, i) => {
    if (!nesne(h) || !SONUCLAR.has(h.sonuc as string))
      throw new RaporHatasi(`harita[${i}].sonuc: uyumlu | ihlal | kisitli | belirsiz | denenemedi olmalı.`);
  });
  veri.bulgular.forEach((b, i) => {
    if (!nesne(b) || typeof b.parmak_izi !== "string")
      throw new RaporHatasi(`bulgular[${i}].parmak_izi: zorunlu alan eksik.`);
    if (!SINIFLAR.has(b.sinif as string))
      throw new RaporHatasi(`bulgular[${i}].sinif: zorunlu alan eksik (beklenen: BOLA | BFLA | DURUM).`);
  });
  return veri as unknown as Rapor;
}

export function raporuAyristir(metin: string): Rapor {
  let veri: unknown;
  try {
    veri = JSON.parse(metin);
  } catch (e) {
    throw new RaporHatasi(`JSON okunamadı: ${(e as Error).message}`);
  }
  return raporuDogrula(veri);
}

export const acikBulgular = (r: Rapor): Bulgu[] => r.bulgular.filter((b) => !b.yok_sayildi);

export function say<T extends string>(liste: T[]): Record<T, number> {
  return liste.reduce((s, x) => ({ ...s, [x]: (s[x] ?? 0) + 1 }), {} as Record<T, number>);
}

export function ozet(r: Rapor) {
  const acik = acikBulgular(r);
  const kurallar = [...new Set(r.harita.map((h) => h.kural))];
  return {
    bulgu: acik.length,
    yokSayilan: r.bulgular.length - acik.length,
    sinif: say(acik.map((b) => b.sinif)) as Partial<Record<Sinif, number>>,
    risk: say(acik.map((b) => b.risk)),
    kuralSayisi: kurallar.length,
    ihlalliKural: new Set(acik.map((b) => b.kural)).size,
    roller: [...new Set(Object.values(r.tarama.kullanicilar))],
    kuralBasina: say(acik.map((b) => b.kural)),
  };
}

/** Kural listesi: ihlal içerenler önce (ihlal sayısına göre), sonra diğerleri; rapordaki sırayla. */
export function kuralListesi(r: Rapor): { kural: string; ihlal: number; yokSayilan: number }[] {
  const sira = [...new Set(r.harita.map((h) => h.kural))];
  const acik = say(acikBulgular(r).map((b) => b.kural));
  const yok = say(r.bulgular.filter((b) => b.yok_sayildi).map((b) => b.kural));
  return sira
    .map((kural) => ({ kural, ihlal: acik[kural] ?? 0, yokSayilan: yok[kural] ?? 0 }))
    .sort((a, b) => b.ihlal - a.ihlal);
}

export function roller(r: Rapor): string[] {
  return [...new Set(r.harita.map((h) => h.rol))];
}

/** Durumsuz kaynağın tek, örtük durumu (docs/sozlesmeler.md, "Durumsuz kaynak"). */
export const DURUMSUZ = "-";

/** Aşamanın ekranda gösterilen adı: durumsuz kaynakta "-" yerine açıklama. */
export const asamaAdi = (durum: string) => (durum === DURUMSUZ ? "durumsuz kaynak" : durum);

/** Bir kural ve rol için harita: aşamalar (rapordaki sırayla) × sahiplik. */
export function haritaTablosu(r: Rapor, kural: string, rol: string) {
  const hucreler = r.harita.filter((h) => h.kural === kural && h.rol === rol);
  const durumlar = [...new Set(hucreler.map((h) => h.durum))];
  const durumsuz = durumlar.length === 1 && durumlar[0] === DURUMSUZ;
  const bul = (durum: string, sahip: string): Hucre | undefined =>
    hucreler.find((h) => h.durum === durum && h.sahip === sahip);
  // Durumsuz kaynakta tek aşama var; "ilk kırılma" anlamsız.
  const ilkKirilma = durumsuz
    ? undefined
    : durumlar.find((d) => ["kendisi", "baskasi"].some((s) => bul(d, s)?.sonuc === "ihlal"));
  return { durumlar, bul, ilkKirilma, durumsuz };
}

export const parmakIzi = (h: Pick<Hucre, "kural" | "rol" | "sahip" | "durum">) =>
  `${h.kural}/${h.rol}/${h.sahip}/${h.durum}`;

export const RISK_ADI: Record<string, string> = { yuksek: "Yüksek", orta: "Orta", dusuk: "Düşük" };
export const KARAR_ADI: Record<string, string> = { izinli: "İzinli", yasak: "Yasak" };
