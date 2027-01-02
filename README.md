<h1 align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/marka/radde-logo-koyu.svg">
    <img src="docs/marka/radde-logo-acik.svg" alt="Radde" width="232">
  </picture>
</h1>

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
  <a href="#nasıl-çalışır">Nasıl çalışır</a> ·
  <a href="#panel">Panel</a> ·
  <a href="#ci-kapısı">CI kapısı</a> ·
  <a href="#sonuçlar">Sonuçlar</a> ·
  <a href="#hızlı-başlangıç">Hızlı başlangıç</a> ·
  <a href="#belgeler">Belgeler</a>
</p>

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/ekran/kapak-koyu.webp">
    <img src="docs/ekran/kapak-acik.webp" alt="Radde paneli: tarayıcıda siparis.iptal kuralının Radde Haritası, yetkinin ilk bozulduğu kargolandi aşaması kırmızı bantla işaretli; önde telefonda 1 numaralı bulgunun ayrıntısı">
  </picture>
</p>

## English summary

**Radde** is a testing tool that finds state-dependent authorization flaws in REST APIs. A customer may cancel their own order, but can they still cancel it after it has shipped? Radde tries each operation for every role, ownership and workflow state, compares the result with business rules written in YAML, and reports each mismatch with the request and response as evidence.

- **Finds:** BOLA (OWASP API1:2023), BFLA (OWASP API5:2023) and state violations
- **Stack:** Python 3.11 test engine and CLI, FastAPI demo API, React + TypeScript report panel, Docker, GitHub Actions
- **CI gate:** fails a pull request that introduces an authorization regression and comments the summary on it
- **Results:** found 19 of the 20 flaws planted in our demo API, with no false alarms on the fixed version. We wrote both the API and the rules, so read this as an upper bound; on VAmPI, which we did not write, it found 2 of 3 and raised 4 false alarms

Built by a team of two. The rest of this README is in Turkish.

### My contribution (Ayşe Nur Kendirci)

I worked on the test engine, the CI gate, the experiments and the report panel.

- **CI gate:** built the pass/fail decision, exit codes, severity threshold and new-findings-only mode, and partial reports for interrupted scans
- **Rule format:** added resources that already exist before a scan and operations not tied to a resource
- **Experiments:** measured scaling and CI time, compared verification methods, and benchmarked Radde against Hadrian
- **Panel:** built the onboarding guide and the refreshed interface, and upgraded it to React 19 and Vite 8
- **Maintenance:** set up the repository and its first rule engine, a 95% test coverage floor and grouped Dependabot updates

---

Bir müşteri kendi siparişini iptal edebilir. Peki sipariş kargoya verildikten sonra da edebiliyor mu? Böyle bir istekte kişi doğrudur, yalnızca aşama yanlıştır. Bu yüzden yalnızca *"kim erişebilir?"* sorusuna bakan araçlar bu açığı görmez.

Radde, API'nin her işleme **kime**, **hangi kayıt üzerinde** ve **iş akışının hangi aşamasında** izin verdiğini tek tek dener. Sonucu YAML ile yazılmış iş kurallarıyla karşılaştırır ve uymayan her durumu kanıt isteği ve yanıtıyla raporlar.

| Açık türü | Sorduğu soru | Örnek |
|---|---|---|
| **BOLA**<br><sub>OWASP API1:2023</sub> | Başkasının kaydında işlem yapılabiliyor mu? | musteri2, musteri1'in siparişini iptal ediyor |
| **BFLA**<br><sub>OWASP API5:2023</sub> | Rolün yapmaması gereken işlem yapılabiliyor mu? | Müşteri siparişi kargoya veriyor |
| **Durum ihlali**<br><sub>Radde'nin odağı</sub> | İşlem yanlış aşamada yapılabiliyor mu? | Müşteri kargolanmış siparişini iptal ediyor |

> [!WARNING]
> Radde yalnızca **ekibin sahip olduğu** veya **bilerek zafiyetli bırakılmış** test ortamlarında (bu repodaki `demo-api`, OWASP crAPI, VAmPI, Juice Shop) çalıştırılır. İzin alınmamış üçüncü taraf sistemlerde kullanılması proje kapsamı dışındadır. Ayrıntı: [SECURITY.md](SECURITY.md).

## Nasıl çalışır

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/ekran/akis-koyu.webp">
    <img src="docs/ekran/akis-acik.webp" alt="Radde'nin akışı: siparis.yaml, openapi.json ve hedef.yaml radde tara motoruna girer. Motor her hücrede kaydı aşamaya getirir, dener, yeniden okur ve karar verir; bunun için test ortamındaki API'ye istek atar. Sonuç rapor.json'a yazılır, panel ve CI kapısı bu raporu kullanır.">
  </picture>
