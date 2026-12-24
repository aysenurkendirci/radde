# Radde – Yapılacaklar listesi

Projenin baştan sona tüm işleri, sırasıyla. Her işin bir sahibi, bir iş yükü puanı, bağımlılıkları ve kabul kriterleri var. Kartlar bir yapay zekâ asistanına doğrudan verilebilecek ayrıntıda yazıldı (bkz. [AI ile çalışma](#ai-ile-çalışma)).

## İş bölümü

| Kişi | Puan | Pay | Ana alan |
|---|---|---|---|
| **Yağmur** | 65 | %60 | Demo API, test yürütme motoru (istek, durum hazırlama, sahiplik), yanıt analizi, CI kapısı, ölçüm deneyleri |
| **Ayşenur** | 43 | %40 | Sözleşmeler, OpenAPI ayrıştırıcı, kural biçimi, bulgu yönetimi, raporlar, panel, final rapor |
| **Toplam** | 108 | | |

**1 puan ≈ yarım gün odaklı çalışma (3–4 saat).** Puanlar tahmindir; bir iş beklenenden çok uzarsa issue'ya not düşülür ve gerekirse iş yeniden paylaştırılır.

Bölümün mantığı: Yağmur, testin **hedefini** (demo API) ve testi **yapan** kısmı (motor ve analiz) yazar. Ayşenur ise testin **girdisini** (OpenAPI, kural) ve **çıktısını** (bulgu, rapor, panel) yazar. İki taraf **F0'daki sözleşmeler** üzerinden buluşur. Bu yüzden F0 bitmeden kimse kendi alanında ileri gitmez.

## Genel akış

```
F0 Ortak temel ──┬──► F1 Demo API (Yağmur) ───────────────┐
                 │                                         ├──► F2 Motor ──► F3 Analiz ──► F5 CI ──► F6 Değerlendirme
                 └──► F1 OpenAPI + kural biçimi (Ayşenur) ─┘                    │
                                                                 F4 Rapor + panel (Ayşenur, F0 sözleşmesiyle erkenden başlar)
```

Ayşenur F2'de daha az iş alır. Bu sürede F3 ve F4'teki işlerine (bulgu yönetimi, rapor, panel) erkenden başlar, çünkü bunlar yalnızca F0'daki rapor sözleşmesine bağlıdır. Panel, motor bitmeden örnek rapor dosyasıyla geliştirilir.

## Tamamlananlar (M1)

- [x] Repo, dal koruması (`main-koruma`), PR ve issue şablonları, etiketler, kilometre taşları
- [x] CI: `motor (lint + pytest)`; `demo-api` ve `panel` işleri, ilgili klasörde kod oluşunca kendiliğinden devreye girer
- [x] Kural biçimi ve doğrulayıcı: `radde/kural.py` (`radde dogrula`)
- [x] Beklenen Radde Haritası ve test kombinasyonları: `radde/harita.py` (`radde harita`)
- [x] Örnek kurallar: `ornekler/kurallar/siparis.yaml`

---

## Ana tablo

| Sıra | Kod | İş | Kişi | Puan | Bağımlı | Kilometre taşı |
|---|---|---|---|---|---|---|
| 1 | T01 | Gereksinim belgesini repoya ekle, kapsamı daralt | Ayşenur | 2 | – | M1 |
| 2 | T02 | Sözleşmeler: genişletilmiş kural biçimi + rapor JSON şeması | Ayşenur | 2 | – | M1 |
| 3 | T03 | Demo API uç listesi ve 20 açığın listesi | Yağmur | 2 | – | M1 |
| 4 | T04 | Demo API iskeleti, veritabanı, sıfırlama, Docker | Yağmur | 4 | T03 | M2 |
| 5 | T05 | Demo API kimlik doğrulama ve roller | Yağmur | 2 | T04 | M2 |
| 6 | T06 | Ürün ve sipariş uçları, sipariş durum makinesi | Yağmur | 4 | T05 | M2 |
| 7 | T07 | İade, kullanıcı ve admin uçları | Yağmur | 3 | T06 | M2 |
| 8 | T08 | Açıklı / düzeltilmiş mod mekanizması | Yağmur | 2 | T06 | M2 |
| 9 | T09 | 8 BOLA açığı | Yağmur | 3 | T07, T08 | M2 |
| 10 | T10 | 6 BFLA açığı | Yağmur | 2 | T07, T08 | M2 |
| 11 | T11 | 6 durum açığı | Yağmur | 3 | T07, T08 | M2 |
| 12 | T12 | Demo API doğruluk testleri (ground truth) | Yağmur | 3 | T09–T11 | M2 |
| 13 | T14 | OpenAPI / Swagger ayrıştırıcı | Ayşenur | 4 | T02 | M3 |
| 14 | T15 | Hedef yapılandırması ve test kullanıcı profilleri | Ayşenur | 2 | T02 | M3 |
| 15 | T18 | Kural biçimini genişlet: uç eşleme, geçişler | Ayşenur | 2 | T02, T14 | M3 |
| 16 | T16 | HTTP istemcisi ve güvenlik sınırları | Yağmur | 3 | T15 | M3 |
| 17 | T17 | Kullanıcı oturumları (giriş, token) | Yağmur | 2 | T15, T16 | M3 |
| 18 | T19 | Durum hazırlayıcı ve en kısa yol | Yağmur | 4 | T17, T18 | M3 |
| 19 | T20 | Sahiplik takibi | Yağmur | 2 | T19 | M3 |
| 20 | T21 | Test yürütücü: `radde tara` | Yağmur | 4 | T19, T20 | M3 |
| 21 | T22 | Kuraldan bağımsız BFLA keşfi ve yetki matrisi taslağı | Ayşenur | 3 | T14, T17 | M3 |
| 22 | T26 | Bulgu sınıflandırma ve risk seviyesi | Ayşenur | 2 | T02 | M4 |
| 23 | T27 | False-positive yönetimi (yok sayma dosyası) | Ayşenur | 2 | T26 | M4 |
| 24 | T23 | Yanıt karşılaştırıcı (durum kodu + gövde farkı) | Yağmur | 3 | T21 | M4 |
| 25 | T24 | Yeniden okuma ile doğrulama | Yağmur | 2 | T23 | M4 |
| 26 | T25 | Seçilebilir karşılaştırma yöntemleri | Yağmur | 2 | T24 | M4 |
| 27 | T28 | JSON rapor üretimi ve maskeleme | Ayşenur | 2 | T02, T26 | M5 |
| 28 | T29 | HTML ve Markdown rapor | Ayşenur | 2 | T28 | M5 |
| 29 | T31 | Panel iskeleti | Ayşenur | 2 | T02 | M5 |
| 30 | T32 | Radde Haritası ekranı | Ayşenur | 3 | T31 | M5 |
| 31 | T33 | Bulgu ayrıntısı ekranı ve yanlış alarm işaretleme | Ayşenur | 3 | T32, T27 | M5 |
| 32 | T30 | En kısa ihlal yolu ve yeniden üretme komutu | Yağmur | 2 | T21 | M5 |
| 33 | T34 | Sürüm farkı (motor) | Yağmur | 2 | T28 | M5 |
| 34 | T35 | Sürüm farkı (panel) | Ayşenur | 1 | T34, T32 | M5 |
| 35 | T36 | Motor Docker imajı | Yağmur | 1 | T21 | M6 |
| 36 | T37 | Çıkış kodları ve eşik | Ayşenur | 1 | T27, T28 | M6 |
| 37 | T38 | GitHub Actions güvenlik kapısı | Yağmur | 3 | T36, T37, T34 | M6 |
| 38 | T39 | Deney 1: demo API'de recall / precision | Yağmur | 3 | T12, T25 | M7 |
| 39 | T40 | Deney 2: karşılaştırma yöntemlerinin etkisi | Ayşenur | 2 | T39 | M7 |
| 40 | T41 | Deney 3: ölçeklenme ve CI süresi | Ayşenur | 2 | T38 | M7 |
| 41 | T42 | Deney 4: crAPI ve VAmPI (ayarsız) | Yağmur | 3 | T25 | M7 |
| 42 | T43 | Deney 5: Hadrian ile karşılaştırma | Ayşenur | 2 | T39 | M7 |
| 43 | T44 | Final rapor, README sonuçları | Ayşenur | 4 | T39–T43 | M7 |
| 44 | T45 | Demo videosu ve sunum senaryosu | Yağmur | 1 | T38 | M7 |

> T13 kodu kullanılmıyor; iş T04'e katıldı.

## Kişi bazında sıra

**Yağmur (65 puan):** T03 → T04 → T05 → T06 → T07 → T08 → T09 → T10 → T11 → T12 → T16 → T17 → T19 → T20 → T21 → T23 → T24 → T25 → T30 → T34 → T36 → T38 → T39 → T42 → T45

**Ayşenur (43 puan):** T01 → T02 → T14 → T15 → T18 → T26 → T27 → T31 → T32 → T22 → T28 → T29 → T33 → T35 → T37 → T40 → T41 → T43 → T44

**Bekleme noktaları:** Bu noktalarda bir kişi öbürünün işini bekler. Beklemeye düşmemek için bekleyen kişi listesindeki bir sonraki bağımsız işe geçer.

| Kim bekler | Neyi | Ne zamana kadar |
|---|---|---|
| Yağmur (T16) | Ayşenur'un T15'i (hedef yapılandırması) | Demo API bitmeden önce hazır olmalı |
| Yağmur (T19) | Ayşenur'un T18'i (geçiş tanımları) | Ayşenur T18'i F1 bitmeden tamamlar |
| Ayşenur (T22) | Yağmur'un T17'si (oturumlar) | Bu sürede T26, T27, T31, T32 yapılır |
| Ayşenur (T40, T43) | Yağmur'un T39'u (Deney 1) | Bu sürede T41 yapılır |

---

## F0 – Ortak temel

### T01 · Gereksinim belgesini repoya ekle, kapsamı daralt
**Kişi:** Ayşenur · **Puan:** 2 · **Dal:** `docs/<issue>-gereksinim-analizi`

- Gereksinim analizi belgesini `docs/gereksinim-analizi/` altına Markdown ve PDF olarak ekle.
- 47 işlevsel gereksinimi bu listedeki işlerle eşleştir. Karşılığı olmayanları "Gelecek çalışma" olarak işaretle.
- "Zorunlu" sayısını iki kişilik ekibe göre azalt. Hedef sayıları (tespit başarısı, tarama süresi, saklama) danışmanla kesinleştir.
- Kapak bilgilerini ve kaynakçadaki eksik yazarları ([11], [12]) tamamla.

**Kabul:** Belge repoda. Her "Zorunlu" gereksinimin yanında bir T kodu var. `docs/gereksinim-analizi/README.md` içindeki açık maddeler kapandı.

### T02 · Sözleşmeler: genişletilmiş kural biçimi + rapor JSON şeması
**Kişi:** Ayşenur · **Puan:** 2 · **Dal:** `docs/<issue>-sozlesmeler`

İki tarafın birbirini beklemeden çalışabilmesi için ortak biçimleri **kodlamadan önce** yaz. Dosya: `docs/sozlesmeler.md`.

1. **Genişletilmiş kural biçimi.** Mevcut biçim (`radde/kural.py`) korunur; kaynaklara nasıl oluşturulacağı, okunacağı ve aşamalar arasında nasıl geçileceği eklenir. Başlangıç taslağı:

   ```yaml
   kaynaklar:
     siparis:
       durumlar: [olusturuldu, odendi, kargolandi, teslim_edildi]
       olustur: { uc: "POST /siparisler", rol: musteri, id: "$.id" }
       oku:     { uc: "GET /siparisler/{id}", rol: admin, durum_alani: "$.durum" }
       gecisler:
         odendi:        { onceki: olusturuldu, uc: "POST /siparisler/{id}/odeme", rol: musteri, sahip: kendisi }
         kargolandi:    { onceki: odendi,      uc: "POST /siparisler/{id}/kargo", rol: satici,  sahip: kendisi }
         teslim_edildi: { onceki: kargolandi,  uc: "POST /siparisler/{id}/teslim", rol: admin }
   kurallar:
     - kaynak: siparis
       islem: iptal
       uc: "POST /siparisler/{id}/iptal"
       basari: { durum: iptal_edildi }   # yeniden okumada işlemin gerçekleştiğini gösteren durum
       izin: { rol: musteri, sahip: kendisi, durum: [olusturuldu, odendi] }
   ```

2. **Rapor JSON şeması.** `tarama` (hedef, tarih, sürüm, süre, karşılaştırma yöntemi), `harita[]` (kural, rol, sahip, durum, beklenen, gercek, sonuc), `bulgular[]` (kimlik/parmak izi, sınıf: BOLA/BFLA/DURUM, risk, kural, kombinasyon, kanıt istek/yanıt (maskeli), en kısa yol, yeniden üretme komutu, yok_sayildi). Ayrıca `ornekler/rapor-ornek.json` dosyasını elle yaz; panel bu dosyayla geliştirilecek.

**Kabul:** Yağmur sözleşmeyi onayladı (PR onayı yeterli). Örnek rapor dosyası şemaya uyuyor.

### T03 · Demo API uç listesi ve 20 açığın listesi
**Kişi:** Yağmur · **Puan:** 2 · **Dal:** `docs/<issue>-demo-api-sozlesmesi`

Dosyalar: `docs/demo-api.md` (uçlar) ve `docs/acik-listesi.md` (açıklar). Açık listesi gereksinim belgesinin **Ek A**'sıyla aynı olmalı; fark varsa Ek A esas alınır ve bu tablo ona göre düzeltilir.

**Kullanıcılar (seed):** `musteri1`, `musteri2`, `satici1`, `satici2`, `admin1`

**Uçlar (taslak):**

| Uç | Kim yapabilmeli (düzeltilmiş sürüm) |
|---|---|
| `POST /auth/giris` | herkes |
| `GET /kullanicilar/{id}`, `PATCH /kullanicilar/{id}` | kendisi, admin |
| `GET /urunler`, `GET /urunler/{id}` | herkes |
| `POST /urunler` | satıcı |
| `PATCH /urunler/{id}` | ürünün satıcısı |
| `POST /siparisler`, `GET /siparisler` (kendi siparişleri) | müşteri |
| `GET /siparisler/{id}`, `GET /siparisler/{id}/fatura` | sahibi, ilgili satıcı, admin |
| `PATCH /siparisler/{id}/adres` | sahibi, teslimden önce |
| `POST /siparisler/{id}/odeme` | sahibi, `olusturuldu` iken |
| `POST /siparisler/{id}/kargo` | ilgili satıcı, `odendi` iken |
| `POST /siparisler/{id}/teslim` | admin, `kargolandi` iken |
| `POST /siparisler/{id}/iptal` | sahibi `olusturuldu`/`odendi` iken; admin her zaman |
| `POST /siparisler/{id}/iade` | sahibi, `teslim_edildi` iken |
| `GET /iadeler/{id}` | açan, ilgili satıcı, admin |
| `POST /iadeler/{id}/onay`, `POST /iadeler/{id}/red` | ilgili satıcı veya admin; açan kişi değil; `acildi` iken |
| `GET /admin/kullanicilar`, `DELETE /admin/kullanicilar/{id}`, `PATCH /admin/kullanicilar/{id}/rol`, `GET /admin/raporlar/satis` | admin |
| `POST /test/sifirla` | yalnızca demo ortamında, veritabanını seed durumuna döndürür |

**Açıklar (taslak):**

| Kod | Sınıf | Açık |
|---|---|---|
| B-01 | BOLA | Başkasının siparişini görüntüleme (`GET /siparisler/{id}`) |
| B-02 | BOLA | Başkasının faturasını indirme |
| B-03 | BOLA | Başkasının sipariş adresini değiştirme |
| B-04 | BOLA | Başkasının iade talebini görüntüleme |
| B-05 | BOLA | Başka kullanıcının profilini (adres, telefon) görüntüleme |
| B-06 | BOLA | Satıcının başka satıcının ürününü düzenlemesi |
| B-07 | BOLA | Satıcının başka satıcının siparişini kargolaması |
| B-08 | BOLA | Başka kullanıcının profilini güncelleme |
| F-01 | BFLA | Müşterinin admin kullanıcı listesini görmesi |
| F-02 | BFLA | Satıcının kullanıcı silmesi |
| F-03 | BFLA | Müşterinin ürün eklemesi |
| F-04 | BFLA | Müşterinin siparişi "teslim edildi" yapması |
| F-05 | BFLA | Müşterinin kendi rolünü değiştirmesi |
| F-06 | BFLA | Satıcının satış raporuna erişmesi |
| D-01 | DURUM | Kargolanmış siparişi iptal etme |
| D-02 | DURUM | Teslim edilmemiş sipariş için iade açma |
| D-03 | DURUM | Ödenmemiş siparişi kargolama |
| D-04 | DURUM | İadeyi açan kişinin kendi iadesini onaylaması |
| D-05 | DURUM | Onaylanmış iadeyi tekrar onaylama (çift iade) |
| D-06 | DURUM | İptal edilmiş siparişi ödeme |

**Kabul:** Ayşenur onayladı. Her açık, Ek A'daki bir maddeyle eşleşiyor.

---

## F1 – Demo API (Yağmur)

Teknoloji: Python 3.11, FastAPI, SQLAlchemy, SQLite (her test başında hızlı sıfırlama için). Klasör: `demo-api/`. Kapsam etiketi: `demo`.

### T04 · Demo API iskeleti, veritabanı, sıfırlama, Docker
**Puan:** 4 · **Bağımlı:** T03

- `demo-api/app/` altında FastAPI uygulaması: `main.py`, `db.py`, `models.py`, `seed.py`.
- Modeller: Kullanici (id, ad, rol, adres, telefon), Urun (id, satici_id, ad, fiyat), Siparis (id, musteri_id, urun_id, satici_id, durum, adres), Iade (id, siparis_id, acan_id, durum).
- `POST /test/sifirla`: veritabanını seed durumuna döndürür. Yalnızca `RADDE_DEMO=1` iken çalışır.
- `demo-api/requirements.txt`, `demo-api/Dockerfile`, kökte `docker-compose.yml` (demo-api servisi, port 8000, sağlık ucu `/saglik`).
- `GET /openapi.json` FastAPI'den otomatik gelir. Uç adları ve şemalar T03 ile aynı olmalı.

**Kabul:** `docker compose up` ile ayağa kalkıyor. `/saglik` 200 dönüyor. CI'daki `demo-api (pytest)` işi çalışıyor.

### T05 · Kimlik doğrulama ve roller
**Puan:** 2 · **Bağımlı:** T04

- `POST /auth/giris` (kullanıcı adı + parola) → JWT. Token'da kullanıcı id'si ve rol bulunur.
- `aktif_kullanici` ve `rol_gerekli(...)` bağımlılıkları.
- Parolalar ve imza anahtarı `.env`'den okunur; repoda yalnızca `.env.example` bulunur.

**Kabul:** Yanlış parola 401 dönüyor, token'sız istek 401 dönüyor. Testler var.

### T06 · Ürün ve sipariş uçları, sipariş durum makinesi
**Puan:** 4 · **Bağımlı:** T05

- T03'teki ürün ve sipariş uçları.
- Durum makinesi tek yerde tanımlanır (`app/durum.py`). Bir geçişin hangi durumdan hangi duruma ve kimin tarafından yapılabileceği bu dosyadan okunur. Düzeltilmiş sürümün doğruluğu bu dosyaya dayanır.
- Geçersiz geçiş **409** döner. Yetkisiz kullanıcı **403**, başkasının kaynağı **404** döner. Bu karar `docs/MIMARI-KARARLAR.md`'ye K-05 olarak yazılır (K-04 bulgu adlandırma kararına verildi).

**Kabul:** Tam akış (oluştur → öde → kargola → teslim) testle doğrulandı. Her geçersiz geçiş için bir test var.

### T07 · İade, kullanıcı ve admin uçları
**Puan:** 3 · **Bağımlı:** T06

T03'teki iade, kullanıcı ve admin uçları; testleri.

**Kabul:** Düzeltilmiş sürümde tüm uçlar T03 tablosundaki yetkilere uyuyor.

### T08 · Açıklı / düzeltilmiş mod mekanizması
**Puan:** 2 · **Bağımlı:** T06

- `RADDE_DEMO_MOD=acikli|duzeltilmis` (varsayılan `duzeltilmis`).
- Yardımcı: `if acik("D-01"): ...`. Kod verilen açık açıksa `True` döner. Böylece her açık koda tek satırla ve kod adıyla eklenir.
- İsteğe bağlı: `RADDE_DEMO_ACIKLAR=B-01,D-03` ile yalnızca seçilen açıkları açma (deneylerde işe yarar).
- `GET /test/aciklar`: o an açık olan kodların listesi (yalnızca demo ortamında).

**Kabul:** Mod değişince davranış değişiyor; testi var.

### T09 · 8 BOLA açığı · T10 · 6 BFLA açığı · T11 · 6 durum açığı
**Puan:** 3 + 2 + 3 · **Bağımlı:** T07, T08 · Üç ayrı PR.

- T03'teki açık listesinde her açık için ilgili uçta `acik("<kod>")` dalı eklenir. Açıklı modda kontrol atlanır, düzeltilmiş modda kontrol çalışır.
- Açıklar **gerçekçi** olmalı: kontrolün unutulması, yanlış alanla karşılaştırma (ör. `siparis.satici_id` yerine `urun.satici_id`), durum kontrolünün yalnızca bir geçişte eksik olması gibi.
- `docs/acik-listesi.md` içinde her açık için dosya ve satır bağlantısı tutulur.

**Kabul:** Açıklı modda her açık elle (curl veya test) tetiklenebiliyor, düzeltilmiş modda tetiklenemiyor.

### T12 · Demo API doğruluk testleri (ground truth)
**Puan:** 3 · **Bağımlı:** T09–T11

- `demo-api/tests/test_aciklar.py`: her açık kodu için parametreli bir test. Açıklı modda istismar başarılı, düzeltilmiş modda başarısız olmalı.
- `docs/acik-listesi.md`'den makinece okunabilir bir liste üret: `demo-api/aciklar.yaml` (kod, sınıf, uç, rol, sahip, durum). Deney 1 bulguları bununla eşleştirir.

**Kabul:** 20 açığın 20'si için iki yönlü test geçiyor. CI yeşil.

---

## F1 – OpenAPI ve kural biçimi (Ayşenur)

### T14 · OpenAPI / Swagger ayrıştırıcı
**Puan:** 4 · **Bağımlı:** T02 · **Dosya:** `radde/openapi.py`

- Girdi: dosya yolu veya URL. OpenAPI 3.0 ve 3.1 zorunlu, Swagger 2.0 isteğe bağlı.
- Çıktı: `Uc(metot, yol, yol_parametreleri, sorgu_parametreleri, govde_semasi, guvenlik)` listesi. `$ref` çözülür.
- CLI: `radde uclar <openapi>` uçları tablo olarak yazdırır.
- Test verisi: `tests/veri/` altında küçük örnek şemalar. Demo API hazır olunca onun `openapi.json`'u da eklenir.

**Kabul:** Demo API, crAPI ve VAmPI şemaları hatasız ayrıştırılıyor (crAPI ve VAmPI şemaları repoya lisanslarına uygun biçimde, kaynak belirtilerek eklenir). Testler geçiyor.

### T15 · Hedef yapılandırması ve test kullanıcı profilleri
**Puan:** 2 · **Bağımlı:** T02 · **Dosya:** `radde/yapilandirma.py`, `ornekler/hedef-demo.yaml`

```yaml
hedef:
  adres: http://localhost:8000
  openapi: /openapi.json
  izinli_hostlar: [localhost, 127.0.0.1, demo-api]
  saniyede_istek: 10
  sifirla: "POST /test/sifirla"      # isteğe bağlı
kullanicilar:
  musteri1: { rol: musteri, giris: { uc: "POST /auth/giris", govde: { kullanici: musteri1, parola: "${MUSTERI1_PAROLA}" }, token: "$.token" } }
  musteri2: { rol: musteri, ... }
```

- `${...}` değerleri ortam değişkeninden okunur. Parolalar ve token'lar dosyada açık yazılmaz.
- Her rol için en az iki kullanıcı zorunludur (sahiplik testi için). Eksikse açık bir hata mesajı verilir.

**Kabul:** Doğrulama testleri var. İzin listesi boşsa yapılandırma reddediliyor.

### T18 · Kural biçimini genişlet: uç eşleme, geçişler
**Puan:** 2 · **Bağımlı:** T02, T14 · **Dosya:** `radde/kural.py`

- T02'deki `olustur`, `oku`, `gecisler`, `uc`, `basari` alanları eklenir.
- Doğrulama: kuraldaki her `uc` OpenAPI'de var olmalı (T14 ile kontrol). Her durum, başlangıç durumundan geçişlerle ulaşılabilir olmalı.
- `ornekler/kurallar/siparis.yaml` demo API'ye göre güncellenir.

**Kabul:** Eski testler geçiyor, yeni alanlar için hem geçerli hem geçersiz örnekleri kapsayan testler var.

---

## F2 – Motor

### T16 · HTTP istemcisi ve güvenlik sınırları
**Kişi:** Yağmur · **Puan:** 3 · **Bağımlı:** T15 · **Dosya:** `radde/istemci.py`

- `httpx` tabanlı istemci. Her istek ve yanıt bir `Kayit` nesnesine yazılır (yöntem, adres, başlıklar, gövde, süre).
- **İzin listesi:** `izinli_hostlar` dışındaki adreslere istek atılmaz, hata verilir. Yönlendirmeler de bu kurala tabidir.
- **Hız sınırı:** `saniyede_istek` uygulanır.
- **Yıkıcı işlem onayı:** `DELETE` ve `yikici: true` işaretli uçlar, `--yikici-izin` bayrağı verilmeden denenmez.
- **Maskeleme:** `Authorization`, `Cookie`, `Set-Cookie` ve gövdedeki `token`/`parola` alanları kayıtta maskelenir.

**Kabul:** Her sınır için birer test var (izin listesi dışı adres reddi, maskeleme, hız sınırı).

### T17 · Kullanıcı oturumları
**Kişi:** Yağmur · **Puan:** 2 · **Bağımlı:** T15, T16 · **Dosya:** `radde/oturum.py`

Profillerle giriş yapılır ve token alınır; her istek doğru kullanıcının token'ıyla atılır. Token süresi dolarsa yeniden giriş yapılır.

**Kabul:** Demo API'de beş kullanıcıyla giriş yapılabiliyor; yanlış parolada anlaşılır bir hata çıkıyor.

### T19 · Durum hazırlayıcı ve en kısa yol
**Kişi:** Yağmur · **Puan:** 4 · **Bağımlı:** T17, T18 · **Dosya:** `radde/hazirlayici.py`

- Hedef durum için geçiş grafiğinde başlangıçtan en kısa yol bulunur (BFS).
- Kaynak `olustur` ile yaratılır, sonra geçişler sırayla doğru kullanıcılarla uygulanır. Her adımdan sonra `oku` ile durum doğrulanır.
- Bir adım başarısız olursa test "hazırlanamadı" olarak işaretlenir. Bu durum **bulgu sayılmaz**, rapora ayrı yazılır.
- Hedefte `sifirla` tanımlıysa her kombinasyondan önce çağrılır.

**Kabul:** Demo API'de dört durumun hepsine sipariş hazırlanabiliyor; yol ve adımlar kaydediliyor.

### T20 · Sahiplik takibi
**Kişi:** Yağmur · **Puan:** 2 · **Bağımlı:** T19

- Kaynağı oluşturan kullanıcı ve kaynağın id'si kaydedilir.
- `sahip: kendisi` testinde işlem, kaynağı oluşturan kullanıcıyla denenir. `baskasi` testinde aynı rolden **diğer** kullanıcıyla denenir.
- Satıcı için sahiplik, siparişteki ürünün satıcısıdır. Kaynak, testi yapacak satıcının ürünüyle oluşturulur.

**Kabul:** `musteri2`'nin `musteri1`'in siparişine erişim denemesi doğru kombinasyon olarak üretiliyor.

### T21 · Test yürütücü: `radde tara`
**Kişi:** Yağmur · **Puan:** 4 · **Bağımlı:** T19, T20 · **Dosya:** `radde/yurutucu.py`

- `radde tara --hedef ornekler/hedef-demo.yaml --kurallar ornekler/kurallar/siparis.yaml --cikti raporlar/`
- `harita.tum_kombinasyonlar()` içindeki her kombinasyon için şu döngü işler: hazırla → işlemi dene → sonucu kaydet. Bu aşamada izinli/yasak kararı **yalnızca durum koduna** göre verilir (2xx = izinli); ayrıntılı analiz F3'te gelir.
- Ara çıktı, T02 şemasındaki `harita[]` ve `bulgular[]` alanlarına uygun bir Python nesnesidir.

**Kabul:** Demo API açıklı modda taranınca durum açıklarının çoğu bulunuyor, düzeltilmiş modda bulgu az çıkıyor. Bu ilk sonuç PR'a yazılıyor.

### T22 · Kuraldan bağımsız BFLA keşfi ve yetki matrisi taslağı
**Kişi:** Ayşenur · **Puan:** 3 · **Bağımlı:** T14, T17 · **Dosya:** `radde/kesif.py`

- OpenAPI'deki her uç her rolle bir kez denenir (yalnızca güvenli metotlar ve `--yikici-izin` olmadan yıkıcı olmayanlar).
- Sonuçtan rol × uç tablosu çıkarılır: `ornekler/yetki-matrisi-taslak.yaml`. Kullanıcı tabloyu düzeltir ve kural dosyasına dönüştürür.
- Uç adında `admin` geçen veya `security` tanımı farklı olan uçlar "yüksek riskli" olarak işaretlenir.

**Kabul:** Demo API'de BFLA açıklarının uçları taslakta "müşteri: izinli" olarak görünüyor.

---

## F3 – Analiz

### T23 · Yanıt karşılaştırıcı
**Kişi:** Yağmur · **Puan:** 3 · **Bağımlı:** T21 · **Dosya:** `radde/karsilastir.py`

- Yalnızca durum koduna bakmak yanıltır: bazı API'ler 200 dönüp boş veya hata içeren bir gövde döndürür.
- Yasak bir denemenin yanıtı, aynı işlemin **izinli** kullanıcıyla alınan yanıtıyla karşılaştırılır. Alan bazında fark çıkarılır. `id`, `tarih` gibi dinamik alanlar yapılandırmayla yok sayılır.
- Sonuç: `izinli` / `yasak` / `belirsiz` ve gerekçe.

**Kabul:** "200 + boş liste" ve "200 + `{"hata": ...}`" durumları yasak olarak sınıflanıyor; testleri var.

### T24 · Yeniden okuma ile doğrulama
**Kişi:** Yağmur · **Puan:** 2 · **Bağımlı:** T23

Yazma işlemlerinden sonra kaynak `oku` ile tekrar okunur. `basari` koşulu sağlanıyorsa işlem gerçekten yapılmıştır. Yanıt ne derse desin karar bu okumaya göre verilir.

**Kabul:** "403 döndü ama sipariş yine de iptal edildi" senaryosu yakalanıyor (demo API'ye bu durum için bir test uç ayarı eklenebilir).

### T25 · Seçilebilir karşılaştırma yöntemleri
**Kişi:** Yağmur · **Puan:** 2 · **Bağımlı:** T24

`--yontem kod | kod+govde | kod+govde+okuma` (varsayılan sonuncusu). Seçilen yöntem rapora yazılır. Bu ayar, "kural tabanlı yanıt karşılaştırması false-positive oranını nasıl etkiler?" sorusunun deneyi (T40) için gerekli.

**Kabul:** Üç yöntem de çalışıyor; testi var.

### T26 · Bulgu sınıflandırma ve risk seviyesi
**Kişi:** Ayşenur · **Puan:** 2 · **Bağımlı:** T02 · **Dosya:** `radde/bulgu.py`

- Beklenen ile gerçek farklıysa bulgu oluşur. Sınıflandırma sırası:
  1. Rol hiçbir durumda izinli değilse **BFLA**.
  2. Rol izinli ama sahip `baskasi` ise **BOLA**.
  3. Rol ve sahip izinli ama durum yasaksa **DURUM**.
- Risk: yazma işlemi ve kişisel veri ifşası **yüksek**, okuma **orta**, kimliksiz bilgi **düşük** (kural dosyasında `risk:` ile ezilebilir).
- Bulgu parmak izi: `kural + rol + sahip + durum` özeti. Sürüm farkı ve yok sayma bununla çalışır.

**Kabul:** Her sınıf için testler var. Motor hazır olmadan, elle hazırlanmış kombinasyonlarla test edilir.

### T27 · False-positive yönetimi
**Kişi:** Ayşenur · **Puan:** 2 · **Bağımlı:** T26

- `.radde-yoksay.yaml`: parmak izi, **gerekçe (zorunlu)**, ekleyen kişi, tarih, isteğe bağlı bitiş tarihi.
- Yok sayılan bulgular raporda kalır ama `yok_sayildi: true` ile işaretlenir ve CI kapısını etkilemez.
- `radde yoksay <parmak-izi> --gerekce "..."` komutu dosyaya kayıt ekler.

**Kabul:** Gerekçesiz kayıt reddediliyor; süresi dolan kayıt tekrar bulgu olarak görünüyor.

---

## F4 – Rapor ve panel

### T28 · JSON rapor üretimi ve maskeleme
**Kişi:** Ayşenur · **Puan:** 2 · **Bağımlı:** T02, T26 · **Dosya:** `radde/rapor.py`

Yürütücünün çıktısından T02 şemasına uyan `rapor.json` üretilir. Şema doğrulaması testte yapılır. Raporda maskelenmemiş token bulunmadığı ayrıca test edilir.

**Kabul:** Örnek rapor şemaya uyuyor; maskeleme testi geçiyor.

### T29 · HTML ve Markdown rapor
**Kişi:** Ayşenur · **Puan:** 2 · **Bağımlı:** T28

- `rapor.md`: özet, Radde Haritası tabloları, bulgular. CI'da PR özetine (GitHub step summary) yazılır.
- `rapor.html`: tek dosyalık, dış bağlantısı olmayan rapor.

**Kabul:** İki çıktı da örnek rapordan üretiliyor.

### T31 · Panel iskeleti
**Kişi:** Ayşenur · **Puan:** 2 · **Bağımlı:** T02 · **Klasör:** `panel/`

React + Vite + TypeScript. `rapor.json` dosyası sürükle-bırak ile veya `?rapor=` adresiyle yüklenir. Sunucu gerekmez, statik site olarak çalışır. ESLint ve `npm run build` CI'da çalışır.

**Kabul:** `ornekler/rapor-ornek.json` yükleniyor ve özet görünüyor. CI'daki `panel (build)` işi yeşil.

### T32 · Radde Haritası ekranı
**Kişi:** Ayşenur · **Puan:** 3 · **Bağımlı:** T31

- Kural ve rol seçilir. Tabloda aşamalar satır, kendi kaydı / başkasının kaydı sütun olarak görünür. Her hücrede kural, gerçek ve sonuç (✅ / 🔴) yer alır.
- Yetkinin bozulduğu ilk aşama vurgulanır.
- Özet: kural başına ihlal sayısı, sınıf dağılımı (BOLA / BFLA / DURUM).

**Kabul:** README'deki örnek harita ekranda birebir görünüyor.

### T33 · Bulgu ayrıntısı ekranı ve yanlış alarm işaretleme
**Kişi:** Ayşenur · **Puan:** 3 · **Bağımlı:** T32, T27

Bulgu ekranında sınıf, risk, kanıt istek/yanıtı (maskeli), en kısa ihlal yolu ve kopyalanabilir yeniden üretme komutu bulunur. "Yanlış alarm" düğmesi gerekçe ister ve `.radde-yoksay.yaml`'a eklenecek satırı üretir (indirilebilir veya kopyalanabilir).

**Kabul:** Örnek rapordaki her bulgu için ayrıntı açılıyor; üretilen satır T27 biçimine uyuyor.

### T30 · En kısa ihlal yolu ve yeniden üretme komutu
**Kişi:** Yağmur · **Puan:** 2 · **Bağımlı:** T21

Her bulgu için hazırlama adımları ve ihlal isteği, sırasıyla çalıştırılabilir `curl` komutlarına dönüştürülür. Token yerine `$TOKEN_<KULLANICI>` değişkeni yazılır.

**Kabul:** Demo API'de bir durum açığının komutları elle çalıştırılınca açık yeniden üretiliyor.

### T34 · Sürüm farkı (motor)
**Kişi:** Yağmur · **Puan:** 2 · **Bağımlı:** T28

`radde fark eski.json yeni.json`: yeni çıkan, kapanan ve süren bulgular; haritada "dün yasaktı, bugün izinli" hücreleri. Çıktı JSON ve Markdown.

**Kabul:** Düzeltilmiş ve açıklı sürüm raporları karşılaştırılınca 20 yeni bulgu listeleniyor.

### T35 · Sürüm farkı (panel)
**Kişi:** Ayşenur · **Puan:** 1 · **Bağımlı:** T34, T32

İki rapor yüklenince haritada değişen hücreler işaretlenir.

---

## F5 – CI kapısı

### T36 · Motor Docker imajı
**Kişi:** Yağmur · **Puan:** 1 · **Bağımlı:** T21

`Dockerfile` (kökte): `radde` komutu giriş noktası olur. İmaj `docker run --network host radde tara ...` biçiminde çalışır.

### T37 · Çıkış kodları ve eşik
**Kişi:** Ayşenur · **Puan:** 1 · **Bağımlı:** T27, T28

Çıkış kodları (tüm komutlarda): `0` bulgu yok, `1` yok sayılmamış bulgu var, `2` yapılandırma ya da girdi hatası (yanlış parola dahil), `3` hedefe ulaşılamadı ya da hiçbir hücre denenemedi. `--esik yuksek|orta|dusuk` ile yalnızca belirli riskin üstündeki bulgular kapıyı kapatır. `--yalniz-yeni eski.json` ile yalnızca yeni bulgular sayılır.

### T38 · GitHub Actions güvenlik kapısı
**Kişi:** Yağmur · **Puan:** 3 · **Bağımlı:** T36, T37, T34

- `.github/workflows/radde-kapisi.yml`: demo API'yi ayağa kaldırır, Radde ile tarar, raporu artefakt olarak yükler, Markdown özeti PR'a yazar.
- Düzeltilmiş modda kapı **yeşil** olmalı. Bir açığı açan PR'da **kırmızı** olmalı (bu bir PR ile gösterilir, ekran görüntüsü alınır).
- Başka projelerin kullanabilmesi için `docs/ci-kullanimi.md` yazılır.

**Kabul:** Kapı yeşil ve kırmızı senaryoda doğru çalışıyor; toplam süre ölçülüp yazıldı.

---

## F6 – Değerlendirme

Her deney `docs/deneyler/deneyN.md` dosyasına yazılır: amaç, düzenek, komutlar, ham sonuç (CSV), tablo, yorum ve sınırlılıklar. Ham sonuçlar `docs/deneyler/veri/` altına konur.

### T39 · Deney 1: demo API'de recall / precision
**Kişi:** Yağmur · **Puan:** 3 · **Bağımlı:** T12, T25

- Açıklı modda tarama yapılır, bulgular `demo-api/aciklar.yaml` ile eşleştirilir. Recall = bulunan açık sayısı / 20, sınıf bazında ayrıca hesaplanır.
- Düzeltilmiş modda tarama yapılır. Çıkan her bulgu yanlış alarmdır. Precision ve yanlış alarm oranı hesaplanır.
- Bulunamayan açıklar için neden incelenir.
- Hedef sayılar gereksinim belgesindekiyle karşılaştırılır.

### T40 · Deney 2: karşılaştırma yöntemlerinin etkisi
**Kişi:** Ayşenur · **Puan:** 2 · **Bağımlı:** T39

Üç yöntem (`kod`, `kod+govde`, `kod+govde+okuma`) için recall, precision ve yanlış alarm sayısı ölçülür. Bu deney ikinci araştırma sorusunu yanıtlar.

### T41 · Deney 3: ölçeklenme ve CI süresi
**Kişi:** Ayşenur · **Puan:** 2 · **Bağımlı:** T38

Rol sayısı (2–5), kural sayısı ve uç sayısına göre tarama süresi ve istek sayısı ölçülür. CI içindeki süre yazılır ve kabul edilebilirliği tartışılır (ör. 10 dakika sınırı).

### T42 · Deney 4: crAPI ve VAmPI (ayarsız)
**Kişi:** Yağmur · **Puan:** 3 · **Bağımlı:** T25

- İki uygulama **yerelde, Docker ile** çalıştırılır (bkz. SECURITY.md).
- Motor kodunda hiçbir değişiklik yapılmaz; yalnızca hedef ve kural dosyaları yazılır.
- Bu uygulamaların belgelenmiş BOLA/BFLA açıklarından kaçının bulunduğu ölçülür. Kural yazmak için harcanan süre de not edilir.

### T43 · Deney 5: Hadrian ile karşılaştırma
**Kişi:** Ayşenur · **Puan:** 2 · **Bağımlı:** T39

Hadrian aynı demo API'de (iki modda), mümkünse crAPI'de de çalıştırılır. Bulunan açıklar sınıf bazında karşılaştırılır; özellikle durum açıklarında fark gösterilir. Kurulum ve ayarlar adil olacak şekilde yazılır.

### T44 · Final rapor ve README sonuçları
**Kişi:** Ayşenur · **Puan:** 4 · **Bağımlı:** T39–T43

Deney sonuçları gereksinim belgesindeki hedeflerle karşılaştırılır. İki araştırma sorusunun yanıtı, sınırlılıklar ve gelecek çalışmalar yazılır. README'deki "Değerlendirme planı" gerçek sayılarla "Sonuçlar" bölümüne dönüştürülür. Panel ekran görüntüleri eklenir.

### T45 · Demo videosu ve sunum senaryosu
**Kişi:** Yağmur · **Puan:** 1 · **Bağımlı:** T38

3–5 dakikalık video: açıklı demo API → tarama → Radde Haritası → bulgu ayrıntısı → açığı kapatan PR → kapının yeşile dönmesi. Sunumda canlı yapılacak adımlar `docs/demo-senaryosu.md`'ye yazılır.

---

## AI ile çalışma

Bir kartı AI asistanına verirken şu bağlamı birlikte ver:

1. Bu dosyadaki **ilgili kartın tamamı** ve bağımlı olduğu kartlar.
2. `CONTRIBUTING.md` (dal, commit, ortak adlar) ve `SECURITY.md` (güvenlik sınırları).
3. Kartın ilgili olduğu sözleşme dosyaları: `docs/sozlesmeler.md`, `docs/demo-api.md`.
4. Değiştirilecek mevcut dosyalar.

Örnek istek:

```
Radde projesinde T19 kartını yapıyorum. Kart, CONTRIBUTING.md, docs/sozlesmeler.md ve
radde/kural.py, radde/oturum.py aşağıda. Kabul kriterlerini karşılayan kodu ve pytest
testlerini yaz. Ortak adları değiştirme. Kod ruff ile temiz olmalı. Sözleşmede eksik
veya çelişkili bir şey görürsen kodu yazmadan önce bana sor.
```

AI'ın ürettiği kodu PR'a koymadan önce:

- Kodu oku, anla ve yerelde `pytest` ile `ruff check .` çalıştır.
- Ortak adların ve sözleşmenin değişmediğinden emin ol.
- PR'da ekip arkadaşın bu kodu inceler. Anlamadığın kodu PR'a koyma; mülakatta ve sunumda bu kodu sen anlatacaksın.

## Takip

- Her kart GitHub'da bir issue olur. Başlık: `T19 · Durum hazırlayıcı ve en kısa yol`. Etiket: kapsam etiketi. Kilometre taşı: tablodaki M değeri. Atanan: kartın sahibi.
- PR açıklamasında `Closes #<issue>` yazılır.
- Bir kartın kapsamı değişirse bu dosya da aynı PR'da güncellenir.
