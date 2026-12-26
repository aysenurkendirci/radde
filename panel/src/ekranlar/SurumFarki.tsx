import { useMemo, useRef, useState } from "react";

import { Matris } from "../bilesenler/Matris";
import { HataKutusu, Panel, RaporYok, Rozet, SinifRozeti, Yerlesim } from "../bilesenler/ortak";
import { Simge } from "../bilesenler/simge";
import { useDil } from "../dil";
import { useDurum } from "../durum";
import { fark, tersSirada, type HucreFarki } from "../fark";
import type { Bulgu, YukluRapor } from "../tipler";
import { parmakIzi, sahiplikler } from "../veri";

function RaporYuvasi({ baslik, y, hangisi }: { baslik: string; y: YukluRapor | null; hangisi: "yeni" | "eski" }) {
  const { dosyaYukle } = useDurum();
  const { t, tarih } = useDil();
  const girdi = useRef<HTMLInputElement>(null);
  return (
    <div className={`flex items-center justify-between gap-3 px-4 py-3 min-w-0 rounded-sm border ${y ? "border-cizgi bg-yuzey" : "border-dashed border-cizgi-guclu"}`}>
      <div className="flex flex-col gap-0.5 min-w-0">
        <span className="etiket">{baslik}</span>
        {y ? (
          <>
            <span className="font-mono text-[12.5px] break-all">{y.ad}</span>
            <span className="text-[12px] text-soluk">
              {tarih(y.rapor.tarama.baslangic)} · {y.rapor.tarama.motor_surumu} · {t("ortak.bulgu", { n: y.rapor.bulgular.filter((b) => !b.yok_sayildi).length })}
            </span>
          </>
        ) : (
          <span className="text-[13px] text-soluk">{t("fark.yuklenmedi")}</span>
        )}
      </div>
      <button type="button" onClick={() => girdi.current?.click()} className={y ? "dugme" : "dugme-birincil"}>
        <Simge ad="yukle" boyut={16} />
        {y ? t("fark.degistir") : t("fark.yukle")}
        <span className="sr-only">: {baslik}</span>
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
          if (f) void dosyaYukle(f, hangisi);
          e.target.value = "";
        }}
      />
    </div>
  );
}

function FarkHucresi({ f }: { f?: HucreFarki }) {
  const { t } = useDil();
  if (!f) return <span className="block px-3 py-2.5 text-soluk">–</span>;
  const k = (x?: string | null) => (x ? t(`karar.${x}` as "karar.izinli") : "?");
  const gecis = (
    <span className="font-mono text-[12px]">
      {k(f.eski?.gercek)} <span className="text-soluk">→</span> {k(f.yeni.gercek)}
    </span>
  );
  if (f.tur === "yeni_ihlal")
    return (
      <span className="flex flex-col gap-1 px-3 py-2.5" title={parmakIzi(f.yeni)}>
        <span className="inline-flex items-center gap-1.5 font-semibold text-hata"><Simge ad="uyari" boyut={14} />{t("fark.yeniIhlal")}</span>
        {gecis}
      </span>
    );
  if (f.tur === "kapandi")
    return (
      <span className="flex flex-col gap-1 px-3 py-2.5" title={parmakIzi(f.yeni)}>
        <span className="inline-flex items-center gap-1.5 font-semibold text-iyi"><Simge ad="tamam" boyut={14} />{t("fark.kapandi")}</span>
        {gecis}
      </span>
    );
  const suren = f.yeni.sonuc === "ihlal";
  return (
    <span className="flex flex-col gap-1 px-3 py-2.5 text-soluk" title={parmakIzi(f.yeni)}>
      <span className={suren ? "text-hata font-semibold" : ""}>{suren ? t("fark.suren") : t(`sonuc.${f.yeni.sonuc}`)}</span>
      {gecis}
    </span>
  );
}

