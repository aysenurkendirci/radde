// Tasarım değişkenleri panel/tasarim/ ile aynı; renkler src/stil.css'teki CSS değişkenlerinden gelir
// (koyu tema prefers-color-scheme ile).
const renk = (ad) => `rgb(var(--${ad}) / <alpha-value>)`;

/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        zemin: renk("zemin"),
        yuzey: renk("yuzey"),
        "yuzey-alt": renk("yuzey-alt"),
        yazi: renk("yazi"),
        soluk: renk("soluk"),
        cizgi: renk("cizgi"),
        birincil: renk("birincil"),
        "birincil-yazi": renk("birincil-yazi"),
        "birincil-kap": renk("birincil-kap"),
        vurgu: renk("vurgu"),
        hata: renk("hata"),
        "hata-kap": renk("hata-kap"),
        "hata-kap-yazi": renk("hata-kap-yazi"),
        iyi: renk("iyi"),
        "iyi-kap": renk("iyi-kap"),
        "iyi-kap-yazi": renk("iyi-kap-yazi"),
        uyari: renk("uyari"),
        "uyari-kap": renk("uyari-kap"),
      },
      fontFamily: {
        baslik: ['"Manrope"', "system-ui", "sans-serif"],
        govde: ['"Instrument Sans"', "system-ui", "sans-serif"],
        mono: ['"Red Hat Mono"', "ui-monospace", "monospace"],
      },
    },
  },
  plugins: [],
};