</p>

`radde tara`, kurallardaki her rol, sahiplik ve aşama birleşimini ayrı bir hücre olarak dener:

1. **Aşamaya getirir.** Kaydı API üzerinden istenen duruma taşır: sipariş ver, öde, kargola.
2. **Dener.** İşlemi o hücrenin kullanıcısıyla yapar.
3. **Yeniden okur.** Durumun gerçekten değişip değişmediğine bakar; yalnızca HTTP koduna güvenmez.
4. **Karar verir.** Sonucu kuralla karşılaştırır. Kurala uymayan sonuç, kanıtıyla birlikte bulgu olur.

Kurallar sade bir YAML dosyasıdır. Aşağıdaki kurala göre müşteri kendi siparişini yalnızca kargolanmadan önce iptal edebilir, admin ise iptal edilmiş olan dışında her siparişi:

```yaml
- kaynak: siparis
  islem: iptal
  uc: "POST /siparisler/{id}/iptal"
  basari: { durum: iptal_edildi }
  izin:
    - rol: musteri
      sahip: kendisi
      durum: [olusturuldu, odendi]
    - rol: admin
      durum: [olusturuldu, odendi, kargolandi, teslim_edildi]
```

Tam örnek: [ornekler/kurallar/siparis.yaml](ornekler/kurallar/siparis.yaml) · Biçim: [docs/sozlesmeler.md](docs/sozlesmeler.md). Kural yazmadan önce `radde kesif` her ucu her rolle dener ve bir yetki matrisi taslağı çıkarır.

## Panel

`rapor.json` panelde açılır. Panel statik bir sitedir: rapor tarayıcıda okunur, hiçbir yere gönderilmez. Arayüz Türkçe ve İngilizce, açık ve koyu temada çalışır; telefonda da kullanılabilir.

**Radde Haritası** (en üstteki görsel) seçili kuralın bütün rollerini tek matriste gösterir. Her hücre API'nin gerçek davranışıdır; yetkinin ilk bozulduğu aşama kırmızı bantla işaretlenir.

### Bulgu ayrıntısı

Ayrıntıda açığa götüren en kısa adım dizisi, kanıt isteği ve yanıtı ile durumun gerçekten değiştiğini gösteren yeniden okuma yer alır. Her açık bulgu haritada, listede ve ayrıntıda aynı delil numarasını taşır. Yanlış alarm, gerekçesiyle birlikte `.radde-yoksay.yaml` satırı olarak buradan üretilir.

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/ekran/bulgu-koyu.webp">
    <img src="docs/ekran/bulgu-acik.webp" alt="Bulgu ayrıntısı: 1 numaralı siparis.iptal bulgusunun dört adımlı gözetim zinciri, kanıt isteği ve 200 yanıtı, durumun kargolandi'dan iptal_edildi'ye geçtiğini gösteren yeniden okuma">
  </picture>
</p>

### Sürüm farkı

İki rapor yan yana konur. Bulgular parmak iziyle eşlenip yeni çıkan, kapanan ve süren diye ayrılır. Harita hücre hücre karşılaştırılır; dün yasak olup bugün izinli olan hücreler kırmızıyla işaretlenir.

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/ekran/fark-koyu.webp">
    <img src="docs/ekran/fark-acik.webp" alt="Sürüm farkı: eski ve yeni rapor, 1 yeni çıkan, 2 kapanan ve 6 süren bulgu, siparis.iptal kuralının hücre hücre harita farkı">
  </picture>
</p>

### İlk açılış rehberi

Dört adımda panelin ne işe yaradığını, bulgu sınıflarını, haritanın nasıl okunduğunu ve kısayolları anlatır. Gösterimler örnek rapordan gelir; rehber yan paneldeki "Nasıl kullanılır?" ile yeniden açılır.

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/ekran/rehber-koyu.webp">
    <img src="docs/ekran/rehber-acik.webp" alt="Rehberin ikinci adımı: BOLA, BFLA ve durum ihlali, her biri örnek rapordan bir istekle anlatılıyor">
  </picture>
</p>

Görseller örnek raporla (`ornekler/rapor-ornek.json`) çekildi. Sürüm farkında eski rapor olarak bu raporun elle değiştirilmiş bir kopyası kullanıldı. Panelin ayrıntıları: [panel/README.md](panel/README.md).

## CI kapısı

