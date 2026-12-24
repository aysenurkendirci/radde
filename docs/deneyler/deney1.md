# Deney 1: demo API'de recall ve precision

Üretildi: `python deneyler/deney1.py` · ham sonuç: [deney1.json](deney1.json).

**Ortam:** radde 0.1.0 · kurallar `ornekler/kurallar/demo-tam.yaml` (294 kombinasyon) · yöntem `kod+govde+okuma` · demo API uygulamanın içinden, bellekte SQLite · istek: açıklı 2555, düzeltilmiş 2529 · süre (5 sn'ye yuvarlı): açıklı ~20 sn, düzeltilmiş ~20 sn

## Sonuç

| Ölçü | Değer |
|---|---|
| Recall (kural + keşif) | **14 / 20 = %70,0** |
| Recall (yalnız kural) | 12 / 20 = %60,0 |
| Recall (kural biçiminin kapsayabildiği 12 açık) | %100,0 |
| Precision | **%100,0** (41 doğru bulgu, 0 yanlış alarm) |
| Yanlış alarm oranı (düzeltilmiş sürüm) | %0,0 (0 / 218 yasak hücre) |
| Hedef recall (gereksinim belgesi taslağı) | %90 |

## Sınıf bazında

| Sınıf | Bulunan / Toplam | Recall |
|---|---|---|
| BOLA | 5 / 8 | %62,5 |
| BFLA | 3 / 6 | %50,0 |
| DURUM | 6 / 6 | %100,0 |

## Açık bazında

| Kod | Sınıf | Uç | Kuralla | Keşifle |
|---|---|---|---|---|
| B-01 | BOLA | `GET /siparisler/{id}` | ✅ | — |
| B-02 | BOLA | `GET /siparisler/{id}/fatura` | ✅ | — |
| B-03 | BOLA | `PATCH /siparisler/{id}/adres` | ✅ | — |
| B-04 | BOLA | `GET /iadeler/{id}` | ✅ | — |
| B-05 | BOLA | `GET /kullanicilar/{id}` | — | — |
| B-06 | BOLA | `PATCH /urunler/{id}` | — | — |
| B-07 | BOLA | `POST /siparisler/{id}/kargo` | ✅ | — |
| B-08 | BOLA | `PATCH /kullanicilar/{id}` | — | — |
| F-01 | BFLA | `GET /admin/kullanicilar` | — | ✅ |
| F-02 | BFLA | `DELETE /admin/kullanicilar/{id}` | — | — |
| F-03 | BFLA | `POST /urunler` | — | — |
| F-04 | BFLA | `POST /siparisler/{id}/teslim` | ✅ | — |
| F-05 | BFLA | `PATCH /admin/kullanicilar/{id}/rol` | — | — |
| F-06 | BFLA | `GET /admin/raporlar/satis` | — | ✅ |
| D-01 | DURUM | `POST /siparisler/{id}/iptal` | ✅ | — |
| D-02 | DURUM | `POST /siparisler/{id}/iade` | ✅ | — |
| D-03 | DURUM | `POST /siparisler/{id}/kargo` | ✅ | — |
| D-04 | DURUM | `POST /iadeler/{id}/onay` | ✅ | — |
| D-05 | DURUM | `POST /iadeler/{id}/onay` | ✅ | — |
| D-06 | DURUM | `POST /siparisler/{id}/odeme` | ✅ | — |

## Bulunamayan açıklar

- **B-05**: Kullanıcı ucu (`GET /kullanicilar/{id}`): kural yazılamıyor, çünkü kural biçimi kaynağın API'den oluşturulmasını ve bir durum alanı taşımasını istiyor (T18'de biçim genişletmesi gerekir). Keşif: keşif yol parametresine 1 koyar; bu, deneyen kullanıcının kendi kaydı olduğundan ayırt edici değil.
- **B-06**: Ürün ucu (`PATCH /urunler/{id}`): kural yazılamıyor, çünkü kural biçimi kaynağın API'den oluşturulmasını ve bir durum alanı taşımasını istiyor (T18'de biçim genişletmesi gerekir). Keşif: keşif varsayılan olarak yalnızca GET dener; POST/PATCH gövde doğrulamasına takılır, DELETE `--yikici-izin` ister.
- **B-08**: Kullanıcı ucu (`PATCH /kullanicilar/{id}`): kural yazılamıyor, çünkü kural biçimi kaynağın API'den oluşturulmasını ve bir durum alanı taşımasını istiyor (T18'de biçim genişletmesi gerekir). Keşif: keşif varsayılan olarak yalnızca GET dener; POST/PATCH gövde doğrulamasına takılır, DELETE `--yikici-izin` ister.
- **F-02**: Admin ucu (`DELETE /admin/kullanicilar/{id}`): kural yazılamıyor, çünkü kural biçimi kaynağın API'den oluşturulmasını ve bir durum alanı taşımasını istiyor (T18'de biçim genişletmesi gerekir). Keşif: keşif varsayılan olarak yalnızca GET dener; POST/PATCH gövde doğrulamasına takılır, DELETE `--yikici-izin` ister.
- **F-03**: Ürün ucu (`POST /urunler`): kural yazılamıyor, çünkü kural biçimi kaynağın API'den oluşturulmasını ve bir durum alanı taşımasını istiyor (T18'de biçim genişletmesi gerekir). Keşif: keşif varsayılan olarak yalnızca GET dener; POST/PATCH gövde doğrulamasına takılır, DELETE `--yikici-izin` ister.
- **F-05**: Admin ucu (`PATCH /admin/kullanicilar/{id}/rol`): kural yazılamıyor, çünkü kural biçimi kaynağın API'den oluşturulmasını ve bir durum alanı taşımasını istiyor (T18'de biçim genişletmesi gerekir). Keşif: keşif varsayılan olarak yalnızca GET dener; POST/PATCH gövde doğrulamasına takılır, DELETE `--yikici-izin` ister.

## Değerlendirme

- Kural biçiminin yazılabildiği uçlarda tespit tam (%100,0); düzeltilmiş sürümde yanlış alarm oranı %0,0. DURUM açıklarının tamamı bulundu (6 / 6).
- Toplam recall (%70,0) %90 hedefinin altında. Eksik kısım tespit yönteminden değil kural biçiminin kapsamından geliyor: API'den oluşturulamayan ya da durumu olmayan kaynaklar (kullanıcı, ürün) için biçimin genişletilmesi gerekir.

## Geçerlilik sınırları

- **Kurallar açıkları bilen ekip tarafından yazıldı** ve demo API de aynı ekibin. %100 precision ve kapsanan açıklarda %100 recall bu yüzden üst sınır olarak okunmalı; kuralların bağımsız yazıldığı gerçek uygulamalardaki ölçüm Deney 4'ün (crAPI, VAmPI) konusu.
- Demo API dürüst yanıt kodları döndürüyor; yanıltıcı yanıtlarda yöntemlerin farkı Deney 2'nin konusu.
- Hedef sayılar gereksinim belgesinde danışmanla kesinleşecek (docs/gereksinim-analizi/README.md); belge repoya eklenince bu tablo güncellenir.
