import { useMemo, useState } from "react";

import { HucreIcerik, Kart, RaporYok, Rozet, Secici, Yerlesim } from "../bilesenler/ortak";
import { useDurum } from "../durum";
import { asamaAdi, haritaTablosu, kuralListesi, ozet, parmakIzi, roller } from "../veri";

export function Harita() {
  const { rapor } = useDurum();
  const kurallar = useMemo(() => (rapor ? kuralListesi(rapor.rapor) : []), [rapor]);
  const rolListesi = useMemo(() => (rapor ? roller(rapor.rapor) : []), [rapor]);
  const [kural, setKural] = useState("");
  const [rol, setRol] = useState("");

  if (!rapor) {
    return (
      <Yerlesim baslik="Radde Haritası">
        <RaporYok />
      </Yerlesim>
    );
  }
  const r = rapor.rapor;
  const k = kural || kurallar[0]?.kural || "";
  const rl = rol || rolListesi[0] || "";
  const t = haritaTablosu(r, k, rl);
  const o = ozet(r);
  const sinifi = (pi: string) => r.bulgular.find((b) => b.parmak_izi === pi)?.sinif;
  const ihlalli = kurallar.filter((x) => x.ihlal > 0);
  const diger = kurallar.filter((x) => x.ihlal === 0);

  return (
    <Yerlesim
      baslik="Radde Haritası"
      aciklama="Kural ve rol bazında aşama × sahiplik yetki matrisi. Yetkinin bozulduğu ilk aşama vurgulanır."
      sag={<Rozet tur={o.bulgu ? "hata" : "iyi"}>{o.bulgu} açık bulgu</Rozet>}
    >
      <Kart className="flex flex-wrap items-end justify-between gap-4">
        <div className="flex flex-wrap items-end gap-4">
          <Secici etiket="Kural" deger={k} degisti={setKural}>
            {ihlalli.length > 0 && (
              <optgroup label={`İhlal içeren (${ihlalli.length})`}>
                {ihlalli.map((x) => (
                  <option key={x.kural} value={x.kural}>{x.kural} · {x.ihlal} ihlal</option>
                ))}
              </optgroup>
            )}
            {diger.length > 0 && (
              <optgroup label={`İhlal yok (${diger.length})`}>
                {diger.map((x) => (
                  <option key={x.kural} value={x.kural}>{x.kural}{x.yokSayilan ? ` · ${x.yokSayilan} yok sayıldı` : ""}</option>
                ))}
              </optgroup>
            )}
          </Secici>
          <Secici etiket="Rol" deger={rl} degisti={setRol}>
            {rolListesi.map((x) => (
              <option key={x}>{x}</option>
            ))}
          </Secici>
        </div>
        {t.ilkKirilma && (
          <div className="px-3 py-2 rounded bg-hata-kap border border-hata text-hata-kap-yazi text-xs font-semibold">
            ⚠ İlk kırılma aşaması: <strong className="font-mono">{t.ilkKirilma}</strong>
          </div>
        )}
      </Kart>

      <section aria-labelledby="matris" className="flex flex-col gap-3">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h2 id="matris" className="font-baslik text-lg font-semibold">Aşama × sahiplik matrisi</h2>
          <span className="text-[13px] text-soluk">🔴 hücreye tıklayınca bulgu ayrıntısı açılır.</span>
        </div>
        <div className="overflow-x-auto border border-cizgi rounded bg-yuzey">
          <table className="w-full min-w-[640px] border-collapse text-left">
            <thead className="bg-yuzey-alt border-b border-cizgi text-xs font-semibold text-soluk uppercase">
              <tr>
                <th className="px-4 py-3 w-[200px]">Aşama</th>
                <th className="px-4 py-3 border-l border-cizgi">Kendi kaydı <span className="font-mono normal-case">(kendisi)</span></th>
                <th className="px-4 py-3 border-l border-cizgi">Başkasının kaydı <span className="font-mono normal-case">(baskasi)</span></th>
              </tr>
            </thead>
            <tbody className="divide-y divide-cizgi">
              {t.durumlar.map((d) => (
                <tr key={d} className={d === t.ilkKirilma ? "bg-hata-kap" : ""}>
                  <th scope="row" className="px-4 py-3 align-top text-left font-normal">
                    <span className="block font-mono text-[13px] font-semibold">{asamaAdi(d)}</span>
                    {d === t.ilkKirilma && <span className="inline-flex mt-1"><Rozet tur="hata">İlk kırılma</Rozet></span>}
                  </th>
                  {(["kendisi", "baskasi"] as const).map((s) => {
                    const h = t.bul(d, s);
                    if (!h) return <td key={s} className="px-4 py-3 border-l border-cizgi text-soluk">-</td>;
                    const pi = parmakIzi(h);
                    return (
                      <td key={s} className="px-4 py-3 border-l border-cizgi align-top">
                        {h.sonuc === "ihlal" ? (
                          <a
                            href={`#/bulgu?pi=${encodeURIComponent(pi)}`}
                            aria-label={`${asamaAdi(d)}, ${s === "kendisi" ? "kendi kaydı" : "başkasının kaydı"}: ${sinifi(pi)} bulgusu, ayrıntıyı aç`}
                            className="block rounded hover:underline focus-visible:outline focus-visible:outline-2 focus-visible:outline-vurgu"
                          >
                            <HucreIcerik h={h} sinif={sinifi(pi)} />
                          </a>
                        ) : (
                          <HucreIcerik h={h} />
                        )}
                      </td>
                    );
                  })}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      <section aria-label="Özet ve dağılım" className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <Kart>
          <header className="flex flex-wrap justify-between gap-2 border-b border-cizgi pb-2 mb-3">
            <h2 className="font-baslik font-semibold">Kural başına ihlal sayısı</h2>
            <span className="text-xs font-semibold text-soluk tabular-nums">Toplam {o.bulgu} ihlal</span>
          </header>
          <ul className="flex flex-col gap-2">
            {ihlalli.map((x) => (
              <li key={x.kural} className="flex justify-between py-1 border-b border-yuzey-alt last:border-0">
                <span className="font-mono text-xs">{x.kural}</span>
                <span className="font-semibold text-hata tabular-nums">{x.ihlal}</span>
              </li>
            ))}
            {!ihlalli.length && <li className="text-soluk">İhlal yok ✅</li>}
          </ul>
        </Kart>
        <Kart>
          <header className="flex justify-between border-b border-cizgi pb-2 mb-3">
            <h2 className="font-baslik font-semibold">Sınıf dağılımı</h2>
            <span className="text-xs font-semibold text-soluk">Tüm kurallar</span>
          </header>
          <div className="grid grid-cols-3 gap-3">
            {(
              [
                ["BOLA", "sahiplik", "text-hata"],
                ["BFLA", "rol", "text-uyari"],
                ["DURUM", "aşama", "text-vurgu"],
              ] as const
            ).map(([s, ad, renk]) => {
              const n = o.sinif[s] ?? 0;
              return (
                <div key={s} className="p-3 rounded bg-yuzey-alt border border-cizgi">
                  <span className={`text-xs font-semibold ${renk}`}>{s}</span>
                  <p className="font-baslik text-2xl font-bold tabular-nums">{n}</p>
                  <span className="text-[13px] text-soluk">%{o.bulgu ? ((n / o.bulgu) * 100).toLocaleString("tr-TR", { maximumFractionDigits: 1 }) : 0} · {ad}</span>
                </div>
              );
            })}
          </div>
        </Kart>
      </section>
    </Yerlesim>
  );
}