Radde, bir PR'ın getirdiği yetki gerilemesini birleşmeden önce yakalar. Yok sayılmamış bir ihlal bulunursa iş kırmızı olur ve özet PR'a yorum olarak yazılır. Aşağıdaki çıktı, kasıtlı bir açık eklenen deneme PR'ından ([#52](https://github.com/aysenurkendirci/radde/pull/52)): müşteri kargolanmış siparişini iptal edebiliyor.

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/ekran/kapi-koyu.webp">
    <img src="docs/ekran/kapi-acik.webp" alt="CI günlüğü: radde tara 168 kombinasyonu deniyor ve 1 ihlal buluyor. Kapı kapalı; bulgu siparis.iptal/musteri/kendisi/kargolandi, durum ihlali, risk yüksek. Çıkış kodu 1.">
  </picture>
</p>

| Çıkış kodu | Anlamı |
|---|---|
| `0` | Kapıyı kapatan bulgu yok |
| `1` | Yok sayılmamış yetki ihlali var |
| `2` | Yapılandırma ya da girdi hatası (kural, hedef, parola) |
| `3` | Hedefe ulaşılamadı ya da yeterince hücre denenemedi |

Bu repoda kapı her PR'da düzeltilmiş demo API'yi tam kural setiyle tarar: 327 kombinasyon, 2.608 istek; iş toplam 1 dk 20 sn sürer. Eşik, yalnızca yeni bulgular ve başka bir projede kullanım: [docs/ci-kullanimi.md](docs/ci-kullanimi.md).

## Sonuçlar

Demo API'ye bilerek 20 yetki açığı eklendi: 8 BOLA, 6 BFLA, 6 durum ihlali. Aynı hedef [Hadrian](https://github.com/praetorian-inc/hadrian) ile de tarandı:

| | Radde | Hadrian |
|---|:-:|:-:|
| Bulunan açık (20) | **19** (%95) | 11 (%55) |
| BOLA (8) | **8** | 6 |
| BFLA (6) | **5** | 2 |
| Durum ihlali (6) | **6** | 3 |
| Precision | **%100** | %34 |
| Düzeltilmiş sürümde yanlış alarm | **0** | 50 |

