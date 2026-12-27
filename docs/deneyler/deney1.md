# Deney 1: demo API'de recall ve precision

Üretildi: `python deneyler/deney1.py` · ham sonuç: [deney1.json](deney1.json).

**Ortam:** radde 0.1.0 · kurallar `ornekler/kurallar/demo-tam.yaml` (327 kombinasyon) · yöntem `kod+govde+okuma` · demo API uygulamanın içinden, bellekte SQLite · istek: açıklı 2639, düzeltilmiş 2608 · süre makineye bağlı olduğu için yazılmaz (betik ekranda gösterir)

## Sonuç

| Ölçü | Değer |
|---|---|
| Recall (kural + keşif) | **19 / 20 = %95,0** |
| Recall (yalnız kural) | 19 / 20 = %95,0 |
| Recall (kural dosyasının kapsadığı 19 açık) | %100,0 |
| Precision | **%100,0** (53 doğru bulgu, 0 yanlış alarm) |
| Yanlış alarm oranı (düzeltilmiş sürüm) | %0,0 (0 / 237 yasak hücre) |
| Hedef recall (gereksinim belgesi taslağı) | %90 |

## Sınıf bazında

| Sınıf | Bulunan / Toplam | Recall |
|---|---|---|
| BOLA | 8 / 8 | %100,0 |
| BFLA | 5 / 6 | %83,3 |
| DURUM | 6 / 6 | %100,0 |

## Açık bazında

| Kod | Sınıf | Uç | Kuralla | Keşifle |
|---|---|---|---|---|
| B-01 | BOLA | `GET /siparisler/{id}` | ✅ | — |
| B-02 | BOLA | `GET /siparisler/{id}/fatura` | ✅ | — |
| B-03 | BOLA | `PATCH /siparisler/{id}/adres` | ✅ | — |
| B-04 | BOLA | `GET /iadeler/{id}` | ✅ | — |
| B-05 | BOLA | `GET /kullanicilar/{id}` | ✅ | — |
| B-06 | BOLA | `PATCH /urunler/{id}` | ✅ | — |
| B-07 | BOLA | `POST /siparisler/{id}/kargo` | ✅ | — |
| B-08 | BOLA | `PATCH /kullanicilar/{id}` | ✅ | — |
| F-01 | BFLA | `GET /admin/kullanicilar` | ✅ | ✅ |
| F-02 | BFLA | `DELETE /admin/kullanicilar/{id}` | — | — |
| F-03 | BFLA | `POST /urunler` | ✅ | — |
| F-04 | BFLA | `POST /siparisler/{id}/teslim` | ✅ | — |
| F-05 | BFLA | `PATCH /admin/kullanicilar/{id}/rol` | ✅ | — |
| F-06 | BFLA | `GET /admin/raporlar/satis` | ✅ | ✅ |
| D-01 | DURUM | `POST /siparisler/{id}/iptal` | ✅ | — |
| D-02 | DURUM | `POST /siparisler/{id}/iade` | ✅ | — |
| D-03 | DURUM | `POST /siparisler/{id}/kargo` | ✅ | — |
| D-04 | DURUM | `POST /iadeler/{id}/onay` | ✅ | — |
| D-05 | DURUM | `POST /iadeler/{id}/onay` | ✅ | — |
| D-06 | DURUM | `POST /siparisler/{id}/odeme` | ✅ | — |

## Ablasyon: her açık tek başına

Kapsanan her açık düzeltilmiş sürümde **yalnız başına** açılıp tarandı (`RADDE_DEMO_MOD=duzeltilmis RADDE_DEMO_ACIKLAR=<kod>`). Eşleştirme sınıfın bozduğu boyutta yapıldığı için gevşektir; bu tablo, bir bulgunun tetiklenmemiş bir açığa yazılıp yazılmadığını ölçer.

| Açık | Tek başına bulgu | Kendisine eşleşen | Başka ya da birden fazla açığa eşleşen |
|---|---|---|---|
| B-01 | 10 | 10 | 0 |
| B-02 | 10 | 10 | 0 |
| B-03 | 3 | 3 | 0 |
| B-04 | 6 | 6 | 0 |
| B-05 | 2 | 2 | 0 |
| B-06 | 1 | 1 | 0 |
| B-07 | 1 | 1 | 0 |
| B-08 | 2 | 2 | 0 |
| D-01 | 1 | 1 | 0 |
| D-02 | 1 | 1 | 0 |
| D-03 | 1 | 1 | 0 |
| D-04 | 1 | 1 | 0 |
| D-05 | 3 | 3 | 0 |
| D-06 | 1 | 1 | 0 |
| F-01 | 2 | 2 | 0 |
| F-03 | 2 | 2 | 0 |
| F-04 | 1 | 1 | 0 |
| F-05 | 2 | 2 | 0 |
| F-06 | 1 | 1 | 0 |

