import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

// Statik site: sunucu gerekmez. Örnek rapor repo kökündeki ornekler/ klasöründen paketlenir.
export default defineConfig({
  base: "./",
  plugins: [react()],
  server: { fs: { allow: [".."] } },
  test: { environment: "node" },
});
