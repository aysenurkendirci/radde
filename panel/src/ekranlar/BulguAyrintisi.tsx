import { useEffect, useMemo, useRef, useState, type ReactNode } from "react";

import { DelilIsareti, GeriBaglanti, Ipucu, KopyalaDugmesi, Panel, RaporYok, RiskRozeti, Rozet, SinifRozeti, Yerlesim } from "../bilesenler/ortak";
import { Simge } from "../bilesenler/simge";
import { RaporUyarilari } from "../bilesenler/Uyarilar";
import { useDil, type Anahtar } from "../dil";
import { useDurum } from "../durum";
import type { Bulgu, Istek } from "../tipler";
import { acikBulgular, bulguUyarilari, delilNumaralari, parmakIziGecerliMi, SAHIPSIZ } from "../veri";
import { bugun, EN_UZUN_EKLEYEN, EN_UZUN_GEREKCE, yoksayHatalari, yoksaySatiri, type YoksayHatasi } from "../yoksay";

function istekMetni(i: Istek): string {
  const satirlar = [`${i.metot} ${i.yol} HTTP/1.1`];
  for (const [k, v] of Object.entries(i.basliklar ?? {})) satirlar.push(`${k}: ${v}`);
  if (i.govde !== undefined) satirlar.push("", JSON.stringify(i.govde, null, 2));
  return satirlar.join("\n");
}

function Alan({ id, etiket, zorunlu, ipucu, hata, children }: {
  id: string;
  etiket: string;
  zorunlu?: boolean;
  ipucu?: string;
  hata?: string;
  children: ReactNode;
}) {
  const { t } = useDil();
  return (
    <div className="flex flex-col gap-1.5">
      <label htmlFor={id} className="text-[13px] font-semibold">
        {etiket} <span className="font-normal text-soluk">({zorunlu ? t("ya.zorunlu") : t("ya.istegeBagli")})</span>
      </label>
      {children}
      {hata ? (
        <p id={`${id}-hata`} className="flex items-start gap-1.5 text-[12.5px] font-semibold text-hata">
          <Simge ad="uyari" boyut={14} className="mt-0.5" />
          {hata}
        </p>
      ) : (
        ipucu && <p id={`${id}-ipucu`} className="text-[12.5px] text-soluk">{ipucu}</p>
      )}
    </div>
  );
}

