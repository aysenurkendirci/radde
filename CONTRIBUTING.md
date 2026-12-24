# Katkı ve çalışma kuralları

Ekip: **Ayşenur** ve **Yağmur**. Kural basit: **Kimse kendi kodunu kendisi birleştirmez.** Birinin açtığı PR'ı öbürü inceler ve onaylar.

## Kısaca akış

1. İşi bir **issue** olarak aç ve kendine ata. Issue numarası işin kodudur: `#12`.
2. `main`'den kendi dalını aç.
3. Küçük, anlamlı commit'lerle çalış.
4. `main`'e **PR** aç, şablonu doldur, ekip arkadaşını inceleyici olarak ekle.
5. **Ekip arkadaşının onayı + yeşil CI** olunca *Squash and merge*. Dal silinir, issue kapanır.

## Dallar

| Dal | Amaç | Kural |
|---|---|---|
| `main` | Tek ana dal, her zaman çalışır durumda | Korumalı. Doğrudan push yok. Yalnızca onaylı PR ile güncellenir. |
| `feature/<issue>-kisa-ad` | Yeni özellik | Örn. `feature/12-openapi-ayristirici` |
| `fix/<issue>-kisa-ad` | Hata düzeltme | Örn. `fix/27-harita-sirasi` |
| `docs/<issue>-kisa-ad` | Yalnızca belge | Örn. `docs/5-gereksinim-analizi` |

### Günlük akış

```bash
git checkout main
git pull                                     # en güncel main'i al
git checkout -b feature/12-openapi-ayristirici
# ... kod yaz, test et ...
pytest && ruff check .
git add <dosyalar>
git commit -m "feat(motor): openapi şemasından uçları çıkarma"
git push -u origin feature/12-openapi-ayristirici
```

Ardından GitHub'da `main`'e PR aç. Açıklamaya `Closes #12` yaz; birleşince issue kendiliğinden kapanır.

PR açıkken `main` ilerlediyse dalını güncelle:

```bash
git fetch origin
git merge origin/main       # çakışma varsa çöz, test et, push'la
```

## Commit mesajları

```
<tür>(<kapsam>): <kısa açıklama>
```

| Tür | Ne zaman |
|---|---|
| `feat` | Yeni özellik |
| `fix` | Hata düzeltme |
| `test` | Test ekleme/düzeltme |
| `docs` | Belge, README, rapor |
| `refactor` | Davranışı değiştirmeyen düzenleme |
| `chore` | Yapılandırma, bağımlılık, CI |

| Kapsam | Klasör |
|---|---|
| `motor` | `radde/` (test motoru, CLI) |
| `kural` | Kural biçimi, `ornekler/kurallar/` |
| `demo` | `demo-api/` |
| `panel` | `panel/` |
| `ci` | `.github/`, Docker |
| `docs` | `docs/`, README |
| `deney` | Ölçüm ve karşılaştırma betikleri/sonuçları |

Örnekler:

```
feat(motor): sipariş durumunu yeniden okuyarak doğrulama
fix(demo): düzeltilmiş sürümde kargolanan sipariş iptali engellendi
test(kural): yasak kombinasyon üretimi testleri
docs(docs): gereksinim analizi eklendi
chore(ci): ruff ve pytest iş akışı
```

- Açıklama Türkçe, küçük harfle başlar, sonunda nokta yoktur.
- Bir commit tek bir mantıklı değişiklik içerir.

## Pull request kuralları

- PR başlığı commit biçimindedir: `feat(motor): openapi ayrıştırıcı`. Squash sonrası `main`'deki commit mesajı bu olur.
- PR şablonundaki kontrol listesi doldurulur.
- **Ekip arkadaşının onayı** ve **yeşil CI** olmadan birleştirilmez. GitHub kendi PR'ını onaylamana izin vermez.
- Yeni commit gelirse eski onay düşer; inceleyen tekrar bakar.
- Tüm inceleme yorumları çözülmeden birleştirilmez.
- Birleştirme yöntemi: **Squash and merge**. Birleştikten sonra dal silinir.
- İnceleyen en geç 24 saat içinde yorum yapar veya onaylar.
- PR'lar küçük tutulur (ideal: 400 satırın altında). Büyük iş birkaç PR'a bölünür.

### İnceleyen neye bakar?

- Kod issue'daki kabul kriterlerini karşılıyor mu?
- Testler var mı, anlamlı mı? (Bir yetki kuralı hem izinli hem yasak durumla test edilmeli.)
- Rapor veya log'a token, parola ya da gerçek kişisel veri sızıyor mu?
- Araç, kapsam dışı bir hedefe istek atabilecek bir yol açıyor mu? (bkz. [SECURITY.md](SECURITY.md))

### Dal koruması (GitHub ruleset: `main-koruma`)

`main` için GitHub tarafında zorunlu tutulanlar:

- Doğrudan push, force push ve dal silme engellidir.
- Birleştirme için 1 onay gerekir (kendi PR'ını onaylayamazsın, yani onay hep ekip arkadaşından gelir).
- Yeni commit gelince eski onay düşer; yorumlar çözülmelidir.
- `motor (lint + pytest)` CI kontrolü yeşil olmalıdır.

Kural seti dosyası: [.github/rulesets/main-koruma.json](.github/rulesets/main-koruma.json). Kurulumu: [docs/github-kurulumu.md](docs/github-kurulumu.md).

## Ortak adlar

Kaynak, işlem, rol ve durum adları ortaktır ve kural dosyalarında, demo API'de ve panelde aynı yazılır:

| Tür | Adlar |
|---|---|
| Roller | `musteri`, `satici`, `admin` |
| Sipariş durumları | `olusturuldu`, `odendi`, `kargolandi`, `teslim_edildi`, `iptal_edildi` |
| Sahiplik | `kendisi`, `baskasi`, `herhangi` |
| İhlal sınıfları | `BOLA`, `BFLA`, `DURUM` |
| Risk seviyeleri | `yuksek`, `orta`, `dusuk` |
| Bulgu parmak izi | `<kaynak>.<islem>/<rol>/<sahip>/<durum>`, ör. `siparis.iptal/musteri/baskasi/kargolandi` (bkz. K-04) |

Yeni bir ad gerekiyorsa önce issue'da ekip arkadaşına sorulur, sonra bu tablo güncellenir.

## Gizli bilgi ve veri

- `.env` dosyası, test kullanıcı token'ları ve parolalar **asla** commit edilmez. Yalnızca `.env.example` örnek değerlerle güncellenir.
- Raporlarda ve test çıktılarında token'lar maskelenir.
- Tarama çıktıları (`raporlar/`, `sonuclar/`) repoya eklenmez; yalnızca deney özetleri `docs/` altına yazılır.
- Yanlışlıkla gizli bilgi push edildiyse hemen ekip arkadaşına haber ver; anahtar değiştirilir.
