// .radde-yoksay.yaml satırı (T27, K-04): parmak_izi, gerekce (zorunlu), ekleyen, tarih, bitis?

export interface YoksayGirdisi {
  parmakIzi: string;
  gerekce: string;
  ekleyen: string;
  tarih: string; // YYYY-AA-GG
  bitis?: string;
}

export function bugun(d = new Date()): string {
  const iki = (n: number) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${iki(d.getMonth() + 1)}-${iki(d.getDate())}`;
}

export function yoksayHazirMi(g: Pick<YoksayGirdisi, "gerekce" | "ekleyen">): boolean {
  return g.gerekce.trim().length > 0 && g.ekleyen.trim().length > 0;
}

/** JSON dizesi YAML'da da geçerli çift tırnaklı dizedir: tırnak, ters bölü ve satır sonu güvenle kaçar. */
export function yoksaySatiri(g: YoksayGirdisi): string {
  const satirlar = [
    `- parmak_izi: ${g.parmakIzi}`,
    `  gerekce: ${JSON.stringify(g.gerekce.trim())}`,
    `  ekleyen: ${JSON.stringify(g.ekleyen.trim())}`,
    `  tarih: ${g.tarih}`,
  ];
  if (g.bitis) satirlar.push(`  bitis: ${g.bitis}`);
  return satirlar.join("\n") + "\n";
}

export const EN_KISA_GEREKCE = 10;
export const EN_UZUN_GEREKCE = 500;
export const EN_UZUN_EKLEYEN = 64;
const EKLEYEN = /^[\p{L}\p{N} ._@-]+$/u;

export type YoksayHatasi =
  | { alan: "gerekce"; anahtar: "ya.hataGerekceBos" | "ya.hataGerekceKisa" | "ya.hataGerekceUzun"; degisken?: Record<string, number> }
  | { alan: "ekleyen"; anahtar: "ya.hataEkleyenBos" | "ya.hataEkleyen" | "ya.hataEkleyenUzun"; degisken?: Record<string, number> }
  | { alan: "bitis"; anahtar: "ya.hataBitisGecmis" };

/** Form doğrulaması: gerekçe 10-500 karakter, ekleyen en çok 64 güvenli karakter, bitiş bugünden sonra. */
export function yoksayHatalari(g: { gerekce: string; ekleyen: string; bitis?: string }, simdi = bugun()): YoksayHatasi[] {
  const h: YoksayHatasi[] = [];
  const gerekce = g.gerekce.trim();
  if (!gerekce) h.push({ alan: "gerekce", anahtar: "ya.hataGerekceBos" });
  else if ([...gerekce].length < EN_KISA_GEREKCE)
    h.push({ alan: "gerekce", anahtar: "ya.hataGerekceKisa", degisken: { n: EN_KISA_GEREKCE, m: [...gerekce].length } });
  else if ([...gerekce].length > EN_UZUN_GEREKCE)
    h.push({ alan: "gerekce", anahtar: "ya.hataGerekceUzun", degisken: { n: EN_UZUN_GEREKCE, m: [...gerekce].length } });
  const ekleyen = g.ekleyen.trim();
  if (!ekleyen) h.push({ alan: "ekleyen", anahtar: "ya.hataEkleyenBos" });
  else if ([...ekleyen].length > EN_UZUN_EKLEYEN) h.push({ alan: "ekleyen", anahtar: "ya.hataEkleyenUzun", degisken: { n: EN_UZUN_EKLEYEN } });
  else if (!EKLEYEN.test(ekleyen)) h.push({ alan: "ekleyen", anahtar: "ya.hataEkleyen" });
  if (g.bitis && g.bitis <= simdi) h.push({ alan: "bitis", anahtar: "ya.hataBitisGecmis" });
  return h;
}
