import { useRef, useState } from "react";

import { Kart, RaporYok, Rozet, SinifRisk, Yerlesim } from "../bilesenler/ortak";
import { useDurum } from "../durum";
import type { Bulgu, Istek } from "../tipler";
import { acikBulgular, asamaAdi, KARAR_ADI } from "../veri";
import { bugun, yoksayHazirMi, yoksaySatiri } from "../yoksay";

function KopyalaDugmesi({ metin, etiket }: { metin: string; etiket: string }) {
  const [tamam, setTamam] = useState(false);
  return (
    <button
      type="button"
      disabled={!metin}
      onClick={() =>
        void navigator.clipboard.writeText(metin).then(() => {
          setTamam(true);
          setTimeout(() => setTamam(false), 1500);
        })
      }
      className="px-3 py-2 rounded border border-cizgi bg-yuzey text-[13px] font-semibold hover:bg-yuzey-alt disabled:opacity-40"
    >
      {tamam ? "Kopyalandı" : etiket}
    </button>
  );
}

function istekMetni(i: Istek): string {
  const satirlar = [`${i.metot} ${i.yol} HTTP/1.1`];
  for (const [k, v] of Object.entries(i.basliklar ?? {})) satirlar.push(`${k}: ${v}`);
  if (i.govde !== undefined) satirlar.push("", JSON.stringify(i.govde, null, 2));
  return satirlar.join("\n");
}

const sahipAdi = (s: string) => (s === "kendisi" ? "kendi kaydı" : "başkasının kaydı");

function YanlisAlarm({ bulgu, kapat }: { bulgu: Bulgu; kapat: () => void }) {
  const [gerekce, setGerekce] = useState("");
  const [ekleyen, setEkleyen] = useState("");
  const [bitis, setBitis] = useState("");
  const hazir = yoksayHazirMi({ gerekce, ekleyen });
  const satir = hazir ? yoksaySatiri({ parmakIzi: bulgu.parmak_izi, gerekce, ekleyen, tarih: bugun(), bitis: bitis || undefined }) : "";
  const indir = () => {
    const url = URL.createObjectURL(new Blob([satir], { type: "text/yaml" }));
    const a = Object.assign(document.createElement("a"), { href: url, download: "radde-yoksay-satir.yaml" });
    a.click();
    URL.revokeObjectURL(url);
  };
  return (
    <div className="flex flex-col gap-3">
      <p className="text-[13px] text-soluk">
        Üretilen satırı projenizdeki <span className="font-mono">.radde-yoksay.yaml</span> dosyasına ekleyin. Komut satırından da eklenebilir:{" "}
        <span className="font-mono break-all">radde yoksay {bulgu.parmak_izi} --gerekce "..."</span>
      </p>
      <label className="flex flex-col gap-1 text-xs font-semibold text-soluk">
        <span>Gerekçe <span className="text-hata">(zorunlu)</span></span>
        <textarea autoFocus rows={3} value={gerekce} onChange={(e) => setGerekce(e.target.value)} className="rounded border border-cizgi bg-yuzey p-2 text-sm text-yazi font-normal" />
      </label>
      <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
        <label className="flex flex-col gap-1 text-xs font-semibold text-soluk">
          <span>Ekleyen <span className="text-hata">(zorunlu)</span></span>
          <input value={ekleyen} onChange={(e) => setEkleyen(e.target.value)} className="rounded border border-cizgi bg-yuzey px-2 py-1 text-sm text-yazi font-normal" />
        </label>
        <label className="flex flex-col gap-1 text-xs font-semibold text-soluk">
          Bitiş tarihi (isteğe bağlı)
          <input type="date" value={bitis} onChange={(e) => setBitis(e.target.value)} className="rounded border border-cizgi bg-yuzey px-2 py-1 text-sm text-yazi font-normal" />
        </label>
      </div>
      <pre className="bg-yuzey-alt border border-cizgi rounded p-3 font-mono text-xs overflow-x-auto">{satir || "# Gerekçe ve ekleyen yazılınca satır burada oluşur."}</pre>
      <div className="flex flex-wrap justify-end gap-2">
        <button type="button" onClick={kapat} className="px-3 py-2 rounded text-[13px] font-semibold">Kapat</button>
        <button type="button" disabled={!hazir} onClick={indir} className="px-3 py-2 rounded border border-cizgi bg-yuzey text-[13px] font-semibold disabled:opacity-40">
          Satırı ayrı dosya olarak indir
        </button>
        <KopyalaDugmesi metin={satir} etiket="Satırı kopyala" />
      </div>
    </div>
  );
}

