<h1 align="center">Radde</h1>

<p align="center">
  <b>REST API'lerde duruma bağlı yetki ihlallerinin otomatik tespiti</b><br>
  <i>Doğru kişi, yanlış aşama.</i>
</p>

<p align="center">
  <a href="https://github.com/aysenurkendirci/radde/actions/workflows/ci.yml"><img src="https://github.com/aysenurkendirci/radde/actions/workflows/ci.yml/badge.svg?branch=main" alt="CI"></a>
  <img src="https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white" alt="Python 3.11">
  <img src="https://img.shields.io/badge/FastAPI-demo%20API-009688?logo=fastapi&logoColor=white" alt="FastAPI">
  <img src="https://img.shields.io/badge/React-panel-149ECA?logo=react&logoColor=white" alt="React">
  <img src="https://img.shields.io/badge/OWASP-API1%20%C2%B7%20API5%202023-000000" alt="OWASP API Top 10">
</p>

<p align="center">
  <a href="#radde-ne-yapar">Ne yapar</a> ·
  <a href="#radde-haritası">Radde Haritası</a> ·
  <a href="#hızlı-başlangıç">Hızlı başlangıç</a> ·
  <a href="#repo-yapısı">Repo yapısı</a> ·
  <a href="#yol-haritası">Yol haritası</a> ·
  <a href="#sonuçlar">Sonuçlar</a> ·
  <a href="#ekip-çalışması">Ekip çalışması</a>
</p>

---

> [!WARNING]
> Radde yalnızca **ekibin sahip olduğu** veya **bilerek zafiyetli bırakılmış** test ortamlarında (bu repodaki `demo-api`, OWASP crAPI, VAmPI, Juice Shop) çalıştırılır. İzin alınmamış üçüncü taraf sistemlerde kullanılması proje kapsamı dışındadır. Ayrıntı: [SECURITY.md](SECURITY.md).

## Neden?

Klasik dinamik tarayıcılar bilinen saldırı kalıplarını iyi yakalar; ancak bir API'nin **kime**, **hangi kayıt üzerinde** ve **iş akışının hangi aşamasında** izin verdiğini bilmez. Bu tür hatalar OWASP API Security Top 10 2023'te ilk sıralarda yer alır:

- **API1:2023 – BOLA:** Ali, Veli'nin siparişini görebiliyor mu?
- **API5:2023 – BFLA:** Normal müşteri, yönetici işlemi yapabiliyor mu?

Mevcut araçlar çoğunlukla *"kim erişebilir?"* sorusuna bakar. Radde bir adım daha atar: **"kim, hangi aşamada erişebilir?"**

## Radde ne yapar?

Her test dört şeye bakar: **rol + sahiplik + durum + işlem**.

1. OpenAPI/Swagger şemasından uç, parametre ve metotları çıkarır.
2. YAML ile yazılan iş kurallarından izinli ve yasak kombinasyonları üretir.
3. Kaynağı API üzerinden istenen aşamaya getirir (sipariş ver → öde → kargolat).
4. İşlemi ilgili test kullanıcısıyla dener.
5. Kaynağı tekrar okuyarak durumun gerçekten değişip değişmediğine bakar (yalnızca HTTP koduna güvenmez).
6. Kurala uymayan sonucu kanıt isteği/yanıtıyla raporlar.

Sahiplik ihlali **BOLA**, rol ihlali **BFLA**, aşama ihlali ise Radde'nin asıl odağı olan **durum ihlali** olarak sınıflanır.

### Örnek kural

```yaml
kaynak: siparis
islem: iptal
izin:
  rol: musteri
  sahip: kendisi
  durum: [olusturuldu, odendi]
```

## Radde Haritası

API'nin **olması gereken** yetkileriyle **gerçekte verdiği** yetkileri aşama aşama yan yana gösterir.

*"Siparişi iptal et" işlemi, müşteri rolü, kendi siparişi:*

