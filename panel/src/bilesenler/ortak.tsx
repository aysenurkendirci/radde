import { useEffect, useRef, useState, type ReactNode } from "react";

import { useDil, type Anahtar } from "../dil";
import { useDurum, type Sayfa, type Tema } from "../durum";
import type { Risk, Sinif } from "../tipler";
import { acikBulgular } from "../veri";
import { Simge, type SimgeAdi } from "./simge";

const NAV: { sayfa: Sayfa; ad: Anahtar; simge: SimgeAdi }[] = [
  { sayfa: { ad: "yukle" }, ad: "nav.ozet", simge: "ozet" },
  { sayfa: { ad: "harita" }, ad: "nav.harita", simge: "harita" },
  { sayfa: { ad: "fark" }, ad: "nav.fark", simge: "fark" },
];

function kayitliDar(): boolean {
  try {
    return localStorage.getItem("radde-ray") === "dar";
  } catch {
    return false;
  }
}

/** Radde'nin işareti: katlanmış olay yeri delil kartı (public/radde.svg; favicon da aynı dosya). */
export function Isaret({ boyut = 32 }: { boyut?: number }) {
  return <img src="./radde.svg" alt="" width={boyut} height={boyut} draggable={false} className="shrink-0 select-none" />;
}

function SecimGrubu<T extends string>({ etiket, deger, secenekler, degisti, dar }: {
  etiket: string;
  deger: T;
  secenekler: { deger: T; ad: string; simge?: SimgeAdi; kisa?: string }[];
  degisti: (v: T) => void;
  dar: boolean;
}) {
  return (
    <div role="radiogroup" aria-label={etiket} className={`flex ${dar ? "flex-col" : ""} rounded-sm border border-ray-cizgi p-0.5 gap-0.5`}>
      {secenekler.map((s) => {
        const secili = s.deger === deger;
        return (
          <button
            key={s.deger}
            type="button"
            role="radio"
            aria-checked={secili}
            aria-label={`${etiket}: ${s.ad}`}
            title={s.ad}
            onClick={() => degisti(s.deger)}
            className={`flex-1 inline-flex items-center justify-center gap-1.5 h-7 px-2 rounded-[1px] text-[12px] font-semibold transition-colors duration-100 ${secili ? "bg-ray-etkin text-ray-yazi" : "text-ray-soluk hover:text-ray-yazi"}`}
          >
            {s.simge ? <Simge ad={s.simge} boyut={15} /> : <span>{s.kisa}</span>}
          </button>
        );
      })}
    </div>
  );
}

