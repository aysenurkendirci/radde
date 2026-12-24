import { useMemo, useState, type DragEvent } from "react";

import ornekJson from "../../../ornekler/rapor-ornek.json";
import { Kart, Rozet, SinifRisk, Yerlesim, tarih } from "../bilesenler/ortak";
import { useDurum } from "../durum";
import { ozet, RISK_ADI } from "../veri";

export function RaporYukleme() {
  const { rapor, yukleniyor, hata, dosyaYukle, metinYukle, git } = useDurum();
  const [suruklen, setSuruklen] = useState(false);
  const [sinif, setSinif] = useState("");
  const [risk, setRisk] = useState("");

  const birak = (e: DragEvent) => {
    e.preventDefault();
    setSuruklen(false);
    const dosya = e.dataTransfer.files[0];
    if (dosya) void dosyaYukle(dosya);
  };
  const o = useMemo(() => (rapor ? ozet(rapor.rapor) : null), [rapor]);
  const bulgular = (rapor?.rapor.bulgular ?? []).filter((b) => (!sinif || b.sinif === sinif) && (!risk || b.risk === risk));

  return (
    <Yerlesim
      baslik="Rapor Yükleme ve Özet"
      aciklama="Motorun ürettiği rapor.json dosyasını sürükleyip bırakın ya da adrese ?rapor= ekleyin."
      sag={
        <button
          type="button"
          disabled={!rapor}
          onClick={() => git({ ad: "harita" })}
          className="px-4 py-2 rounded bg-birincil text-birincil-yazi text-[13px] font-semibold disabled:opacity-40"
        >
          Haritaya geç
        </button>
      }
    >
      <section aria-label="Rapor yükleme yöntemleri" className="grid grid-cols-1 lg:grid-cols-3 gap-4">
        <div
          onDragOver={(e) => {
            e.preventDefault();
            setSuruklen(true);
          }}
          onDragLeave={() => setSuruklen(false)}
          onDrop={birak}
          className={`lg:col-span-2 bg-yuzey border border-dashed rounded p-6 flex flex-col items-center text-center gap-3 ${suruklen ? "border-vurgu bg-birincil-kap" : "border-soluk"}`}
        >
          <span aria-hidden className="text-3xl text-vurgu">⇪</span>
          <div>
            <h2 className="font-baslik font-semibold">rapor.json dosyasını buraya sürükleyip bırakın</h2>
            <p className="text-[13px] text-soluk mt-1">Dosya tarayıcıda okunur, hiçbir sunucuya gönderilmez.</p>
          </div>
          <div className="flex flex-wrap justify-center gap-2">
            <label className="cursor-pointer px-4 py-2 rounded bg-birincil text-birincil-yazi text-[13px] font-semibold focus-within:outline focus-within:outline-2 focus-within:outline-vurgu">
              Dosya seç
              <input type="file" accept=".json,application/json" className="sr-only" onChange={(e) => e.target.files?.[0] && void dosyaYukle(e.target.files[0])} />
            </label>
            <button
              type="button"
              onClick={() => metinYukle(JSON.stringify(ornekJson), "ornekler/rapor-ornek.json")}
              className="px-4 py-2 rounded bg-yuzey border border-cizgi text-[13px] font-semibold hover:bg-yuzey-alt"
            >
              Örnek raporu yükle
            </button>
          </div>
        </div>
        <Kart>
          <h2 className="font-baslik font-semibold">Adresle açma</h2>
          <p className="text-[13px] text-soluk mt-2">Panel statik barındırılıyorsa rapor, adres parametresiyle açılır. Dosya panelle aynı sunucuda olmalıdır.</p>
          <code className="block mt-3 rounded border border-cizgi bg-yuzey-alt font-mono text-xs px-3 py-2 break-all">?rapor=raporlar/rapor.json</code>
        </Kart>
      </section>

      {yukleniyor && (
        <Kart>
          <p role="status" className="font-semibold">Rapor okunuyor…</p>
        </Kart>
      )}
      {hata && (
        <section role="alert" className="bg-hata-kap border border-hata rounded p-4 text-hata-kap-yazi">
          <h2 className="font-baslik font-semibold">Bu dosya Radde rapor şemasına uymuyor</h2>
          <code className="block mt-2 rounded bg-yuzey border border-hata font-mono text-xs px-3 py-2 text-yazi break-all">{hata}</code>
          <p className="text-[13px] mt-2">Dosyanın <span className="font-mono">radde tara</span> ile üretildiğinden emin olun.</p>
        </section>
      )}
      {!rapor && !hata && !yukleniyor && <p className="text-center text-soluk">Özet, rapor yüklendikten sonra burada görünür.</p>}

      {rapor && o && (
        <>
          <section aria-labelledby="ozet" className="flex flex-col gap-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h2 id="ozet" className="font-baslik text-lg font-semibold">Tarama özeti</h2>
              <Rozet tur="iyi">✓ Rapor geçerli</Rozet>
            </div>
            <dl className="bg-yuzey border border-cizgi rounded p-4 grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
              {[
                ["Hedef", rapor.rapor.tarama.hedef],
                ["Tarama zamanı", tarih(rapor.rapor.tarama.baslangic)],
                ["Motor", `${rapor.rapor.tarama.motor_surumu} · ${rapor.rapor.tarama.karsilastirma_yontemi}`],
                ["Kural dosyası", rapor.rapor.tarama.kural_dosyasi || "-"],
              ].map(([k, v]) => (
                <div key={k} className="min-w-0">
                  <dt className="text-xs font-semibold text-soluk uppercase">{k}</dt>
                  <dd className="font-mono text-xs break-all">{v}</dd>
                </div>
              ))}
            </dl>
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
              <Kart>
                <span className="text-xs font-semibold text-soluk uppercase">Toplam bulgu</span>
                <p className="font-baslik text-2xl font-bold text-hata tabular-nums">{o.bulgu}</p>
                <p className="text-[13px] text-soluk">
                  {Object.entries(o.risk).map(([k, v]) => `${v} ${RISK_ADI[k]}`).join(" · ") || "-"}
                  {o.yokSayilan ? ` · ayrıca ${o.yokSayilan} yok sayıldı` : ""}
                </p>
              </Kart>
              <Kart>
                <span className="text-xs font-semibold text-soluk uppercase">Test edilen kural</span>
                <p className="font-baslik text-2xl font-bold tabular-nums">{o.kuralSayisi}</p>
                <p className="text-[13px] text-soluk">{o.ihlalliKural} kuralda ihlal var</p>
              </Kart>
              <Kart>
                <span className="text-xs font-semibold text-soluk uppercase">Sınıf dağılımı</span>
                <p className="font-baslik text-2xl font-bold tabular-nums">{`${o.sinif.BOLA ?? 0} / ${o.sinif.BFLA ?? 0} / ${o.sinif.DURUM ?? 0}`}</p>
                <p className="text-[13px] text-soluk">BOLA · BFLA · DURUM</p>
              </Kart>
              <Kart>
                <span className="text-xs font-semibold text-soluk uppercase">Tarama süresi</span>
                <p className="font-baslik text-2xl font-bold tabular-nums">{rapor.rapor.tarama.sure_sn.toLocaleString("tr-TR")} sn</p>
                <p className="text-[13px] text-soluk">{rapor.rapor.tarama.istek_sayisi} HTTP isteği · {o.roller.length} rol</p>
              </Kart>
            </div>
          </section>

          <section aria-labelledby="bulgular" className="flex flex-col gap-3">
            <div className="flex flex-wrap items-end justify-between gap-3">
              <h2 id="bulgular" className="font-baslik text-lg font-semibold">
                Bulgular <span className="text-[13px] font-normal text-soluk tabular-nums">({bulgular.length} / {rapor.rapor.bulgular.length})</span>
              </h2>
              <div className="flex flex-wrap gap-3">
                <label className="flex flex-col gap-1 text-xs font-semibold text-soluk">
                  Sınıf
                  <select value={sinif} onChange={(e) => setSinif(e.target.value)} className="rounded border border-cizgi bg-yuzey px-2 py-1 text-sm text-yazi">
                    <option value="">Tümü</option>
                    <option>BOLA</option>
                    <option>BFLA</option>
                    <option>DURUM</option>
                  </select>
                </label>
                <label className="flex flex-col gap-1 text-xs font-semibold text-soluk">
                  Risk
                  <select value={risk} onChange={(e) => setRisk(e.target.value)} className="rounded border border-cizgi bg-yuzey px-2 py-1 text-sm text-yazi">
                    <option value="">Tümü</option>
                    <option value="yuksek">Yüksek</option>
                    <option value="orta">Orta</option>
                    <option value="dusuk">Düşük</option>
                  </select>
                </label>
              </div>
            </div>
            <div className="overflow-x-auto border border-cizgi rounded bg-yuzey">
              <table className="w-full min-w-[640px] border-collapse text-left">
                <thead className="bg-yuzey-alt border-b border-cizgi text-xs font-semibold text-soluk uppercase">
                  <tr>
                    <th className="px-4 py-3">Parmak izi (kural / rol / sahip / durum)</th>
                    <th className="px-4 py-3 border-l border-cizgi">Sınıf · risk</th>
                    <th className="px-4 py-3 border-l border-cizgi"><span className="sr-only">İşlem</span></th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-cizgi">
                  {bulgular.map((b) => (
                    <tr key={b.parmak_izi} className={b.yok_sayildi ? "opacity-60" : ""}>
                      <td className="px-4 py-3 font-mono text-xs break-all">{b.parmak_izi}</td>
                      <td className="px-4 py-3 border-l border-cizgi">
                        <SinifRisk sinif={b.sinif} risk={b.risk} /> {b.yok_sayildi && <Rozet tur="notr">Yok sayıldı</Rozet>}
                      </td>
                      <td className="px-4 py-3 border-l border-cizgi">
                        <a href={`#/bulgu?pi=${encodeURIComponent(b.parmak_izi)}`} className="text-[13px] font-semibold text-vurgu hover:underline">Ayrıntı</a>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>
        </>
      )}
    </Yerlesim>
  );
}
