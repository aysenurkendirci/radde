# Deney 3: ölçeklenme ve CI süresi (T41)

> `python deneyler/deney3.py` ile üretildi; elle düzenlemeyin.

**Ortam:** radde 0.1.0 · kurallar `ornekler/kurallar/demo-tam.yaml` · demo API düzeltilmiş mod, uygulamanın içinden (bellekte SQLite) · yöntem `kod+govde+okuma` · istek sayıları her çalıştırmada aynı · CI süreleri GitHub'da ölçülen `radde kapısı` adımlarından.

## Sonuç

- İstek sayısı kombinasyon sayısıyla **doğrusal**: kombinasyon başına **8,60** istek (rol serisinde en büyük artık 4,8 istek). Kombinasyon = Σ kural × rol × 2 sahiplik × kaynağın durum sayısı.
- Bu kural dosyasında her rol **98** kombinasyon, yaklaşık **843** istek ekliyor.
- CI'da hız sınırı (`saniyede_istek: 10`) belirleyici: tarama süresi ≈ istek / 10. `radde kapısı` işi = 49 sn sabit + istek × 0,104 sn.
- 10 dakika sınırında tarama en çok **5.318** istek atabilir (≈ 619 kombinasyon).
- Hız sınırı 100'e çıkarılınca CI'daki gerçek hız 74,5 istek/sn'de kalıyor (motor ve demo API aynı runner'da); tam kural dosyasının kapı işi 1 dk 17 sn.

## Rol sayısı

Demo API'nin üç rolü de durum makinesinde gerekli (müşteri oluşturur, satıcı kargolar, admin okur ve teslim eder), bu yüzden 2 rollü tarama demo API'de kurulamaz; 2 rol satırı doğrudan **hesaplanmıştır**. 4–6 rol, var olan bir rolün hesaplarıyla giriş yapan ve izinleri o rolle aynı olan **sanal rollerle** ölçüldü. Düzeltilmiş modda 0 bulgu ve 0 denenemeyen hücre, sanal rollerin doğru kurulduğunu gösterir.

Her rol aynı sayıda kombinasyon ekliyor ama istek artışı role göre biraz değişiyor. Varsayılan yöntemde okuma işleminin başarılı yanıtı, aynı isteğin izinli bir kullanıcıdaki yanıtıyla karşılaştırılır (bir ek istek); admin daha çok kaydı okuyabildiği için bu karşılaştırmadan daha çok yapar.

| Rol | Roller | Kombinasyon | İstek | Bir önceki satırdan fark | Bulgu | Denenemedi | CI işi (tahmin) |
|---|---|---|---|---|---|---|---|
| 2 (hesap) | — | 196 | ≈ 1.684 | — | — | — | 3 dk 43 sn |
| 3 | musteri, satici, admin | 294 | 2.529 | — | 0 | 0 | 5 dk 11 sn |
| 4 | musteri, satici, admin, musteri_2 | 392 | 3.368 | +839 | 0 | 0 | 6 dk 38 sn |
| 5 | musteri, satici, admin, musteri_2, satici_2 | 490 | 4.207 | +839 | 0 | 0 | 8 dk 05 sn |
| 6 | musteri, satici, admin, musteri_2, satici_2, admin_2 | 588 | 5.058 | +851 | 0 | 0 | 9 dk 33 sn |

## Kural (uç) sayısı

Bu kural dosyasında her kural ayrı bir uçtur; uç sayısı kural sayısına eşit. Her kural **tek başına** tarandı. Hücreler birbirinden bağımsız (her hücreden önce sıfırlama), bu yüzden süre kurallar üzerinden toplanır: kural başına istek toplamı (girişler bir kez sayılarak) **2.529**, tam tarama **2.529** (eşit).

Kuralın maliyetini uç sayısından çok **kaynağın durum sayısı** ve durumun **hazırlık derinliği** belirler: her hücrede kaynak sıfırdan oluşturulup istenen duruma getirilir (her geçiş bir istek ve bir doğrulama okuması). İade kuralları siparişi önce teslim edilmiş duruma getirdiği için en pahalılarıdır.

| Kural | Uç | Durum | Kombinasyon | İstek | İstek / kombinasyon | Birikimli istek |
|---|---|---|---|---|---|---|
| `siparis.goruntule` | `GET /siparisler/{id}` | 5 | 30 | 229 | 7,6 | 229 |
| `siparis.fatura` | `GET /siparisler/{id}/fatura` | 5 | 30 | 229 | 7,6 | 453 |
| `siparis.adres_degistir` | `PATCH /siparisler/{id}/adres` | 5 | 30 | 209 | 7,0 | 657 |
| `siparis.odeme` | `POST /siparisler/{id}/odeme` | 5 | 30 | 233 | 7,8 | 885 |
| `siparis.kargola` | `POST /siparisler/{id}/kargo` | 5 | 30 | 233 | 7,8 | 1.113 |
| `siparis.teslim` | `POST /siparisler/{id}/teslim` | 5 | 30 | 233 | 7,8 | 1.341 |
| `siparis.iptal` | `POST /siparisler/{id}/iptal` | 5 | 30 | 233 | 7,8 | 1.569 |
| `siparis.iade_ac` | `POST /siparisler/{id}/iade` | 5 | 30 | 209 | 7,0 | 1.773 |
| `iade.goruntule` | `GET /iadeler/{id}` | 3 | 18 | 257 | 14,3 | 2.025 |
| `iade.onayla` | `POST /iadeler/{id}/onay` | 3 | 18 | 257 | 14,3 | 2.277 |
| `iade.reddet` | `POST /iadeler/{id}/red` | 3 | 18 | 257 | 14,3 | 2.529 |

