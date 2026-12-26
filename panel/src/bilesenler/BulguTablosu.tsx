import { useEffect, useMemo, useRef, useState } from "react";

import { useDil, type Anahtar } from "../dil";
import type { Bulgu, Rapor, Sinif } from "../tipler";
import { delilNumaralari } from "../veri";
import { DelilIsareti, RiskRozeti, Rozet, SinifRozeti } from "./ortak";
import { Simge } from "./simge";

type Kolon = "delil" | "kural" | "rol" | "sahip" | "asama" | "sinif" | "risk";
const KOLONLAR: Kolon[] = ["delil", "kural", "rol", "sahip", "asama", "sinif", "risk"];
const SINIFLAR: Sinif[] = ["BOLA", "BFLA", "DURUM"];
const RISK_SIRA = { yuksek: 0, orta: 1, dusuk: 2 } as const;

/** Klavye kısayolu yazı alanındayken çalışmaz. */
const yaziAlaninda = (e: KeyboardEvent) => {
  const h = e.target as HTMLElement | null;
  return !!h && (h.tagName === "INPUT" || h.tagName === "TEXTAREA" || h.tagName === "SELECT" || h.isContentEditable);
};

export function BulguTablosu({ rapor, sinifSuzgeci, sinifSec }: { rapor: Rapor; sinifSuzgeci: string; sinifSec: (s: string) => void }) {
  const { t, asama, sahip } = useDil();
  const [ara, setAra] = useState("");
  const [risk, setRisk] = useState("");
  const [yokSayilan, setYokSayilan] = useState(false);
  const [siralama, setSiralama] = useState<{ kolon: Kolon; artan: boolean }>({ kolon: "delil", artan: true });
  const [secili, setSecili] = useState(-1);
  const araKutusu = useRef<HTMLInputElement>(null);
  const govde = useRef<HTMLTableSectionElement>(null);

  const numara = useMemo(() => delilNumaralari(rapor), [rapor]);
  const sayilar = useMemo(() => {
    const acik = rapor.bulgular.filter((b) => yokSayilan || !b.yok_sayildi);
    return Object.fromEntries(SINIFLAR.map((s) => [s, acik.filter((b) => b.sinif === s).length])) as Record<Sinif, number>;
  }, [rapor, yokSayilan]);

  const satirlar = useMemo(() => {
    const q = ara.trim().toLocaleLowerCase("tr-TR");
    const deger = (b: Bulgu, k: Kolon): string | number => {
      if (k === "delil") return numara.get(b.parmak_izi) ?? 9999;
      if (k === "risk") return RISK_SIRA[b.risk];
      if (k === "asama") return b.durum;
      return b[k];
    };
    return rapor.bulgular
      .filter((b) => (yokSayilan || !b.yok_sayildi) && (!sinifSuzgeci || b.sinif === sinifSuzgeci) && (!risk || b.risk === risk))
      .filter((b) => !q || b.parmak_izi.toLocaleLowerCase("tr-TR").includes(q))
      .sort((a, b) => {
        const x = deger(a, siralama.kolon);
        const y = deger(b, siralama.kolon);
        const f = typeof x === "number" && typeof y === "number" ? x - y : String(x).localeCompare(String(y), "tr");
        return siralama.artan ? f : -f;
      });
  }, [rapor, ara, risk, sinifSuzgeci, yokSayilan, siralama, numara]);

  // Kısayollar: "/" arama, j/k satır, Enter aç.
  useEffect(() => {
    const dinle = (e: KeyboardEvent) => {
      // Açık bir pencere (rehber, yanlış alarm, mobil menü) varken arkadaki liste tuşlara tepki vermez.
      if (e.metaKey || e.ctrlKey || e.altKey || document.querySelector("dialog[open], [aria-modal='true']")) return;
      if (e.key === "/" && !yaziAlaninda(e)) {
        e.preventDefault();
        araKutusu.current?.focus();
        return;
      }
      if (yaziAlaninda(e) || !satirlar.length) return;
      if (e.key === "j" || e.key === "k") {
        e.preventDefault();
        setSecili((i) => {
          const y = e.key === "j" ? Math.min(i + 1, satirlar.length - 1) : Math.max(i - 1, 0);
          govde.current?.querySelectorAll<HTMLAnchorElement>("a[data-satir]")[y]?.focus();
          return y;
        });
      }
    };
    window.addEventListener("keydown", dinle);
    return () => window.removeEventListener("keydown", dinle);
  }, [satirlar.length]);

  const temizle = () => {
    setAra("");
    setRisk("");
    sinifSec("");
  };
  const suzgecVar = !!(ara || risk || sinifSuzgeci);
  const kolonBasligi = (k: Kolon) => {
    const etkin = siralama.kolon === k;
    return (
      <th
        key={k}
        scope="col"
        aria-sort={etkin ? (siralama.artan ? "ascending" : "descending") : undefined}
        className={`px-3 py-0 font-semibold ${k === "delil" ? "w-[76px]" : ""}`}
      >
        <button
          type="button"
          onClick={() => setSiralama((s) => ({ kolon: k, artan: s.kolon === k ? !s.artan : true }))}
          className={`inline-flex items-center gap-1 h-9 hover:text-yazi ${etkin ? "text-yazi" : ""}`}
        >
          {t(`kolon.${k}` as Anahtar)}
          <Simge ad={etkin ? (siralama.artan ? "artan" : "azalan") : "sirala"} boyut={13} className={etkin ? "" : "opacity-40"} />
          {etkin && <span className="sr-only">, {t(siralama.artan ? "siralama.artan" : "siralama.azalan")}</span>}
        </button>
      </th>
    );
  };

  return (
    <section aria-labelledby="bulgular" className="flex flex-col gap-3">
      <div className="flex flex-wrap items-baseline justify-between gap-3">
        <h2 id="bulgular" className="text-[17px] font-semibold">{t("liste.baslik")}</h2>
        <p className="text-[12.5px] text-soluk" aria-live="polite">
          {t("liste.sayac", { n: satirlar.length, toplam: rapor.bulgular.filter((b) => yokSayilan || !b.yok_sayildi).length })}
        </p>
      </div>

      <div className="flex flex-wrap items-center gap-2 p-2 bg-yuzey border border-cizgi rounded-sm">
        <label className="relative flex-1 min-w-[220px]">
          <span className="sr-only">{t("liste.ara")}</span>
          <Simge ad="ara" boyut={16} className="absolute left-2.5 top-1/2 -translate-y-1/2 text-soluk pointer-events-none" />
          <input
            ref={araKutusu}
            type="search"
            value={ara}
            onChange={(e) => setAra(e.target.value)}
            placeholder={t("liste.ara")}
            className="giris w-full pl-8 pr-8 font-mono text-[12.5px]"
          />
          <kbd className="absolute right-2 top-1/2 -translate-y-1/2 hidden sm:inline-flex items-center justify-center w-5 h-5 rounded-sm border border-cizgi font-mono text-[11px] text-soluk">/</kbd>
        </label>
        <div role="group" aria-label={t("liste.sinif")} className="flex rounded-sm border border-cizgi p-0.5 gap-0.5">
          {["", ...SINIFLAR].map((s) => {
            const etkin = sinifSuzgeci === s;
            return (
              <button
                key={s || "tumu"}
                type="button"
                aria-pressed={etkin}
                onClick={() => sinifSec(s)}
                className={`inline-flex items-center gap-1.5 h-7 px-2.5 rounded-[1px] text-[12.5px] font-semibold ${etkin ? "bg-yazi text-zemin" : "text-soluk hover:text-yazi hover:bg-yuzey-alt"}`}
              >
                {s || t("ortak.tumu")}
                {s && <span className={`tabular-nums ${etkin ? "opacity-80" : ""}`}>{sayilar[s as Sinif]}</span>}
              </button>
            );
          })}
        </div>
        <label className="flex items-center gap-2">
          <span className="etiket">{t("liste.risk")}</span>
          <select value={risk} onChange={(e) => setRisk(e.target.value)} className="giris pr-7">
            <option value="">{t("ortak.tumu")}</option>
            <option value="yuksek">{t("risk.yuksek")}</option>
            <option value="orta">{t("risk.orta")}</option>
            <option value="dusuk">{t("risk.dusuk")}</option>
          </select>
        </label>
        <label className="flex items-center gap-2 h-9 px-2 text-[12.5px] font-semibold text-soluk cursor-pointer select-none">
          <input type="checkbox" checked={yokSayilan} onChange={(e) => setYokSayilan(e.target.checked)} className="w-4 h-4 accent-[rgb(var(--yazi))]" />
          {t("liste.yokSayilanlar")}
        </label>
      </div>

      <div className="overflow-x-auto border border-cizgi rounded-sm bg-yuzey">
        <table className="w-full min-w-[820px] border-collapse text-left text-[13px]">
          <thead className="bg-yuzey-alt border-b border-cizgi text-[12px] text-soluk">
            <tr>{KOLONLAR.map(kolonBasligi)}</tr>
          </thead>
          <tbody ref={govde}>
            {satirlar.map((b, i) => {
              const n = numara.get(b.parmak_izi);
              const href = `#/bulgu?pi=${encodeURIComponent(b.parmak_izi)}`;
              return (
                <tr
                  key={b.parmak_izi}
                  onClick={(e) => {
                    if ((e.target as HTMLElement).closest("a")) return;
                    window.location.hash = href;
                  }}
                  className={`group border-b border-cizgi last:border-0 cursor-pointer hover:bg-yuzey-alt focus-within:bg-yuzey-alt ${secili === i ? "bg-yuzey-alt" : ""} ${b.yok_sayildi ? "text-soluk" : ""}`}
                >
                  <td className="px-3 py-2.5">
                    <a href={href} data-satir onFocus={() => setSecili(i)} className="inline-flex rounded-sm focus-visible:outline-offset-4" aria-label={`${n ? t("ortak.delil", { n }) : t("ortak.yokSayildi")}: ${b.parmak_izi}`}>
                      {n ? <DelilIsareti n={n} /> : <Rozet tur="notr">{t("ortak.yokSayildi")}</Rozet>}
                    </a>
                  </td>
                  <td className="px-3 py-2.5 font-mono text-[12.5px] font-semibold group-hover:underline">{b.kural}</td>
                  <td className="px-3 py-2.5 font-mono text-[12.5px]">{b.rol}</td>
                  <td className="px-3 py-2.5">{sahip(b.sahip)}</td>
                  <td className="px-3 py-2.5 font-mono text-[12.5px]">{asama(b.durum, b.sahip)}</td>
                  <td className="px-3 py-2.5"><SinifRozeti sinif={b.sinif} /></td>
                  <td className="px-3 py-2.5"><RiskRozeti risk={b.risk} /></td>
                </tr>
              );
            })}
          </tbody>
        </table>
        {!satirlar.length && (
          <div className="px-4 py-10 flex flex-col items-center gap-3 text-center">
            <p className="text-soluk">{suzgecVar ? t("liste.bos") : t("liste.temiz")}</p>
            {suzgecVar && (
              <button type="button" onClick={temizle} className="dugme">
                {t("liste.temizle")}
              </button>
            )}
          </div>
        )}
      </div>
    </section>
  );
}
