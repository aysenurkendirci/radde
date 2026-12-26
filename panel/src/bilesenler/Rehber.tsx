// Rehber: panelin ne işe yaradığını, bulgunun ne olduğunu, haritanın nasıl okunduğunu ve kullanım adımlarını
// dört kısa adımda anlatır. İlk açılışta bir kez gelir; yan paneldeki "Nasıl kullanılır?" ile yeniden açılır.
// Gösterimler uydurma değil, örnek rapordan (ornekler/rapor-ornek.json) okunur.

import { useEffect, useRef, useState, type KeyboardEvent } from "react";

import { useDil, type Anahtar } from "../dil";
import { useDurum } from "../durum";
import { ORNEK, REHBER_ROL, rehberOrnekleri } from "../ornek";
import { parmakIzi } from "../veri";
import { Matris } from "./Matris";
import { DelilIsareti, Isaret, SinifRozeti } from "./ortak";
import { Simge, type SimgeAdi } from "./simge";

const ADIMLAR: Anahtar[] = ["rehber.b1", "rehber.b2", "rehber.b3", "rehber.b4"];
const { numara: NUMARA, matris: MATRIS, siniflar: SINIF_ORNEKLERI } = rehberOrnekleri();

function Amac() {
  const { t } = useDil();
  const dugumler: { ad: Anahtar; simge?: SimgeAdi; satirlar: string[] }[] = [
    { ad: "rehber.akis1", simge: "dosya", satirlar: [ORNEK.tarama.kural_dosyasi.split("/").pop() ?? "", "openapi.json"] },
    { ad: "rehber.akis2", simge: "komut", satirlar: ["radde tara"] },
    { ad: "rehber.akis3", simge: "dosya", satirlar: ["rapor.json"] },
    { ad: "rehber.akis4", satirlar: [] },
  ];
  return (
    <div className="flex flex-col gap-6">
      <div className="flex flex-col gap-2.5 max-w-[64ch]">
        <p>{t("rehber.m1a")}</p>
        <p className="text-soluk">{t("rehber.m1b")}</p>
      </div>
      <ol className="flex flex-col sm:flex-row">
        {dugumler.map((d, i) => {
          const son = i === dugumler.length - 1;
          return (
            <li key={d.ad} className="flex flex-col sm:flex-row sm:flex-1 min-w-0">
              <div className={`flex-1 min-w-0 rounded-sm border px-3 py-3 flex flex-col gap-1.5 ${son ? "border-yazi bg-yuzey" : "border-cizgi bg-yuzey-alt/60"}`}>
                <span className="flex items-center gap-2">
                  {d.simge ? <Simge ad={d.simge} boyut={16} className="text-soluk" /> : <Isaret boyut={18} />}
                  <span className="text-[13px] font-semibold">{t(d.ad)}</span>
                </span>
                {d.satirlar.map((s) => (
                  <code key={s} className="font-mono text-[12px] text-soluk break-all">{s}</code>
                ))}
                {son && <span className="text-[12px] text-soluk">{t("rehber.buradasiniz")}</span>}
              </div>
              {!son && (
                <span aria-hidden className="flex items-center justify-center h-6 sm:h-auto sm:w-6 text-cizgi-guclu">
                  <Simge ad="sag" boyut={16} className="rotate-90 sm:rotate-0" />
                </span>
              )}
            </li>
          );
        })}
      </ol>
    </div>
  );
}

function BulguSiniflari() {
  const { t } = useDil();
  return (
    <div className="flex flex-col gap-5">
      <p className="max-w-[64ch]">{t("rehber.m2")}</p>
      <ul className="border border-cizgi rounded-sm divide-y divide-cizgi">
        {SINIF_ORNEKLERI.map(({ sinif, bulgu, n }) => {
          const istek = bulgu.kanit.istek;
          return (
            <li key={sinif} className="grid grid-cols-[56px_minmax(0,1fr)] gap-x-4 px-4 py-3">
              <span className="pt-px">
                <SinifRozeti sinif={sinif} />
              </span>
              <div className="min-w-0 flex flex-col gap-0.5">
                <p className="font-semibold">{t(`rehber.${sinif}`)}</p>
                <p className="text-[13px] text-soluk">{t(`rehber.${sinif}ornek`)}</p>
                <p className="flex flex-wrap items-center gap-x-2 gap-y-1 mt-1.5 font-mono text-[12px]">
                  <DelilIsareti n={n} />
                  <span>{istek.kullanici}</span>
                  <span className="text-soluk break-all">
                    {istek.metot} {istek.yol}
                  </span>
                  <Simge ad="sag" boyut={12} className="text-soluk" />
                  <span className="font-semibold text-hata">{bulgu.kanit.yanit.kod}</span>
                </p>
              </div>
            </li>
          );
        })}
      </ul>
      <section aria-labelledby="rehber-neden" className="flex flex-col gap-1 max-w-[64ch]">
        <h3 id="rehber-neden" className="font-semibold">{t("rehber.nedenBaslik")}</h3>
        <p>{t("rehber.neden")}</p>
      </section>
    </div>
  );
}