function Ray({ dar, mobil, kapat, daraltDegistir }: { dar: boolean; mobil?: boolean; kapat?: () => void; daraltDegistir?: () => void }) {
  const { sayfa, git, rapor, tema, temaSec, rehberAc } = useDurum();
  const { t, dil, dilSec, tarih } = useDil();
  const acik = rapor ? acikBulgular(rapor.rapor).length : 0;
  const daraltEtiketi = dar ? t("ray.genislet") : t("ray.daralt");
  return (
    <div className="flex flex-col h-full gap-6 p-3">
      <div className={`flex ${dar ? "flex-col items-center gap-3" : "items-center gap-2.5 pl-1"} pt-1`}>
        <Isaret />
        {!dar && (
          <div className="min-w-0 flex-1">
            <p className="font-semibold text-[15px] leading-none text-ray-yazi">{t("uygulama.ad")}</p>
            <p className="text-[12px] text-ray-soluk mt-1">{t("uygulama.alt")}</p>
          </div>
        )}
        {mobil ? (
          <button type="button" onClick={kapat} aria-label={t("ray.kapat")} className="ml-auto inline-flex items-center justify-center w-9 h-9 rounded-sm text-ray-yazi hover:bg-ray-etkin">
            <Simge ad="kapat" />
          </button>
        ) : (
          daraltDegistir && (
            <button
              type="button"
              onClick={daraltDegistir}
              aria-label={daraltEtiketi}
              aria-expanded={!dar}
              aria-controls="ray"
              title={daraltEtiketi}
              className="inline-flex items-center justify-center w-8 h-8 shrink-0 rounded-sm text-ray-soluk hover:text-ray-yazi hover:bg-ray-etkin"
            >
              <Simge ad={dar ? "genislet" : "daralt"} />
            </button>
          )
        )}
      </div>

      <nav aria-label={t("nav.ana")} className="flex flex-col gap-0.5">
        {NAV.map((n) => {
          const etkin = sayfa.ad === n.sayfa.ad || (sayfa.ad === "bulgu" && n.sayfa.ad === "harita");
          return (
            <a
              key={n.ad}
              href={`#/${n.sayfa.ad}`}
              aria-current={etkin ? "page" : undefined}
              title={dar ? t(n.ad) : undefined}
              onClick={(e) => {
                e.preventDefault();
                git(n.sayfa);
                kapat?.();
              }}
              className={`relative flex items-center gap-3 h-9 rounded-sm text-[13px] font-semibold transition-colors duration-100 ${dar ? "justify-center" : "px-2.5"} ${etkin ? "bg-ray-etkin text-ray-yazi" : "text-ray-soluk hover:text-ray-yazi hover:bg-ray-etkin/60"}`}
            >
              <Simge ad={n.simge} />
              {dar ? <span className="sr-only">{t(n.ad)}</span> : <span className="truncate">{t(n.ad)}</span>}
              {n.sayfa.ad === "harita" && acik > 0 && (
                <span className={dar ? "absolute -top-0.5 -right-0.5" : "ml-auto"}>
                  <span className="inline-flex items-center justify-center min-w-[20px] h-[18px] px-1 rounded-sm bg-delil text-delil-yazi font-sayi text-[13px] font-semibold leading-none">
                    {acik}
                    <span className="sr-only"> ({t("ortak.acikBulgu", { n: acik })})</span>
                  </span>
                </span>
              )}
            </a>
          );
        })}
      </nav>

      {!dar && (
        <section aria-labelledby="etkin-rapor" className="flex flex-col gap-2 px-1">
          <h2 id="etkin-rapor" className="text-[12px] font-semibold text-ray-soluk">{t("ray.etkinRapor")}</h2>
          {rapor ? (
            <div className="flex flex-col gap-1 border-t border-ray-cizgi pt-2">
              <span className="font-mono text-[12px] text-ray-yazi break-all">{rapor.ad}</span>
              <span className="text-[12px] text-ray-soluk">
                {tarih(rapor.rapor.tarama.baslangic)} · {(rapor.boyut / 1024).toFixed(1)} KB
              </span>
              <span className="font-mono text-[12px] text-ray-soluk break-all">{rapor.rapor.tarama.hedef}</span>
            </div>
          ) : (
            <p className="text-[12px] text-ray-soluk border-t border-ray-cizgi pt-2">{t("ray.raporYok")}</p>
          )}
        </section>
      )}

      <div className="mt-auto flex flex-col gap-3">
        <button
          type="button"
          onClick={() => {
            kapat?.();
            rehberAc();
          }}
          title={dar ? t("rehber.ac") : undefined}
          className={`flex items-center gap-3 h-9 rounded-sm text-[13px] font-semibold text-ray-soluk hover:text-ray-yazi hover:bg-ray-etkin/60 transition-colors duration-100 ${dar ? "justify-center" : "px-2.5"}`}
        >
          <Simge ad="kitap" />
          {dar ? <span className="sr-only">{t("rehber.ac")}</span> : <span className="truncate">{t("rehber.ac")}</span>}
        </button>
        {!dar && <h2 className="text-[12px] font-semibold text-ray-soluk px-1">{t("ray.ayarlar")}</h2>}
        <SecimGrubu<Tema>
          etiket={t("ray.tema")}
          deger={tema}
          degisti={temaSec}
          dar={dar}
          secenekler={[
            { deger: "sistem", ad: t("tema.sistem"), simge: "ekran" },
            { deger: "acik", ad: t("tema.acik"), simge: "gunes" },
            { deger: "koyu", ad: t("tema.koyu"), simge: "ay" },
          ]}
        />
        <SecimGrubu
          etiket={t("ray.dil")}
          deger={dil}
          degisti={dilSec}
          dar={dar}
          secenekler={[
            { deger: "tr", ad: "Türkçe", kisa: "TR" },
            { deger: "en", ad: "English", kisa: "EN" },
          ]}
        />
        {!dar && !mobil && (
          <dl className="hidden xl:grid grid-cols-[auto_1fr] gap-x-2 gap-y-1.5 text-[12px] text-ray-soluk px-1 pt-1">
            <dt className="flex gap-1"><kbd className="kbd">j</kbd><kbd className="kbd">k</kbd></dt>
            <dd>{t("kisayol.liste")}</dd>
            <dt><kbd className="kbd">/</kbd></dt>
            <dd>{t("kisayol.ara")}</dd>
            <dt className="flex gap-1"><kbd className="kbd">[</kbd><kbd className="kbd">]</kbd></dt>
            <dd>{t("kisayol.oncekiSonraki")}</dd>
          </dl>
        )}
      </div>
    </div>
  );
}