export function BulguAyrintisi({ parmakIzi, eski }: { parmakIzi: string; eski?: boolean }) {
  const durum = useDurum();
  const pencere = useRef<HTMLDialogElement>(null);
  const [acik, setAcik] = useState(false);
  const kaynak = eski ? durum.eski : durum.rapor;
  if (!kaynak) {
    return (
      <Yerlesim baslik="Bulgu Ayrıntısı">
        <RaporYok />
      </Yerlesim>
    );
  }
  const liste = acikBulgular(kaynak.rapor);
  const b = kaynak.rapor.bulgular.find((x) => x.parmak_izi === parmakIzi);
  if (!b) {
    return (
      <Yerlesim baslik="Bulgu Ayrıntısı">
        <Kart>Raporda bu parmak izine sahip bulgu yok: <span className="font-mono break-all">{parmakIzi}</span></Kart>
      </Yerlesim>
    );
  }
  const sira = liste.findIndex((x) => x.parmak_izi === b.parmak_izi);
  const onceki = sira > 0 ? liste[sira - 1] : undefined;
  const sonraki = sira >= 0 && sira < liste.length - 1 ? liste[sira + 1] : undefined;
  const sahibi = b.en_kisa_yol[0]?.kullanici;
  const ac = () => {
    setAcik(true);
    pencere.current?.showModal();
  };
  const bag = (x?: Bulgu) => (x ? `#/bulgu?pi=${encodeURIComponent(x.parmak_izi)}` : undefined);
  const { istek, yanit, dogrulama } = b.kanit;

  return (
    <Yerlesim
      baslik={b.kural}
      aciklama={`Parmak izi: ${b.parmak_izi}`}
      sag={
        <div className="flex flex-wrap items-center gap-2">
          <SinifRisk sinif={b.sinif} risk={b.risk} />
          {b.yok_sayildi && <Rozet tur="notr">Yok sayıldı</Rozet>}
          {!b.yok_sayildi && (
            <button type="button" onClick={ac} className="px-4 py-2 rounded border border-cizgi bg-yuzey text-[13px] font-semibold hover:bg-yuzey-alt">
              ⚑ Yanlış alarm olarak işaretle
            </button>
          )}
        </div>
      }
    >
      <div className="flex flex-wrap items-center justify-between gap-2 -mt-4">
        <button type="button" onClick={() => history.back()} className="text-xs font-semibold text-vurgu hover:underline">← Geri dön</button>
        {sira >= 0 && (
          <nav aria-label="Bulgular arasında geçiş" className="flex items-center gap-2 text-xs font-semibold">
            <a href={bag(onceki)} aria-disabled={!onceki} className={`px-2 py-1 rounded border border-cizgi ${onceki ? "hover:bg-yuzey-alt" : "opacity-40 pointer-events-none"}`}>‹ Önceki</a>
            <span className="text-soluk tabular-nums">{sira + 1} / {liste.length}</span>
            <a href={bag(sonraki)} aria-disabled={!sonraki} className={`px-2 py-1 rounded border border-cizgi ${sonraki ? "hover:bg-yuzey-alt" : "opacity-40 pointer-events-none"}`}>Sonraki ›</a>
          </nav>
        )}
      </div>

      {b.yok_sayma && (
        <Kart>
          <h2 className="font-semibold">Yok sayıldı</h2>
          <p className="text-[13px] text-soluk mt-1">
            {b.yok_sayma.gerekce} — {b.yok_sayma.ekleyen}, {b.yok_sayma.tarih}
            {b.yok_sayma.bitis ? ` (bitiş ${b.yok_sayma.bitis})` : ""}
          </p>
        </Kart>
      )}

      <section aria-label="Kural ve en kısa yol" className="grid grid-cols-1 lg:grid-cols-3 gap-4">
        <Kart>
          <h2 className="text-xs font-semibold text-soluk uppercase mb-2">Kural ve gerçek</h2>
          <dl className="flex flex-col gap-1 text-[13px]">
            {[
              ["Rol", b.rol],
              ["İsteği yapan", istek.kullanici],
              ["Kaydın sahibi", `${sahibi ?? "?"} (${b.sahip})`],
              ["Aşama", asamaAdi(b.durum)],
              ["Kural", KARAR_ADI[b.beklenen]],
              ["Gerçek", `${KARAR_ADI[b.gercek]}${dogrulama ? " · yeniden okumayla doğrulandı" : ""}`],
            ].map(([k, v]) => (
              <div key={k} className="flex flex-wrap justify-between gap-2 border-b border-yuzey-alt pb-1 last:border-0">
                <dt className="text-soluk">{k}</dt>
                <dd className={`font-mono text-xs ${k === "Gerçek" ? "text-hata font-semibold" : ""}`}>{v}</dd>
              </div>
            ))}
          </dl>
          <p className="mt-2 p-2 rounded bg-yuzey-alt text-[13px] text-soluk">
            <strong className="text-yazi">Neden {b.sinif}?</strong>{" "}
            {b.sinif === "BFLA" && `'${b.rol}' rolü bu işlemi hiçbir koşulda yapamaz.`}
            {b.sinif === "BOLA" && `İşlem ${sahipAdi(b.sahip)} üzerinde yapıldı; rol başkasının kaydına hiçbir aşamada erişemez.`}
            {b.sinif === "DURUM" && `Rol ve sahiplik uygun, ama '${b.durum}' aşamasında işlem yasak.`} Öncelik (K-04): BFLA → BOLA → DURUM.
          </p>
        </Kart>
        <Kart className="lg:col-span-2">
          <h2 className="font-baslik font-semibold">En kısa ihlal yolu</h2>
          <p className="text-[13px] text-soluk mt-1">Açığa götüren en az adım ve her adımı yapan kullanıcı:</p>
          <ol className="flex flex-wrap items-center gap-2 mt-3">
            {b.en_kisa_yol.map((a, i) => (
              <li key={a.sira} className="flex items-center gap-2">
                {i > 0 && <span aria-hidden className="text-soluk">→</span>}
                <span className={`px-3 py-2 rounded border flex flex-col ${a.ihlal ? "bg-hata-kap border-hata text-hata-kap-yazi" : "bg-yuzey-alt border-cizgi"}`}>
                  <span className="font-mono text-xs font-semibold">{a.sira}. {a.islem}{a.ihlal ? " 🔴" : ""}</span>
                  <span className="text-[13px] opacity-80">{a.kullanici}</span>
                </span>
              </li>
            ))}
          </ol>
        </Kart>
      </section>

      <section aria-labelledby="kanit" className="flex flex-col gap-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2 id="kanit" className="font-baslik text-lg font-semibold">Kanıt</h2>
          <span className="text-[13px] text-soluk">Token'lar raporda hiç yer almaz; yerlerinde değişken adı yazılır.</span>
        </div>
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
          <Kart className="min-w-0">
            <h3 className="font-semibold border-b border-cizgi pb-2 mb-2">1. İhlal isteği <span className="text-[13px] font-normal text-soluk">{istek.kullanici}</span></h3>
            <pre className="bg-yuzey-alt border border-cizgi rounded p-3 font-mono text-xs overflow-x-auto">{istekMetni(istek)}</pre>
          </Kart>
          <Kart className="min-w-0">
            <h3 className="font-semibold border-b border-cizgi pb-2 mb-2">2. Yanıt <span className="font-mono text-[13px] font-normal">{yanit.kod}</span></h3>
            <pre className="bg-yuzey-alt border border-cizgi rounded p-3 font-mono text-xs overflow-x-auto">{JSON.stringify(yanit.govde ?? null, null, 2)}</pre>
          </Kart>
          <Kart className={`min-w-0 ${dogrulama ? "border-hata" : ""}`}>
            <h3 className="font-semibold border-b border-cizgi pb-2 mb-2">3. Doğrulama (yeniden okuma) {dogrulama && <span className="text-[13px] font-normal text-soluk">{dogrulama.istek.kullanici}</span>}</h3>
            {dogrulama ? (
              <>
                <pre className="bg-yuzey-alt border border-cizgi rounded p-3 font-mono text-xs overflow-x-auto">{`${istekMetni(dogrulama.istek)}\n\n→ "durum": "${dogrulama.once}"  (önce)\n→ "durum": "${dogrulama.sonra}" (sonra)`}</pre>
                <p className="text-[13px] text-hata font-semibold mt-2">Kaydın durumu gerçekten değişti: işlem uygulandı.</p>
              </>
            ) : (
              <p className="text-[13px] text-soluk">Okuma işlemi ya da durumu değiştirmeyen işlem: karar yanıt ve gövde karşılaştırmasına dayanıyor.</p>
            )}
          </Kart>
        </div>
      </section>

      <Kart>
        <header className="flex flex-wrap items-center justify-between gap-2 border-b border-cizgi pb-2 mb-3">
          <div>
            <h2 className="font-baslik font-semibold">Yeniden üretme komutu</h2>
            <p className="text-[13px] text-soluk">Gerekenler: curl, jq. Önce HEDEF ve TOKEN_&lt;KULLANICI&gt; değişkenlerini tanımlayın.</p>
          </div>
          <KopyalaDugmesi metin={b.yeniden_uretme} etiket="Komutu kopyala" />
        </header>
        <pre className="bg-yuzey-alt border border-cizgi rounded p-3 font-mono text-xs overflow-x-auto">{b.yeniden_uretme}</pre>
      </Kart>

      <dialog
        ref={pencere}
        onClose={() => setAcik(false)}
        aria-labelledby="ya-baslik"
        className="rounded border border-cizgi bg-yuzey text-yazi p-0 w-[calc(100%-32px)] max-w-lg backdrop:bg-black/40"
      >
        <div className="p-4 flex flex-col gap-3">
          <h2 id="ya-baslik" className="font-baslik font-semibold">Yanlış alarm olarak işaretle</h2>
          {acik && <YanlisAlarm bulgu={b} kapat={() => pencere.current?.close()} />}
        </div>
      </dialog>
    </Yerlesim>
  );
}