function HaritaOrnegi() {
  const { t } = useDil();
  return (
    <div className="flex flex-col gap-5">
      <p className="max-w-[64ch]">{t("rehber.m3")}</p>
      <div className="flex flex-col gap-1.5">
        <Matris
          sikisik
          baslik={t("rehber.ornekNot")}
          roller={[REHBER_ROL]}
          durumlar={MATRIS.durumlar}
          sahiplikler={MATRIS.sahiplikler}
          ilkKirilma={MATRIS.rolIlkKirilma(REHBER_ROL)}
          hucre={(rl, d, s) => {
            const h = MATRIS.bul(rl, d, s);
            if (!h) return { icerik: <span className="block px-3 py-2 text-soluk">–</span> };
            const gercek = h.gercek ? t(`karar.${h.gercek}`) : "?";
            if (h.sonuc === "ihlal")
              return {
                icerik: (
                  <span className="flex items-center gap-2 px-3 py-2">
                    <DelilIsareti n={NUMARA.get(parmakIzi(h)) ?? 0} />
                    <span className="font-semibold text-hata">{gercek}</span>
                  </span>
                ),
                zemin: "bg-hata-kap/45",
              };
            return {
              icerik: (
                <span className="flex items-center gap-2 px-3 py-2">
                  <Simge ad="tamam" boyut={15} className="text-iyi" />
                  {gercek}
                </span>
              ),
            };
          }}
        />
        <p className="text-[12px] text-soluk">{t("rehber.ornekNot")}</p>
      </div>
      <dl className="grid grid-cols-[44px_minmax(0,1fr)] gap-x-3 gap-y-3 items-center text-[13px]">
        <dt className="flex justify-center">
          <DelilIsareti n={1} />
        </dt>
        <dd>{t("rehber.m3ihlal")}</dd>
        <dt className="flex justify-center">
          <Simge ad="tamam" boyut={16} className="text-iyi" />
          <span className="sr-only">{t("sonuc.uyumlu")}</span>
        </dt>
        <dd>{t("rehber.m3uyumlu")}</dd>
        <dt className="flex justify-center">
          <span aria-hidden className="block w-7 h-[3px] bg-hata" />
          <span className="sr-only">{t("harita.ilkKirilma")}</span>
        </dt>
        <dd>{t("rehber.m3bant")}</dd>
      </dl>
    </div>
  );
}

function Kullanim() {
  const { t } = useDil();
  const adimlar: Anahtar[] = ["rehber.s1", "rehber.s2", "rehber.s3", "rehber.s4", "rehber.s5"];
  const kisayollar: [string[], Anahtar][] = [
    [["/"], "kisayol.ara"],
    [["j", "k"], "kisayol.liste"],
    [["[", "]"], "kisayol.oncekiSonraki"],
  ];
  return (
    <div className="flex flex-col gap-5">
      <ol className="flex flex-col">
        {adimlar.map((a, i) => {
          const son = i === adimlar.length - 1;
          return (
            <li key={a} className="grid grid-cols-[28px_minmax(0,1fr)] gap-x-3">
              <div className="flex flex-col items-center">
                <span aria-hidden className="inline-flex items-center justify-center w-7 h-7 rounded-sm border border-cizgi-guclu font-sayi font-semibold text-[15px] text-soluk">
                  {i + 1}
                </span>
                {!son && <span aria-hidden className="w-px flex-1 min-h-[12px] bg-cizgi-guclu" />}
              </div>
              <p className={`pt-1 max-w-[60ch] ${son ? "" : "pb-4"}`}>{t(a)}</p>
            </li>
          );
        })}
      </ol>
      <section aria-labelledby="rehber-kisayol" className="flex flex-col gap-2 border-t border-cizgi pt-4">
        <h3 id="rehber-kisayol" className="etiket">{t("ray.kisayollar")}</h3>
        <dl className="flex flex-wrap gap-x-6 gap-y-2 text-[12.5px]">
          {kisayollar.map(([tuslar, ad]) => (
            <div key={ad} className="flex items-center gap-2">
              <dt className="flex gap-1">
                {tuslar.map((k) => (
                  <kbd key={k} className="tus">{k}</kbd>
                ))}
              </dt>
              <dd>{t(ad)}</dd>
            </div>
          ))}
        </dl>
      </section>
    </div>
  );
}

const ICERIK = [Amac, BulguSiniflari, HaritaOrnegi, Kullanim];

