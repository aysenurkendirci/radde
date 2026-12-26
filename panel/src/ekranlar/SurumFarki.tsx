import { useMemo, useState } from "react";

import { Kart, RaporYok, Rozet, Secici, Yerlesim, tarih } from "../bilesenler/ortak";
import { useDurum } from "../durum";
import { fark, type HucreFarki } from "../fark";
import type { Bulgu, YukluRapor } from "../tipler";
import { asamaAdi, KARAR_ADI, parmakIzi, RISK_ADI, sahipBasligi, sahiplikler } from "../veri";

function RaporKarti({ baslik, y, hangisi }: { baslik: string; y: YukluRapor | null; hangisi: "yeni" | "eski" }) {
  const { dosyaYukle } = useDurum();
  return (
    <Kart className="flex flex-wrap items-center justify-between gap-3">
      <div className="flex flex-col gap-1 min-w-0">
        <span className="text-xs font-semibold text-soluk uppercase">{baslik}</span>
        {y ? (
          <>
            <span className="font-mono text-[13px] break-all">{y.ad}</span>
            <span className="text-[13px] text-soluk tabular-nums">
              {tarih(y.rapor.tarama.baslangic)} · {y.rapor.tarama.motor_surumu} · {y.rapor.bulgular.filter((b) => !b.yok_sayildi).length} bulgu
            </span>
          </>
        ) : (
          <span className="text-[13px] text-soluk">Yüklenmedi</span>
        )}
      </div>
      <label className="cursor-pointer px-3 py-2 rounded border border-cizgi bg-yuzey text-[13px] font-semibold hover:bg-yuzey-alt focus-within:outline focus-within:outline-2 focus-within:outline-vurgu">
        {y ? "Değiştir" : "Yükle"}
        <input type="file" accept=".json,application/json" className="sr-only" aria-label={`${baslik} yükle`} onChange={(e) => e.target.files?.[0] && void dosyaYukle(e.target.files[0], hangisi)} />
      </label>
    </Kart>
  );
}

function HucreMetni({ f }: { f?: HucreFarki }) {
  if (!f) return <span className="text-soluk">-</span>;
  const eski = f.eski?.gercek ? KARAR_ADI[f.eski.gercek] : "?";
  const yeni = f.yeni.gercek ? KARAR_ADI[f.yeni.gercek] : "?";
  if (f.tur === "yeni_ihlal")
    return (
      <div className="flex flex-wrap items-center gap-2">
        <span className="font-semibold text-hata-kap-yazi">{eski} → {yeni}</span>
        <Rozet tur="hata">🔴 Dün yasaktı, bugün izinli</Rozet>
      </div>
    );
  if (f.tur === "kapandi")
    return (
      <div className="flex flex-wrap items-center gap-2">
        <span className="font-semibold text-iyi-kap-yazi">{eski} → {yeni}</span>
        <Rozet tur="iyi">✅ Kapandı</Rozet>
      </div>
    );
  const simge = f.yeni.sonuc === "ihlal" ? "🔴 süren ihlal" : f.yeni.sonuc === "uyumlu" ? "✅" : f.yeni.sonuc;
  return <span className="text-soluk">{eski} → {yeni} · {simge}</span>;
}

function Liste({ baslik, renk, bulgular, eski }: { baslik: string; renk: string; bulgular: Bulgu[]; eski?: boolean }) {
  return (
    <Kart>
      <header className="flex justify-between border-b border-cizgi pb-2 mb-3">
        <h3 className={`font-baslik font-semibold ${renk}`}>{baslik}</h3>
        <span className="text-xs font-semibold tabular-nums">{bulgular.length}</span>
      </header>
      <ul className="flex flex-col gap-2">
        {bulgular.map((b) => (
          <li key={b.parmak_izi} className="p-2 rounded bg-yuzey-alt border border-cizgi flex flex-col gap-1">
            <a href={`#/bulgu?pi=${encodeURIComponent(b.parmak_izi)}${eski ? "&rapor=eski" : ""}`} className="font-mono text-xs font-semibold break-all hover:underline">
              {b.parmak_izi}
            </a>
            <span className="text-[13px] text-soluk">{b.sinif} · {RISK_ADI[b.risk]}{eski ? " · eski rapordaki ayrıntı" : ""}</span>
          </li>
        ))}
        {!bulgular.length && <li className="text-[13px] text-soluk">Yok</li>}
      </ul>
    </Kart>
  );
}

