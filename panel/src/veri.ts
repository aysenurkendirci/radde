// Rapor okuma, temel doğrulama ve özet. Tam şema doğrulaması motorda (radde/rapor.py) yapılır;
// panel, yanlış dosyada anlaşılır bir hata verecek kadar denetler.

import type { Bulgu, Hucre, Rapor, RaporUyarisi, Sinif } from "./tipler";

/** Şema hatası: message Türkçe, en İngilizce; ikisi de hatalı alanın yolunu içerir. */
export class RaporHatasi extends Error {
  constructor(
    message: string,
    readonly en: string = message,
  ) {
    super(message);
  }
}

const SINIFLAR = ["BOLA", "BFLA", "DURUM"];
const SONUCLAR = ["uyumlu", "ihlal", "kisitli", "belirsiz", "denenemedi"];
const KARARLAR = ["izinli", "yasak"];
const RISKLER = ["yuksek", "orta", "dusuk"];
const SAHIPLER = ["kendisi", "baskasi", "-"];
const METOTLAR = ["GET", "POST", "PUT", "PATCH", "DELETE"];
const YONTEMLER = ["durum_kodu", "govde_farki", "yeniden_okuma"];

// rapor.schema.json ile aynı biçimler (#59: durumsuz kaynakta aşama, kaynaksız işlemde sahip ve aşama "-").
const AD = /^[a-z][a-z0-9_]*$/;
const KURAL_ADI = /^[a-z][a-z0-9_]*\.[a-z][a-z0-9_]*$/;
const ASAMA = /^(?:[a-z][a-z0-9_]*|-)$/;
const PARMAK_IZI = /^[a-z][a-z0-9_]*\.[a-z][a-z0-9_]*\/[a-z][a-z0-9_]*\/(?:(?:kendisi|baskasi)\/(?:[a-z][a-z0-9_]*|-)|-\/-)$/;
const UC = /^(?:GET|POST|PUT|PATCH|DELETE) \//;
const GUN = /^\d{4}-\d{2}-\d{2}$/;

function nesne(d: unknown): d is Record<string, unknown> {
  return typeof d === "object" && d !== null && !Array.isArray(d);
}

const hata = (yol: string, tr: string, en: string) => new RaporHatasi(`${yol}: ${tr}`, `${yol}: ${en}`);
const eksik = (yol: string, ek = "", ekEn = ek) => hata(yol, `zorunlu alan eksik${ek}.`, `required field missing${ekEn}.`);

function metin(o: Record<string, unknown>, alan: string, yol: string): string {
  if (typeof o[alan] !== "string") throw eksik(`${yol}.${alan}`);
  return o[alan] as string;
}

function secenek(o: Record<string, unknown>, alan: string, yol: string, liste: string[]): string {
  const v = o[alan];
  const beklenen = liste.join(" | ");
  if (v === undefined) throw eksik(`${yol}.${alan}`, ` (beklenen: ${beklenen})`, ` (expected: ${beklenen})`);
  if (typeof v !== "string" || !liste.includes(v))
    throw hata(`${yol}.${alan}`, `${beklenen} olmalı, ${JSON.stringify(v)} geldi.`, `must be ${beklenen}, got ${JSON.stringify(v)}.`);
  return v;
}

function bicim(o: Record<string, unknown>, alan: string, yol: string, re: RegExp, ornek: string): string {
  const v = metin(o, alan, yol);
  if (!re.test(v))
    throw hata(`${yol}.${alan}`, `biçimi geçersiz: ${JSON.stringify(v)} (ör. ${ornek}).`, `invalid format: ${JSON.stringify(v)} (e.g. ${ornek}).`);
  return v;
}

function sayi(o: Record<string, unknown>, alan: string, yol: string, enAz: number, tam = false): number {
  const v = o[alan];
  if (typeof v !== "number" || !Number.isFinite(v)) throw eksik(`${yol}.${alan}`);
  if (v < enAz || (tam && !Number.isInteger(v)))
    throw hata(`${yol}.${alan}`, `${tam ? "tam sayı, " : ""}en az ${enAz} olmalı (${v}).`, `must be ${tam ? "an integer " : ""}≥ ${enAz} (${v}).`);
  return v;
}