- **Kural dosyasının kapsadığı 19 açığın hepsi bulundu.** Kural biçimi artık durumsuz kaynakları (ürün), başlangıçta var olan kayıtları (kullanıcı) ve kaynağa bağlı olmayan işlemleri de yazabiliyor ([#59](https://github.com/aysenurkendirci/radde/issues/59)); recall %70'ten %95'e çıktı. Dışarıda kalan tek açık F-02 (kullanıcı silme): kuralı bilerek yazılmadı, nedeni [Deney 1](docs/deneyler/deney1.md)'de. Hadrian'ın bulup Radde'nin bulmadığı açık kalmadı ([Deney 5](docs/deneyler/deney5.md)).
- **Yeniden okuma fark yaratıyor.** Reddi `200 {"hata": ...}` ile dönen bir API'de yalnız durum koduna bakmak precision'ı %11,2'ye düşürüyor; gövdeye de bakınca %100. İşlemi yapıp `403` dönen bir API'de yazma ihlallerini yalnız yeniden okuma yakalıyor: 19 açıktan 10 yerine 16'sı ([Deney 2](docs/deneyler/deney2.md)).
- **Ayarsız başka bir API'de:** VAmPI'de kuralı yazılabilen 3 açıktan 2'si bulundu; düzeltilmiş modda 12 yasak hücreden 4'ü yanlış alarm verdi ([Deney 4](docs/deneyler/deney4.md)).
- **crAPI'de yerel ölçüm:** iki BOLA okuma kuralı (GET) 42 istekle 2/2 buldu; mekanik raporu kuralının hazırlığı (POST) 6 test kaydı oluşturdu. Bu iki açık kapatılmış yerel bir crAPI imajında aynı ölçüm 38 istekte 0 bulgu verdi. Yıkıcı video silme C-07 çalıştırılmadı, C-14 ölçüm biçiminin dışında ([crAPI sonucu](docs/deneyler/deney4-crapi.md)).
- **Hadrian v1.0.0, crAPI:** yalnızca GET tabanlı BOLA şablonu çalıştı. 6 bulgu kaydı tekilleştirilince 2 nesneye iniyor (araç konumu, sipariş); C-01'in ucunu ikisi de buldu, C-02'yi (kimlik sorgu parametresinde) yalnız Radde buldu. OTP, yazma ve silme şablonları çalıştırılmadı ([yöntem ve sonuç](docs/deneyler/hadrian-crapi.md), [maskelenmiş JSON](docs/deneyler/hadrian-crapi.json)).

> [!NOTE]
> Demo API'yi de kuralları da açıkları bilen aynı ekip yazdı; demo API sayıları bir üst sınır olarak okunmalı. Ekibin yazmadığı VAmPI'de sayılar düşüyor. Her deney tek komutla yeniden üretilir (`python deneyler/deneyN.py`); yöntem ve ham veriler [docs/deneyler/](docs/deneyler/) altında.

## Hızlı başlangıç

Python 3.11 gerekir.

```bash
git clone https://github.com/aysenurkendirci/radde.git && cd radde
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -e ".[dev]"

radde dogrula ornekler/kurallar/siparis.yaml                 # kural dosyasını doğrula
radde harita  ornekler/kurallar/siparis.yaml --rol musteri   # beklenen haritayı yazdır
```

Demo API'yi açıklı modda başlatıp tarayın. Docker gerekir; `.env.example` dosyasını `.env` olarak kopyalayıp veritabanı adresini ve parolaları doldurun (bkz. [demo-api](demo-api/)):

```bash
RADDE_DEMO_MOD=acikli docker compose up --build -d
set -a; . ./.env; set +a
radde tara --hedef ornekler/hedef-demo.yaml \
  --kurallar ornekler/kurallar/siparis.yaml --cikti raporlar/
```

Paneli başlatıp `raporlar/rapor.json` dosyasını sayfaya sürükleyin:

```bash
cd panel && npm ci && npm run dev   # http://localhost:5173
```

| Komut | Ne yapar |
|---|---|
| `radde dogrula` | Kural dosyasını doğrular |
| `radde harita` | Beklenen Radde Haritasını yazdırır |
| `radde uclar` | OpenAPI/Swagger şemasındaki uçları listeler |
| `radde tara` | Hedef API'yi kurallara göre tarar, `rapor.json` yazar |
| `radde rapor` | `rapor.json`'dan `rapor.md` ve `rapor.html` üretir |
| `radde fark` | İki raporu karşılaştırır: yeni, kapanan, süren bulgular |
| `radde kesif` | Her ucu her rolle dener, yetki matrisi taslağı yazar |
| `radde yoksay` | Bir bulguyu gerekçesiyle yok sayma dosyasına ekler |

## Repo yapısı

```
radde/
├── radde/       # Test motoru (Python paketi, CLI: radde)
├── tests/       # Motor testleri (pytest)
├── demo-api/    # Bilerek açık bırakılmış e-ticaret API'si ve düzeltilmiş sürümü (FastAPI)
├── panel/       # Web paneli (React, Vite, TypeScript)
├── ornekler/    # Örnek kurallar, hedef yapılandırmaları ve örnek rapor
├── deneyler/    # Deney betikleri
├── docs/        # Sözleşmeler, mimari kararlar, deney sonuçları
└── .github/     # CI, Radde kapısı, PR ve issue şablonları
```

## Belgeler

- [Sözleşmeler: kural ve rapor biçimi](docs/sozlesmeler.md)
- [Mimari kararlar](docs/MIMARI-KARARLAR.md)
- [CI güvenlik kapısı](docs/ci-kullanimi.md) ve [motoru Docker ile çalıştırma](docs/motor-docker.md)
- [Deney sonuçları](docs/deneyler/)
- [Demo API sözleşmesi](docs/demo-api.md) ve [açık listesi](docs/acik-listesi.md)
- [Demo senaryosu](docs/demo-senaryosu.md)
- [Panel: kurulum, ekranlar ve kısayollar](panel/README.md)
- [Gereksinim analizi](docs/gereksinim-analizi/)
- [Yapılacaklar ve iş bölümü](docs/YAPILACAKLAR.md)
- [GitHub kurulumu (dal koruma)](docs/github-kurulumu.md)

## Durum

Planlanan işler tamamlandı; ilk sürüm [v0.1.0](https://github.com/aysenurkendirci/radde/releases/tag/v0.1.0). Motor, demo API, panel ve CI kapısı çalışıyor; Deney 1–5 tamamlandı (crAPI ölçümünün sınırları [sonuç raporunda](docs/deneyler/deney4-crapi.md)). Deney 1, 2 ve 5 genişleyen kural biçimiyle ([#59](https://github.com/aysenurkendirci/radde/issues/59)) yeniden ölçüldü.

## Ekip

Radde'yi [Ayşe Nur](https://github.com/aysenurkendirci) ve [Yağmur](https://github.com/Yagmurerol) geliştiriyor.

`main` korumalıdır; kimse doğrudan push yapamaz. Her iş bir issue ile başlar, kendi dalında yapılır ve ekip arkadaşının onayı ile yeşil CI sonrasında birleşir. Ayrıntı: [CONTRIBUTING.md](CONTRIBUTING.md).

## Kaynaklar

- OWASP API Security Top 10 – 2023: https://owasp.org/API-Security/editions/2023/en/0x11-t10/
- OWASP crAPI: https://github.com/OWASP/crAPI
- OWASP Juice Shop: https://owasp.org/www-project-juice-shop/
- VAmPI: https://github.com/erev0s/VAmPI

## Lisans

[MIT](LICENSE)