| Aşama | Kural | Gerçek | Sonuç |
|---|---|---|---|
| Oluşturuldu | İzinli | İzinli | ✅ |
| Ödendi | İzinli | İzinli | ✅ |
| Kargolandı | Yasak | İzinli | 🔴 Açık |
| Teslim edildi | Yasak | Yasak | ✅ |
| İptal edildi | Yasak | Yasak | ✅ |

Haritayı iki parça tamamlar:

- **En kısa ihlal yolu:** Açığa götüren en az adım (sipariş ver → öde → kargolat → iptal et). Geliştirici hatayı tek komutla yeniden üretir.
- **Sürüm farkı:** Yeni sürümün haritası öncekiyle karşılaştırılır: *"Dün yasaktı, bugün izinli."* CI bu durumda birleştirmeyi durdurur.

## Hızlı başlangıç

```bash
git clone <repo-adresi> radde && cd radde
python -m venv .venv
# Windows: .venv\Scripts\activate   ·   macOS/Linux: source .venv/bin/activate
pip install -e ".[dev]"

radde dogrula ornekler/kurallar/siparis.yaml
radde harita  ornekler/kurallar/siparis.yaml --rol musteri
radde yoksay  siparis.iptal/musteri/baskasi/kargolandi --gerekce "..."   # yanlış alarmı yok say
pytest
```

Demo API'yi tarama (`.env`'de ortak veritabanı adresi ve parolalar; bkz. [demo-api](demo-api/)):

```bash
RADDE_DEMO_MOD=acikli docker compose up --build -d
set -a; . ./.env; set +a
radde tara  --hedef ornekler/hedef-demo.yaml --kurallar ornekler/kurallar/siparis.yaml --cikti raporlar/
radde kesif --hedef ornekler/hedef-demo.yaml --cikti raporlar/yetki-matrisi-taslak.yaml
```

### CI kapısı ve çıkış kodları

`radde tara` raporları her durumda yazar, sonra kapı kararını verir. Çıkış kodu tüm komutlarda aynı anlamı taşır:

| Kod | Anlamı |
|---|---|
| `0` | Kapıyı kapatan bulgu yok |
| `1` | Yok sayılmamış, eşiğin üstünde (`--yalniz-yeni` verildiyse yeni) bulgu var |
| `2` | Yapılandırma ya da girdi hatası: kural, hedef, yok sayma dosyası, rapor, yanlış parola, eksik seçenek |
| `3` | Hedefe ulaşılamadı (bağlantı, zaman aşımı), tarama yarıda kesildi, hiçbir hücre denenemedi ya da `--en-az-denenen` sağlanmadı |

| Seçenek | Ne yapar |
|---|---|
| `--esik yuksek\|orta\|dusuk` | Yalnızca bu risk seviyesi ve üstündeki bulgular kapıyı kapatır (varsayılan `dusuk`, yani hepsi) |
| `--yalniz-yeni ESKI_RAPOR` | Yalnızca eski `rapor.json`'da olmayan bulgular (parmak iziyle) kapıyı kapatır. Eski rapor taramadan önce okunur; bozuksa tarama başlamadan `2` |
| `--en-az-denenen YUZDE` | Denenen hücre oranı bunun altındaysa kapı kararı verilmez, çıkış `3` (ör. `90`). Varsayılan yok: yıkıcı işlemler `--yikici-izin` olmadan meşru olarak denenmez |

`.radde-yoksay.yaml`'da geçerli kaydı olan bulgu raporda kalır ama kapıyı hiçbir zaman kapatmaz. Taramadan önce tüm test kullanıcıları giriş yapar; bir parola yanlışsa tarama hiç başlamaz (`2`). Böylece yüzlerce hücre "denenemedi" yazıp sahte bir "0 bulgu" çıkmaz.

Hücrelerin bir kısmı denenemediyse her taramada `Uyarı: 160/168 hücre denenemedi (%95,2). En sık neden: ...` satırı basılır. Tarama ortasında bağlantı koparsa o ana kadarki sonuçlarla rapor yine yazılır; kalan hücreler `denenemedi` ve `tarama kesildi` nedeniyle işaretlenir, çıkış `3` olur.