function YanlisAlarm({ bulgu, kapat }: { bulgu: Bulgu; kapat: () => void }) {
  const { t } = useDil();
  const [gerekce, setGerekce] = useState("");
  const [ekleyen, setEkleyen] = useState("");
  const [bitis, setBitis] = useState("");
  const [dokunulan, setDokunulan] = useState<Record<string, boolean>>({});
  const [gonderildi, setGonderildi] = useState(false);

  const hatalar = yoksayHatalari({ gerekce, ekleyen, bitis: bitis || undefined });
  const hataMetni = (alan: YoksayHatasi["alan"]) => {
    const h = hatalar.find((x) => x.alan === alan);
    if (!h || !(gonderildi || dokunulan[alan])) return undefined;
    return t(h.anahtar as Anahtar, "degisken" in h ? h.degisken : undefined);
  };
  const gecerli = hatalar.length === 0;
  const satir = gecerli ? yoksaySatiri({ parmakIzi: bulgu.parmak_izi, gerekce, ekleyen, tarih: bugun(), bitis: bitis || undefined }) : "";

  /** Geçersizse hataları gösterir ve ilk hatalı alana odaklanır; geçerliyse true döner. */
  const denetle = () => {
    setGonderildi(true);
    if (gecerli) return true;
    document.getElementById(`ya-${hatalar[0].alan}`)?.focus();
    return false;
  };
  const indir = () => {
    if (!denetle()) return;
    const url = URL.createObjectURL(new Blob([satir], { type: "text/yaml" }));
    const a = Object.assign(document.createElement("a"), { href: url, download: "radde-yoksay-satir.yaml" });
    a.click();
    URL.revokeObjectURL(url);
  };
  const aria = (alan: string, ipucu = true) => {
    const h = hataMetni(alan as YoksayHatasi["alan"]);
    return {
      "aria-invalid": h ? true : undefined,
      "aria-describedby": h ? `ya-${alan}-hata` : ipucu ? `ya-${alan}-ipucu` : undefined,
      onBlur: () => setDokunulan((d) => ({ ...d, [alan]: true })),
    };
  };
  const kenar = (alan: string) => (hataMetni(alan as YoksayHatasi["alan"]) ? "border-hata focus-visible:outline-hata" : "");

  return (
    <form
      noValidate
      onSubmit={(e) => {
        e.preventDefault();
        if (denetle()) void navigator.clipboard.writeText(satir).catch(() => undefined);
      }}
      className="flex flex-col gap-4"
    >
      <p className="text-[13px] text-soluk">
        {t("ya.aciklama")} <code className="font-mono text-[12px] text-yazi break-all">radde yoksay {bulgu.parmak_izi} --gerekce "..."</code>
      </p>
      {gonderildi && !gecerli && (
        <p role="alert" className="text-[13px] font-semibold text-hata-kap-yazi bg-hata-kap border border-hata/40 rounded-sm px-3 py-2">
          {t("ya.hatalar", { n: hatalar.length })}
        </p>
      )}
      <Alan id="ya-gerekce" etiket={t("ya.gerekce")} zorunlu ipucu={t("ya.gerekceIpucu")} hata={hataMetni("gerekce")}>
        <textarea
          id="ya-gerekce"
          autoFocus
          rows={3}
          maxLength={EN_UZUN_GEREKCE}
          value={gerekce}
          onChange={(e) => setGerekce(e.target.value)}
          className={`rounded-sm border border-cizgi bg-yuzey px-3 py-2 text-[13px] hover:border-cizgi-guclu ${kenar("gerekce")}`}
          {...aria("gerekce")}
        />
        <span className="text-[11.5px] text-soluk self-end tabular-nums" aria-hidden>
          {t("ya.sayac", { n: [...gerekce.trim()].length, en: EN_UZUN_GEREKCE })}
        </span>
      </Alan>
      <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
        <Alan id="ya-ekleyen" etiket={t("ya.ekleyen")} zorunlu ipucu={t("ya.ekleyenIpucu")} hata={hataMetni("ekleyen")}>
          <input id="ya-ekleyen" autoComplete="username" maxLength={EN_UZUN_EKLEYEN} value={ekleyen} onChange={(e) => setEkleyen(e.target.value)} className={`giris ${kenar("ekleyen")}`} {...aria("ekleyen")} />
        </Alan>
        <Alan id="ya-bitis" etiket={t("ya.bitis")} ipucu={t("ya.bitisIpucu")} hata={hataMetni("bitis")}>
          <input id="ya-bitis" type="date" min={bugun()} value={bitis} onChange={(e) => setBitis(e.target.value)} className={`giris ${kenar("bitis")}`} {...aria("bitis")} />
        </Alan>
      </div>
      <div className="flex flex-col gap-1.5">
        <span className="text-[13px] font-semibold">{t("ya.onizleme")}</span>
        <pre className="kod" aria-live="polite">{satir || t("ya.onizlemeBos")}</pre>
      </div>
      <div className="flex flex-wrap justify-end gap-2 border-t border-cizgi -mx-5 px-5 -mb-1 pt-4">
        <button type="button" onClick={kapat} className="dugme mr-auto">{t("ya.kapat")}</button>
        <button type="button" onClick={indir} className="dugme">
          <Simge ad="indir" boyut={16} />
          {t("ya.indir")}
        </button>
        <KopyalaVeyaDenetle satir={satir} denetle={denetle} />
      </div>
    </form>
  );
}