function Liste({ baslik, tur, bulgular, eski }: { baslik: string; tur: "hata" | "iyi" | "notr"; bulgular: Bulgu[]; eski?: boolean }) {
  const { t } = useDil();
  return (
    <Panel
      baslik={baslik}
      sag={<Rozet tur={bulgular.length ? tur : "notr"}>{bulgular.length}</Rozet>}
      govde="p-0"
    >
      <ul className="divide-y divide-cizgi">
        {bulgular.map((b) => (
          <li key={b.parmak_izi}>
            <a href={`#/bulgu?pi=${encodeURIComponent(b.parmak_izi)}${eski ? "&rapor=eski" : ""}`} className="group flex flex-col gap-1 px-4 py-2.5 hover:bg-yuzey-alt">
              <span className="font-mono text-[12.5px] font-semibold break-all group-hover:underline">{b.parmak_izi}</span>
              <span className="flex items-center gap-2 text-[12px] text-soluk">
                <SinifRozeti sinif={b.sinif} />
                {t(`risk.${b.risk}`)}
                {eski && ` · ${t("fark.eskiAyrinti")}`}
              </span>
            </a>
          </li>
        ))}
        {!bulgular.length && <li className="px-4 py-3 text-[13px] text-soluk">{t("ortak.yok")}</li>}
      </ul>
    </Panel>
  );
}

export function SurumFarki() {
  const { rapor, eski, yerDegistir } = useDurum();
  const { t, tarih } = useDil();
  const f = useMemo(() => (rapor && eski ? fark(eski.rapor, rapor.rapor) : null), [rapor, eski]);

  const kurallar = useMemo(() => {
    if (!f) return [];
    const sira = [...new Set(f.hucreler.map((h) => h.yeni.kural))];
    const degisim = (k: string) => f.hucreler.filter((h) => h.yeni.kural === k && (h.tur === "yeni_ihlal" || h.tur === "kapandi")).length;
    return sira.map((k) => ({ kural: k, n: degisim(k) })).sort((a, b) => b.n - a.n);
  }, [f]);

  const tersSira = !!rapor && !!eski && tersSirada(eski.rapor, rapor.rapor);
  const uyarilar: string[] = [];
  if (rapor && eski) {
    if (rapor.rapor.tarama.baslangic === eski.rapor.tarama.baslangic) uyarilar.push(t("fark.ayniRapor"));
    if (rapor.rapor.tarama.hedef !== eski.rapor.tarama.hedef)
      uyarilar.push(t("fark.farkliHedef", { eski: eski.rapor.tarama.hedef, yeni: rapor.rapor.tarama.hedef }));
  }

  return (
    <Yerlesim baslik={t("fark.baslik")} aciklama={t("fark.aciklama")}>
      <section aria-label={t("fark.baslik")} className="grid grid-cols-1 md:grid-cols-[minmax(0,1fr)_auto_minmax(0,1fr)] gap-3 items-center">
        <RaporYuvasi baslik={t("fark.eski")} y={eski} hangisi="eski" />
        <Simge ad="sag" boyut={20} className="hidden md:block text-soluk justify-self-center" />
        <RaporYuvasi baslik={t("fark.yeni")} y={rapor} hangisi="yeni" />
      </section>

      <HataKutusu />

      {tersSira && rapor && eski && (
        <div role="status" className="flex flex-wrap items-center gap-x-4 gap-y-2 text-[13px] border border-uyari/40 bg-uyari-kap text-uyari rounded-sm px-3 py-2 font-semibold">
          <span className="flex items-start gap-2 flex-1 min-w-[240px]">
            <Simge ad="uyari" boyut={16} className="mt-0.5" />
            {t("fark.eskiDahaYeni", { eski: tarih(eski.rapor.tarama.baslangic), yeni: tarih(rapor.rapor.tarama.baslangic) })}
          </span>
          <button type="button" onClick={yerDegistir} className="dugme h-8">
            <Simge ad="degistir" boyut={15} />
            {t("fark.yerDegistir")}
          </button>
        </div>
      )}

      {uyarilar.map((u) => (
        <p key={u} role="status" className="flex items-start gap-2 text-[13px] border border-uyari/40 bg-uyari-kap text-uyari rounded-sm px-3 py-2 font-semibold">
          <Simge ad="uyari" boyut={16} className="mt-0.5" />
          {u}
        </p>
      ))}

      {!rapor && <RaporYok />}
      {rapor && !eski && <p className="text-center text-soluk py-6">{t("fark.eskiGerek")}</p>}

      {f && (
        <>
          <dl className="grid grid-cols-3 border border-cizgi rounded-sm bg-yuzey divide-x divide-cizgi">
            {(
              [
                [t("fark.yeniCikan"), f.yeniCikan.length, "text-hata"],
                [t("fark.kapanan"), f.kapanan.length, "text-iyi"],
                [t("fark.suren"), f.suren.length, ""],
              ] as const
            ).map(([ad, n, renk]) => (
              <div key={ad} className="px-4 py-3 flex flex-col">
                <dt className="etiket">{ad}</dt>
                <dd className={`font-sayi font-semibold text-[32px] leading-none mt-1 ${n ? renk : "text-soluk"}`}>{n}</dd>
              </div>
            ))}
          </dl>

          <FarkMatrisi f={f} kurallar={kurallar} />

          <section aria-label={t("fark.baslik")} className="grid grid-cols-1 lg:grid-cols-3 gap-4 items-start">
            <Liste baslik={t("fark.yeniCikan")} tur="hata" bulgular={f.yeniCikan} />
            <Liste baslik={t("fark.kapanan")} tur="iyi" bulgular={f.kapanan} eski />
            <Liste baslik={t("fark.suren")} tur="notr" bulgular={f.suren} />
          </section>
        </>
      )}
    </Yerlesim>
  );
}