```bash
radde tara --hedef ornekler/hedef-demo.yaml --kurallar ornekler/kurallar/siparis.yaml \
  --esik orta --yalniz-yeni onceki/rapor.json
# Kapı kapalı: 1 bulgu (eşik: orta; yalnızca yeni bulgular; 1 yok sayıldı; 6 eski raporda da var)
#   - siparis.kargola/musteri/kendisi/odendi (BFLA, risk: yuksek)
```

## Repo yapısı

```
radde/
├── radde/                 # Test motoru (Python paketi, CLI: `radde`)
├── tests/                 # Motor testleri (pytest)
├── ornekler/kurallar/     # Örnek YAML iş kuralları
├── demo-api/              # Bilerek açık bırakılmış e-ticaret API'si + düzeltilmiş sürüm (FastAPI)
├── panel/                 # Radde Haritası web paneli (React)
├── docs/                  # Gereksinim analizi, mimari kararlar, deney sonuçları
└── .github/               # CI, PR/issue şablonları, dal koruma kural seti
```

## Yol haritası

| Kilometre taşı | Kapsam | Durum |
|---|---|---|
| **M1 – Temel** | Repo, CI, kural biçimi ve doğrulayıcı, beklenen harita | ✅ Bitti |
| **M2 – Demo API** | Müşteri/satıcı/admin rolleri, sipariş akışı, bilerek eklenmiş 20 açık (8 BOLA, 6 BFLA, 6 durum) ve düzeltilmiş sürüm | ✅ Bitti |
| **M3 – Motor** | OpenAPI ayrıştırıcı, test kullanıcı profilleri, istek şablonları, durum hazırlama, BOLA/BFLA/durum testleri | ✅ Bitti |
| **M4 – Analiz** | Durum kodu + yanıt gövdesi farkı, yeniden okuma ile doğrulama, false-positive yönetimi | ✅ Bitti |
| **M5 – Harita ve panel** | Radde Haritası, en kısa ihlal yolu, kanıtlı rapor (JSON/HTML), web paneli | ✅ Bitti |
| **M6 – CI kapısı** | Docker imajı, GitHub Actions güvenlik kapısı, sürüm farkı | ✅ Bitti |
| **M7 – Değerlendirme** | Recall, precision, süre; crAPI/VAmPI üzerinde ayarsız deneme; Hadrian ile karşılaştırma | Sürüyor: crAPI deneyleri kaldı |

## Sonuçlar

Her deney tek komutla yeniden üretilir (`python deneyler/deneyN.py`). Yöntem, ham sayılar ve geçerlilik sınırları [docs/deneyler/](docs/deneyler/) altında. crAPI sonuçları henüz yok.