**Sonuç:** her açık tek başına kendi bulgusunu üretiyor ve hiçbir bulgu başka bir açığa eşleşmiyor; kapsanan açıklardaki tespit eşleştirme kuralının değil ölçümün sonucu.

## Bileşik bulgular

Tek başına taramaların birleşimi **51** bulgu, hepsi açıkken **53**. Aradakiler yalnızca birden fazla açık birlikteyken görünür: tek bir yetki ya da durum denetimiyle değil, kontrollerin birlikte gevşemesiyle oluşan **duruma bağlı, bileşik** ihlaller. Yanlış alarm değildir; açıklı sürümün gerçek davranışıdır.

Birlikte üreten ikili, bulgunun ucundaki açıklar ikişer ikişer açılarak ölçülür. Farklı uçlardaki açıklar ya da üç ve daha fazla açık denenmez; böyle bir bileşik bulguda sütunda "bulunamadı" yazar.

| Parmak izi | Sınıf | Eşleşen açıklar | Birlikte üreten açık ikilisi |
|---|---|---|---|
| `siparis.kargola/satici/baskasi/olusturuldu` | BOLA | B-07, D-03 | B-07 + D-03 |
| `iade.onayla/musteri/kendisi/onaylandi` | BFLA | D-05 | D-04 + D-05 |

## #59 ile değişim

Kural biçimine durumsuz kaynak (ürün), var olan kaynak (kullanıcı) ve kaynaksız işlem (koleksiyon) eklendi; `demo-tam.yaml` bu uçların kurallarıyla genişletildi.

| Ölçü | #59 öncesi | Şimdi |
|---|---|---|
| Kombinasyon | 294 | 327 |
| Kural dosyasının kapsadığı açık | 12 | 19 |
| Bulunan (kural + keşif) | 14 / 20 | 19 / 20 |
| Bulunan (yalnız kural) | 12 / 20 | 19 / 20 |
| Doğru bulgu | 41 | 53 |
| Bulunamayan | B-05, B-06, B-08, F-02, F-03, F-05 | F-02 |

Kullanıcı listesi (F-01), ürün ekleme (F-03) ve kendi rolünü değiştirme (F-05) açıklarında uygulama temsilci rolün yanında başka rollere de izin veriyor (F-01'de satıcı, F-03'te admin, F-05'te satıcı). Bu hücreler aynı açığa eşlenir (`EK_ROLLER`); ablasyon tablosu her birinin yalnızca o açık açıkken çıktığını gösterir.

## Bulunamayan açıklar

- **F-02**: Admin ucu (`DELETE /admin/kullanicilar/{id}`): kural yazılmadı: silme yıkıcı işlem (`--yikici-izin` ister) ve var olan kaynak modeli (#59) aynı roldeki başka kullanıcının kaydını dener; satıcıların kayıtları ürünlerine bağlı olduğu için silme iki sürümde de 409 döner. Açık, satıcının başka roldeki (müşteri) bir kaydı silmesidir; roller arası erişim bu modelle denenmez. Keşif: keşif varsayılan olarak yalnızca GET dener; POST/PATCH gövde doğrulamasına takılır, DELETE `--yikici-izin` ister.

## Değerlendirme

- Kural dosyasının kapsadığı uçlarda recall %100,0; düzeltilmiş sürümde yanlış alarm oranı %0,0. DURUM açıklarının tamamı bulundu (6 / 6).
- Toplam recall (%95,0) %90 hedefinin üstünde. Bulunamayan açık(lar) (F-02) için kural yazılmadı; tespit yönteminden değil kuralın kapsamından kaynaklanıyor, nedeni yukarıda.

## Geçerlilik sınırları

- **Kurallar açıkları bilen ekip tarafından yazıldı** ve demo API de aynı ekibin. %100 precision ve kapsanan açıklarda %100 recall bu yüzden üst sınır olarak okunmalı; kuralların bağımsız yazıldığı gerçek uygulamalardaki ölçüm Deney 4'ün (crAPI, VAmPI) konusu.
- Demo API dürüst yanıt kodları döndürüyor; yanıltıcı yanıtlarda yöntemlerin farkı Deney 2'nin konusu.
- Hedef sayılar taslak, ekipçe kesinleşecek (docs/gereksinim-analizi/README.md); belge repoya eklenince bu tablo güncellenir.