export function Yerlesim({ baslik, aciklama, sag, ust, children }: {
  baslik: ReactNode;
  aciklama?: ReactNode;
  sag?: ReactNode;
  ust?: ReactNode;
  children: ReactNode;
}) {
  const { t } = useDil();
  const { rehberAc } = useDurum();
  const [dar, setDar] = useState(kayitliDar);
  const [cekmece, setCekmece] = useState(false);
  const menuDugmesi = useRef<HTMLButtonElement>(null);

  useEffect(() => {
    try {
      localStorage.setItem("radde-ray", dar ? "dar" : "genis");
    } catch {
      /* depolama kapalı */
    }
  }, [dar]);

  useEffect(() => {
    if (!cekmece) return;
    const kapat = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        setCekmece(false);
        menuDugmesi.current?.focus();
      }
    };
    window.addEventListener("keydown", kapat);
    return () => window.removeEventListener("keydown", kapat);
  }, [cekmece]);

  return (
    <div className="min-h-screen lg:flex">
      <aside
        id="ray"
        aria-label={t("nav.ana")}
        className={`hidden lg:flex flex-col shrink-0 sticky top-0 h-screen bg-ray text-ray-yazi transition-[width] duration-200 ease-out ${dar ? "w-[64px]" : "w-[248px]"}`}
      >
        <div className="flex-1 min-h-0 overflow-y-auto overflow-x-hidden">
          <Ray dar={dar} daraltDegistir={() => setDar((d) => !d)} />
        </div>
      </aside>

      <div className="lg:hidden sticky top-0 z-30 flex items-center gap-3 h-14 px-3 bg-ray text-ray-yazi">
        <button
          ref={menuDugmesi}
          type="button"
          onClick={() => setCekmece(true)}
          aria-label={t("ray.menu")}
          aria-expanded={cekmece}
          className="inline-flex items-center justify-center w-10 h-10 rounded-sm hover:bg-ray-etkin"
        >
          <Simge ad="menu" />
        </button>
        <Isaret boyut={28} />
        <span className="font-semibold text-[15px]">{t("uygulama.ad")}</span>
        <button
          type="button"
          onClick={rehberAc}
          aria-label={t("rehber.ac")}
          title={t("rehber.ac")}
          className="ml-auto inline-flex items-center justify-center w-10 h-10 rounded-sm text-ray-soluk hover:text-ray-yazi hover:bg-ray-etkin"
        >
          <Simge ad="kitap" />
        </button>
      </div>
      {cekmece && (
        <div className="lg:hidden fixed inset-0 z-40" role="dialog" aria-modal="true" aria-label={t("nav.ana")}>
          <button type="button" aria-label={t("ray.kapat")} className="absolute inset-0 bg-black/50" onClick={() => setCekmece(false)} />
          <div className="absolute inset-y-0 left-0 w-[280px] max-w-[85vw] bg-ray text-ray-yazi overflow-y-auto shadow-[8px_0_24px_rgb(0_0_0/0.3)]">
            <Ray dar={false} mobil kapat={() => setCekmece(false)} />
          </div>
        </div>
      )}

      <div className="flex-1 min-w-0 flex flex-col">
        <header className="border-b border-cizgi bg-yuzey">
          <div className="max-w-[1320px] mx-auto px-4 sm:px-6 lg:px-8 pt-5 pb-4 flex flex-col gap-3">
            {ust}
            <div className="flex flex-wrap items-end justify-between gap-x-6 gap-y-3">
              <div className="min-w-0 max-w-[80ch]">
                <h1 className="text-[22px] leading-tight font-bold tracking-[-0.01em] break-words">{baslik}</h1>
                {aciklama && <div className="text-[13px] text-soluk mt-1.5">{aciklama}</div>}
              </div>
              {sag}
            </div>
          </div>
        </header>
        <main id="icerik" tabIndex={-1} className="flex-1 w-full max-w-[1320px] mx-auto px-4 sm:px-6 lg:px-8 py-6 flex flex-col gap-8 outline-none">
          {children}
        </main>
      </div>
    </div>
  );
}

