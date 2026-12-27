// Uygulama durumu: etkin rapor, sürüm farkı için eski rapor ve basit hash yönlendirme.

import { createContext, useCallback, useContext, useEffect, useState, type ReactNode } from "react";

import type { YukluRapor } from "./tipler";
import type { Anahtar } from "./dil";
import { ORNEK_AD, ORNEK_METIN } from "./ornek";
import { dosyaDenetle, raporAdresiDenetle, RaporHatasi, raporuAyristir, raporUyarilari } from "./veri";

/** Yükleme hatası: ya sözlük anahtarı ya da şema hatasının iki dilli metni. */
export interface YuklemeHatasi {
  ad: string;
  anahtar?: Anahtar;
  degisken?: Record<string, string | number>;
  tr?: string;
  en?: string;
}

export type Sayfa =
  | { ad: "yukle" }
  | { ad: "harita"; kural?: string }
  | { ad: "bulgu"; parmakIzi: string; eski?: boolean }
  | { ad: "fark" };

export function hashCoz(hash: string): Sayfa {
  const [yol, sorgu = ""] = hash.replace(/^#\/?/, "").split("?");
  const p = new URLSearchParams(sorgu);
  if (yol === "harita") return p.get("kural") ? { ad: "harita", kural: p.get("kural")! } : { ad: "harita" };
  if (yol === "fark") return { ad: "fark" };
  if (yol === "bulgu" && p.get("pi")) return { ad: "bulgu", parmakIzi: p.get("pi")!, eski: p.get("rapor") === "eski" };
  return { ad: "yukle" };
}

export function hashUret(s: Sayfa): string {
  if (s.ad === "harita" && s.kural) return `#/harita?kural=${encodeURIComponent(s.kural)}`;
  if (s.ad === "bulgu") return `#/bulgu?pi=${encodeURIComponent(s.parmakIzi)}${s.eski ? "&rapor=eski" : ""}`;
  return `#/${s.ad}`;
}

export type Tema = "sistem" | "acik" | "koyu";

function kayitliTema(): Tema {
  try {
    const t = localStorage.getItem("radde-tema");
    return t === "acik" || t === "koyu" ? t : "sistem";
  } catch {
    return "sistem";
  }
}

// Rehber bir kez kendiliğinden açılır; kapatılınca (atla, Esc, bitir) bir daha açılmaz, yan panelden yeniden açılır.
const REHBER_ANAHTARI = "radde-rehber-v1";

function rehberGorulduMu(): boolean {
  try {
    return localStorage.getItem(REHBER_ANAHTARI) === "goruldu";
  } catch {
    return false;
  }
}

interface Durum {
  tema: Tema;
  temaSec: (t: Tema) => void;
  rapor: YukluRapor | null;
  eski: YukluRapor | null;
  yukleniyor: boolean;
  hata: YuklemeHatasi | null;
  sayfa: Sayfa;
  git: (s: Sayfa) => void;
  dosyaYukle: (dosya: File, hangisi?: "yeni" | "eski") => Promise<void>;
  metinYukle: (metin: string, ad: string, hangisi?: "yeni" | "eski") => void;
  ornekYukle: () => void;
  /** Sürüm farkında eski ve yeni raporun yerini değiştirir. */
  yerDegistir: () => void;
  rehber: boolean;
  rehberAc: () => void;
  rehberKapat: () => void;
}

const Baglam = createContext<Durum | null>(null);

export function DurumSaglayici({ children }: { children: ReactNode }) {
  const [rapor, setRapor] = useState<YukluRapor | null>(null);
  const [eski, setEski] = useState<YukluRapor | null>(null);
  // ?rapor=yol: statik barındırmada rapor adresle açılır. Adres açılışta bir kez denetlenir; sonucu ilk
  // duruma yazılır, aşağıdaki etki yalnızca geçerli adresi indirir (etkide eşzamanlı setState yok).
  const [acilisRaporu] = useState(() => {
    const adres = new URLSearchParams(window.location.search).get("rapor");
    return adres ? { adres, sorun: raporAdresiDenetle(adres, window.location.href) } : null;
  });
  const [yukleniyor, setYukleniyor] = useState(() => acilisRaporu !== null && !acilisRaporu.sorun);
  const [hata, setHata] = useState<YuklemeHatasi | null>(() =>
    acilisRaporu?.sorun
      ? { ad: acilisRaporu.adres, anahtar: acilisRaporu.sorun, degisken: { adres: acilisRaporu.adres } }
      : null,
  );
  const [sayfa, setSayfa] = useState<Sayfa>(() => hashCoz(window.location.hash));
  const [tema, setTema] = useState<Tema>(kayitliTema);
  const [rehber, setRehber] = useState(() => !rehberGorulduMu());

  // Tema <html data-tema> ile uygulanır; "sistem" seçiliyken işletim sistemi tercihi izlenir.
  useEffect(() => {
    const mq = window.matchMedia("(prefers-color-scheme: dark)");
    const uygula = () => {
      const koyu = tema === "sistem" ? mq.matches : tema === "koyu";
      document.documentElement.dataset.tema = koyu ? "koyu" : "acik";
    };
    uygula();
    try {
      if (tema === "sistem") localStorage.removeItem("radde-tema");
      else localStorage.setItem("radde-tema", tema);
    } catch {
      /* depolama kapalıysa seçim yalnızca bu oturumda geçerli */
    }
    mq.addEventListener("change", uygula);
    return () => mq.removeEventListener("change", uygula);
  }, [tema]);

  useEffect(() => {
    const dinle = () => setSayfa(hashCoz(window.location.hash));
    window.addEventListener("hashchange", dinle);
    return () => window.removeEventListener("hashchange", dinle);
  }, []);

  const git = useCallback((s: Sayfa) => {
    window.location.hash = hashUret(s);
  }, []);

  const metinYukle = useCallback((metin: string, ad: string, hangisi: "yeni" | "eski" = "yeni") => {
    try {
      const r = raporuAyristir(metin);
      const y: YukluRapor = { rapor: r, ad, boyut: new Blob([metin]).size, uyarilar: raporUyarilari(r) };
      if (hangisi === "eski") setEski(y);
      else setRapor(y);
      setHata(null);
    } catch (e) {
      const m = (e as Error).message;
      setHata({ ad, tr: m, en: e instanceof RaporHatasi ? e.en : m });
    }
  }, []);

  const dosyaYukle = useCallback(
    async (dosya: File, hangisi: "yeni" | "eski" = "yeni") => {
      const sorun = dosyaDenetle(dosya.name, dosya.size);
      if (sorun) {
        setHata({ ad: dosya.name, ...sorun });
        return;
      }
      setYukleniyor(true);
      try {
        metinYukle(await dosya.text(), dosya.name, hangisi);
      } finally {
        setYukleniyor(false);
      }
    },
    [metinYukle],
  );

  const ornekYukle = useCallback(() => metinYukle(ORNEK_METIN, ORNEK_AD), [metinYukle]);

  const yerDegistir = useCallback(() => {
    setRapor(eski);
    setEski(rapor);
  }, [rapor, eski]);

  const rehberAc = useCallback(() => setRehber(true), []);
  const rehberKapat = useCallback(() => {
    setRehber(false);
    try {
      localStorage.setItem(REHBER_ANAHTARI, "goruldu");
    } catch {
      /* depolama kapalıysa rehber sonraki açılışta yine gelir */
    }
  }, []);

  // Yalnızca panelle aynı sunucudaki .json dosyası okunur (denetim yukarıda, acilisRaporu).
  useEffect(() => {
    if (!acilisRaporu || acilisRaporu.sorun) return;
    const { adres } = acilisRaporu;
    fetch(adres)
      .then((r) => {
        if (!r.ok) throw new Error(`${r.status} ${r.statusText}`);
        return r.text();
      })
      .then((metin) => metinYukle(metin, adres))
      .catch((e: Error) => setHata({ ad: adres, anahtar: "yukle.hataAdres", degisken: { adres, neden: e.message } }))
      .finally(() => setYukleniyor(false));
  }, [acilisRaporu, metinYukle]);

  return (
    <Baglam.Provider
      value={{ tema, temaSec: setTema, rapor, eski, yukleniyor, hata, sayfa, git, dosyaYukle, metinYukle, ornekYukle, yerDegistir, rehber, rehberAc, rehberKapat }}
    >
      {children}
    </Baglam.Provider>
  );
}

export function useDurum(): Durum {
  const d = useContext(Baglam);
  if (!d) throw new Error("DurumSaglayici yok");
  return d;
}
