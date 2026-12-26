import { useMemo, useRef, useState, type DragEvent } from "react";

import { BulguTablosu } from "../bilesenler/BulguTablosu";
import { HataKutusu, Ipucu, Panel, Yerlesim } from "../bilesenler/ortak";
import { Simge } from "../bilesenler/simge";
import { RaporUyarilari } from "../bilesenler/Uyarilar";
import { useDil } from "../dil";
import { useDurum } from "../durum";
import type { Sinif } from "../tipler";
import { EN_BUYUK_MB, ozet } from "../veri";

const SINIF_RENK: Record<Sinif, string> = { BOLA: "bg-bola", BFLA: "bg-bfla", DURUM: "bg-durum" };

function DosyaSec({ birincil, etiket, id }: { birincil?: boolean; etiket: string; id?: string }) {
  const { dosyaYukle } = useDurum();
  const girdi = useRef<HTMLInputElement>(null);
  return (
    <>
      <button id={id} type="button" onClick={() => girdi.current?.click()} className={birincil ? "dugme-birincil" : "dugme"}>
        <Simge ad="yukle" boyut={16} />
        {etiket}
      </button>
      <input
        ref={girdi}
        type="file"
        accept=".json,application/json"
        className="sr-only"
        tabIndex={-1}
        aria-hidden
        onChange={(e) => {
          const f = e.target.files?.[0];
          if (f) void dosyaYukle(f);
          e.target.value = "";
        }}
      />
    </>
  );
}

function YuklemeAlani() {
  const { yukleniyor, dosyaYukle, ornekYukle } = useDurum();
  const { t } = useDil();
  const [suruklen, setSuruklen] = useState(false);
  const birak = (e: DragEvent) => {
    e.preventDefault();
    setSuruklen(false);
    const dosya = e.dataTransfer.files[0];
    if (dosya) void dosyaYukle(dosya);
  };
  return (
    <section aria-label={t("yukle.baslik")} className="grid grid-cols-1 lg:grid-cols-[minmax(0,2fr)_minmax(0,1fr)] gap-4">
      <div
        onDragOver={(e) => {
          e.preventDefault();
          setSuruklen(true);
        }}
        onDragLeave={() => setSuruklen(false)}
        onDrop={birak}
        className={`relative rounded-sm border-2 border-dashed px-6 py-14 flex flex-col items-center text-center gap-5 transition-colors duration-100 ${suruklen ? "border-vurgu bg-vurgu/5" : "border-cizgi-guclu bg-yuzey"}`}
      >
        <span className={`inline-flex items-center justify-center w-14 h-14 rounded-sm border ${suruklen ? "border-vurgu text-vurgu" : "border-cizgi text-soluk"}`}>
          <Simge ad="dosya" boyut={26} />
        </span>
        <div className="flex flex-col gap-1">
          <h2 className="text-[17px] font-semibold">{t("yukle.birak")}</h2>
          <p className="text-[13px] text-soluk">{t("yukle.birakAlt", { mb: EN_BUYUK_MB })}</p>
        </div>
        <div className="flex flex-wrap justify-center gap-2">
          <DosyaSec birincil id="dosya-sec" etiket={t("yukle.sec")} />
          <button type="button" onClick={ornekYukle} className="dugme">
            {t("yukle.ornek")}
          </button>
        </div>
        {yukleniyor && (
          <p role="status" className="text-[13px] font-semibold text-soluk">
            {t("yukle.okunuyor")}
          </p>
        )}
      </div>
      <Panel baslik={t("yukle.adres")}>
        <div className="flex flex-col gap-3">
          <p className="text-[13px] text-soluk">{t("yukle.adresAciklama")}</p>
          <div className="flex items-center gap-1 rounded-sm border border-cizgi bg-yuzey-alt pl-3">
            <Simge ad="baglanti" boyut={15} className="text-soluk" />
            <code className="flex-1 font-mono text-[12.5px] py-2 break-all">?rapor=raporlar/rapor.json</code>
          </div>
        </div>
      </Panel>
    </section>
  );
}

