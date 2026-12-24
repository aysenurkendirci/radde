# panel

Radde web paneli (React + Vite + TypeScript + Tailwind). Motorun ürettiği `rapor.json`'u okur ve gösterir. **Sunucu gerekmez**: statik site olarak çalışır, rapor tarayıcıda okunur, hiçbir yere gönderilmez; fontlar da paketle gelir, dış istek yoktur.

```bash
cd panel
npm ci
npm run dev        # http://localhost:5173
npm run lint && npm test && npm run build   # CI'daki panel (build) işi
```

Rapor yükleme: sürükle-bırak, dosya seç, "Örnek raporu yükle" (`ornekler/rapor-ornek.json`) ya da adres parametresi `?rapor=raporlar/rapor.json` (dosya panelle aynı sunucuda olmalı).

| Ekran | Kart | Adres |
|---|---|---|
| Rapor yükleme ve özet | T31 | `#/yukle` |
| Radde Haritası | T32 | `#/harita` |
| Bulgu ayrıntısı ve yanlış alarm | T33 | `#/bulgu?pi=<parmak-izi>` |
| Sürüm farkı | T35 | `#/fark` |

Tasarımlar: [tasarim/](tasarim/). Rapor biçimi: [docs/sozlesmeler.md](../docs/sozlesmeler.md).
