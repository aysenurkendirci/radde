# Deney 4: VAmPI (motor ayarsız)

> Bu dosya `python deneyler/deney4.py` ile üretilir, elle düzenlenmez.

**Ortam:** radde 0.1.0 · `erev0s/vampi@sha256:d3d562f8fc1660767228018cc9f48a26782321a3f142f319b13592061284bd71` · kurallar `ornekler/deney4/vampi.yaml` (4 kural, 24 kombinasyon) · yöntem `kod+govde+okuma` · istek: açıklı 119, düzeltilmiş 115 · tarama denemesi: açıklı 2, düzeltilmiş 1 · süre makineye bağlı olduğu için yazılmaz

## Özet

| Ölçüt | Değer |
|---|---|
| Belgelenmiş yetki açığı | 4 |
| Kuralı yazılabilen | 3 |
| Bulunan | 2 (V-01, V-03) |
| Ayırt edilemeyen (düzeltilmiş modda da aynı ihlal) | 1 (V-02) |
| Bulundu ama yanlış sınıflandı | 1 (V-01) |
| Recall (kuralı yazılabilenler) | %67 |
| Recall (belgelenmiş tüm yetki açıkları) | %50 |
| Düzeltilmiş modda yanlış alarm | 4 / 12 yasak hücre (%33); tekil (rol, durum): 2 / 3 · kurallar: hesap.parola_degistir |
| Denenemeyen hücre | açıklı 0, düzeltilmiş 0 |

## Açıklar

Kaynaklarda sahiplik tanımlı olmadığından `kendisi` ve `baskasi` aynı kullanıcıyla denenir; her sonuç iki hücrede görünür. İhlal sütunlarında parantez içindeki sayı tekil (rol, durum) sayısıdır.

| Kod | Açık | Belgelenen sınıf | Raporlanan sınıf | Kural | Açıklı modda ihlal | Düzeltilmiş modda ihlal | Sonuç |
|---|---|---|---|---|---|---|---|
| V-01 | Broken Object Level Authorization (kitabın gizli içeriği) | BOLA | BFLA | `kitap.goruntule` | 4 (2) | 0 (0) | bulundu, yanlış sınıf |
| V-02 | Unauthorized Password Change (başkasının parolası) | BOLA | BFLA | `hesap.parola_degistir` | 4 (2) | 4 (2) | ayırt edilemedi |
| V-03 | Excessive Data Exposure (hata ayıklama ucu parolaları döker) | BFLA | BFLA | `hesap.hata_ayiklama_listesi` | 4 (2) | 4 (2), açık bu modda da var | bulundu |
| V-04 | Mass Assignment (kayıtta admin: true) | BFLA | — | yazılamadı | — | — | kural yazılamadı |

Kural yazılamayanlar:

- **V-04:** Yetki, istek gövdesindeki bir alanla yükseltiliyor. Kural biçimi erişimi rol, sahiplik ve durumla ifade eder; gövdedeki ayrıcalıklı alanı ve sonucunu (yeni hesabın admin olması) değil.

Kapsam dışı (yetkiyle ilgisiz, README'de listeli): SQL injection, User and password enumeration, RegexDOS, Lack of resources & rate limiting, JWT authentication bypass via weak signing key.

## Bulgular

Sınıflar: Açıklı (vulnerable=1): BFLA 12 · Düzeltilmiş (vulnerable=0): BFLA 8

**Açıklı (vulnerable=1):**

- `hesap.hata_ayiklama_listesi/diger/baskasi/success`
- `hesap.hata_ayiklama_listesi/diger/kendisi/success`
- `hesap.hata_ayiklama_listesi/sahip/baskasi/success`
- `hesap.hata_ayiklama_listesi/sahip/kendisi/success`
- `hesap.parola_degistir/admin/baskasi/success`
- `hesap.parola_degistir/admin/kendisi/success`
- `hesap.parola_degistir/diger/baskasi/success`
- `hesap.parola_degistir/diger/kendisi/success`
- `kitap.goruntule/admin/baskasi/success`
- `kitap.goruntule/admin/kendisi/success`
- `kitap.goruntule/diger/baskasi/success`
- `kitap.goruntule/diger/kendisi/success`

**Düzeltilmiş (vulnerable=0):**

- `hesap.hata_ayiklama_listesi/diger/baskasi/success`
- `hesap.hata_ayiklama_listesi/diger/kendisi/success`
- `hesap.hata_ayiklama_listesi/sahip/baskasi/success`
- `hesap.hata_ayiklama_listesi/sahip/kendisi/success`
- `hesap.parola_degistir/admin/baskasi/success`
- `hesap.parola_degistir/admin/kendisi/success`
- `hesap.parola_degistir/diger/baskasi/success`
- `hesap.parola_degistir/diger/kendisi/success`

## Hazırlık

Docker çalışırken repo kökünden:

```bash
export VAMPI_NAME1_PAROLA=... VAMPI_NAME2_PAROLA=... VAMPI_ADMIN_PAROLA=...
python deneyler/deney4.py
```

Parolalar VAmPI'nin örnek kullanıcılarınındır (VAmPI kaynağı, `models/user_model.py`,
`init_db_users`). Değerler `.env` dosyasında tutulur, repoya yazılmaz. Betik imajı özetiyle
sabitlenmiş VAmPI'yi yalnızca `127.0.0.1:5002`'ye bağlı başlatır, iki modu sırayla tarar ve
konteyneri kapatır.