function RehberPenceresi() {
  const { rehberKapat, rapor, ornekYukle, git } = useDurum();
  const { t } = useDil();
  const pencere = useRef<HTMLDialogElement>(null);
  const birincil = useRef<HTMLButtonElement>(null);
  const baslik = useRef<HTMLHeadingElement>(null);
  const [adim, setAdim] = useState(0);
  const [yon, setYon] = useState<1 | -1>(1);
  const son = adim === ADIMLAR.length - 1;
  const Icerik = ICERIK[adim];

  useEffect(() => {
    const d = pencere.current;
    if (d && !d.open) d.showModal();
    birincil.current?.focus();
  }, []);

  // Adım değişince odak pencerede kalır: odaktaki düğme kaybolduysa başlığa geçer.
  useEffect(() => {
    if (!pencere.current?.contains(document.activeElement)) baslik.current?.focus();
  }, [adim]);

  const adimaGec = (i: number) => {
    if (i < 0 || i >= ADIMLAR.length || i === adim) return;
    setYon(i > adim ? 1 : -1);
    setAdim(i);
  };
  // Pencere kapanınca (Esc dahil) onClose rehberi görüldü sayar; odak, rehberi açan düğmeye döner.
  const kapat = () => pencere.current?.close();
  const ornekleBasla = () => {
    ornekYukle();
    git({ ad: "harita" });
    kapat();
  };
  const kendiRaporum = () => {
    git({ ad: "yukle" });
    kapat();
    window.setTimeout(() => document.getElementById("dosya-sec")?.focus(), 60);
  };
  const tus = (e: KeyboardEvent<HTMLDialogElement>) => {
    if (e.key === "ArrowRight") adimaGec(adim + 1);
    else if (e.key === "ArrowLeft") adimaGec(adim - 1);
    else return;
    e.preventDefault();
  };

  return (
    <dialog
      ref={pencere}
      aria-labelledby="rehber-baslik"
      onClose={rehberKapat}
      onKeyDown={tus}
      className="open:flex flex-col overflow-hidden p-0 w-[calc(100%-24px)] max-w-[760px] max-h-[calc(100dvh-24px)] rounded-sm border border-cizgi bg-yuzey text-yazi shadow-[0_24px_64px_rgb(0_0_0/0.28)] backdrop:bg-[rgb(10_11_13/0.6)]"
    >
      <header className="flex items-start justify-between gap-4 px-5 sm:px-6 pt-5 pb-4">
        <h2 id="rehber-baslik" ref={baslik} tabIndex={-1} className="text-[20px] leading-tight font-bold tracking-[-0.01em] outline-none">
          {t(ADIMLAR[adim])}
        </h2>
        <button
          type="button"
          onClick={kapat}
          aria-label={t("rehber.atla")}
          title={t("rehber.atla")}
          className="-mr-2 -mt-1 inline-flex items-center justify-center w-8 h-8 shrink-0 rounded-sm text-soluk hover:text-yazi hover:bg-yuzey-alt"
        >
          <Simge ad="kapat" boyut={16} />
        </button>
      </header>

      <div key={adim} data-yon={yon} className="rehber-adim flex-1 min-h-0 overflow-y-auto px-5 sm:px-6 pb-6">
        <Icerik />
      </div>

      <footer className="flex flex-wrap items-center gap-x-2 gap-y-3 px-5 sm:px-6 py-4 border-t border-cizgi">
        <div className="flex items-center gap-3">
          <ol aria-label={t("rehber.etiket")} className="flex items-center">
            {ADIMLAR.map((a, i) => (
              <li key={a}>
                <button
                  type="button"
                  onClick={() => adimaGec(i)}
                  aria-label={t("rehber.adimaGit", { i: i + 1, baslik: t(a) })}
                  aria-current={i === adim ? "step" : undefined}
                  className="group flex items-center h-6 px-[3px]"
                >
                  <span
                    className={`block h-[3px] w-6 rounded-[1px] transition-colors duration-150 ${i === adim ? "bg-yazi" : i < adim ? "bg-cizgi-guclu" : "bg-cizgi group-hover:bg-cizgi-guclu"}`}
                  />
                </button>
              </li>
            ))}
          </ol>
          <span aria-live="polite" className="text-[12.5px] text-soluk tabular-nums whitespace-nowrap">
            {t("rehber.adim", { i: adim + 1, n: ADIMLAR.length })}
          </span>
        </div>
        <div className="ml-auto flex flex-wrap items-center justify-end gap-2">
          {!son && (
            <button type="button" onClick={kapat} className="dugme-metin">
              {t("rehber.atla")}
            </button>
          )}
          {adim > 0 && (
            <button type="button" onClick={() => adimaGec(adim - 1)} className="dugme">
              {t("rehber.geri")}
            </button>
          )}
          {son && !rapor && (
            <button type="button" onClick={kendiRaporum} className="dugme">
              {t("rehber.kendi")}
            </button>
          )}
          <button ref={birincil} type="button" onClick={!son ? () => adimaGec(adim + 1) : rapor ? kapat : ornekleBasla} className="dugme-birincil">
            {!son ? t("rehber.ileri") : rapor ? t("rehber.bitir") : t("rehber.ornekle")}
            {!son && <Simge ad="sag" boyut={14} />}
          </button>
        </div>
      </footer>
    </dialog>
  );
}

/** Uygulama kökünde bir kez çizilir; pencere yalnızca açıkken bağlanır, kapanınca adım sıfırlanır. */
export function Rehber() {
  const { rehber } = useDurum();
  return rehber ? <RehberPenceresi /> : null;
}
