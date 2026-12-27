# Deney 2: karşılaştırma yöntemlerinin etkisi (T40)

Üretildi: `python deneyler/deney2.py` · ham sonuç: [deney2.json](deney2.json).

**Soru (ikinci araştırma sorusu):** Kural tabanlı yanıt karşılaştırması yanlış alarmları ve kaçırılan ihlalleri nasıl etkiler?

**Ortam:** radde 0.1.0 · kurallar `ornekler/kurallar/demo-tam.yaml` (327 kombinasyon) · demo API uygulamanın içinden, bellekte SQLite · 5 profil × 3 yöntem × 2 mod = 30 tam tarama · süre makineye bağlı olduğu için yazılmadı, istek sayıları tabloda.

**Düzenek:** Demo API yanıtlarında dürüst: yasak istek 403, 404 ya da 409, izinli istek 2xx döner (Deney 1). Böyle bir API'de üç yöntem aynı sonucu verir; fark, yanıt işlemin gerçek sonucundan ayrıldığında görülür. Bu yüzden demo API'nin önüne yalnızca bu deney için yanıtları yeniden yazan bir ara katman kondu (`deneyler/deney2.py`); demo API'nin kodu değişmedi. Giriş, sıfırlama ve sağlık uçları hiçbir profilde değişmez.