export function SurumFarki() {
  const { rapor, eski } = useDurum();
  const f = useMemo(() => (rapor && eski ? fark(eski.rapor, rapor.rapor) : null), [rapor, eski]);
  const [kural, setKural] = useState("");
  const [rol, setRol] = useState("");

  const kurallar = useMemo(() => {
    if (!f) return [];
    const sira = [...new Set(f.hucreler.map((h) => h.yeni.kural))];
    const degisim = (k: string) => f.hucreler.filter((h) => h.yeni.kural === k && (h.tur === "yeni_ihlal" || h.tur === "kapandi")).length;
    return sira.map((k) => ({ kural: k, n: degisim(k) })).sort((a, b) => b.n - a.n);
  }, [f]);

  return (
    <Yerlesim
      baslik="Sürüm Farkı"
      aciklama="İki taramayı karşılaştırın. “Dün yasaktı, bugün izinli” hücreler haritada işaretlenir."
      sag={f && <Rozet tur={f.yeniCikan.length ? "hata" : "iyi"}>{f.yeniCikan.length} yeni bulgu</Rozet>}
    >
      <section aria-label="Karşılaştırılan raporlar" className="grid grid-cols-1 md:grid-cols-2 gap-4">
        <RaporKarti baslik="Eski rapor (taban)" y={eski} hangisi="eski" />
        <RaporKarti baslik="Yeni rapor (güncel)" y={rapor} hangisi="yeni" />
      </section>
      {!rapor && <RaporYok />}
      {rapor && !eski && <p className="text-center text-soluk">Karşılaştırmak için eski raporu yükleyin.</p>}

      {f && (
        <>
          {(() => {
            const k = kural || kurallar[0]?.kural || "";
            const roller = [...new Set(f.hucreler.filter((h) => h.yeni.kural === k).map((h) => h.yeni.rol))];
            const rl = rol || roller[0] || "";
            const satirlar = f.hucreler.filter((h) => h.yeni.kural === k && h.yeni.rol === rl);
            const durumlar = [...new Set(satirlar.map((h) => h.yeni.durum))];
            const bul = (d: string, s: string) => satirlar.find((h) => h.yeni.durum === d && h.yeni.sahip === s);
            const sutunlar = sahiplikler(satirlar.map((h) => h.yeni.sahip));
            return (
              <>
                <Kart className="flex flex-wrap items-end gap-4">
                  <Secici etiket="Kural" deger={k} degisti={setKural}>
                    {kurallar.map((x) => (
                      <option key={x.kural} value={x.kural}>{x.kural}{x.n ? ` · ${x.n} değişiklik` : ""}</option>
                    ))}
                  </Secici>
                  <Secici etiket="Rol" deger={rl} degisti={setRol}>
                    {roller.map((x) => (
                      <option key={x}>{x}</option>
                    ))}
                  </Secici>
                </Kart>
                <section aria-labelledby="fark-baslik" className="flex flex-col gap-3">
                  <div className="flex flex-wrap items-center justify-between gap-3">
                    <h2 id="fark-baslik" className="font-baslik text-lg font-semibold">Harita farkı — <span className="font-mono text-base">{k} · {rl}</span></h2>
                    <div className="flex flex-wrap gap-2"><Rozet tur="hata">Yeni ihlal</Rozet><Rozet tur="iyi">Kapandı</Rozet><Rozet tur="notr">Değişmedi</Rozet></div>
                  </div>
                  <p className="text-[13px] text-soluk">Hücrelerde API'nin gerçek davranışı gösterilir: eski → yeni.</p>
                  <div className="overflow-x-auto border border-cizgi rounded bg-yuzey">
                    <table className="w-full min-w-[640px] border-collapse text-left text-[13px]">
                      <thead className="bg-yuzey-alt border-b border-cizgi text-xs font-semibold text-soluk uppercase">
                        <tr>
                          <th className="px-4 py-3 w-[180px]">Aşama</th>
                          {sutunlar.map((s) => (
                            <th key={s} className="px-4 py-3 border-l border-cizgi">{sahipBasligi(s)}</th>
                          ))}
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-cizgi">
                        {durumlar.map((d) => (
                          <tr key={d}>
                            <th scope="row" className="px-4 py-3 font-mono text-xs font-normal">{asamaAdi(d, sutunlar[0])}</th>
                            {sutunlar.map((s) => {
                              const h = bul(d, s);
                              const zemin = h?.tur === "yeni_ihlal" ? "bg-hata-kap" : h?.tur === "kapandi" ? "bg-iyi-kap" : "";
                              return (
                                <td key={s} className={`px-4 py-3 border-l border-cizgi ${zemin}`} title={h ? parmakIzi(h.yeni) : undefined}>
                                  <HucreMetni f={h} />
                                </td>
                              );
                            })}
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </section>
              </>
            );
          })()}
          <section aria-label="Bulgu değişimleri" className="grid grid-cols-1 lg:grid-cols-3 gap-4 items-start">
            <Liste baslik="Yeni çıkanlar" renk="text-hata" bulgular={f.yeniCikan} />
            <Liste baslik="Kapananlar" renk="text-iyi" bulgular={f.kapanan} eski />
            <Liste baslik="Sürenler" renk="" bulgular={f.suren} />
          </section>
        </>
      )}
    </Yerlesim>
  );
}
