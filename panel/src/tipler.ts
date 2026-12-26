// rapor.json tipleri. Kaynak: radde/rapor.schema.json (docs/sozlesmeler.md).

export type Karar = "izinli" | "yasak";
export type Sonuc = "uyumlu" | "ihlal" | "kisitli" | "belirsiz" | "denenemedi";
export type Sinif = "BOLA" | "BFLA" | "DURUM";
export type Risk = "yuksek" | "orta" | "dusuk";
// "-": kaynaksız işlem (koleksiyon), kayıt ve sahiplik yok (docs/sozlesmeler.md, "Kaynaksız işlem").
export type Sahip = "kendisi" | "baskasi" | "-";

export interface Istek {
  metot: string;
  yol: string;
  kullanici: string;
  basliklar?: Record<string, string>;
  govde?: unknown;
}

export interface Hucre {
  kural: string;
  rol: string;
  sahip: Sahip;
  durum: string;
  beklenen: Karar;
  gercek: Karar | null;
  sonuc: Sonuc;
  aciklama?: string;
}

export interface YolAdimi {
  sira: number;
  islem: string;
  uc: string;
  kullanici: string;
  ihlal?: boolean;
}

export interface YokSayma {
  gerekce: string;
  ekleyen: string;
  tarih: string;
  bitis?: string;
}

export interface Bulgu {
  parmak_izi: string;
  sinif: Sinif;
  risk: Risk;
  kural: string;
  rol: string;
  sahip: Sahip;
  durum: string;
  beklenen: Karar;
  gercek: Karar;
  kanit: {
    istek: Istek;
    yanit: { kod: number; govde?: unknown };
    dogrulama?: { istek: Istek; once: string; sonra: string };
  };
  en_kisa_yol: YolAdimi[];
  yeniden_uretme: string;
  yok_sayildi: boolean;
  yok_sayma?: YokSayma;
}

export interface Rapor {
  sema_surumu: 1;
  tarama: {
    hedef: string;
    openapi: string;
    kural_dosyasi: string;
    baslangic: string;
    sure_sn: number;
    istek_sayisi: number;
    motor_surumu: string;
    karsilastirma_yontemi: string;
    kullanicilar: Record<string, string>;
  };
  harita: Hucre[];
  bulgular: Bulgu[];
}

/** Raporu açmayı engellemeyen sorun: gizli bilgi şüphesi ya da alanlar arası tutarsızlık. */
export interface RaporUyarisi {
  tur: "gizli" | "tutarsiz";
  yer: string;
  tr: string;
  en: string;
}

export interface YukluRapor {
  rapor: Rapor;
  ad: string;
  boyut: number;
  uyarilar: RaporUyarisi[];
}