function FarkMatrisi({ f, kurallar }: { f: ReturnType<typeof fark>; kurallar: { kural: string; n: number }[] }) {
  const { t } = useDil();
  const [k, setK] = useState(kurallar[0]?.kural ?? "");
  const kural = kurallar.some((x) => x.kural === k) ? k : (kurallar[0]?.kural ?? "");
  const satirlar = f.hucreler.filter((h) => h.yeni.kural === kural);
  const roller = [...new Set(satirlar.map((h) => h.yeni.rol))];
  const durumlar = [...new Set(satirlar.map((h) => h.yeni.durum))];
  const sutunlar = sahiplikler(satirlar.map((h) => h.yeni.sahip));
  const bul = (rl: string, d: string, s: string) => satirlar.find((h) => h.yeni.rol === rl && h.yeni.durum === d && h.yeni.sahip === s);

  return (
    <section aria-labelledby="fark-harita" className="flex flex-col gap-3">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h2 id="fark-harita" className="text-[17px] font-semibold">{t("fark.harita")}</h2>
          <p className="text-[12.5px] text-soluk mt-0.5">{t("fark.hucreNot")}</p>
        </div>
        <label className="flex flex-col gap-1 min-w-[260px]">
          <span className="etiket">{t("harita.kuralSec")}</span>
          <select value={kural} onChange={(e) => setK(e.target.value)} className="giris font-mono">
            {kurallar.map((x) => (
              <option key={x.kural} value={x.kural}>
                {x.kural}
                {x.n ? ` · ${t("fark.degisiklik", { n: x.n })}` : ""}
              </option>
            ))}
          </select>
        </label>
      </div>
      <Matris
        baslik={`${t("fark.harita")}: ${kural}`}
        roller={roller}
        durumlar={durumlar}
        sahiplikler={sutunlar}
        hucre={(rl, d, s) => {
          const h = bul(rl, d, s);
          return { icerik: <FarkHucresi f={h} />, zemin: h?.tur === "yeni_ihlal" ? "bg-hata-kap/60" : h?.tur === "kapandi" ? "bg-iyi-kap/70" : undefined };
        }}
      />
      <div className="flex flex-wrap gap-x-5 gap-y-2 text-[12px] text-soluk">
        <span className="inline-flex items-center gap-1.5"><span aria-hidden className="w-3 h-3 rounded-[1px] bg-hata-kap border border-hata/40" />{t("fark.yeniIhlalUzun")}</span>
        <span className="inline-flex items-center gap-1.5"><span aria-hidden className="w-3 h-3 rounded-[1px] bg-iyi-kap border border-iyi/40" />{t("fark.kapandi")}</span>
        <span className="inline-flex items-center gap-1.5"><span aria-hidden className="w-3 h-3 rounded-[1px] bg-yuzey border border-cizgi" />{t("fark.degismedi")}</span>
      </div>
    </section>
  );
}