| Soru | Sonuç | Ayrıntı |
|---|---|---|
| **Recall:** Demo API'deki 20 bilinen açığın kaçı bulundu? | **14/20 (%70).** 12'si kural dosyasıyla, 2'si kuraldan bağımsız BFLA keşfiyle bulundu. Kural biçiminin yazabildiği 12 açığın hepsi bulundu; 6 durum ihlali de bunların içinde. Kalan 8 açığın kuralı bugünkü biçimle yazılamıyor ([#59](https://github.com/aysenurkendirci/radde/issues/59)). | [Deney 1](docs/deneyler/deney1.md) |
| **Precision:** Bulguların kaçı gerçek? | **%100.** 41 doğru bulgu, 0 yanlış alarm. Düzeltilmiş sürümdeki 218 yasak hücrede de 0 yanlış alarm. | [Deney 1](docs/deneyler/deney1.md) |
| **Yanıt karşılaştırması:** Yöntem yanlış alarmı ve kaçırmayı nasıl etkiler? | Yanıt dürüstse üç yöntem aynı sonucu veriyor. Reddi `200 {"hata": ...}` ile dönen bir API'de yalnız durum koduna bakan `kod` yönteminin precision'ı %9,4'e düşüyor, gövdeye bakınca %100'e çıkıyor. İşlemi yapıp `403` dönen bir API'de yazma ihlallerini yalnız yeniden okuma yakalıyor: 3/12 açık yerine 9/12. Varsayılan `kod+govde+okuma` hiçbir profilde diğerlerinden kötü değil; bedeli %8,4 fazla istek. | [Deney 2](docs/deneyler/deney2.md) |
| **Süre:** Tarama CI'da kabul edilebilir mi? | İstek sayısı kombinasyonla doğrusal büyüyor, kombinasyon başına 8,6 istek. Tam kural dosyası (294 kombinasyon, 2.529 istek) saniyede 10 istek sınırıyla CI'da yaklaşık 5 dk 11 sn sürüyor; sınır 100 olunca kapı işi 1 dk 17 sn. 10 dakikalık bir işe en çok 5.318 istek sığıyor. | [Deney 3](docs/deneyler/deney3.md) |
| **Genellenebilirlik:** Ayar yapmadan başka bir API'de? | VAmPI'de 4 belgelenmiş yetki açığından 3'ünün kuralı yazılabildi, 2'si bulundu: kuralı yazılabilenlerde %67, hepsinde %50. Düzeltilmiş modda 12 yasak hücreden 4'ü yanlış alarm verdi. crAPI deneyi sürüyor. | [Deney 4](docs/deneyler/deney4.md) |
| **Karşılaştırma:** Hadrian aynı hedefte ne buluyor? | Demo API'de Hadrian 11/20 açık buldu (%55), precision %34, düzeltilmiş sürümde 50 bulgu. Radde'de bu sayılar 14/20, %100 ve 0. Hadrian BOLA'da önde (6/8'e karşı 5/8), durum ihlallerinde geride (3/6'ya karşı 6/6). | [Deney 5](docs/deneyler/deney5.md) |

> [!NOTE]
> Demo API'yi de kuralları da açıkları bilen aynı ekip yazdı. Demo API'deki recall ve precision bu yüzden bir üst sınır olarak okunmalı. Ekibin yazmadığı VAmPI'de sayılar düşüyor.

## Belgeler

- [Yapılacaklar listesi ve iş bölümü](docs/YAPILACAKLAR.md)
- [Gereksinim analizi](docs/gereksinim-analizi/)
- [Mimari kararlar](docs/MIMARI-KARARLAR.md)
- [Sözleşmeler: kural ve rapor biçimi](docs/sozlesmeler.md)
- [Demo API sözleşmesi](docs/demo-api.md) ve [açık listesi](docs/acik-listesi.md)
- [Deney sonuçları](docs/deneyler/)
- [CI güvenlik kapısı](docs/ci-kullanimi.md) ve [motoru Docker ile çalıştırma](docs/motor-docker.md)
- [Demo senaryosu](docs/demo-senaryosu.md)
- [GitHub kurulumu (dal koruma)](docs/github-kurulumu.md)
- [Katkı ve çalışma kuralları](CONTRIBUTING.md)
- [Güvenlik ve kapsam](SECURITY.md)

## Ekip çalışması

Ekip: **Ayşenur** ve **Yağmur**.

`main` korumalıdır; kimse doğrudan push yapamaz. Her iş bir issue ile başlar, kendi dalında yapılır ve `main`'e açılan bir PR ile, **ekip arkadaşının onayı** ve **yeşil CI** sonrasında birleşir. Ayrıntılar [CONTRIBUTING.md](CONTRIBUTING.md) içinde.

## Kaynaklar

- OWASP API Security Top 10 – 2023: https://owasp.org/API-Security/editions/2023/en/0x11-t10/
- OWASP crAPI: https://github.com/OWASP/crAPI
- OWASP Juice Shop: https://owasp.org/www-project-juice-shop/
- VAmPI: https://github.com/erev0s/VAmPI
