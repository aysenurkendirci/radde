// Panelin simgeleri: 20×20 ızgara, 1,6 çizgi kalınlığı, yuvarlak uç. Emoji ya da yazı karakteri kullanılmaz.

const YOLLAR = {
  ozet: "M4 4h12v12H4zM4 8h12M8 8v8",
  harita: "M3.5 3.5h13v13h-13zM3.5 8.2h13M3.5 12.8h13M8.2 3.5v13M12.8 3.5v13",
  fark: "M6 3v14M6 3 3.5 5.5M6 3l2.5 2.5M14 17V3m0 14-2.5-2.5M14 17l2.5-2.5",
  yukle: "M10 13V3.5m0 0L6.5 7M10 3.5 13.5 7M4 12.5V16h12v-3.5",
  indir: "M10 3.5V13m0 0-3.5-3.5M10 13l3.5-3.5M4 12.5V16h12v-3.5",
  kopyala: "M7 7h9v9H7zM4 13V4h9",
  tamam: "m4.5 10.5 3.5 3.5 7.5-8",
  bayrak: "M5 17V3.5m0 0h9l-2 3.5 2 3.5H5",
  sol: "M12 4.5 6.5 10l5.5 5.5",
  sag: "m8 4.5 5.5 5.5L8 15.5",
  ara: "M9 15a6 6 0 1 0 0-12 6 6 0 0 0 0 12Zm4.3-1.7L17 17",
  uyari: "M10 3 2.5 16.5h15L10 3Zm0 5v4m0 2.2v.3",
  kapat: "m5 5 10 10M15 5 5 15",
  menu: "M3.5 6h13M3.5 10h13M3.5 14h13",
  daralt: "M3.5 3.5h13v13h-13zM8 3.5v13M13 8l-2 2 2 2",
  genislet: "M3.5 3.5h13v13h-13zM8 3.5v13M11 8l2 2-2 2",
  gunes: "M10 13.2a3.2 3.2 0 1 0 0-6.4 3.2 3.2 0 0 0 0 6.4ZM10 2.5v1.7m0 11.6v1.7M2.5 10h1.7m11.6 0h1.7M4.7 4.7l1.2 1.2m8.2 8.2 1.2 1.2m0-10.6-1.2 1.2m-8.2 8.2-1.2 1.2",
  ay: "M15.8 12.6A6.5 6.5 0 0 1 7.4 4.2a6.5 6.5 0 1 0 8.4 8.4Z",
  ekran: "M3 4h14v9.5H3zM7 16.5h6M10 13.5v3",
  dosya: "M5 2.8h6.5L15 6.3v10.9H5zM11.5 2.8v3.5H15",
  baglanti: "M8.5 11.5a3 3 0 0 0 4.2 0l2.6-2.6a3 3 0 0 0-4.2-4.2l-.9.9m-.7 4.9a3 3 0 0 0-4.2 0l-2.6 2.6a3 3 0 0 0 4.2 4.2l.9-.9",
  muhur: "M10 2.8 12 4.5l2.6-.2.6 2.5 2.2 1.4-1 2.4 1 2.4-2.2 1.4-.6 2.5-2.6-.2L10 18.2 8 16.5l-2.6.2-.6-2.5-2.2-1.4 1-2.4-1-2.4 2.2-1.4.6-2.5 2.6.2L10 2.8Zm-2.6 7.6 1.8 1.8 3.6-3.8",
  sirala: "M7 4v12m0 0-2.5-2.5M7 16l2.5-2.5M13 16V4m0 0-2.5 2.5M13 4l2.5 2.5",
  artan: "M10 15V5m0 0-3.5 3.5M10 5l3.5 3.5",
  azalan: "M10 5v10m0 0-3.5-3.5M10 15l3.5-3.5",
  bilgi: "M10 17.5a7.5 7.5 0 1 0 0-15 7.5 7.5 0 0 0 0 15ZM10 9.2v4.6M10 6.4v.2",
  kitap: "M3.5 4.6c2.2-.8 4.4-.6 6.5.9 2.1-1.5 4.3-1.7 6.5-.9v10.9c-2.2-.8-4.4-.6-6.5.9-2.1-1.5-4.3-1.7-6.5-.9zM10 5.5v10.9",
  degistir: "M4 7h11.5L12.5 4M16 13H4.5l3 3",
  komut: "M3 4h14v12H3zM6.5 8.5l2.5 2-2.5 2M10.5 13h3",
} as const;

export type SimgeAdi = keyof typeof YOLLAR;

export function Simge({ ad, boyut = 18, className = "" }: { ad: SimgeAdi; boyut?: number; className?: string }) {
  return (
    <svg
      aria-hidden="true"
      width={boyut}
      height={boyut}
      viewBox="0 0 20 20"
      fill="none"
      stroke="currentColor"
      strokeWidth={1.6}
      strokeLinecap="round"
      strokeLinejoin="round"
      className={`shrink-0 ${className}`}
    >
      <path d={YOLLAR[ad]} />
    </svg>
  );
}
