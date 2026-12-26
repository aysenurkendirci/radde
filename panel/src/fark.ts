// Sürüm farkı (T35): radde/fark.py ile aynı mantık. Eşleştirme parmak iziyle (K-04).

import type { Bulgu, Hucre, Karar, Rapor, Sonuc } from "./tipler";
import { acikBulgular, parmakIzi } from "./veri";

export type HucreDegisimi = "yeni_ihlal" | "kapandi" | "degisti" | "ayni";

export interface HucreFarki {
  eski?: Hucre;
  yeni: Hucre;
  tur: HucreDegisimi;
}

export function hucreFarki(eski: Hucre | undefined, yeni: Hucre): HucreDegisimi {
  if (!eski) return "ayni";
  const ayni = (a: Karar | null, b: Karar | null, x: Sonuc, y: Sonuc) => a === b && x === y;
  if (ayni(eski.gercek, yeni.gercek, eski.sonuc, yeni.sonuc)) return "ayni";
  if (yeni.sonuc === "ihlal" && eski.sonuc !== "ihlal") return "yeni_ihlal";
  if (eski.sonuc === "ihlal" && yeni.sonuc !== "ihlal") return "kapandi";
  return "degisti";
}

/** "Eski" rapor yenisinden sonra alınmışsa fark ters okunur: kapanan bulgular yeni çıkmış görünür. */
export const tersSirada = (eski: Rapor, yeni: Rapor): boolean =>
  Date.parse(eski.tarama.baslangic) > Date.parse(yeni.tarama.baslangic);

export function fark(eski: Rapor, yeni: Rapor) {
  const eskiB = new Map(acikBulgular(eski).map((b) => [b.parmak_izi, b]));
  const yeniB = new Map(acikBulgular(yeni).map((b) => [b.parmak_izi, b]));
  const eskiH = new Map(eski.harita.map((h) => [parmakIzi(h), h]));
  const hucreler: HucreFarki[] = yeni.harita.map((h) => {
    const o = eskiH.get(parmakIzi(h));
    return { eski: o, yeni: h, tur: hucreFarki(o, h) };
  });
  const yeniCikan: Bulgu[] = [...yeniB.values()].filter((b) => !eskiB.has(b.parmak_izi));
  const kapanan: Bulgu[] = [...eskiB.values()].filter((b) => !yeniB.has(b.parmak_izi));
  const suren: Bulgu[] = [...yeniB.values()].filter((b) => eskiB.has(b.parmak_izi));
  return { yeniCikan, kapanan, suren, hucreler };
}