/** Kopyala düğmesi; form geçersizse kopyalamak yerine hataları gösterir. */
function KopyalaVeyaDenetle({ satir, denetle }: { satir: string; denetle: () => boolean }) {
  const { t } = useDil();
  const [tamam, setTamam] = useState(false);
  useEffect(() => {
    if (!tamam) return;
    const z = setTimeout(() => setTamam(false), 1600);
    return () => clearTimeout(z);
  }, [tamam]);
  return (
    <button
      type="button"
      onClick={() => {
        if (!denetle()) return;
        void navigator.clipboard.writeText(satir).then(() => setTamam(true));
      }}
      className="dugme-birincil"
    >
      <Simge ad={tamam ? "tamam" : "kopyala"} boyut={16} />
      <span aria-live="polite">{tamam ? t("ortak.kopyalandi") : t("ya.kopyala")}</span>
    </button>
  );
}

function KodPaneli({ baslik, ek, metin, vurgulu }: { baslik: ReactNode; ek?: ReactNode; metin: string; vurgulu?: boolean }) {
  return (
    <section className={`bg-yuzey border rounded-sm min-w-0 flex flex-col ${vurgulu ? "border-hata/50" : "border-cizgi"}`}>
      <header className="flex items-center justify-between gap-2 pl-4 pr-1.5 h-11 border-b border-cizgi">
        <h3 className="text-[13px] font-semibold flex items-center gap-2 min-w-0">{baslik}</h3>
        <div className="flex items-center gap-1">
          {ek}
          <KopyalaDugmesi metin={metin} kucuk />
        </div>
      </header>
      <pre className="flex-1 font-mono text-[12.5px] leading-[1.6] p-4 overflow-x-auto whitespace-pre">{metin}</pre>
    </section>
  );
}

