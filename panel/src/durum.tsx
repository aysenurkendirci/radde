// Uygulama durumu: etkin rapor, sürüm farkı için eski rapor ve basit hash yönlendirme.

import { createContext, useCallback, useContext, useEffect, useState, type ReactNode } from "react";

import type { YukluRapor } from "./tipler";
import { raporuAyristir } from "./veri";

export type Sayfa =
  | { ad: "yukle" }
  | { ad: "harita" }
  | { ad: "bulgu"; parmakIzi: string; eski?: boolean }
  | { ad: "fark" };

export function hashCoz(hash: string): Sayfa {
  const [yol, sorgu = ""] = hash.replace(/^#\/?/, "").split("?");
  const p = new URLSearchParams(sorgu);
  if (yol === "harita") return { ad: "harita" };
  if (yol === "fark") return { ad: "fark" };
  if (yol === "bulgu" && p.get("pi")) return { ad: "bulgu", parmakIzi: p.get("pi")!, eski: p.get("rapor") === "eski" };
  return { ad: "yukle" };
}

export function hashUret(s: Sayfa): string {
  if (s.ad === "bulgu") return `#/bulgu?pi=${encodeURIComponent(s.parmakIzi)}${s.eski ? "&rapor=eski" : ""}`;
  return `#/${s.ad}`;
}

interface Durum {
  rapor: YukluRapor | null;
  eski: YukluRapor | null;
  yukleniyor: boolean;
  hata: string | null;
  sayfa: Sayfa;
  git: (s: Sayfa) => void;
  dosyaYukle: (dosya: File, hangisi?: "yeni" | "eski") => Promise<void>;
  metinYukle: (metin: string, ad: string, hangisi?: "yeni" | "eski") => void;
}

const Baglam = createContext<Durum | null>(null);

export function DurumSaglayici({ children }: { children: ReactNode }) {
  const [rapor, setRapor] = useState<YukluRapor | null>(null);
  const [eski, setEski] = useState<YukluRapor | null>(null);
  const [yukleniyor, setYukleniyor] = useState(false);
  const [hata, setHata] = useState<string | null>(null);
  const [sayfa, setSayfa] = useState<Sayfa>(() => hashCoz(window.location.hash));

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
      const y = { rapor: raporuAyristir(metin), ad, boyut: new Blob([metin]).size };
      if (hangisi === "eski") setEski(y);
      else setRapor(y);
      setHata(null);
    } catch (e) {
      setHata(`${ad}: ${(e as Error).message}`);
    }
  }, []);

  const dosyaYukle = useCallback(
    async (dosya: File, hangisi: "yeni" | "eski" = "yeni") => {
      setYukleniyor(true);
      try {
        metinYukle(await dosya.text(), dosya.name, hangisi);
      } finally {
        setYukleniyor(false);
      }
    },
    [metinYukle],
  );

  // ?rapor=yol: statik barındırmada rapor adresle açılır (panelle aynı sunucuda olmalı).
  useEffect(() => {
    const adres = new URLSearchParams(window.location.search).get("rapor");
    if (!adres) return;
    setYukleniyor(true);
    fetch(adres)
      .then((r) => {
        if (!r.ok) throw new Error(`${r.status} ${r.statusText}`);
        return r.text();
      })
      .then((metin) => metinYukle(metin, adres))
      .catch((e) => setHata(`${adres} okunamadı (${e.message}). Dosya panelle aynı sunucuda mı?`))
      .finally(() => setYukleniyor(false));
  }, [metinYukle]);

  return (
    <Baglam.Provider value={{ rapor, eski, yukleniyor, hata, sayfa, git, dosyaYukle, metinYukle }}>
      {children}
    </Baglam.Provider>
  );
}

export function useDurum(): Durum {
  const d = useContext(Baglam);
  if (!d) throw new Error("DurumSaglayici yok");
  return d;
}
