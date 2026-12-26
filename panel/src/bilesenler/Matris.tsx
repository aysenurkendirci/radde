import type { ReactNode } from "react";

import { useDil } from "../dil";

/** Aşama satırları × (rol × sahiplik) sütunları. Harita ve sürüm farkı aynı iskeleti kullanır.
 *  sikisik: sabit sütun genişliği yok; dar alanda (rehber, mobil) kaydırmadan sığar. */
export function Matris({ baslik, roller, durumlar, sahiplikler, ilkKirilma, rolEk, hucre, sikisik }: {
  baslik: string;
  roller: string[];
  durumlar: string[];
  sahiplikler: string[];
  ilkKirilma?: string;
  rolEk?: (rol: string) => ReactNode;
  hucre: (rol: string, durum: string, sahip: string) => { icerik: ReactNode; zemin?: string };
  sikisik?: boolean;
}) {
  const { t, asama, sahip } = useDil();
  const tekSutun = sahiplikler.length === 1;
  const sutunSayisi = roller.length * sahiplikler.length;
  return (
    <div className="overflow-x-auto border border-cizgi rounded-sm bg-yuzey">
      <table className="w-full border-collapse text-left text-[13px]" style={{ minWidth: sikisik ? undefined : 150 + sutunSayisi * 112 }}>
        <caption className="sr-only">{baslik}</caption>
        <thead className="text-[12px] text-soluk">
          <tr className="bg-yuzey-alt">
            <th scope="col" rowSpan={tekSutun ? 1 : 2} className={`px-3 py-2.5 align-bottom font-semibold border-b border-cizgi ${sikisik ? "" : "w-[150px]"}`}>
              {t("harita.asama")}
            </th>
            {roller.map((r) => (
              <th key={r} scope="colgroup" colSpan={sahiplikler.length} className={`px-3 pt-2.5 ${tekSutun ? "pb-2.5 border-b" : "pb-1"} border-l border-cizgi font-semibold text-yazi`}>
                <span className="flex items-center justify-between gap-2">
                  <span className="font-mono text-[13px]">{r}</span>
                  {rolEk?.(r)}
                </span>
                {tekSutun && <span className="block font-normal text-soluk text-[12px]">{sahip(sahiplikler[0])}</span>}
              </th>
            ))}
          </tr>
          {!tekSutun && (
            <tr className="bg-yuzey-alt border-b border-cizgi">
              {roller.map((r) =>
                sahiplikler.map((s, i) => (
                  <th key={`${r}-${s}`} scope="col" className={`px-3 pb-2 pt-0.5 font-normal ${i === 0 ? "border-l border-cizgi" : ""}`}>
                    {sahip(s)}
                  </th>
                )),
              )}
            </tr>
          )}
        </thead>
        <tbody>
          {durumlar.map((d) => {
            const kirik = d === ilkKirilma;
            let sira = 0;
            return (
              <tr key={d} className="border-b border-cizgi last:border-0">
                <th scope="row" style={kirik ? { ["--sira" as string]: sira++ } : undefined} className={`px-3 py-2.5 align-top text-left font-normal ${kirik ? "kirilma-hucre bg-hata-kap/60" : ""}`}>
                  <span className={`block font-mono text-[12.5px] font-semibold ${sikisik ? "whitespace-nowrap" : "break-all"}`}>{asama(d, sahiplikler[0])}</span>
                  {kirik && <span className="inline-block mt-1 text-[11.5px] font-semibold text-hata-kap-yazi">{t("harita.ilkKirilma")}</span>}
                </th>
                {roller.map((r) =>
                  sahiplikler.map((s, i) => {
                    const h = hucre(r, d, s);
                    return (
                      <td
                        key={`${r}-${s}`}
                        style={kirik ? { ["--sira" as string]: sira++ } : undefined}
                        className={`p-0 align-top ${i === 0 ? "border-l border-cizgi" : ""} ${kirik ? "kirilma-hucre" : ""} ${h.zemin ?? (kirik ? "bg-hata-kap/30" : "")}`}
                      >
                        {h.icerik}
                      </td>
                    );
                  }),
                )}
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}
