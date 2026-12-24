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