export function RaporYukleme() {
  const { rapor, git } = useDurum();
  const { t, tarih, sayi } = useDil();
  const [sinif, setSinif] = useState("");
  const o = useMemo(() => (rapor ? ozet(rapor.rapor) : null), [rapor]);

  if (!rapor || !o) {
    return (
      <Yerlesim baslik={t("yukle.baslik")} aciklama={t("yukle.aciklama")}>
        <YuklemeAlani />
        <HataKutusu />
      </Yerlesim>
    );
  }

  const r = rapor.rapor;
  const olcu: [number | string, string][] = [
    [o.kuralSayisi, t("ozet.kural", { n: o.ihlalliKural })],
    [o.roller.length, t("ozet.rol")],
    [r.tarama.istek_sayisi, t("ozet.istek")],
    [sayi(r.tarama.sure_sn), t("ozet.sure")],
  ];

  return (
    <Yerlesim
      baslik={t("yukle.baslik")}
      aciklama={<span className="font-mono break-all">{rapor.ad}</span>}
      sag={
        <div className="flex flex-wrap gap-2">
          <DosyaSec etiket={t("yukle.degistir")} />
          <button type="button" onClick={() => git({ ad: "harita" })} className="dugme-birincil">
            <Simge ad="harita" boyut={16} />
            {t("yukle.haritayaGec")}
          </button>
        </div>
      }
    >
      <HataKutusu />
      <RaporUyarilari uyarilar={rapor.uyarilar} />

      <section aria-label={t("ozet.dagilim")} className="bg-yuzey border border-cizgi rounded-sm">
        <dl className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 border-b border-cizgi">
          {(
            [
              [t("ozet.hedef"), r.tarama.hedef],
              [t("ozet.zaman"), tarih(r.tarama.baslangic)],
              [t("ozet.motor"), `${r.tarama.motor_surumu} · ${r.tarama.karsilastirma_yontemi}`],
              [t("ozet.kuralDosyasi"), r.tarama.kural_dosyasi || "-"],
            ] as const
          ).map(([k, v], i) => (
            <div key={k} className={`min-w-0 px-4 py-3 ${i ? "border-t sm:border-t-0 sm:border-l border-cizgi" : ""} ${i === 2 ? "sm:border-l-0 sm:border-t xl:border-t-0 xl:border-l" : ""}`}>
              <dt className="etiket">{k}</dt>
              <dd className="font-mono text-[12.5px] mt-0.5 break-all">{v}</dd>
            </div>
          ))}
        </dl>

        <div className="grid grid-cols-1 lg:grid-cols-[auto_minmax(0,1fr)] gap-x-10 gap-y-6 px-4 py-5 items-center">
          <div className="flex items-end gap-3">
            <span className={`font-sayi font-semibold text-[56px] leading-[0.85] ${o.bulgu ? "text-yazi" : "text-iyi"}`}>{o.bulgu}</span>
            <div className="pb-0.5">
              <p className="font-semibold">{t("ozet.acik")}</p>
              {o.yokSayilan > 0 && <p className="text-[12.5px] text-soluk">{t("ozet.yokSayilan", { n: o.yokSayilan })}</p>}
            </div>
          </div>
          <div className="flex flex-col gap-3 min-w-0">
            {o.bulgu > 0 && (
              <div className="flex flex-col gap-2">
                <div className="flex h-2.5 w-full overflow-hidden rounded-[1px] bg-yuzey-alt" aria-hidden>
                  {(["BOLA", "BFLA", "DURUM"] as Sinif[]).map((s) => (
                    <span key={s} className={SINIF_RENK[s]} style={{ width: `${((o.sinif[s] ?? 0) / o.bulgu) * 100}%` }} />
                  ))}
                </div>
                <ul className="flex flex-wrap gap-x-5 gap-y-1 text-[12.5px]">
                  {(["BOLA", "BFLA", "DURUM"] as Sinif[]).map((s) => (
                    <li key={s}>
                      <button type="button" onClick={() => setSinif(sinif === s ? "" : s)} aria-pressed={sinif === s} className="inline-flex items-center gap-1.5 hover:underline">
                        <span aria-hidden className={`w-2.5 h-2.5 rounded-[1px] ${SINIF_RENK[s]}`} />
                        <span className="font-mono font-semibold">{s}</span>
                        <span className="tabular-nums">{o.sinif[s] ?? 0}</span>
                        <span className="text-soluk">· {t(`sinif.${s}`)}</span>
                      </button>
                    </li>
                  ))}
                </ul>
              </div>
            )}
            <dl className="flex flex-wrap gap-x-6 gap-y-2 text-[13px]">
              {olcu.map(([n, ad]) => (
                <div key={ad} className="flex items-baseline gap-1.5">
                  <dt className="sr-only">{ad}</dt>
                  <dd className="font-sayi font-semibold text-[20px] leading-none">{n}</dd>
                  <span aria-hidden className="text-soluk">{ad}</span>
                </div>
              ))}
            </dl>
          </div>
        </div>
      </section>

      {o.bulgu > 0 && <Ipucu anahtar="liste">{t("ipucu.liste")}</Ipucu>}
      <BulguTablosu rapor={r} sinifSuzgeci={sinif} sinifSec={setSinif} />
    </Yerlesim>
  );
}