/** Son dosya yükleme hatası (yükleme ve sürüm farkı ekranı). Rapor yüklenince kaybolur. */
export function HataKutusu() {
  const { hata } = useDurum();
  const { t, dil } = useDil();
  if (!hata) return null;
  const ayrinti = hata.anahtar ? t(hata.anahtar, hata.degisken) : dil === "en" ? hata.en : hata.tr;
  return (
    <section role="alert" className="border border-hata/50 bg-hata-kap text-hata-kap-yazi rounded-sm p-4 flex gap-3">
      <Simge ad="uyari" boyut={20} className="mt-0.5" />
      <div className="min-w-0 flex flex-col gap-2">
        <h2 className="font-semibold">{t("yukle.hataBaslik")}</h2>
        <p className="font-mono text-[12.5px] break-all">{hata.ad}</p>
        <p className="font-mono text-[12.5px] bg-yuzey text-yazi border border-hata/30 rounded-sm px-3 py-2 break-words">{ayrinti}</p>
        {!hata.anahtar && <p className="text-[13px]">{t("yukle.hataIpucu")}</p>}
      </div>
    </section>
  );
}

function ipucuKapaliMi(anahtar: string): boolean {
  try {
    return localStorage.getItem(`radde-ipucu-${anahtar}`) === "kapali";
  } catch {
    return false;
  }
}

/** Ekranın ilk kullanımında çıkan kısa ipucu; "Anladım" denince o tarayıcıda bir daha gösterilmez. */
export function Ipucu({ anahtar, children }: { anahtar: string; children: ReactNode }) {
  const { t } = useDil();
  const [kapali, setKapali] = useState(() => ipucuKapaliMi(anahtar));
  if (kapali) return null;
  const kapat = () => {
    setKapali(true);
    try {
      localStorage.setItem(`radde-ipucu-${anahtar}`, "kapali");
    } catch {
      /* depolama kapalıysa ipucu yalnızca bu oturumda gizlenir */
    }
    // Düğme kaybolunca odak içeriğin başına geçer, sayfanın başına düşmez.
    document.getElementById("icerik")?.focus({ preventScroll: true });
  };
  return (
    <div role="note" className="flex items-start gap-3 rounded-sm border border-cizgi bg-yuzey px-3.5 py-2.5 text-[13px]">
      <Simge ad="bilgi" boyut={16} className="mt-0.5 text-vurgu" />
      <p className="min-w-0 max-w-[90ch]">{children}</p>
      <button type="button" onClick={kapat} className="ml-auto -my-1 shrink-0 inline-flex items-center h-7 px-2 rounded-sm text-[12.5px] font-semibold text-soluk hover:text-yazi hover:bg-yuzey-alt">
        {t("ipucu.anladim")}
      </button>
    </div>
  );
}

/** Delil işareti: açık bulgunun rapordaki sabit numarası; haritada, listede, ayrıntıda aynıdır. */
export function DelilIsareti({ n, buyuk = false }: { n: number; buyuk?: boolean }) {
  const { t } = useDil();
  const g = buyuk ? 44 : 30;
  const y = buyuk ? 32 : 22;
  return (
    <span className="relative inline-flex items-end justify-center shrink-0" style={{ width: g, height: y }} title={t("ortak.delil", { n })}>
      <svg aria-hidden="true" width={g} height={y} viewBox="0 0 30 22" className="absolute inset-0" preserveAspectRatio="none">
        <path d="M6.5 1h17L29 21H1L6.5 1Z" fill="rgb(var(--delil))" stroke="rgb(var(--delil-yazi) / 0.3)" strokeWidth="1" vectorEffect="non-scaling-stroke" />
      </svg>
      <span className={`relative font-sayi font-semibold text-delil-yazi leading-none ${buyuk ? "text-[22px] pb-[5px]" : "text-[15px] pb-[3px]"}`}>
        <span className="sr-only">{t("ortak.delil", { n: "" })}</span>
        {n}
      </span>
    </span>
  );
}

export function SinifRozeti({ sinif }: { sinif: Sinif }) {
  const { t } = useDil();
  const renk = { BOLA: "text-bola border-bola/40 bg-bola/10", BFLA: "text-bfla border-bfla/40 bg-bfla/10", DURUM: "text-durum border-durum/40 bg-durum/10" }[sinif];
  return (
    <span title={t(`sinif.${sinif}`)} className={`inline-flex items-center h-[22px] px-1.5 rounded-sm border font-mono text-[11.5px] font-semibold ${renk}`}>
      {sinif}
    </span>
  );
}