export function BulguAyrintisi({ parmakIzi, eski }: { parmakIzi: string; eski?: boolean }) {
  const durum = useDurum();
  const { t, asama, sahip } = useDil();
  const pencere = useRef<HTMLDialogElement>(null);
  const [acik, setAcik] = useState(false);
  const kaynak = eski ? durum.eski : durum.rapor;
  const numara = useMemo(() => (kaynak ? delilNumaralari(kaynak.rapor) : new Map<string, number>()), [kaynak]);
  const liste = useMemo(() => (kaynak ? acikBulgular(kaynak.rapor) : []), [kaynak]);
  const sira = liste.findIndex((x) => x.parmak_izi === parmakIzi);
  const onceki = sira > 0 ? liste[sira - 1] : undefined;
  const sonraki = sira >= 0 && sira < liste.length - 1 ? liste[sira + 1] : undefined;
  const bag = (x?: Bulgu) => (x ? `#/bulgu?pi=${encodeURIComponent(x.parmak_izi)}${eski ? "&rapor=eski" : ""}` : undefined);

  useEffect(() => {
    const dinle = (e: KeyboardEvent) => {
      const h = e.target as HTMLElement;
      if (e.metaKey || e.ctrlKey || e.altKey || h.closest("input, textarea, select, dialog[open]")) return;
      const hedef = e.key === "[" ? bag(onceki) : e.key === "]" ? bag(sonraki) : undefined;
      if (hedef) window.location.hash = hedef;
    };
    window.addEventListener("keydown", dinle);
    return () => window.removeEventListener("keydown", dinle);
  });

  if (!kaynak) {
    return (
      <Yerlesim baslik={t("bulgu.baslik")}>
        <RaporYok />
      </Yerlesim>
    );
  }
  if (!parmakIziGecerliMi(parmakIzi)) {
    return (
      <Yerlesim baslik={t("bulgu.baslik")} ust={<GeriBaglanti href="#/harita">{t("harita.baslik")}</GeriBaglanti>}>
        <div role="alert" className="border border-hata/40 bg-hata-kap text-hata-kap-yazi rounded-sm p-4 flex flex-col gap-2">
          <p className="font-semibold">{t("bulgu.gecersiz")}</p>
          <code className="font-mono text-[12.5px] break-all">{parmakIzi}</code>
        </div>
      </Yerlesim>
    );
  }
  const b = kaynak.rapor.bulgular.find((x) => x.parmak_izi === parmakIzi);
  if (!b) {
    return (
      <Yerlesim baslik={t("bulgu.baslik")} ust={<GeriBaglanti href="#/harita">{t("harita.baslik")}</GeriBaglanti>}>
        <p className="border border-cizgi bg-yuzey rounded-sm p-4">
          {t("bulgu.yok")} <span className="font-mono break-all">{parmakIzi}</span>
        </p>
      </Yerlesim>
    );
  }
  const n = numara.get(b.parmak_izi);
  const uyarilar = bulguUyarilari(kaynak.uyarilar, kaynak.rapor.bulgular.indexOf(b));
  const sahibi = b.en_kisa_yol[0]?.kullanici;
  const { istek, yanit, dogrulama } = b.kanit;
  const ac = () => {
    setAcik(true);
    pencere.current?.showModal();
  };
  const neden =
    b.sinif === "BFLA"
      ? t("bulgu.nedenBFLA", { rol: b.rol })
      : b.sinif === "BOLA"
        ? t("bulgu.nedenBOLA", { sahip: sahip(b.sahip) })
        : t("bulgu.nedenDURUM", { asama: asama(b.durum, b.sahip) });

  const kararSatirlari: [string, ReactNode, string?][] = [
    [t("bulgu.rol"), b.rol, "font-mono"],
    [t("bulgu.isteyen"), istek.kullanici, "font-mono"],
    [t("bulgu.sahibi"), b.sahip === SAHIPSIZ ? t("bulgu.sahipsiz") : `${sahibi ?? "?"} · ${sahip(b.sahip)}`],
    [t("bulgu.asama"), asama(b.durum, b.sahip), "font-mono"],
    [t("bulgu.kural"), t(`karar.${b.beklenen}`)],
    [t("bulgu.gercek"), t(`karar.${b.gercek}`), "text-hata font-semibold"],
  ];

  return (
    <Yerlesim
      ust={
        <div className="flex flex-wrap items-center justify-between gap-3">
          <GeriBaglanti href={`#/harita?kural=${encodeURIComponent(b.kural)}`}>
            {t("harita.baslik")} / <span className="font-mono">{b.kural}</span>
          </GeriBaglanti>
          {sira >= 0 && (
            <nav aria-label={t("bulgu.gezinme")} className="flex items-center gap-1 text-[12.5px] font-semibold">
              <a href={bag(onceki)} aria-disabled={!onceki} className={`dugme h-8 px-2 ${onceki ? "" : "opacity-40 pointer-events-none"}`}>
                <Simge ad="sol" boyut={14} />
                {t("bulgu.onceki")}
              </a>
              <span className="text-soluk tabular-nums px-2">{t("bulgu.sira", { i: sira + 1, n: liste.length })}</span>
              <a href={bag(sonraki)} aria-disabled={!sonraki} className={`dugme h-8 px-2 ${sonraki ? "" : "opacity-40 pointer-events-none"}`}>
                {t("bulgu.sonraki")}
                <Simge ad="sag" boyut={14} />
              </a>
            </nav>
          )}
        </div>
      }
      baslik={
        <span className="flex items-center gap-3">
          {n && <DelilIsareti n={n} buyuk />}
          <span className="font-mono break-all">{b.kural}</span>
        </span>
      }
      aciklama={
        <span className="flex flex-wrap items-center gap-2">
          <span className="etiket">{t("bulgu.parmakIzi")}</span>
          <code className="font-mono text-[12.5px] text-yazi break-all">{b.parmak_izi}</code>
          <KopyalaDugmesi metin={b.parmak_izi} kucuk />
          {eski && <Rozet tur="notr">{t("bulgu.eskiRapor")}</Rozet>}
        </span>
      }
      sag={
        <div className="flex flex-wrap items-center gap-2">
          <SinifRozeti sinif={b.sinif} />
          <RiskRozeti risk={b.risk} />
          {b.yok_sayildi ? (
            <Rozet tur="notr">{t("ortak.yokSayildi")}</Rozet>
          ) : (
            <button type="button" onClick={ac} className="dugme">
              <Simge ad="bayrak" boyut={16} />
              {t("bulgu.yanlisAlarm")}
            </button>
          )}
        </div>
      }
    >
      <RaporUyarilari uyarilar={uyarilar} />
      <Ipucu anahtar="bulgu">{t("ipucu.bulgu")}</Ipucu>
      {b.yok_sayma && (
        <p className="border border-cizgi bg-yuzey rounded-sm px-4 py-3 text-[13px]">
          <strong className="font-semibold">{t("bulgu.yokSayma", { ekleyen: b.yok_sayma.ekleyen, tarih: b.yok_sayma.tarih })}</strong>
          {b.yok_sayma.bitis ? ` (${t("bulgu.bitis", { tarih: b.yok_sayma.bitis })})` : ""}: {b.yok_sayma.gerekce}
        </p>
      )}

      <div className="grid grid-cols-1 xl:grid-cols-[minmax(0,1fr)_340px] gap-6 items-start">
        <div className="flex flex-col gap-6 min-w-0">
          <Panel id="zincir" baslik={t("bulgu.zincir")} aciklama={t("bulgu.zincirAciklama")} govde="px-4 py-3">
            <ol className="flex flex-col">
              {b.en_kisa_yol.map((a, i) => {
                const son = i === b.en_kisa_yol.length - 1;
                return (
                  <li key={a.sira} className="grid grid-cols-[28px_minmax(0,1fr)] gap-x-3">
                    <div className="flex flex-col items-center">
                      <span className={`inline-flex items-center justify-center w-7 h-7 rounded-sm font-sayi font-semibold text-[15px] ${a.ihlal ? "bg-hata text-yuzey" : "border border-cizgi-guclu text-soluk"}`}>
                        {a.sira}
                      </span>
                      {!son && <span aria-hidden className="w-px flex-1 min-h-[14px] bg-cizgi-guclu" />}
                    </div>
                    <div className={`flex flex-wrap items-baseline gap-x-4 gap-y-0.5 ${son ? "" : "pb-5"} pt-1`}>
                      <span className={`font-semibold ${a.ihlal ? "text-hata" : ""}`}>{a.islem}</span>
                      <code className="font-mono text-[12.5px] text-soluk break-all">{a.uc}</code>
                      <span className="inline-flex items-center gap-1 text-[12.5px]">
                        <span className="text-soluk">·</span>
                        <span className="font-mono">{a.kullanici}</span>
                      </span>
                      {a.ihlal && <Rozet tur="hata">{t("bulgu.ihlalAdimi")}</Rozet>}
                    </div>
                  </li>
                );
              })}
            </ol>
          </Panel>

          <section aria-labelledby="kanit" className="flex flex-col gap-3">
            <div className="flex flex-wrap items-baseline justify-between gap-2">
              <h2 id="kanit" className="text-[17px] font-semibold">{t("bulgu.kanit")}</h2>
              <p className="text-[12.5px] text-soluk">{t("bulgu.kanitNot")}</p>
            </div>
            <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
              <KodPaneli baslik={<>{t("bulgu.istek")} <span className="font-mono font-normal text-soluk">{istek.kullanici}</span></>} metin={istekMetni(istek)} />
              <KodPaneli
                baslik={t("bulgu.yanit")}
                ek={<span className={`font-mono text-[12.5px] font-semibold px-1.5 rounded-sm ${yanit.kod < 300 ? "bg-hata-kap text-hata-kap-yazi" : "bg-yuzey-alt"}`}>{yanit.kod}</span>}
                metin={JSON.stringify(yanit.govde ?? null, null, 2)}
                vurgulu={yanit.kod < 300}
              />
            </div>
            <section className={`rounded-sm border p-4 flex flex-col gap-3 ${dogrulama ? "border-hata/50 bg-hata-kap/50" : "border-cizgi bg-yuzey"}`}>
              <div className="flex items-start gap-3">
                <Simge ad="muhur" boyut={22} className={dogrulama ? "text-hata" : "text-soluk"} />
                <div className="min-w-0 flex flex-col gap-2">
                  <h3 className="text-[13px] font-semibold">{t("bulgu.muhur")}</h3>
                  <p className="text-[13px]">{dogrulama ? t("bulgu.muhurVar", { kullanici: dogrulama.istek.kullanici }) : t("bulgu.muhurYok")}</p>
                  {dogrulama && (
                    <p className="flex flex-wrap items-center gap-2 font-mono text-[12.5px]">
                      <span className="px-2 py-0.5 rounded-sm border border-cizgi bg-yuzey">
                        <span className="text-soluk">{t("bulgu.once")}:</span> {dogrulama.once}
                      </span>
                      <Simge ad="sag" boyut={14} className="text-soluk" />
                      <span className="px-2 py-0.5 rounded-sm border border-hata/50 bg-yuzey text-hata font-semibold">
                        <span className="text-soluk font-normal">{t("bulgu.sonra")}:</span> {dogrulama.sonra}
                      </span>
                    </p>
                  )}
                </div>
              </div>
              {dogrulama && <pre className="kod bg-yuzey">{istekMetni(dogrulama.istek)}</pre>}
            </section>
          </section>

          <Panel
            id="yeniden"
            baslik={t("bulgu.yeniden")}
            aciklama={t("bulgu.yenidenAciklama")}
            sag={<KopyalaDugmesi metin={b.yeniden_uretme} etiket={t("bulgu.komutuKopyala")} />}
            govde="p-0"
          >
            <pre className="font-mono text-[12.5px] leading-[1.6] p-4 overflow-x-auto whitespace-pre">{b.yeniden_uretme}</pre>
          </Panel>
        </div>

        <aside className="xl:sticky xl:top-4 flex flex-col gap-4">
          <Panel id="karar" baslik={t("bulgu.karar")} govde="p-0">
            <dl className="divide-y divide-cizgi text-[13px]">
              {kararSatirlari.map(([k, v, sinif]) => (
                <div key={k} className="grid grid-cols-[120px_minmax(0,1fr)] gap-3 px-4 py-2">
                  <dt className="text-soluk">{k}</dt>
                  <dd className={`break-words ${sinif ?? ""}`}>{v}</dd>
                </div>
              ))}
            </dl>
            {dogrulama && (
              <p className="flex items-center gap-1.5 px-4 py-2 border-t border-cizgi text-[12.5px] text-soluk">
                <Simge ad="muhur" boyut={14} />
                {t("bulgu.dogrulandi")}
              </p>
            )}
          </Panel>
          <section className="bg-yuzey border border-cizgi rounded-sm p-4 flex flex-col gap-2">
            <h2 className="text-[14px] font-semibold flex items-center gap-2">
              {t("bulgu.neden", { sinif: b.sinif })}
            </h2>
            <p className="text-[13px]">{neden}</p>
            <p className="text-[12.5px] text-soluk">{t("bulgu.oncelik")}</p>
          </section>
        </aside>
      </div>

      <dialog
        ref={pencere}
        onClose={() => setAcik(false)}
        aria-labelledby="ya-baslik"
        className="rounded-sm border border-cizgi bg-yuzey text-yazi p-0 w-[calc(100%-32px)] max-w-xl shadow-[0_16px_48px_rgb(0_0_0/0.25)] backdrop:bg-black/50"
      >
        <div className="px-5 py-4 border-b border-cizgi flex items-center justify-between gap-3">
          <h2 id="ya-baslik" className="text-[16px] font-semibold">{t("ya.baslik")}</h2>
          <button type="button" onClick={() => pencere.current?.close()} aria-label={t("ya.kapat")} className="inline-flex items-center justify-center w-8 h-8 rounded-sm text-soluk hover:text-yazi hover:bg-yuzey-alt">
            <Simge ad="kapat" boyut={16} />
          </button>
        </div>
        <div className="px-5 py-4">{acik && <YanlisAlarm bulgu={b} kapat={() => pencere.current?.close()} />}</div>
      </dialog>
    </Yerlesim>
  );
}
