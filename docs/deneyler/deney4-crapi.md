# Deney 4: OWASP crAPI (yerel, okuma kontrolleri)

> Bu dosya `python deneyler/deney4.py --crapi` ile üretilir.

**Ortam:** radde 0.1.0 · crAPI 1.1.6-rc8 (yerel kurulum; kullanıcı tarafından sağlanır) · hedef `http://127.0.0.1:8888` · kurallar `ornekler/deney4/crapi.yaml` (2 kural, 12 kombinasyon) · yöntem `kod+govde+okuma` · istek 42 · süre 4.58 sn

## Özet

| Ölçüt | Değer |
|---|---|
| Belgelenmiş ve kapsamdaki yetki açığı | 2 |
| Kuralı yazılabilen | 2 |
| Bulunan | 2 (C-01, C-02) |
| Recall (kuralı yazılabilenler) | %100 |
| Denenemeyen hücre | 0 |

## Açıklar

| Kod | Açık | Belgelenen sınıf | Raporlanan sınıf | Kural | İhlal hücresi | Sonuç |
|---|---|---|---|---|---:|---|
| C-01 | Başka kullanıcının araç konumunu görüntüleme | BOLA | BFLA | `arac.konum` | 2 | bulundu |
| C-02 | Başka kullanıcının mekanik raporunu görüntüleme | BOLA | BFLA | `rapor.goruntule` | 2 | bulundu |

## Kapsam sınırı

- Yalnızca `arac.konum` ve `rapor.goruntule` GET kuralları tarandı.
- crAPI C-07 video silme kuralı yıkıcı olduğu için hiç çalıştırılmadı; C-14 kimliksiz uç mevcut oturum açmış rol modeliyle ölçülemiyor.
- Rapor kuralının 6 hücresini hazırlarken `contact_mechanic` POST ucu çağrılır; başarılı istekler yeni mekanik raporu kayıtları oluşturdu.
- crAPI giriş yanıtında kullanıcı kimliği olmadığı için sahiplik rol ayrımıyla (`sahip`, `diger`) modellendi. Bu yüzden belgelenen sınıf BOLA iken motor ihlali rol farkı olarak BFLA raporluyor; `diger` rolünün kendi kaydı olmadığından `diger/kendisi` hücresi de sahibin kaydına erişiyor (her açıkta 2 ihlal hücresi, 1 tekil ihlal).
- Düzeltilmiş crAPI (yerel imaj, `285ccc3`) ile tekrar ölçüldü: 38 istek, 0 bulgu (yanlış alarm yok). Bu ölçüm betikle üretilmedi; ayrıntı [`hadrian-crapi.md`](./hadrian-crapi.md)'de.

## Kural yazım süresi

Yaklaşık **1 saat 20 dakika**. Dayanak: `feature/57-crapi` dalının açılması ile ilk crAPI ölçüm commit'i arasındaki Git zaman damgaları. Aktif kural yazım süresi ayrıca ölçülmedi; aralık keşif ve ilk ölçüm hazırlığını da içerir.

## Bulgular

Sınıflar: BFLA 4

- `arac.konum/diger/baskasi/-`
- `arac.konum/diger/kendisi/-`
- `rapor.goruntule/diger/baskasi/-`
- `rapor.goruntule/diger/kendisi/-`

Kapsam dışı:

- C-07: admin video silme (yıkıcı; bu çalıştırmada kapsam dışı)
- C-14: kimlik doğrulamasız uç (mevcut kural biçimi oturum açmış rollerle sınırlı)
