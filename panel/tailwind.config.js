// Renkler src/stil.css'teki CSS değişkenlerinden gelir (tema: <html data-tema>).
const renk = (ad) => `rgb(var(--${ad}) / <alpha-value>)`;

const ADLAR = [
  "zemin", "yuzey", "yuzey-alt", "yazi", "soluk", "cizgi", "cizgi-guclu",
  "ray", "ray-yazi", "ray-soluk", "ray-cizgi", "ray-etkin",
  "delil", "delil-yazi", "vurgu",
  "hata", "hata-kap", "hata-kap-yazi", "iyi", "iyi-kap", "iyi-kap-yazi", "uyari", "uyari-kap",
  "bola", "bfla", "durum",
];

/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: Object.fromEntries(ADLAR.map((a) => [a, renk(a)])),
      fontFamily: {
        govde: ['"Public Sans"', "system-ui", "sans-serif"],
        sayi: ['"Barlow Condensed"', '"Public Sans"', "sans-serif"],
        mono: ['"Red Hat Mono"', "ui-monospace", "monospace"],
      },
      borderRadius: { sm: "2px" },
    },
  },
  plugins: [],
};
