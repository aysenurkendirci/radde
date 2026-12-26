import { useMemo, useState } from "react";

import { Matris } from "../bilesenler/Matris";
import { DelilIsareti, Ipucu, Panel, RaporYok, RiskRozeti, SinifRozeti, Yerlesim } from "../bilesenler/ortak";
import { Simge } from "../bilesenler/simge";
import { useDil } from "../dil";
import { useDurum } from "../durum";
import type { Hucre } from "../tipler";
import { acikBulgular, delilNumaralari, kuralListesi, kuralMatrisi, parmakIzi } from "../veri";

function HucreGorunumu({ h, n, aria }: { h?: Hucre; n?: number; aria: string }) {
  const { t } = useDil();
  if (!h) return <span className="block px-3 py-2.5 text-soluk">–</span>;
  const gercek = h.gercek ? t(`karar.${h.gercek}`) : "?";
  if (h.sonuc === "ihlal") {
    return (
      <a
        href={`#/bulgu?pi=${encodeURIComponent(parmakIzi(h))}`}
        aria-label={aria}
        title={h.aciklama}
        className="group flex items-start gap-2.5 px-3 py-2.5 h-full hover:bg-hata-kap focus-visible:outline-offset-[-2px]"
      >
        {n ? <DelilIsareti n={n} /> : <Simge ad="bayrak" boyut={16} className="text-soluk mt-0.5" />}
        <span className="min-w-0">
          <span className="block font-semibold text-hata group-hover:underline">{gercek}</span>
          <span className="block text-[11.5px] text-soluk">{t("harita.beklenenGercek", { beklenen: t(`karar.${h.beklenen}`).toLocaleLowerCase(), gercek: gercek.toLocaleLowerCase() })}</span>
        </span>
      </a>
    );
  }
  const uyumlu = h.sonuc === "uyumlu";
  return (
    <span className="flex items-start gap-2 px-3 py-2.5" title={h.aciklama} aria-label={aria}>
      <Simge ad={uyumlu ? "tamam" : "uyari"} boyut={15} className={`mt-0.5 ${uyumlu ? "text-iyi" : "text-uyari"}`} />
      <span className="min-w-0">
        <span className={`block ${uyumlu ? "" : "text-soluk"}`}>{uyumlu ? gercek : t(`sonuc.${h.sonuc}`)}</span>
        {!uyumlu && h.aciklama && <span className="block text-[11.5px] text-soluk line-clamp-2">{h.aciklama}</span>}
      </span>
    </span>
  );
}

