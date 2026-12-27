# CI güvenlik kapısı

`.github/workflows/radde-kapisi.yml` (T38), her PR'da ve `main`'e her push'ta API'yi Radde ile tarar. Yetki ihlali bulunursa iş **kırmızı** olur ve PR'a özet yorum yazılır. Bu repoda hedef, `docker compose` ile ayağa kaldırılan **düzeltilmiş** demo API'dir: kodu değiştiren bir PR bir açık getirirse kapı onu yakalar.

## Ne yapar?

1. Demo API için parolaları ve imza anahtarını **rastgele** üretir (`.env`, günlükte maskeli).
2. Demo API'yi `docker compose` ile başlatır, sağlık denetimini bekler.
3. Motor imajını (`Dockerfile`, T36) derler ve demo API'nin **tam kural setiyle** tarar:
   `radde tara --hedef ornekler/hedef-ci.yaml --kurallar ornekler/kurallar/demo-tam.yaml --en-az-denenen 100 --cikti raporlar`
   - `demo-tam.yaml`: demo API'nin bütün kaynakları (327 kombinasyon; #59 ile ürün, kullanıcı ve koleksiyon işlemleri de); yalnızca siparişler değil.
   - `--en-az-denenen 100`: demo API'de her hücre denenebiliyor. Bir hücre bile denenemezse tarama yarım sayılır ve kapı kırmızı olur (`3`); yarım tarama sahte yeşil veremez.
   - `hedef-ci.yaml`: `hedef-demo.yaml` ile aynı, yalnızca `saniyede_istek: 100`. Hedef yalnızca CI makinesindeki yerel demo API olduğu için hız yükseltildi; gerçek bir ortamı tararken düşük tutun (bkz. [Süre](#süre)). İki dosyanın ayrışmadığını `tests/test_hedef_ci.py` denetliyor.
4. `rapor.md`'yi iş özetine yazar; `raporlar/` klasörünü **radde-raporu** artefaktı olarak yükler (30 gün).
5. Ayrı bir iş, artefakttaki özeti PR'a yorum olarak yazar (önceki kapı yorumunu günceller).
6. Çıkış koduna göre karar verir:

| Kod | Kapı | Anlamı |
|---|---|---|
| `0` | ✅ yeşil | Kapatan bulgu yok |
| `1` | ❌ kırmızı | Yok sayılmamış yetki ihlali var |
| `2` | ⚠️ kırmızı | Yapılandırma ya da girdi hatası (kural, hedef, parola) |
| `3` | ⚠️ kırmızı | Hedefe ulaşılamadı ya da hiçbir hücre denenemedi |

## Güvenlik

- **İki iş, iki yetki.** `tara` işi PR'ın kodunu (demo API, motor) çalıştırır; belirteci yalnızca **okuyabilir**. `yorum` işi PR'ın kodunu hiç çalıştırmaz (checkout yok), yalnızca artefakttaki özeti yazar ve yalnızca `pull-requests: write` yetkisi vardır. Böylece PR kodu yazma yetkili belirtece ulaşamaz.
- **Fork'tan gelen PR'lar** için GitHub belirteci yazamaz; `yorum` işi atlanır, özet iş sayfasında kalır.
- **Eylemler commit özetiyle (SHA) sabit**; etiket başka bir koda taşınsa da iş akışı etkilenmez. Güncellerken yeni sürümün SHA'sı yazılır.
- PR'dan gelen metinler (rapor, günlük) kabuk komutlarına `${{ }}` ile gömülmez; dosya ve ortam değişkeniyle taşınır.
- Artefakta yalnızca `raporlar/` girer; `.env` girmez. Raporda token yoktur (`$TOKEN_<KULLANICI>`), motor yazmadan önce denetler.
- Tarama yalnızca hedef yapılandırmasındaki **izin listesindeki** hostlara istek atar (`localhost`, `127.0.0.1`, `demo-api`).

## Başka bir projede kullanmak

1. Hedef API'yi iş akışında ayağa kaldırın (ya da yalnızca sizin olan bir test ortamını kullanın, bkz. `SECURITY.md`).
2. Hedef yapılandırması (`hedef.yaml`) ve kural dosyası yazın; parolaları GitHub **Secrets**'tan ortam değişkeni olarak verin (`${MUSTERI1_PAROLA}` gibi).
3. Tarama adımında kendi dosyalarınızı verin. Kullanışlı seçenekler:
   - `--esik yuksek|orta|dusuk`: yalnızca bu riskin üstündeki bulgular kapıyı kapatsın.
   - `--yalniz-yeni eski/rapor.json`: yalnızca ana daldaki son rapora göre **yeni** bulgular kapatsın (son raporu artefakttan indirin; dosya yoksa seçeneği vermeyin, yoksa `2`).
   - `--en-az-denenen YUZDE`: yarım kalan taramada sahte yeşili önler.
4. Kabul edilmiş yanlış alarmları `.radde-yoksay.yaml`'a gerekçesiyle yazın (`radde yoksay`); kapıyı etkilemezler.

## Yeşil ve kırmızı senaryo (T38 kabulü)

| Senaryo | Sonuç | Çalıştırma |
|---|---|---|
| Düzeltilmiş demo API (#51, `siparis.yaml`) | ✅ yeşil, 168/168 hücre uyumlu, 0 bulgu, çıkış `0` | [51633498751](https://github.com/aysenurkendirci/radde/actions/runs/51633498751) |
| Kasıtlı açık: müşteri kargolanmış siparişini iptal edebiliyor (deneme PR'ı #52, birleştirilmedi) | ❌ kırmızı, **1 DURUM bulgusu** `siparis.iptal/musteri/kendisi/kargolandi`, çıkış `1` | [51634150540](https://github.com/aysenurkendirci/radde/actions/runs/51634150540) |
| Bilinmeyen seçenek (ilk deneme) | ⚠️ kırmızı, çıkış `2` (yapılandırma hatası) | #51'in ilk commit'i |
| Düzeltilmiş demo API, tam kural seti (`demo-tam.yaml`, `hedef-ci.yaml`, `--en-az-denenen 100`) | ✅ yeşil, 294/294 hücre uyumlu, 0 bulgu, çıkış `0` | [51664051679](https://github.com/aysenurkendirci/radde/actions/runs/51664051679) |
| Aynısı, #59 ile genişleyen kural seti | ✅ yeşil, 327/327 hücre uyumlu, 0 bulgu, çıkış `0` | [52171895615](https://github.com/aysenurkendirci/radde/actions/runs/52171895615) |

İlk üçü kapı yalnızca `siparis.yaml` ile tararken alındı. Her üçünde de özet PR'a yorum olarak yazıldı; ikinci çalıştırma önceki yorumu güncelledi.

## Süre

Düzeltilmiş demo API, GitHub'ın `ubuntu-latest` makinesi:

| Adım | Şu an: `demo-tam.yaml`, `hedef-ci.yaml` (327 kombinasyon, 2.608 istek, saniyede 100) | Önce: `siparis.yaml`, `hedef-demo.yaml` (168 kombinasyon, 1.370 istek, saniyede 10) |
|---|---|---|
| Demo API'yi başlatma (derleme + sağlık denetimi) | 27 sn | 30 sn |
| Motor imajını derleme | 9 sn | 5 sn |
| Tarama | **38 sn** | 140 sn |
| Diğer (checkout, özet, artefakt, durdurma) | ~6 sn | ~5 sn |
| **`radde kapısı` işi toplam** | **1 dk 20 sn** | 3 dk 3 sn |
| Çalıştırma | [52171895615](https://github.com/aysenurkendirci/radde/actions/runs/52171895615) | [51633498751](https://github.com/aysenurkendirci/radde/actions/runs/51633498751) |

`radde kapısı (PR yorumu)` işi ayrıca ~7 sn sürüyor.

Önceki taramanın neredeyse tamamı hız sınırından geliyordu (`saniyede_istek: 10` → 1.370 istek ≈ 137 sn). Saniyede 100'de sınır artık belirleyici değil: 2.608 istek 38 sn'de bitiyor (saniyede ~69 istek; Deney 3'teki ölçümle uyumlu, #61). Bu yüzden kapsam neredeyse iki katına çıktığı halde kapı daha kısa sürüyor.

Hız sınırını yalnızca hedef sizin CI makinenizde ayağa kalkan bir test API'si olduğunda yükseltin (motor en fazla 100'e izin veriyor). Paylaşılan ya da gerçek ortamlarda `hedef-demo.yaml`'daki gibi düşük tutun.