## CI süresi

`radde kapısı` işinin ölçülen adım süreleri (`ornekler/kurallar/siparis.yaml`, 1.370 istek, `saniyede_istek: 10`, `ubuntu-latest`):

| Çalıştırma | Olay | Tarama | İş toplamı | Tarama dışı |
|---|---|---|---|---|
| 51633498751 | PR #51 | 140 sn | 183 sn | 43 sn |
| 51634918765 | PR #51 | 138 sn | 182 sn | 44 sn |
| 51634150540 | PR #52 (kırmızı) | 142 sn | 191 sn | 49 sn |
| 51643142687 | main push | 138 sn | 178 sn | 40 sn |
| 51645545406 | PR #58 | 138 sn | 185 sn | 47 sn |

Tarama 1.370 istekte 138–142 sn sürüyor: hız sınırının verdiği 137 sn'nin hemen üstünde, yani CI'da süreyi motor ya da demo API değil **hız sınırı** belirliyor. Model: iş = 49 sn (tarama dışı adımların en kötüsü; ortalama 44,6 sn) + istek × 0,1036 sn (ölçülen en yavaş istek başı süre).

### Yüksek hızlarda CI kapasitesi

Tam kural dosyası CI'da üç hız sınırında tarandı (`.github/workflows/deney3-ci.yml`, çalıştırma 51652766010; düzeltilmiş demo API, `--en-az-denenen 100`, üçünde de çıkış `0`):

| `saniyede_istek` | İstek | Gerçek istek/sn | Verim | Tarama | İş toplamı | 10 dakikada en çok istek |
|---|---|---|---|---|---|---|
| 10 | 2.530 | 10,0 | %100 | 254 sn | 5 dk 00 sn | 5.510 |
| 50 | 2.530 | 44,5 | %89 | 58 sn | 1 dk 42 sn | 24.519 |
| 100 | 2.530 | 74,5 | %74 | 35 sn | 1 dk 17 sn | 41.049 |

Sınır sütunu her hızın kendi gerçek istek/sn'sinden ve 49 sn sabitten hesaplandı. Özetteki 5.318 istek ise kapının beş çalıştırmasının en yavaş istek başı süresinden (ihtiyatlı) geliyor.

- **Model doğrulandı:** 10 istek/sn'de 2.530 istek için model 5 dk 11 sn diyor, ölçülen iş 5 dk 00 sn (model 11 sn ihtiyatlı).
- **Yüksek hızda sınırı motor ve demo API koyuyor:** 100 istek/sn istendiğinde gerçek hız 74,5 istek/sn (%74). İkisi aynı runner'da çalışıyor; her istek sırayla atılıyor.

## Tartışma: 10 dakika kabul edilebilir mi?

- Ölçüm sırasında kapı `siparis.yaml` ile 1.370 istek atıyordu, işi en çok 3 dk 11 sn sürdü; tam kural dosyası (2.529 istek) **5 dk 11 sn**. İkisi de sınırın içinde.
- Sınır, hız 10 istek/sn'de **5.318** istek. Bu kural dosyasıyla 6 role kadar sığıyor (6 rolde pay 27 sn); daha büyük API'lerde kural sayısı ve durum derinliği büyüdükçe sınır aşılır.
- En büyük kaldıraç `saniyede_istek`: 10 → 100 tam kural dosyasının kapı işini 5 dk 00 sn'den **1 dk 17 sn**'ye indiriyor; 10 dakikaya sığan istek 5.510'den **41.049**'e çıkıyor. Bu yalnızca hedef CI'daki yerel demo API olduğunda yapılmalı; gerçek (paylaşılan) ortamlarda hız düşük tutulur ve süre hız sınırıyla belirlenir.
- Kombinasyon sayısı kural, rol, sahiplik ve durum sayılarının çarpımı olduğu için, sınıra yaklaşan projelerde PR'da yalnızca değişen kaynağın kurallarını, `main`'de tam dosyayı taramak (ve `--yalniz-yeni` ile eski bulguları ayırmak) makul bir bölüştürme.

## Geçerlilik sınırları

- Sanal roller kopyaladıkları rolle aynı izinlere sahip. Kararın istek sayısı izinlere bağlı: yazma işlemlerinde durum her seferinde yeniden okunur, okuma işlemlerinde başarılı yanıt izinli bir kullanıcının yanıtıyla karşılaştırılır. Farklı izinleri olan gerçek bir rol bu yüzden birkaç istek farklı ekleyebilir; kombinasyon başına istek bir **ortalama**dır.
- İstek sayıları uygulamanın içinden ölçüldü. `radde tara` komutu taramadan önce bütün kullanıcıları giriş yaptırdığı için (T37) ağ üzerinden bir giriş isteği fazla atar (CI'da 2.530, burada 2.529); süre farkı ihmal edilebilir.
- CI süreleri tek bir runner türünden (`ubuntu-latest`), her hız için tek çalıştırmadan; runner'lar arasında birkaç saniyelik oynama var (kapının beş çalıştırmasında tarama 138–142 sn).