function KuralListesi({ kurallar, secili, kuralAc }: { kurallar: ReturnType<typeof kuralListesi>; secili: string; kuralAc: (k: string) => void }) {
  const { t } = useDil();
  const [ara, setAra] = useState("");
  const q = ara.trim().toLocaleLowerCase("tr-TR");
  const gorunen = kurallar.filter((k) => !q || k.kural.toLocaleLowerCase("tr-TR").includes(q));
  const gruplar = [
    { ad: t("harita.ihlalli"), liste: gorunen.filter((k) => k.ihlal > 0) },
    { ad: t("harita.temiz"), liste: gorunen.filter((k) => k.ihlal === 0) },
  ].filter((g) => g.liste.length);
  return (
    <nav aria-label={t("harita.kurallar")} className="bg-yuzey border border-cizgi rounded-sm lg:sticky lg:top-4 lg:max-h-[calc(100vh-2rem)] flex flex-col min-h-0">
      <div className="p-2 border-b border-cizgi">
        <label className="relative block">
          <span className="sr-only">{t("harita.kuralAra")}</span>
          <Simge ad="ara" boyut={15} className="absolute left-2.5 top-1/2 -translate-y-1/2 text-soluk pointer-events-none" />
          <input type="search" value={ara} onChange={(e) => setAra(e.target.value)} placeholder={t("harita.kuralAra")} className="giris w-full pl-8 h-8 font-mono text-[12.5px]" />
        </label>
      </div>
      <div className="overflow-y-auto py-1">
        {gruplar.map((g) => (
          <div key={g.ad} className="py-1">
            <h3 className="px-3 py-1 text-[11.5px] font-semibold text-soluk">{g.ad} <span className="tabular-nums">({g.liste.length})</span></h3>
            <ul>
              {g.liste.map((k) => {
                const etkin = k.kural === secili;
                return (
                  <li key={k.kural}>
                    <a
                      href={`#/harita?kural=${encodeURIComponent(k.kural)}`}
                      aria-current={etkin ? "true" : undefined}
                      onClick={(e) => {
                        e.preventDefault();
                        kuralAc(k.kural);
                      }}
                      className={`flex items-center justify-between gap-2 mx-1 px-2 h-9 rounded-sm font-mono text-[12.5px] ${etkin ? "bg-yazi text-zemin" : "hover:bg-yuzey-alt"}`}
                    >
                      <span className="truncate">{k.kural}</span>
                      {k.ihlal > 0 ? (
                        <span className="inline-flex items-center justify-center min-w-[22px] h-[18px] px-1 rounded-sm bg-delil text-delil-yazi font-sayi text-[13px] font-semibold leading-none">
                          {k.ihlal}
                        </span>
                      ) : k.yokSayilan ? (
                        <span className={`text-[11.5px] font-govde ${etkin ? "opacity-80" : "text-soluk"}`}>{t("ortak.yokSayildi")} {k.yokSayilan}</span>
                      ) : (
                        <Simge ad="tamam" boyut={14} className={etkin ? "" : "text-iyi"} />
                      )}
                    </a>
                  </li>
                );
              })}
            </ul>
          </div>
        ))}
      </div>
    </nav>
  );
}