export function RiskRozeti({ risk }: { risk: Risk }) {
  const { t } = useDil();
  const renk = {
    yuksek: "bg-hata-kap text-hata-kap-yazi border-hata/40",
    orta: "bg-uyari-kap text-uyari border-uyari/40",
    dusuk: "bg-yuzey-alt text-soluk border-cizgi",
  }[risk];
  const dolu = { yuksek: 3, orta: 2, dusuk: 1 }[risk];
  return (
    <span className={`inline-flex items-center gap-1.5 h-[22px] px-1.5 rounded-sm border text-[12px] font-semibold ${renk}`}>
      <span aria-hidden className="inline-flex items-end gap-[2px]">
        {[1, 2, 3].map((i) => (
          <span key={i} className={`w-[3px] rounded-[1px] bg-current ${i <= dolu ? "" : "opacity-25"}`} style={{ height: 4 + i * 2 }} />
        ))}
      </span>
      {t(`risk.${risk}`)}
    </span>
  );
}

export function Rozet({ tur, children }: { tur: "hata" | "iyi" | "uyari" | "notr"; children: ReactNode }) {
  const renk = {
    hata: "bg-hata-kap text-hata-kap-yazi border-hata/40",
    iyi: "bg-iyi-kap text-iyi-kap-yazi border-iyi/40",
    uyari: "bg-uyari-kap text-uyari border-uyari/40",
    notr: "bg-yuzey-alt text-soluk border-cizgi",
  }[tur];
  return <span className={`inline-flex items-center gap-1 h-[22px] px-1.5 rounded-sm border text-[12px] font-semibold whitespace-nowrap ${renk}`}>{children}</span>;
}

export function KopyalaDugmesi({ metin, etiket, kucuk }: { metin: string; etiket?: string; kucuk?: boolean }) {
  const { t } = useDil();
  const [durum, setDurum] = useState<"bos" | "tamam" | "hata">("bos");
  useEffect(() => {
    if (durum === "bos") return;
    const z = setTimeout(() => setDurum("bos"), 1600);
    return () => clearTimeout(z);
  }, [durum]);
  const yazi = durum === "tamam" ? t("ortak.kopyalandi") : durum === "hata" ? t("ortak.kopyalanamadi") : (etiket ?? t("ortak.kopyala"));
  return (
    <button
      type="button"
      disabled={!metin}
      onClick={() =>
        navigator.clipboard.writeText(metin).then(
          () => setDurum("tamam"),
          () => setDurum("hata"),
        )
      }
      aria-label={kucuk ? yazi : undefined}
      title={kucuk ? yazi : undefined}
      className={kucuk ? "inline-flex items-center justify-center w-8 h-8 rounded-sm text-soluk hover:text-yazi hover:bg-yuzey-alt" : "dugme"}
    >
      <Simge ad={durum === "tamam" ? "tamam" : "kopyala"} boyut={16} className={durum === "tamam" ? "text-iyi" : ""} />
      {!kucuk && <span aria-live="polite">{yazi}</span>}
    </button>
  );
}

export function Panel({ baslik, aciklama, sag, children, className = "", govde = "p-4", id }: {
  baslik?: ReactNode;
  aciklama?: ReactNode;
  sag?: ReactNode;
  children: ReactNode;
  className?: string;
  govde?: string;
  id?: string;
}) {
  return (
    <section aria-labelledby={baslik && id ? id : undefined} className={`bg-yuzey border border-cizgi rounded-sm min-w-0 ${className}`}>
      {baslik && (
        <header className="flex flex-wrap items-center justify-between gap-x-4 gap-y-2 px-4 py-3 border-b border-cizgi">
          <div className="min-w-0">
            <h2 id={id} className="text-[14px] font-semibold">{baslik}</h2>
            {aciklama && <p className="text-[12.5px] text-soluk mt-0.5">{aciklama}</p>}
          </div>
          {sag}
        </header>
      )}
      <div className={govde}>{children}</div>
    </section>
  );
}

export function RaporYok() {
  const { git } = useDurum();
  const { t } = useDil();
  return (
    <div className="border border-dashed border-cizgi-guclu rounded-sm px-6 py-12 flex flex-col items-center text-center gap-4">
      <Simge ad="dosya" boyut={28} className="text-soluk" />
      <p className="text-soluk max-w-[44ch]">{t("ortak.raporYok")}</p>
      <button type="button" onClick={() => git({ ad: "yukle" })} className="dugme-birincil">
        <Simge ad="yukle" boyut={16} />
        {t("ortak.raporYukle")}
      </button>
    </div>
  );
}

export function GeriBaglanti({ href, children }: { href: string; children: ReactNode }) {
  return (
    <a href={href} className="inline-flex items-center gap-1 text-[12.5px] font-semibold text-soluk hover:text-yazi w-fit">
      <Simge ad="sol" boyut={14} />
      {children}
    </a>
  );
}