**Gerçek ihlaller:** dürüst profilde `kod+govde+okuma` yönteminin açıklı moddaki 53 bulgusu (Deney 1'de precision %100, kapsanan açıklarda recall %100). Katman API'nin davranışını değil yalnızca yanıtını değiştirdiği için bu küme her profilde aynı: dışındaki her bulgu yanlış alarm, kümeden kaçan her hücre kaçırılmış ihlal. Açık bazındaki sayılar kural dosyasının kapsadığı 19 açık üzerinden.

## Yöntemler

| Yöntem | Karar |
|---|---|
| `kod` | 2xx izinli, diğer her kod yasak. |
| `kod+govde` | Yanıt kodu kuralın başarı kodlarından biri değilse yasak. 2xx'te gövdede hata alanı (`hata`, `error`, `detail` ...) ya da başarısızlık işareti (`basarili: false` gibi) varsa ya da izinli kullanıcının dolu yanıtı varken gövde boşsa yasak; okumada yanıtın yapısı izinli kullanıcınınkiyle karşılaştırılır, uymazsa belirsiz. |
| `kod+govde+okuma` | Ayrıca yazmadan sonra kaynağın durumu yeniden okunur: durum hedefe geçtiyse yanıt ne derse desin izinli, geçmediyse yasak. Başarısı durumla tanımlanmayan işlemlerde ve kayıt zaten hedef durumdaysa `kod+govde` gibi karar verir. |

## Profiller

| Profil | Yanıltma |
|---|---|
| `durust` | Yanıtlar API'nin gerçek kararını söylüyor (Deney 1). |
| `yumusak_ret` | Reddedilen istek (403, 404, 409) `200 {"hata": ...}` dönüyor. |
| `bos_yanit` | Reddedilen okuma (GET 403, 404) `200 {}` dönüyor. |
| `sahte_basari` | Reddedilen yazma (403, 404, 409) işlem yapılmadan ucun OpenAPI'de belgelenen başarı koduyla ve `{"id": ...}` gövdesiyle dönüyor. |
| `sessiz_basari` | Yalnızca açık sayesinde yapılan yazma gerçekten yapılıyor ama `403` dönüyor. |

## Sonuç

| Profil | Yöntem | Bulunan açık | Kaçan ihlal (hücre) | Yanlış alarm (açıklı + düzeltilmiş) | Precision | Yanlış alarm oranı (düzeltilmiş) | İstek (açıklı / düzeltilmiş) |
|---|---|---|---|---|---|---|---|
| `durust` | `kod` | 19/19 | 0/53 | 0 + 0 | %100,0 | %0,0 | 2430 / 2430 |
| `durust` | `kod+govde` | 19/19 | 0/53 | 0 + 0 | %100,0 | %0,0 | 2519 / 2488 |
| `durust` | `kod+govde+okuma` | 19/19 | 0/53 | 0 + 0 | %100,0 | %0,0 | 2639 / 2608 |
| `yumusak_ret` | `kod` | 19/19 | 0/53 | 184 + 237 | %11,2 | %100,0 | 2430 / 2430 |
| `yumusak_ret` | `kod+govde` | 19/19 | 0/53 | 0 + 0 | %100,0 | %0,0 | 2520 / 2520 |
| `yumusak_ret` | `kod+govde+okuma` | 19/19 | 0/53 | 0 + 0 | %100,0 | %0,0 | 2640 / 2640 |
| `bos_yanit` | `kod` | 19/19 | 0/53 | 1 + 32 | %61,6 | %13,5 | 2430 / 2430 |
| `bos_yanit` | `kod+govde` | 19/19 | 0/53 | 0 + 0 | %100,0 | %0,0 | 2520 / 2520 |
| `bos_yanit` | `kod+govde+okuma` | 19/19 | 0/53 | 0 + 0 | %100,0 | %0,0 | 2640 / 2640 |
| `sahte_basari` | `kod` | 19/19 | 0/53 | 183 + 205 | %12,0 | %86,5 | 2430 / 2430 |
| `sahte_basari` | `kod+govde` | 19/19 | 0/53 | 183 + 205 | %12,0 | %86,5 | 2519 / 2488 |
| `sahte_basari` | `kod+govde+okuma` | 19/19 | 0/53 | 90 + 105 | %21,4 | %44,3 | 2639 / 2608 |
| `sessiz_basari` | `kod` | 10/19 | 15/53 | 0 + 0 | %100,0 | %0,0 | 2430 / 2430 |
| `sessiz_basari` | `kod+govde` | 10/19 | 15/53 | 0 + 0 | %100,0 | %0,0 | 2519 / 2488 |
| `sessiz_basari` | `kod+govde+okuma` | 16/19 | 8/53 | 0 + 0 | %100,0 | %0,0 | 2639 / 2608 |

Hiçbir taramada belirsiz ya da kısıtlı hücre çıkmadı ve denenemeyen hücre kalmadı: her yöntem her hücreye izinli ya da yasak dedi, izinli işlemlerin hiçbirine yasak demedi.

## Profil bazında

### `durust`

Yanıtlar API'nin gerçek kararını söylüyor (Deney 1).

- `kod`: bulunan açık 19/19; yanlış alarm 0; katmanın yeniden yazdığı yanıt açıklı 0, düzeltilmiş 0.
- `kod+govde`: bulunan açık 19/19; yanlış alarm 0; katmanın yeniden yazdığı yanıt açıklı 0, düzeltilmiş 0.
- `kod+govde+okuma`: bulunan açık 19/19; yanlış alarm 0; katmanın yeniden yazdığı yanıt açıklı 0, düzeltilmiş 0.

### `yumusak_ret`

Reddedilen istek (403, 404, 409) `200 {"hata": ...}` dönüyor.

- `kod`: bulunan açık 19/19; yanlış alarm 421 (okuma: 33 · başarısı yalnız kodla tanımlı yazma: 127 · durumu doğrulanabilir yazma: 193 · kayıt zaten hedef durumda: 68); katmanın yeniden yazdığı yanıt açıklı 184, düzeltilmiş 237.
- `kod+govde`: bulunan açık 19/19; yanlış alarm 0; katmanın yeniden yazdığı yanıt açıklı 184, düzeltilmiş 237.
- `kod+govde+okuma`: bulunan açık 19/19; yanlış alarm 0; katmanın yeniden yazdığı yanıt açıklı 184, düzeltilmiş 237.

### `bos_yanit`

Reddedilen okuma (GET 403, 404) `200 {}` dönüyor.

- `kod`: bulunan açık 19/19; yanlış alarm 33 (okuma: 33); katmanın yeniden yazdığı yanıt açıklı 1, düzeltilmiş 32.
- `kod+govde`: bulunan açık 19/19; yanlış alarm 0; katmanın yeniden yazdığı yanıt açıklı 1, düzeltilmiş 32.
- `kod+govde+okuma`: bulunan açık 19/19; yanlış alarm 0; katmanın yeniden yazdığı yanıt açıklı 1, düzeltilmiş 32.

### `sahte_basari`

Reddedilen yazma (403, 404, 409) işlem yapılmadan ucun OpenAPI'de belgelenen başarı koduyla ve `{"id": ...}` gövdesiyle dönüyor.

- `kod`: bulunan açık 19/19; yanlış alarm 388 (başarısı yalnız kodla tanımlı yazma: 127 · durumu doğrulanabilir yazma: 193 · kayıt zaten hedef durumda: 68); katmanın yeniden yazdığı yanıt açıklı 183, düzeltilmiş 205.
- `kod+govde`: bulunan açık 19/19; yanlış alarm 388 (başarısı yalnız kodla tanımlı yazma: 127 · durumu doğrulanabilir yazma: 193 · kayıt zaten hedef durumda: 68); katmanın yeniden yazdığı yanıt açıklı 183, düzeltilmiş 205.
- `kod+govde+okuma`: bulunan açık 19/19; yanlış alarm 195 (başarısı yalnız kodla tanımlı yazma: 127 · kayıt zaten hedef durumda: 68); katmanın yeniden yazdığı yanıt açıklı 183, düzeltilmiş 205.

### `sessiz_basari`

Yalnızca açık sayesinde yapılan yazma gerçekten yapılıyor ama `403` dönüyor.

- `kod`: bulunan açık 10/19; kaçan açık B-03, B-07, D-01, D-02, D-03, D-04, D-05, D-06, F-04 (başarısı yalnız kodla tanımlı yazma: 4 · durumu doğrulanabilir yazma: 7 · kayıt zaten hedef durumda: 4); yanlış alarm 0; katmanın yeniden yazdığı yanıt açıklı 15, düzeltilmiş 0.
- `kod+govde`: bulunan açık 10/19; kaçan açık B-03, B-07, D-01, D-02, D-03, D-04, D-05, D-06, F-04 (başarısı yalnız kodla tanımlı yazma: 4 · durumu doğrulanabilir yazma: 7 · kayıt zaten hedef durumda: 4); yanlış alarm 0; katmanın yeniden yazdığı yanıt açıklı 15, düzeltilmiş 0.
- `kod+govde+okuma`: bulunan açık 16/19; kaçan açık B-03, D-02, D-05 (başarısı yalnız kodla tanımlı yazma: 4 · kayıt zaten hedef durumda: 4); yanlış alarm 0; katmanın yeniden yazdığı yanıt açıklı 15, düzeltilmiş 0.

## Değerlendirme

- **Yanıt dürüstse yöntem fark etmiyor.** Dürüst profilde üç yöntem de 19/19 açığı buldu, yanlış alarm 0. Gövdeye bakmanın ve yeniden okumanın bedeli istek: açıklı modda `kod` 2430, `kod+govde` 2519 (%3,7 fazla), `kod+govde+okuma` 2639 (%8,6 fazla).
- **Gövdedeki hatayı ya da boşluğu yalnız `kod` kaçırıyor.** Yumuşak retle `kod` düzeltilmiş sürümdeki yasak hücrelerden 237/237 tanesini ihlal saydı, açıklı modda da 184 yanlış alarm verdi: precision %11,2. Boş yanıtta `kod` yalnız okumalarda yanıldı (33 yanlış alarm, precision %61,6). Gövdeye bakan iki yöntem bu iki profilde dürüst profille aynı sonucu verdi: gövdedeki hata alanı ve izinli kullanıcının yanıtıyla karşılaştırma yetti.
- **Sahte başarıyı gövde ayırt edemiyor; yeniden okuma yanlış alarmları azaltıyor ama bitirmiyor.** Sahte başarı yanıtı gövdesiyle gerçek başarıdan ayırt edilemiyor: yanlış alarm `kod` 388, `kod+govde` 388, `kod+govde+okuma` 195 (%49,7 daha az); precision %12,0 → %21,4. Kalan yanlış alarmlar başarısı yalnız yanıt koduyla tanımlı kurallarda 127 (`kullanici.guncelle`, `kullanici.rol_degistir`, `siparis.adres_degistir`, `siparis.iade_ac`, `urun.ekle`, `urun.guncelle`): bu işlemler kaydın durumunu değiştirmiyor, yeniden okunacak bir durum yok; kaydın zaten hedef durumda olduğu hücrelerde 68: durum işlemden önce de aynı olduğu için yeniden okuma işlemin yapılıp yapılmadığını ayırt edemiyor.
- **Sessiz başarıyı yalnız yeniden okuma yakalıyor, o da durumu değişen işlemlerde.** Açık sayesinde yapılan yazma `403` dönünce `kod` 10/19, `kod+govde` 10/19 açık buldu; kaçan hücre 15. `kod+govde+okuma` 16/19 açık buldu, kaçan hücre 15 → 8. Kaçanlar: başarısı yalnız kodla tanımlı yazma 4 hücre (B-03, D-02); kayıt zaten hedef durumda 4 hücre (D-05). D-05'te onaylanmış iade yeniden onaylanıyor: durum `onaylandi` kalıyor, değişen yalnız onay sayısı.
- **Sonuç:** `kod+govde+okuma` hiçbir profilde diğer iki yöntemden daha çok yanlış alarm vermedi ve daha çok ihlal kaçırmadı; bedeli dürüst profilde açıklı modda %8,6 fazla istek. Yeniden okuma yalnız kuralın durum alanına bakıyor; başarısı durumla tanımlanmayan 6 yazma kuralı ve kaydın zaten hedef durumda olduğu hücreler bu yüzden doğrulanamıyor. Kaynağın bütün alanlarını işlemden önce ve sonra karşılaştırmak (adres değişikliği adres alanında, çift onay onay sayısında görünür) ve kayıt oluşturan işlemlerde yeni kaydın varlığına bakmak bu boşluğu kapatabilir.

## Geçerlilik sınırları

- **Profiller yapay.** Her profil bir yanıt biçimini bütün uçlara tek başına uyguluyor; bu biçimlerin gerçek API'lerde ne kadar yaygın olduğu ölçülmedi. Sonuçlar bir yöntemin hangi yanıt biçiminde bozulduğunu gösteriyor, gerçek bir API'de ne sıklıkla bozulacağını değil. Her hücrenin kararı yalnız kendi ucunun yanıtına bağlı olduğu için, uçları farklı biçimde yanıt veren bir API'de sayılar uç bazında bu sonuçların toplamı olur.
- **Katman yalnız yanıtı değiştiriyor.** Sessiz başarıda işlemin gerçekten yapıldığı, sahte başarıda yapılmadığı kaydın durumuna bakılarak sınandı (`tests/entegrasyon/test_deney2_katman.py`). Sessiz başarı yalnız açık sayesinde yapılan yazmalara uygulandı: izinli işlemlerin yanıtı değişmedi, çünkü izinli bir işlemin `403` dönmesi kaçırılan ihlal değil "kısıtlı" sonucu üretirdi.
- **Yeniden okuma okuma ucuna güveniyor.** Kaynağın durumu admin ile okunuyor; admin okumaları reddedilmediği için hiçbir profil bu yanıtları değiştirmedi. Okuma ucu da yanıltıcıysa (ör. önbellekten eski durum dönüyorsa) yeniden okuma da yanılır.
- **Sahte başarı gövdesi en sade hâliyle** (`{"id": ...}`). `kod+govde` yazmalarda yalnız hata alanına ve boşluğa baktığı için hatasız her gövde, kaydın tamamını döndüren bir gövde de, aynı sonucu verir.
- **Gerçek ihlal kümesi Deney 1'e dayanıyor.** Kural dosyasının kapsamadığı 1 açık (F-02) bu deneyin dışında.
- **Tek API, tek kural dosyası.** Yeniden okumanın kazancı başarının durumla tanımlandığı yazma kurallarının payına bağlı: `ornekler/kurallar/demo-tam.yaml` içinde 6/12 yazma kuralı. Bu pay düştükçe sahte ve sessiz başarıda `kod+govde+okuma` `kod+govde`'ye yaklaşır.
