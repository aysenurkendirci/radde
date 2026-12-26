# panel

Radde web paneli (React + Vite + TypeScript + Tailwind). Motorun ürettiği `rapor.json`'u okur ve gösterir. **Sunucu gerekmez**: statik site olarak çalışır, rapor tarayıcıda okunur, hiçbir yere gönderilmez; fontlar da paketle gelir, dış istek yoktur.

```bash
cd panel
npm ci
npm run dev        # http://localhost:5173
npm run lint && npm test && npm run build   # CI'daki panel (build) işi
```

Rapor yükleme: sürükle-bırak, dosya seç, "Örnek raporu aç" (`ornekler/rapor-ornek.json`) ya da adres parametresi `?rapor=raporlar/rapor.json`. Adres yalnızca panelle aynı sunucudaki bir `.json` dosyasını gösterebilir; başka sunucuya istek atılmaz. Dosya yalnızca `.json`, en çok 50 MB; şemaya uymayan dosyada hatalı alanın yolu gösterilir.

Rapor açıldıktan sonra iki tür uyarı çıkabilir; ikisi de raporu açmayı engellemez:

- **Gizli bilgi (kırmızı):** istekte açık token, `Bearer`/`Basic` değeri ya da çerez gibi gizli başlık var. Motor bunları değişken adıyla yazar; açık değer görünüyorsa rapor paylaşılmamalı ve yeniden üretilmeli.
- **Tutarsızlık (sarı):** haritada karşılığı olmayan bulgu, `tarama.kullanicilar` içinde olmayan kullanıcı, rolü tutmayan istek ya da yanlış işaretli yol adımı. Dosya elle düzenlenmiş olabilir.

| Ekran | Kart | Adres |
|---|---|---|
| Rapor yükleme ve özet | T31 | `#/yukle` |
| Radde Haritası | T32 | `#/harita`, `#/harita?kural=<kural>` |
| Bulgu ayrıntısı ve yanlış alarm | T33 | `#/bulgu?pi=<parmak-izi>` |
| Sürüm farkı | T35 | `#/fark` |

Arayüz:

- **Delil numarası:** her açık bulgu raporda sabit bir numara alır (sarı işaret); haritada, listede ve ayrıntıda aynıdır.
- **Harita:** seçili kuralın tüm rolleri tek matristedir; yetkinin ilk bozulduğu aşama kırmızı bantla işaretlenir.
- **Dil:** Türkçe ve İngilizce (yan panelden; seçim tarayıcıda saklanır). Rapor içeriği çevrilmez.
- **Tema:** sistem, açık, koyu. Yan panel daraltılabilir; mobilde menü olarak açılır.
- **Kısayollar:** `/` arama, `j`/`k` listede gezinme, `[`/`]` önceki/sonraki bulgu.
- **Rehber:** ilk açılışta dört adımlı tanıtım (panel ne işe yarar, bulgu nedir, harita nasıl okunur, nasıl kullanılır). Gösterimler örnek rapordan gelir. Atlanabilir; yan paneldeki "Nasıl kullanılır?" ile yeniden açılır.
- **İpuçları:** özet, harita ve bulgu ekranında ilk kullanımda kısa bir ipucu çıkar; "Anladım" denince o tarayıcıda bir daha gösterilmez.

Logo: [docs/marka/](../docs/marka/) (işaret ve yazılı logo, açık ve koyu zemin için; vektör). İlk tasarım taslakları: [tasarim/](tasarim/). Rapor biçimi: [docs/sozlesmeler.md](../docs/sozlesmeler.md).