function istekDenetle(i: unknown, yol: string) {
  if (!nesne(i)) throw eksik(yol);
  secenek(i, "metot", yol, METOTLAR);
  bicim(i, "yol", yol, /^\//, "/siparisler/41");
  metin(i, "kullanici", yol);
  if (i.basliklar !== undefined) {
    if (!nesne(i.basliklar)) throw hata(`${yol}.basliklar`, "nesne olmalı.", "must be an object.");
    for (const [k, v] of Object.entries(i.basliklar))
      if (typeof v !== "string") throw hata(`${yol}.basliklar.${k}`, "metin olmalı.", "must be a string.");
  }
}

/** Şema denetimi: bozuk alan raporu açmayı engeller (RaporHatasi, hatalı alanın yoluyla). */
export function raporuDogrula(veri: unknown): Rapor {
  if (!nesne(veri)) throw new RaporHatasi("Dosya bir JSON nesnesi değil.", "The file is not a JSON object.");
  if (veri.sema_surumu !== 1) {
    const g = JSON.stringify(veri.sema_surumu);
    throw new RaporHatasi(`sema_surumu: 1 bekleniyordu, ${g} geldi.`, `sema_surumu: expected 1, got ${g}.`);
  }
  const t = veri.tarama;
  if (!nesne(t)) throw eksik("tarama");
  metin(t, "hedef", "tarama");
  const baslangic = metin(t, "baslangic", "tarama");
  if (Number.isNaN(Date.parse(baslangic)))
    throw hata("tarama.baslangic", `tarih-saat değil: ${JSON.stringify(baslangic)}.`, `not a date-time: ${JSON.stringify(baslangic)}.`);
  metin(t, "motor_surumu", "tarama");
  secenek(t, "karsilastirma_yontemi", "tarama", YONTEMLER);
  for (const alan of ["openapi", "kural_dosyasi"]) if (t[alan] !== undefined) metin(t, alan, "tarama");
  if (t.sure_sn !== undefined) sayi(t, "sure_sn", "tarama", 0);
  if (t.istek_sayisi !== undefined) sayi(t, "istek_sayisi", "tarama", 0, true);
  if (t.kullanicilar !== undefined) {
    if (!nesne(t.kullanicilar)) throw hata("tarama.kullanicilar", "nesne olmalı (kullanıcı → rol).", "must be an object (user → role).");
    for (const k of Object.keys(t.kullanicilar)) bicim(t.kullanicilar, k, "tarama.kullanicilar", AD, "musteri");
  }

  if (!Array.isArray(veri.harita)) throw hata("harita", "liste olmalı.", "must be a list.");
  if (!Array.isArray(veri.bulgular)) throw hata("bulgular", "liste olmalı.", "must be a list.");

  const hucreler = new Map<string, string>();
  veri.harita.forEach((h, i) => {
    const yol = `harita[${i}]`;
    if (!nesne(h)) throw hata(yol, "nesne olmalı.", "must be an object.");
    secenek(h, "sonuc", yol, SONUCLAR);
    const kural = bicim(h, "kural", yol, KURAL_ADI, "siparis.iptal");
    const rol = bicim(h, "rol", yol, AD, "musteri");
    const sahip = secenek(h, "sahip", yol, SAHIPLER);
    const durum = bicim(h, "durum", yol, ASAMA, "odendi");
    if (sahip === "-" && durum !== "-")
      throw hata(`${yol}.durum`, 'kaynaksız işlemde (sahip "-") aşama da "-" olmalı.', 'a collection operation (sahip "-") must have durum "-".');
    secenek(h, "beklenen", yol, KARARLAR);
    if (h.gercek !== null) secenek(h, "gercek", yol, KARARLAR);
    const pi = `${kural}/${rol}/${sahip}/${durum}`;
    if (hucreler.has(pi)) throw hata(yol, `aynı hücre iki kez var (${pi}).`, `duplicate cell (${pi}).`);
    hucreler.set(pi, h.sonuc as string);
  });

  const bulgular = new Set<string>();
  veri.bulgular.forEach((b, i) => {
    const yol = `bulgular[${i}]`;
    if (!nesne(b) || typeof b.parmak_izi !== "string") throw eksik(`${yol}.parmak_izi`);
    secenek(b, "sinif", yol, SINIFLAR);
    secenek(b, "risk", yol, RISKLER);
    const pi = bicim(b, "parmak_izi", yol, PARMAK_IZI, "siparis.iptal/musteri/baskasi/kargolandi");
    const alanlar = `${metin(b, "kural", yol)}/${metin(b, "rol", yol)}/${metin(b, "sahip", yol)}/${metin(b, "durum", yol)}`;
    if (alanlar !== pi)
      throw hata(`${yol}.parmak_izi`, `kural/rol/sahip/durum alanlarıyla uyuşmuyor (${alanlar}).`, `does not match kural/rol/sahip/durum (${alanlar}).`);
    if (bulgular.has(pi)) throw hata(yol, `aynı bulgu iki kez var (${pi}).`, `duplicate finding (${pi}).`);
    bulgular.add(pi);
    secenek(b, "beklenen", yol, KARARLAR);
    secenek(b, "gercek", yol, KARARLAR);
    const k = b.kanit;
    if (!nesne(k) || !nesne(k.istek) || !nesne(k.yanit)) throw eksik(`${yol}.kanit`);
    istekDenetle(k.istek, `${yol}.kanit.istek`);
    sayi(k.yanit, "kod", `${yol}.kanit.yanit`, 100, true);
    if (k.dogrulama !== undefined) {
      if (!nesne(k.dogrulama)) throw hata(`${yol}.kanit.dogrulama`, "nesne olmalı.", "must be an object.");
      istekDenetle(k.dogrulama.istek, `${yol}.kanit.dogrulama.istek`);
      metin(k.dogrulama, "once", `${yol}.kanit.dogrulama`);
      metin(k.dogrulama, "sonra", `${yol}.kanit.dogrulama`);
    }
    if (!Array.isArray(b.en_kisa_yol)) throw eksik(`${yol}.en_kisa_yol`);
    if (!b.en_kisa_yol.length) throw hata(`${yol}.en_kisa_yol`, "boş olamaz.", "must not be empty.");
    b.en_kisa_yol.forEach((a, j) => {
      const ay = `${yol}.en_kisa_yol[${j}]`;
      if (!nesne(a)) throw hata(ay, "nesne olmalı.", "must be an object.");
      sayi(a, "sira", ay, 1, true);
      metin(a, "islem", ay);
      bicim(a, "uc", ay, UC, "POST /siparisler/{id}/iptal");
      metin(a, "kullanici", ay);
    });
    metin(b, "yeniden_uretme", yol);
    if (typeof b.yok_sayildi !== "boolean") throw eksik(`${yol}.yok_sayildi`);
    if (b.yok_sayma !== undefined) {
      const y = b.yok_sayma;
      if (!nesne(y)) throw hata(`${yol}.yok_sayma`, "nesne olmalı.", "must be an object.");
      metin(y, "gerekce", `${yol}.yok_sayma`);
      metin(y, "ekleyen", `${yol}.yok_sayma`);
      bicim(y, "tarih", `${yol}.yok_sayma`, GUN, "2026-12-24");
      if (y.bitis !== undefined) bicim(y, "bitis", `${yol}.yok_sayma`, GUN, "2027-03-01");
    }
  });
  return veri as unknown as Rapor;
}

export type { RaporUyarisi };

// radde/rapor.py ile aynı gizli bilgi kalıpları: JWT, değişken olmayan Bearer/Basic değeri, gizli başlıklar.
const JWT = /eyJ[A-Za-z0-9_-]{4,}\.[A-Za-z0-9_-]{4,}\.[A-Za-z0-9_-]*/;
const YETKI_DEGERI = /\b(?:Bearer(?=\s)|Basic(?=\s+[A-Za-z0-9+/]{8,}={0,2}(?![A-Za-z0-9+/=])))\s+(?!\$\{?TOKEN_[A-Z0-9_]+\b)(?!\*\*\*)[^\s"'`\\,;)}\]]+/i;
const GIZLI_BASLIKLAR = new Set(["cookie", "set-cookie", "proxy-authorization", "x-api-key", "x-auth-token"]);

/** Raporu açmayı engellemeyen ama bilinmesi gereken sorunlar: gizli bilgi şüphesi ve iç tutarsızlıklar. */
export function raporUyarilari(r: Rapor): RaporUyarisi[] {
  const u: RaporUyarisi[] = [];
  const gizli = (yer: string) =>
    u.push({
      tur: "gizli",
      yer,
      tr: "gizli bilgi (token, parola ya da çerez) olabilir. Bu raporu paylaşmayın.",
      en: "may contain a secret (token, password or cookie). Do not share this report.",
    });
  const gez = (d: unknown, yer: string) => {
    if (typeof d === "string") {
      if (JWT.test(d) || YETKI_DEGERI.test(d)) gizli(yer);
    } else if (Array.isArray(d)) d.forEach((x, i) => gez(x, `${yer}[${i}]`));
    else if (nesne(d))
      for (const [k, v] of Object.entries(d)) {
        if (yer.endsWith(".basliklar") && GIZLI_BASLIKLAR.has(k.toLowerCase()) && v !== "***") gizli(`${yer}.${k}`);
        else gez(v, `${yer}.${k}`);
      }
  };
  gez(r.bulgular, "bulgular");

  const kullanicilar = r.tarama.kullanicilar ?? {};
  const ihlaller = new Set(r.harita.filter((h) => h.sonuc === "ihlal").map((h) => parmakIzi(h)));
  r.bulgular.forEach((b, i) => {
    const yer = `bulgular[${i}]`;
    if (!ihlaller.has(b.parmak_izi))
      u.push({ tur: "tutarsiz", yer, tr: "haritada bu parmak izine ait ihlal hücresi yok.", en: "no violation cell with this fingerprint in harita." });
    const kimler = [b.kanit.istek.kullanici, ...b.en_kisa_yol.map((a) => a.kullanici), ...(b.kanit.dogrulama ? [b.kanit.dogrulama.istek.kullanici] : [])];
    const bilinmeyen = [...new Set(kimler.filter((k) => !(k in kullanicilar)))];
    if (Object.keys(kullanicilar).length && bilinmeyen.length)
      u.push({ tur: "tutarsiz", yer, tr: `tarama.kullanicilar içinde olmayan kullanıcı: ${bilinmeyen.join(", ")}.`, en: `user not in tarama.kullanicilar: ${bilinmeyen.join(", ")}.` });
    const rol = kullanicilar[b.kanit.istek.kullanici];
    if (rol && rol !== b.rol)
      u.push({ tur: "tutarsiz", yer, tr: `ihlal isteğini yapan ${b.kanit.istek.kullanici} (${rol}) bulgunun rolünde (${b.rol}) değil.`, en: `${b.kanit.istek.kullanici} (${rol}) made the request but the finding's role is ${b.rol}.` });
    const isaretli = b.en_kisa_yol.flatMap((a, j) => (a.ihlal ? [j] : []));
    if (isaretli.length !== 1 || isaretli[0] !== b.en_kisa_yol.length - 1)
      u.push({ tur: "tutarsiz", yer: `${yer}.en_kisa_yol`, tr: "yalnızca son adım ihlal olarak işaretlenmeli.", en: "only the last step should be marked as the violation." });
  });
  return u;
}

/** Rapordaki i. bulguya (bulgular[i]) ait uyarılar; bulgular[1] bulgular[10]'u kapsamaz. */
export function bulguUyarilari(uyarilar: RaporUyarisi[], i: number): RaporUyarisi[] {
  const p = `bulgular[${i}]`;
  return uyarilar.filter((u) => u.yer === p || u.yer.startsWith(`${p}.`) || u.yer.startsWith(`${p}[`));
}

/** ?rapor= adresi: yalnızca panelle aynı sunucudaki bir .json dosyası (panel dışarıya istek atmaz). */
export function raporAdresiDenetle(adres: string, taban: string): "yukle.hataAdresDis" | "yukle.hataAdresUzanti" | null {
  let url: URL;
  try {
    url = new URL(adres, taban);
  } catch {
    return "yukle.hataAdresDis";
  }
  if (url.origin !== new URL(taban).origin || !/^https?:$/.test(url.protocol)) return "yukle.hataAdresDis";
  if (!/\.json$/i.test(url.pathname)) return "yukle.hataAdresUzanti";
  return null;
}

/** Adres çubuğundan gelen parmak izinin biçimi (rapor.schema.json). */
export const parmakIziGecerliMi = (pi: string) => PARMAK_IZI.test(pi);

export function raporuAyristir(metin: string): Rapor {
  let veri: unknown;
  try {
    veri = JSON.parse(metin);
  } catch (e) {
    const m = (e as Error).message;
    throw new RaporHatasi(`JSON okunamadı: ${m}`, `Could not parse JSON: ${m}`);
  }
  return raporuDogrula(veri);
}

export const acikBulgular = (r: Rapor): Bulgu[] => r.bulgular.filter((b) => !b.yok_sayildi);

export function say<T extends string>(liste: T[]): Record<T, number> {
  return liste.reduce((s, x) => ({ ...s, [x]: (s[x] ?? 0) + 1 }), {} as Record<T, number>);
}

export function ozet(r: Rapor) {
  const acik = acikBulgular(r);
  const kurallar = [...new Set(r.harita.map((h) => h.kural))];
  return {
    bulgu: acik.length,
    yokSayilan: r.bulgular.length - acik.length,
    sinif: say(acik.map((b) => b.sinif)) as Partial<Record<Sinif, number>>,
    risk: say(acik.map((b) => b.risk)),
    kuralSayisi: kurallar.length,
    ihlalliKural: new Set(acik.map((b) => b.kural)).size,
    roller: [...new Set(Object.values(r.tarama.kullanicilar))],
    kuralBasina: say(acik.map((b) => b.kural)),
  };
}

/** Kural listesi: ihlal içerenler önce (ihlal sayısına göre), sonra diğerleri; rapordaki sırayla. */
export function kuralListesi(r: Rapor): { kural: string; ihlal: number; yokSayilan: number }[] {
  const sira = [...new Set(r.harita.map((h) => h.kural))];
  const acik = say(acikBulgular(r).map((b) => b.kural));
  const yok = say(r.bulgular.filter((b) => b.yok_sayildi).map((b) => b.kural));
  return sira
    .map((kural) => ({ kural, ihlal: acik[kural] ?? 0, yokSayilan: yok[kural] ?? 0 }))
    .sort((a, b) => b.ihlal - a.ihlal);
}

export function roller(r: Rapor): string[] {
  return [...new Set(r.harita.map((h) => h.rol))];
}

/** Durumsuz kaynağın tek, örtük durumu (docs/sozlesmeler.md, "Durumsuz kaynak"). */
export const DURUMSUZ = "-";

/** Kaynaksız işlemin (koleksiyon) tek, örtük sahipliği (docs/sozlesmeler.md, "Kaynaksız işlem"). */
export const SAHIPSIZ = "-";
export const TEST_SAHIPLIKLERI = ["kendisi", "baskasi"] as const;

/** Aşamanın ekranda gösterilen adı: "-" yerine açıklama (kaynaksız işlemde sahip de "-"). */
export const asamaAdi = (durum: string, sahip?: string) =>
  durum !== DURUMSUZ ? durum : sahip === SAHIPSIZ ? "kaynaksız işlem" : "durumsuz kaynak";

const SAHIP_ADLARI: Record<string, string> = {
  kendisi: "kendi kaydı",
  baskasi: "başkasının kaydı",
  [SAHIPSIZ]: "koleksiyon",
};
/** Sahipliğin ekranda gösterilen adı (küçük harfle; başlıkta ilk harfi büyütülür). */
export const sahipAdi = (s: string) => SAHIP_ADLARI[s] ?? s;
export const sahipBasligi = (s: string) => {
  const ad = sahipAdi(s);
  return ad.charAt(0).toLocaleUpperCase("tr-TR") + ad.slice(1);
};

/** Bir hücre grubunun sahiplik sütunları: kaynaksız işlemde tek sütun ("-"), diğerlerinde kendisi ve baskasi. */
export const sahiplikler = (sahipler: string[]): string[] =>
  sahipler.length > 0 && sahipler.every((s) => s === SAHIPSIZ) ? [SAHIPSIZ] : [...TEST_SAHIPLIKLERI];

/** Bir kural ve rol için harita: aşamalar (rapordaki sırayla) × sahiplik. */
export function haritaTablosu(r: Rapor, kural: string, rol: string) {
  const hucreler = r.harita.filter((h) => h.kural === kural && h.rol === rol);
  const durumlar = [...new Set(hucreler.map((h) => h.durum))];
  const durumsuz = durumlar.length === 1 && durumlar[0] === DURUMSUZ;
  const sutunlar = sahiplikler(hucreler.map((h) => h.sahip));
  const kaynaksiz = sutunlar.length === 1 && sutunlar[0] === SAHIPSIZ;
  const bul = (durum: string, sahip: string): Hucre | undefined =>
    hucreler.find((h) => h.durum === durum && h.sahip === sahip);
  // Durumsuz kaynakta ve kaynaksız işlemde tek aşama var; "ilk kırılma" anlamsız.
  const ilkKirilma = durumsuz
    ? undefined
    : durumlar.find((d) => sutunlar.some((s) => bul(d, s)?.sonuc === "ihlal"));
  return { durumlar, bul, ilkKirilma, durumsuz, sahiplikler: sutunlar, kaynaksiz };
}

export const parmakIzi = (h: Pick<Hucre, "kural" | "rol" | "sahip" | "durum">) =>
  `${h.kural}/${h.rol}/${h.sahip}/${h.durum}`;

export const RISK_ADI: Record<string, string> = { yuksek: "Yüksek", orta: "Orta", dusuk: "Düşük" };
export const KARAR_ADI: Record<string, string> = { izinli: "İzinli", yasak: "Yasak" };

/** Delil numaraları: açık bulgular rapordaki sırayla 1'den numaralanır; aynı rapor içinde her ekranda aynıdır. */
export function delilNumaralari(r: Rapor): Map<string, number> {
  return new Map(acikBulgular(r).map((b, i) => [b.parmak_izi, i + 1]));
}

/** Bir kuralın tüm rolleri tek matriste: aşamalar (rapordaki sırayla) × rol × sahiplik. */
export function kuralMatrisi(r: Rapor, kural: string) {
  const hucreler = r.harita.filter((h) => h.kural === kural);
  const roller = [...new Set(hucreler.map((h) => h.rol))];
  const durumlar = [...new Set(hucreler.map((h) => h.durum))];
  const durumsuz = durumlar.length === 1 && durumlar[0] === DURUMSUZ;
  const sutunlar = sahiplikler(hucreler.map((h) => h.sahip));
  const kaynaksiz = sutunlar.length === 1 && sutunlar[0] === SAHIPSIZ;
  const bul = (rol: string, durum: string, sahip: string): Hucre | undefined =>
    hucreler.find((h) => h.rol === rol && h.durum === durum && h.sahip === sahip);
  const ihlalVar = (d: string, rl?: string) =>
    (rl ? [rl] : roller).some((x) => sutunlar.some((s) => bul(x, d, s)?.sonuc === "ihlal"));
  // Tek aşamalı kaynakta (durumsuz ya da kaynaksız) "ilk kırılma" anlamsız.
  const ilkKirilma = durumsuz ? undefined : durumlar.find((d) => ihlalVar(d));
  const rolIlkKirilma = (rl: string) => (durumsuz ? undefined : durumlar.find((d) => ihlalVar(d, rl)));
  const ihlalSayisi = hucreler.filter((h) => h.sonuc === "ihlal").length;
  return { roller, durumlar, sahiplikler: sutunlar, bul, ilkKirilma, rolIlkKirilma, durumsuz, kaynaksiz, ihlalSayisi };
}

export const SINIF_ACIKLAMA: Record<Sinif, string> = {
  BOLA: "sahiplik",
  BFLA: "rol yetkisi",
  DURUM: "iş akışı aşaması",
};

export const SONUC_METNI: Record<string, string> = {
  uyumlu: "Uyumlu",
  ihlal: "İhlal",
  kisitli: "Kısıtlı",
  belirsiz: "Belirsiz",
  denenemedi: "Denenemedi",
};

/** Yüklenebilecek en büyük rapor (MB). Büyük taramalarda bile rapor birkaç MB'ı geçmez. */
export const EN_BUYUK_MB = 50;

/** Dosya okunmadan önceki denetim: uzantı, boş dosya, boyut. Hata yoksa null. */
export function dosyaDenetle(ad: string, boyut: number): { anahtar: "yukle.hataUzanti" | "yukle.hataBos" | "yukle.hataBoyut"; degisken: Record<string, string | number> } | null {
  if (!/\.json$/i.test(ad)) return { anahtar: "yukle.hataUzanti", degisken: { ad } };
  if (boyut === 0) return { anahtar: "yukle.hataBos", degisken: {} };
  if (boyut > EN_BUYUK_MB * 1024 * 1024)
    return { anahtar: "yukle.hataBoyut", degisken: { boyut: (boyut / 1024 / 1024).toFixed(1), mb: EN_BUYUK_MB } };
  return null;
}