export function Harita({ kural: istenen }: { kural?: string }) {
  const { rapor, git } = useDurum();
  const { t, asama, sahip } = useDil();
  const kurallar = useMemo(() => (rapor ? kuralListesi(rapor.rapor) : []), [rapor]);
  const numara = useMemo(() => (rapor ? delilNumaralari(rapor.rapor) : new Map<string, number>()), [rapor]);

  if (!rapor) {
    return (
      <Yerlesim baslik={t("harita.baslik")} aciklama={t("harita.aciklama")}>
        <RaporYok />
      </Yerlesim>
    );
  }
  const r = rapor.rapor;
  const bulunamadi = !!istenen && !kurallar.some((k) => k.kural === istenen);
  const k = istenen && !bulunamadi ? istenen : (kurallar[0]?.kural ?? "");
  const m = kuralMatrisi(r, k);
  const bulgular = acikBulgular(r).filter((b) => b.kural === k);
  const kuralAc = (x: string) => git({ ad: "harita", kural: x });

  return (
    <Yerlesim baslik={t("harita.baslik")} aciklama={t("harita.aciklama")}>
      {bulunamadi && (
        <p role="status" className="text-[13px] border border-uyari/40 bg-uyari-kap text-uyari rounded-sm px-3 py-2 font-semibold">
          {t("harita.kuralBulunamadi", { kural: istenen })}
        </p>
      )}
      <div className="grid grid-cols-1 lg:grid-cols-[232px_minmax(0,1fr)] gap-6 items-start">
        <div className="hidden lg:block">
          <KuralListesi kurallar={kurallar} secili={k} kuralAc={kuralAc} />
        </div>
        <label className="lg:hidden flex flex-col gap-1">
          <span className="etiket">{t("harita.kuralSec")}</span>
          <select value={k} onChange={(e) => kuralAc(e.target.value)} className="giris font-mono">
            {kurallar.map((x) => (
              <option key={x.kural} value={x.kural}>
                {x.kural}
                {x.ihlal ? ` · ${x.ihlal}` : ""}
              </option>
            ))}
          </select>
        </label>

        <div className="flex flex-col gap-5 min-w-0">
          <div className="flex flex-wrap items-end justify-between gap-3">
            <div className="min-w-0">
              <h2 className="font-mono text-[19px] font-semibold break-all">{k}</h2>
              <p className="text-[13px] text-soluk mt-1">
                {m.ilkKirilma ? (
                  <span className="text-hata-kap-yazi font-semibold">{t("harita.ilkKirilmaAciklama", { asama: m.ilkKirilma })}</span>
                ) : bulgular.length ? (
                  t("harita.ipucu")
                ) : (
                  t("harita.temizKural")
                )}
              </p>
            </div>
            {bulgular.length > 0 && (
              <div className="flex items-center gap-2">
                {(["BOLA", "BFLA", "DURUM"] as const).map((s) => {
                  const n = bulgular.filter((b) => b.sinif === s).length;
                  return n ? (
                    <span key={s} className="inline-flex items-center gap-1.5">
                      <SinifRozeti sinif={s} />
                      <span className="tabular-nums text-[13px] font-semibold">{n}</span>
                    </span>
                  ) : null;
                })}
              </div>
            )}
          </div>

          {bulgular.length > 0 && <Ipucu anahtar="harita">{t("ipucu.harita")}</Ipucu>}

          <Matris
            key={k}
            baslik={`${t("harita.baslik")}: ${k}`}
            roller={m.roller}
            durumlar={m.durumlar}
            sahiplikler={m.sahiplikler}
            ilkKirilma={m.ilkKirilma}
            rolEk={(rl) => {
              const n = bulgular.filter((b) => b.rol === rl).length;
              return n ? <span className="inline-flex items-center justify-center min-w-[20px] h-[18px] px-1 rounded-sm bg-delil text-delil-yazi font-sayi text-[13px] font-semibold leading-none">{n}</span> : null;
            }}
            hucre={(rl, d, s) => {
              const h = m.bul(rl, d, s);
              const n = h ? numara.get(parmakIzi(h)) : undefined;
              const aria = t("harita.hucreEtiket", { asama: asama(d, s), rol: rl, sahip: sahip(s), sonuc: h ? t(`sonuc.${h.sonuc}`) : "-" }) + (n ? ` (${t("ortak.delil", { n })})` : "");
              return { icerik: <HucreGorunumu h={h} n={n} aria={aria} />, zemin: h?.sonuc === "ihlal" ? "bg-hata-kap/45" : undefined };
            }}
          />

          <div className="flex flex-wrap items-center gap-x-5 gap-y-2 text-[12px] text-soluk" aria-label={t("harita.lejant")}>
            <span className="inline-flex items-center gap-1.5"><DelilIsareti n={1} /> {t("sonuc.ihlal")}</span>
            <span className="inline-flex items-center gap-1.5"><Simge ad="tamam" boyut={15} className="text-iyi" /> {t("sonuc.uyumlu")}</span>
            <span className="inline-flex items-center gap-1.5"><Simge ad="uyari" boyut={15} className="text-uyari" /> {t("sonuc.denenemedi")} / {t("sonuc.belirsiz")}</span>
            {!m.durumsuz && <span className="inline-flex items-center gap-1.5"><span aria-hidden className="w-6 h-[3px] bg-hata" /> {t("harita.ilkKirilma")}</span>}
          </div>

          {bulgular.length > 0 && (
            <Panel baslik={t("liste.baslik")} govde="p-0">
              <ul className="divide-y divide-cizgi">
                {bulgular.map((b) => (
                  <li key={b.parmak_izi}>
                    <a href={`#/bulgu?pi=${encodeURIComponent(b.parmak_izi)}`} className="group flex flex-wrap items-center gap-x-3 gap-y-1 px-4 py-2.5 hover:bg-yuzey-alt">
                      <DelilIsareti n={numara.get(b.parmak_izi) ?? 0} />
                      <span className="font-mono text-[12.5px] group-hover:underline break-all flex-1 min-w-[200px]">{b.parmak_izi}</span>
                      <SinifRozeti sinif={b.sinif} />
                      <RiskRozeti risk={b.risk} />
                      <Simge ad="sag" boyut={16} className="hidden sm:block text-soluk" />
                    </a>
                  </li>
                ))}
              </ul>
            </Panel>
          )}
        </div>
      </div>
    </Yerlesim>
  );
}
