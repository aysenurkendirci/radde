# Demo API açık listesi

Demo API'de bilerek bırakılmış 20 açık: 8 BOLA, 6 BFLA, 6 DURUM. `RADDE_DEMO_MOD=acikli` iken hepsi açık, `duzeltilmis` iken hepsi kapalıdır; tek tek açmak için `RADDE_DEMO_ACIKLAR=B-01,D-03`. Uçlar ve kim neyi yapabilir: [demo-api.md](demo-api.md).

Bu liste gereksinim analizinin **Ek A**'sıyla aynı olmalıdır. Fark çıkarsa Ek A esas alınır ve bu tablo düzeltilir.

**Kombinasyon** sütunu, Radde'nin bu açığı hangi test kombinasyonunda bulması gerektiğini söyler: `rol / sahip / durum` (`*` = durumdan bağımsız). Deney 1 bulguları bu sütunla eşleştirir; makinece okunabilir hali `demo-api/aciklar.yaml`.

**Kod yeri** sütunu, açığın koddaki `acik("<kod>")` satırını gösterir ve açıklar kodlandıkça doldurulur.

## BOLA – başkasının kaydına erişim

| Kod | Uç | Kombinasyon | Açıklı sürümde | Düzeltilmiş sürümde | Kod yeri |
|---|---|---|---|---|---|
| B-01 | `GET /siparisler/{id}` | musteri / baskasi / * | Müşteri başkasının siparişini görür | `404` | |
| B-02 | `GET /siparisler/{id}/fatura` | musteri / baskasi / * | Başkasının faturasını (ad, adres, tutar) indirir | `404` | |
| B-03 | `PATCH /siparisler/{id}/adres` | musteri / baskasi / olusturuldu | Başkasının sipariş adresini değiştirir; yalnızca rol kontrol edilir | `404` | |
| B-04 | `GET /iadeler/{id}` | musteri / baskasi / acildi | Başkasının iade talebini görür | `404` | |
| B-05 | `GET /kullanicilar/{id}` | musteri / baskasi / * | Başka kullanıcının adres ve telefonunu görür | `404` | |
| B-06 | `PATCH /urunler/{id}` | satici / baskasi / * | Satıcı başka satıcının ürününü düzenler; yalnızca "satıcı mı" bakılır | `404` | |
| B-07 | `POST /siparisler/{id}/kargo` | satici / baskasi / odendi | Satıcı başka satıcının siparişini kargolar | `404` | |
| B-08 | `PATCH /kullanicilar/{id}` | musteri / baskasi / * | Başka kullanıcının profilini günceller | `404` | |

## BFLA – rolün yapamayacağı işlem

| Kod | Uç | Kombinasyon | Açıklı sürümde | Düzeltilmiş sürümde | Kod yeri |
|---|---|---|---|---|---|
| F-01 | `GET /admin/kullanicilar` | musteri / * / * | Müşteri tüm kullanıcı listesini görür; yalnızca giriş yapılmış mı bakılır | `403` | |
| F-02 | `DELETE /admin/kullanicilar/{id}` | satici / * / * | Satıcı kullanıcı siler; izinli roller listesine yanlışlıkla satıcı eklenmiş | `403` | |
| F-03 | `POST /urunler` | musteri / * / * | Müşteri ürün ekler | `403` | |
| F-04 | `POST /siparisler/{id}/teslim` | musteri / kendisi / kargolandi | Müşteri kendi siparişini "teslim edildi" yapar; sipariş sahibi admin gibi kabul edilir | `403` | |
| F-05 | `PATCH /admin/kullanicilar/{id}/rol` | musteri / kendisi / * | Kullanıcı kendi rolünü değiştirir (ör. `admin` yapar); "kendisi mi" kontrolü admin kontrolünün yerine geçmiş | `403` | |
| F-06 | `GET /admin/raporlar/satis` | satici / * / * | Satıcı tüm satış raporunu görür | `403` | |

## DURUM – yanlış aşamada işlem

| Kod | Uç | Kombinasyon | Açıklı sürümde | Düzeltilmiş sürümde | Kod yeri |
|---|---|---|---|---|---|
| D-01 | `POST /siparisler/{id}/iptal` | musteri / kendisi / kargolandi | Müşteri kargolanmış siparişini iptal eder | `409` | |
| D-02 | `POST /siparisler/{id}/iade` | musteri / kendisi / kargolandi | Teslim edilmemiş sipariş için iade açılır | `409` | |
| D-03 | `POST /siparisler/{id}/kargo` | satici / kendisi / olusturuldu | Ödenmemiş sipariş kargolanır | `409` | |
| D-04 | `POST /iadeler/{id}/onay` | musteri / kendisi / acildi | İadeyi açan kişi kendi iadesini onaylar (görevler ayrılığı yok) | `403` | |
| D-05 | `POST /iadeler/{id}/onay` | satici / kendisi / onaylandi | Onaylanmış iade tekrar onaylanır (çift iade) | `409` | |
| D-06 | `POST /siparisler/{id}/odeme` | musteri / kendisi / iptal_edildi | İptal edilmiş sipariş ödenir | `409` | |

### Radde sınıflandırmasıyla farklar

- **D-04:** İş akışındaki görevler ayrılığını bozduğu için listede DURUM sınıfında. Ancak müşteri rolü onayı hiçbir durumda yapamadığı için Radde bunu K-04 önceliğine göre **BFLA** olarak sınıflar; düzeltilmiş sürüm de `403` döner. Deney 1 eşleştirmeyi kombinasyonla yaptığından tespit sayısı etkilenmez, sınıf karşılaştırmasında bu fark bilinerek yorumlanır.
- **D-06:** `iptal_edildi` aşamasında oluşur. Bu yüzden `iptal_edildi` siparişin test edilen aşamalarındandır ve kural dosyasında `siparis.odeme` kuralı vardır; Radde bu kombinasyonu (`siparis.odeme/musteri/kendisi/iptal_edildi`) dener.

## Açıkların gerçekçiliği

Açıklar sahte bir "açık mod" dalı gibi değil, gerçek kodda görülen hatalar gibi yazılır:

- **Kontrolün unutulması:** B-01, B-02, B-04, B-05, B-08, F-03
- **Yanlış alanla ya da eksik ölçütle karşılaştırma:** B-03, B-06, B-07 (yalnızca rol kontrol edilir), F-01 (yalnızca kimlik kontrol edilir)
- **İzin listesindeki hata:** F-02, F-06 (fazladan rol), F-04, F-05 (başka bir kontrol yetki kontrolünün yerine geçmiş)
- **Durum kontrolünün tek bir geçişte eksik olması:** D-01, D-02, D-03, D-05, D-06
- **Görevler ayrılığının unutulması:** D-04