## Yorum

**Bulunanlar.** V-01'in bulguları açıklı modda çıkıp düzeltilmiş modda kayboluyor: açık gerçekten
ayırt ediliyor. V-03 VAmPI'nin bayrağına bağlı değil; düzeltilmiş modda da hata ayıklama ucu herkese
açık, oradaki bulgular yanlış alarm değil.

**Ayırt edilemeyen: V-02.** Parola değiştirme kuralı iki modda da aynı ihlalleri veriyor. Açıklı
moddaki ihlal, düzeltilmiş moddaki yanlış alarmla aynı sinyal olduğu için açığın kanıtı sayılmadı;
V-02 "bulunan"a girmiyor.

**Yanlış sınıf.** Sahiplik rol ayrımıyla modellendiği için (aşağıda 4. madde) BOLA açıkları raporda
BFLA olarak görünüyor; Özet'teki "yanlış sınıflandı" satırı bunu sayıyor.

**Yanlış alarmlar: yalnızca yanıt koduna bakılan yazma ucu.** Düzeltilmiş VAmPI, parola değiştirme
isteğinde yoldaki kullanıcı adını yok sayıp **çağıranın kendi** parolasını değiştiriyor ve yine
`204` dönüyor. Kaynakta okunabilir bir durum alanı olmadığından kural `basari: { kod: [204] }` ile
yazılabildi; motor işlemin hangi hesaba uygulandığını göremiyor. Demo API'de bu sorun yok, çünkü orada
her yazma işlemi `basari: { durum: ... }` ile yeniden okunarak doğrulanıyor (T24). Durumsuz kaynaklar
için "işlem sonrası şu alan şu değeri almalı" biçiminde bir başarı ölçütü bu yanlış alarmı kapatır ve
V-02'yi ayırt edilebilir kılar.

**Biçim zorlamaları.** Kurallar motor koduna dokunmadan yazıldı ama kural biçimi VAmPI'ye doğrudan
uymuyor. Yapılanlar `ornekler/deney4/` dosyalarının başında yazılı:

1. Kaynaklarda durum alanı yok: her kaynağa tek bir `success` durumu verildi, yanıttaki sabit bir
   alandan okunuyor.
2. `POST /books/v1` yanıtı kitabın kimliğini döndürmüyor: kitap, yanıttaki sabit `status`
   değeriyle aynı başlıkla oluşturuldu ki `id: $.status` başlığı versin.
3. Hesap API'den oluşturulmuyor, var olan kullanılıyor: `olustur` yerine `GET /me` okundu.
4. Giriş yanıtında kullanıcı kimliği yok, `sahipler` yazılamıyor: sahiplik rol ayrımıyla
   (`sahip` / `diger`) modellendi. Bu yüzden BOLA açıkları raporda **BFLA** sınıfında görünüyor; açık
   bulunuyor ama sınıfı yanlış.
5. Motor her rol için iki kullanıcı istiyor, VAmPI'de sıfırlamadan sağ çıkan üç hesap var: her rolün
   ikinci kaydı aynı hesaba giriş yapıyor. Sahiplik tanımsız olduğundan motor yalnızca ilk kullanıcıyı
   kullanıyor, sonuç etkilenmiyor.

Bunlar kural biçimi için girdi: var olan (API'den oluşturulmayan) kaynak, durumsuz kaynak, kimliği
yanıt dışından (ör. istek gövdesinden ya da ayrı bir uçtan) alınan kaynak ve kullanıcı kimliğini girişten
sonra ayrı bir uçtan (`GET /me`) okuma. Biçimi genişletmek T18'in konusu; bu deney motoru değiştirmedi.

**Hedeften gelen gürültü.** VAmPI'nin `/createdb` ucu örnek kitaplara `randrange(100)` ile başlık
veriyor; başlıklar çakışınca 500 dönüyor. Bu her sıfırlamada yaklaşık %3, motor her kombinasyondan önce
sıfırladığı için 24 hücrelik bir taramada yaklaşık yarı yarıya. Böyle bir hücre "denenemedi" kalırsa
betik taramayı yineliyor (en çok üç kez); deneme sayısı Ortam satırında, kalan denenemeyen hücre Özet'te.

**Kural yazma süresi.** Hedef ve kural dosyaları, VAmPI'nin OpenAPI şeması ve kaynak kodu okunarak
yaklaşık 45 dakikada yazıldı (keşif dahil). Sürenin çoğu kodlamaya değil, biçimin uymadığı yerlere
çözüm aramaya gitti. Süre betikle ölçülmedi, yazarın notudur.

## Geçerlilik sınırları

- Tek uygulama, dört belgelenmiş yetki açığı: sayılar küçük, oranlar genellenemez.
- Kurallar VAmPI'nin kaynak kodu görülerek yazıldı; kara kutu bir hedefte yetki kuralını çıkarmak daha
  uzun sürer ve eksik kalabilir.
- Doğruluk, açığın kuralı üzerinden eşleştirildi: bir kuraldaki her ihlal o kuralın açığına sayıldı.

## crAPI

crAPI'nin yerel, salt-okunur ölçümleri ve bu deneyin kapsam sınırları ayrı rapordadır:
[`deney4-crapi.md`](./deney4-crapi.md).
