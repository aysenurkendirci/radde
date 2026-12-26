// Örnek rapor: "Örnek raporu aç" düğmesi ve rehberdeki gösterimler aynı dosyayı kullanır.

import ornekJson from "../../ornekler/rapor-ornek.json";
import type { Rapor, Sinif } from "./tipler";
import { acikBulgular, delilNumaralari, kuralMatrisi } from "./veri";

export const ORNEK_AD = "ornekler/rapor-ornek.json";
export const ORNEK_METIN = JSON.stringify(ornekJson);
// Şemaya uygunluğunu dogrulama.test.ts denetler; rehber yalnızca gösterim için okur.
export const ORNEK = ornekJson as unknown as Rapor;

/** Rehberin harita örneği: tek kural, tek rol. */
export const REHBER_KURAL = "siparis.iptal";
export const REHBER_ROL = "musteri";

/** Rehberdeki gösterimler: delil numaraları, harita örneği ve her sınıfın rapordaki ilk açık bulgusu. */
export function rehberOrnekleri(r: Rapor = ORNEK) {
  const numara = delilNumaralari(r);
  const matris = kuralMatrisi(r, REHBER_KURAL);
  const siniflar = (["BOLA", "BFLA", "DURUM"] as Sinif[]).flatMap((sinif) => {
    const bulgu = acikBulgular(r).find((b) => b.sinif === sinif);
    return bulgu ? [{ sinif, bulgu, n: numara.get(bulgu.parmak_izi) ?? 0 }] : [];
  });
  return { numara, matris, siniflar };
}
