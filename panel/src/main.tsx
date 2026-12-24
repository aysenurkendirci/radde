import "@fontsource/manrope/600.css";
import "@fontsource/manrope/700.css";
import "@fontsource/instrument-sans/400.css";
import "@fontsource/instrument-sans/600.css";
import "@fontsource/red-hat-mono/400.css";
import "./stil.css";

import { StrictMode } from "react";
import { createRoot } from "react-dom/client";

import { DurumSaglayici, useDurum } from "./durum";
import { BulguAyrintisi } from "./ekranlar/BulguAyrintisi";
import { Harita } from "./ekranlar/Harita";
import { RaporYukleme } from "./ekranlar/RaporYukleme";
import { SurumFarki } from "./ekranlar/SurumFarki";

function Uygulama() {
  const { sayfa } = useDurum();
  switch (sayfa.ad) {
    case "harita":
      return <Harita />;
    case "bulgu":
      return <BulguAyrintisi key={sayfa.parmakIzi} parmakIzi={sayfa.parmakIzi} eski={sayfa.eski} />;
    case "fark":
      return <SurumFarki />;
    default:
      return <RaporYukleme />;
  }
}

createRoot(document.getElementById("kok")!).render(
  <StrictMode>
    <DurumSaglayici>
      <Uygulama />
    </DurumSaglayici>
  </StrictMode>,
);
