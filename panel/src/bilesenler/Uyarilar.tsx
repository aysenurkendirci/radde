import { useState } from "react";

import { useDil } from "../dil";
import type { RaporUyarisi } from "../tipler";
import { Simge } from "./simge";

const ILK = 3;

function Kutu({ tur, uyarilar }: { tur: RaporUyarisi["tur"]; uyarilar: RaporUyarisi[] }) {
  const { t, dil } = useDil();
  const [tumu, setTumu] = useState(false);
  const gizli = tur === "gizli";
  const gorunen = tumu ? uyarilar : uyarilar.slice(0, ILK);
  return (
    <section
      role={gizli ? "alert" : "status"}
      className={`rounded-sm border p-4 flex gap-3 ${gizli ? "border-hata/50 bg-hata-kap text-hata-kap-yazi" : "border-uyari/40 bg-uyari-kap text-uyari"}`}
    >
      <Simge ad="uyari" boyut={20} className="mt-0.5" />
      <div className="min-w-0 flex-1 flex flex-col gap-2">
        <h2 className="font-semibold">{gizli ? t("uyari.gizliBaslik") : t("uyari.tutarsizBaslik", { n: uyarilar.length })}</h2>
        <p className="text-[13px] max-w-[80ch]">{gizli ? t("uyari.gizliAciklama") : t("uyari.tutarsizAciklama")}</p>
        <ul className="flex flex-col gap-1 text-[12.5px]">
          {gorunen.map((u, i) => (
            <li key={`${u.yer}-${i}`} className="flex flex-wrap gap-x-2 min-w-0">
              <code className="font-mono font-semibold break-all">{u.yer}</code>
              {!gizli && <span className="break-words">{dil === "en" ? u.en : u.tr}</span>}
            </li>
          ))}
        </ul>
        {uyarilar.length > ILK && (
          <button
            type="button"
            onClick={() => setTumu((x) => !x)}
            aria-expanded={tumu}
            className="self-start text-[12.5px] font-semibold underline underline-offset-2 hover:no-underline"
          >
            {tumu ? t("uyari.daha") : t("uyari.tumu", { n: uyarilar.length })}
          </button>
        )}
      </div>
    </section>
  );
}

/** Raporu açmayı engellemeyen uyarılar: gizli bilgi şüphesi kırmızı, tutarsızlıklar sarı kutuda. */
export function RaporUyarilari({ uyarilar }: { uyarilar: RaporUyarisi[] }) {
  if (!uyarilar.length) return null;
  const gizli = uyarilar.filter((u) => u.tur === "gizli");
  const tutarsiz = uyarilar.filter((u) => u.tur === "tutarsiz");
  return (
    <div className="flex flex-col gap-3">
      {gizli.length > 0 && <Kutu tur="gizli" uyarilar={gizli} />}
      {tutarsiz.length > 0 && <Kutu tur="tutarsiz" uyarilar={tutarsiz} />}
    </div>
  );
}
