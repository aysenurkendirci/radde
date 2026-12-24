import type { ReactNode } from "react";

import { useDurum, type Sayfa } from "../durum";
import type { Hucre, Sinif } from "../tipler";
import { KARAR_ADI, RISK_ADI } from "../veri";

const NAV: { sayfa: Sayfa; ad: string; simge: string }[] = [
  { sayfa: { ad: "harita" }, ad: "Radde Haritası", simge: "▦" },
  { sayfa: { ad: "yukle" }, ad: "Rapor Yükle", simge: "⇪" },
  { sayfa: { ad: "fark" }, ad: "Sürüm Farkı", simge: "⇄" },
];

export function Yerlesim({ baslik, aciklama, sag, children }: { baslik: string; aciklama?: string; sag?: ReactNode; children: ReactNode }) {
  const { sayfa, git, rapor } = useDurum();
  return (
    <div className="min-h-screen flex flex-col lg:flex-row">
      <aside className="w-full lg:w-[220px] shrink-0 bg-birincil-kap border-b lg:border-b-0 lg:border-r border-cizgi">
        <div className="p-4 flex flex-col gap-6">
          <div className="flex items-center gap-2 border-b border-cizgi pb-3">
            <span aria-hidden className="inline-flex items-center justify-center w-7 h-7 rounded bg-birincil text-birincil-yazi font-mono text-xs font-semibold">R</span>
            <div>
              <p className="font-baslik font-semibold leading-none">Radde Panel</p>
              <p className="text-[13px] text-soluk mt-1">Statik · sunucu gerekmez</p>
            </div>
          </div>
          <nav aria-label="Ana gezinme" className="flex flex-col gap-1">
            {NAV.map((n) => {
              const etkin = sayfa.ad === n.sayfa.ad || (sayfa.ad === "bulgu" && n.sayfa.ad === "harita");
              return (
                <a
                  key={n.ad}
                  href={`#/${n.sayfa.ad}`}
                  aria-current={etkin ? "page" : undefined}
                  onClick={(e) => {
                    e.preventDefault();
                    git(n.sayfa);
                  }}
                  className={`flex items-center gap-2 px-3 py-2 rounded text-[13px] font-semibold transition-colors duration-100 ${etkin ? "bg-birincil text-birincil-yazi" : "hover:bg-yuzey"}`}
                >
                  <span aria-hidden>{n.simge}</span>
                  {n.ad}
                </a>
              );
            })}
          </nav>
          <div className="border-t border-cizgi pt-4 flex flex-col gap-2">
            <span className="text-xs font-semibold uppercase">Etkin rapor</span>
            {rapor ? (
              <div className="p-3 rounded bg-yuzey border border-cizgi flex flex-col gap-1">
                <span className="font-mono text-xs break-all">{rapor.ad}</span>
                <span className="text-[13px] text-soluk tabular-nums">
                  {tarih(rapor.rapor.tarama.baslangic)} · {(rapor.boyut / 1024).toFixed(1)} KB
                </span>
              </div>
            ) : (
              <p className="text-[13px] text-soluk">Henüz rapor yüklenmedi.</p>
            )}
          </div>
        </div>
      </aside>
      <div className="flex-1 min-w-0 flex flex-col">
        <header className="bg-yuzey border-b border-cizgi px-4 sm:px-6 py-4">
          <div className="max-w-[1200px] mx-auto flex flex-wrap items-center justify-between gap-4">
            <div className="min-w-0">
              <h1 className="font-baslik text-2xl font-bold">{baslik}</h1>
              {aciklama && <p className="text-[13px] text-soluk mt-1">{aciklama}</p>}
            </div>
            {sag}
          </div>
        </header>
        <main className="flex-1 px-4 sm:px-6 py-6">
          <div className="max-w-[1200px] mx-auto flex flex-col gap-8">{children}</div>
        </main>
      </div>
    </div>
  );
}

export function tarih(iso: string): string {
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  return d.toLocaleString("tr-TR", { dateStyle: "short", timeStyle: "short" });
}

export function Kart({ children, className = "" }: { children: ReactNode; className?: string }) {
  return <section className={`bg-yuzey border border-cizgi rounded p-4 ${className}`}>{children}</section>;
}

export function Rozet({ tur, children }: { tur: "hata" | "iyi" | "uyari" | "notr"; children: ReactNode }) {
  const renk = {
    hata: "bg-hata-kap text-hata-kap-yazi border-hata",
    iyi: "bg-iyi-kap text-iyi-kap-yazi border-iyi",
    uyari: "bg-uyari-kap text-uyari border-uyari",
    notr: "bg-yuzey text-soluk border-cizgi",
  }[tur];
  return <span className={`inline-flex items-center px-2 py-0.5 rounded-sm border text-xs font-semibold ${renk}`}>{children}</span>;
}

export function SinifRisk({ sinif, risk }: { sinif: Sinif; risk: string }) {
  return <Rozet tur={risk === "yuksek" ? "hata" : "uyari"}>{sinif} · {RISK_ADI[risk] ?? risk}</Rozet>;
}

export const SONUC_ADI: Record<string, string> = {
  uyumlu: "✅ Uyumlu",
  ihlal: "🔴",
  kisitli: "🟡 Kısıtlı",
  belirsiz: "❔ Belirsiz",
  denenemedi: "⏸ Denenemedi",
};

export function HucreIcerik({ h, sinif }: { h: Hucre; sinif?: string }) {
  const ihlal = h.sonuc === "ihlal";
  return (
    <div className="grid grid-cols-3 gap-2 items-center" title={h.aciklama}>
      <div>
        <span className="block text-xs font-semibold text-soluk">Kural</span>
        <span className="text-sm">{KARAR_ADI[h.beklenen]}</span>
      </div>
      <div>
        <span className="block text-xs font-semibold text-soluk">Gerçek</span>
        <span className={`text-sm ${ihlal ? "font-semibold text-hata" : ""}`}>{h.gercek ? KARAR_ADI[h.gercek] : "?"}</span>
      </div>
      <div>
        <span className="block text-xs font-semibold text-soluk">Sonuç</span>
        {ihlal ? <Rozet tur="hata">🔴 {sinif ?? "İhlal"}</Rozet> : <Rozet tur={h.sonuc === "uyumlu" ? "iyi" : "notr"}>{SONUC_ADI[h.sonuc]}</Rozet>}
      </div>
    </div>
  );
}

export function Secici({ etiket, deger, degisti, children }: { etiket: string; deger: string; degisti: (v: string) => void; children: ReactNode }) {
  return (
    <label className="flex flex-col gap-1 w-full sm:w-auto sm:min-w-[240px]">
      <span className="text-xs font-semibold text-soluk">{etiket}</span>
      <select value={deger} onChange={(e) => degisti(e.target.value)} className="rounded border border-cizgi bg-yuzey px-3 py-2 text-sm focus:outline focus:outline-2 focus:outline-vurgu">
        {children}
      </select>
    </label>
  );
}

export function RaporYok() {
  const { git } = useDurum();
  return (
    <Kart className="text-center">
      <p className="text-soluk">Önce bir rapor yükleyin.</p>
      <button type="button" onClick={() => git({ ad: "yukle" })} className="mt-3 px-4 py-2 rounded bg-birincil text-birincil-yazi text-[13px] font-semibold">
        Rapor yükle
      </button>
    </Kart>
  );
}
