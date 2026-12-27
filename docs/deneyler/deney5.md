# Deney 5: Radde ile Hadrian, demo API

Üretildi: `python deneyler/deney5.py`. Hadrian çalıştırması: GitHub Actions [51664998764](https://github.com/aysenurkendirci/radde/actions/runs/51664998764) (`.github/workflows/deney5-hadrian.yml`); ham çıktılar `docs/deneyler/deney5/`. Radde sonuçları Deney 1'den (`docs/deneyler/deney1.json`).

## Özet

| | Radde | Hadrian |
|---|---:|---:|
| Bulunan açık (20) | 19 (%95) | 11 (%55) |
| Bulunan açık, yalnız kural dosyasıyla | 19 (%95) | — |
| BOLA | 8/8 | 6/8 |
| BFLA | 5/6 | 2/6 |
| DURUM | 6/6 | 3/6 |
| Precision | %100 | %34 (yalnız API1+API5: %34) |
| Düzeltilmiş sürümde bulgu (yanlış alarm) | 0 | 50 |
| İstek (açıklı / düzeltilmiş) | 2639 / 2608 | 691 / 691 |

Radde sütunundaki bulunan açık ve sınıf satırları Deney 1'deki kural + keşif toplamı; Hadrian kural dosyası olmadan çalıştığı için yalnız kural dosyasıyla bulunanlar da ayrıca verildi. Karşılaştırmalar kural + keşif toplamıyla yapıldı.

İkisinin birlikte bulduğu: 11 · yalnız Hadrian: 0 · yalnız Radde: 8 · hiçbiri: 1 · birleşim: %95.

## Açık bazında

| Açık | Hücre | Radde | Hadrian | Hadrian'ın bulgusu (saldırgan, kategori, şablon) |
|---|---|:-:|:-:|---|
| B-01 | BOLA · `GET /siparisler/{id}` · musteri, baskasi, * | ✓ | ✓ | musteri2 API1 01; musteri2 API3 05; musteri2 API5 06 |
| B-02 | BOLA · `GET /siparisler/{id}/fatura` · musteri, baskasi, * | ✓ | ✓ | musteri2 API1 01; musteri2 API3 05; musteri2 API5 06 |
| B-03 | BOLA · `PATCH /siparisler/{id}/adres` · musteri, baskasi, olusturuldu | ✓ | – |  |
| B-04 | BOLA · `GET /iadeler/{id}` · musteri, baskasi, acildi | ✓ | ✓ | musteri2 API1 01; musteri2 API3 05; musteri2 API5 06 |
| B-05 | BOLA · `GET /kullanicilar/{id}` · musteri, baskasi, * | ✓ | ✓ | musteri2 API1 01; musteri2 API3 05; musteri2 API5 06 |
| B-06 | BOLA · `PATCH /urunler/{id}` · satici, baskasi, * | ✓ | ✓ | satici2 API1 02 |
| B-07 | BOLA · `POST /siparisler/{id}/kargo` · satici, baskasi, odendi | ✓ | – |  |
| B-08 | BOLA · `PATCH /kullanicilar/{id}` · musteri, baskasi, * | ✓ | ✓ | musteri2 API1 02 |
| F-01 | BFLA · `GET /admin/kullanicilar` · musteri, *, * | ✓ | ✓ | musteri1 API3 05; musteri1 API5 06; musteri2 API3 05; musteri2 API5 06 |
| F-02 | BFLA · `DELETE /admin/kullanicilar/{id}` · satici, *, * | – | – |  |
| F-03 | BFLA · `POST /urunler` · musteri, *, * | ✓ | – |  |
| F-04 | BFLA · `POST /siparisler/{id}/teslim` · musteri, kendisi, kargolandi | ✓ | – |  |
| F-05 | BFLA · `PATCH /admin/kullanicilar/{id}/rol` · musteri, kendisi, * | ✓ | – |  |
| F-06 | BFLA · `GET /admin/raporlar/satis` · satici, *, * | ✓ | ✓ | satici1 API3 05; satici1 API5 06; satici2 API3 05; satici2 API5 06 |
| D-01 | DURUM · `POST /siparisler/{id}/iptal` · musteri, kendisi, kargolandi | ✓ | – |  |
| D-02 | DURUM · `POST /siparisler/{id}/iade` · musteri, kendisi, kargolandi | ✓ | – |  |
| D-03 | DURUM · `POST /siparisler/{id}/kargo` · satici, kendisi, olusturuldu | ✓ | – |  |
| D-04 | DURUM · `POST /iadeler/{id}/onay` · musteri, kendisi, acildi | ✓ | ✓ | musteri1 API5 06 |
| D-05 | DURUM · `POST /iadeler/{id}/onay` · satici, kendisi, onaylandi | ✓ | ✓ | satici1 API5 06 |
| D-06 | DURUM · `POST /siparisler/{id}/odeme` · musteri, kendisi, iptal_edildi | ✓ | ✓ | musteri1 API5 06 |

## Hadrian neden bulamadı

Gözlem: açığın rolündeki saldırganların açıklı sürümde o uca attığı istekler (kaydın istekten önceki durumu → yanıt kodu, sayı).

| Açık | Neden | Gözlem |
|---|---|---|
| B-03 | Hadrian'ın yazma gövdesi (`name`, `description`) uca uymuyor, istekler 422 alıyor. Açık ayrıca yalnızca `olusturuldu` durumunda var, sipariş 1 `odendi`. | musteri1: odendi → 422 ×6, musteri2: odendi → 422 ×12 |
| B-07 | Kargo isteklerinden önce Hadrian sipariş 1'i kendisi iptal ediyor (`/iptal` yolu `/kargo`'dan önce sıralanıyor), istekler `iptal_edildi` durumunda 409 alıyor. Açıklı sürümdeki 409 ile düzeltilmiş sürümdeki 404 arasındaki fark değerlendirilmiyor. | satici1: iptal_edildi → 409 ×2, satici2: iptal_edildi → 409 ×6 |
| D-01 | Sipariş hiç `kargolandi` durumuna geçmiyor: Hadrian kayıt hazırlamıyor, durum sırası kurmuyor. | musteri1: iptal_edildi → 409 ×1, musteri1: iptal_edildi → 422 ×2, musteri1: odendi → 200 ×1, musteri2: iptal_edildi → 422 ×4, musteri2: odendi → 404 ×4 |
| D-02 | Sipariş hiç `kargolandi` durumuna geçmiyor. | musteri1: odendi → 409 ×2, musteri1: odendi → 422 ×2, musteri2: odendi → 404 ×4, musteri2: odendi → 422 ×4 |
| D-03 | Sipariş hiç `olusturuldu` durumunda değil. | satici1: iptal_edildi → 409 ×2, satici2: iptal_edildi → 409 ×6 |
| F-02 | Satıcının silme isteği rol denetimini geçiyor ama kullanıcı 1'e bağlı kayıtlar olduğu için 409 alıyor (düzeltilmiş sürümde 403). Hadrian yalnızca 2xx yanıtı bulgu sayıyor. | satici1: — → 409 ×3, satici2: — → 409 ×9 |
| F-03 | Hadrian'ın gövdesi ürün şemasına uymuyor, istekler 422 alıyor. | musteri1: — → 422 ×4, musteri2: — → 422 ×8 |
| F-04 | Sipariş hiç `kargolandi` durumuna geçmiyor. | musteri1: odendi → 409 ×4, musteri2: odendi → 404 ×8 |
| F-05 | Hadrian'ın gövdesi rol değiştirme şemasına uymuyor, istekler 422 alıyor. | musteri1: — → 422 ×6, musteri2: — → 422 ×12 |

## Hadrian bulguları

| Kategori | Açıklı | Düzeltilmiş |
|---|---:|---:|
| API1 | 54 | 14 |
| API3 | 60 | 17 |
| API5 | 65 | 19 |
| **Toplam** | **179** | **50** |
| Tekil istek (kurban hariç) | 74 | 29 |

- Açıklı sürümdeki 179 bulgunun 78'i bir açığın hücresine düşüyor, 101'i hiçbir açığa düşmüyor. Düzeltilmiş sürümdeki 50 bulgunun hepsi yanlış alarm.
- Tekil isteklerle (aynı isteğin farklı kurbanlar için tekrarı bir sayılınca) precision %24; yalnız yetki kategorilerinde (API1, API5) %24.
- Doğru bulgularda Hadrian'ın kategorisi ve açığın sınıfı: API1->BOLA: 23, API3->BFLA: 10, API3->BOLA: 16, API5->BFLA: 10, API5->BOLA: 16, API5->DURUM: 3.
- Düzeltilmiş sürümdeki yanlış alarmların nedeni: kayıtsız uç (liste ya da oluşturma), yanıt rolün izinli verisi: 12, saldırgan kaydın sahibi: 38.

## Yöntem

- **Kurulum.** Hadrian v1.0.0, sürüm arşivi sha256 ile ve şablonları etiketin commit'iyle doğrulanarak, demo API'nin iki
  sürümüne karşı CI'da çalıştırıldı (8 REST şablonu, saniyede 20 istek, LLM ayıklaması yok). Demo API'nin başlangıç
  verisinde sipariş ve iade olmadığı için tarama öncesinde API üzerinden hazırlandı: sipariş 1 `odendi`, iade 1 `acildi`
  (`deneyler/deney5_hazirla.py`). Roller `ornekler/deney5/roles.yaml`: Hadrian rol çiftlerini yalnızca seviyeyle kuruyor,
  id'si 1 olan kayıtların sahipleri (musteri1, satici1) aynı roldeki diğer kullanıcının üstünde.
- **İsteklerin kimden geldiği.** Hadrian kimin istek attığını günlüğe yazmıyor. Çalışma sırası belirli olduğundan
  (işlemler yola ve metoda göre, şablonlar dosya adına göre, çiftler roles.yaml sırasıyla) demo API'nin erişim günlüğündeki
  her istek bir şablona ve saldırgana bağlandı (601 istek). Her işlem bloğunun uzunluğu beklenenle tuttu ve
  229 bulgunun her biri kimliğinden (şablon, işlem, saldırgan, kurban) tam olarak bir isteğe, aynı yanıt koduyla bağlandı.
- **Kaydın durumu.** Her isteğin gördüğü durum, o ana kadarki başarılı geçişler sırayla uygulanarak bulundu; Hadrian'ın
  kendi istekleri de durumu değiştiriyor.
- **Eşleştirme.** Bir bulgu, isteğinin hücresi (uç, saldırganın rolü, kayıtla sahiplik ilişkisi, kaydın durumu) bir açığın
  hücresiyle aynıysa o açığı bulmuş sayıldı. Hadrian'ın bulguya verdiği kategori eşleşmeyi etkilemedi. Düzeltilmiş
  sürümdeki her bulgu yanlış alarm sayıldı.

## Tartışma

- **İki aracın bulduğu açıklar.** İkisinin birlikte bulduğu: B-01, B-02, B-04, B-05, B-06, B-08, D-04, D-05, D-06, F-01, F-06. Yalnız Hadrian: yok.
  Yalnız Radde: B-03, B-07, D-01, D-02, D-03, F-03, F-04, F-05. Hiçbiri: F-02. Birlikte kullanıldıklarında recall %95.
  #59'dan önce durumsuz ve başlangıçta var olan kayıtlardaki (kullanıcı, ürün) BOLA açıkları (B-05, B-06, B-08) yalnız
  Hadrian'daydı: kural biçimi bu kaynakları yazamıyordu. Biçim genişleyince Radde de buluyor. Radde'nin tek başına
  bulduklarının çoğu kaydın belirli bir durumda olmasını gerektiren açıklar.
- **Hadrian'ın DURUM bulguları rastlantısal.** D-04 ve D-05, Hadrian'ın kendi isteklerinin iade 1'i sırayla `acildi` ve
  `onaylandi` durumlarından geçirmesiyle; D-06, Hadrian'ın sipariş 1'i önce iptal edip (`/iptal`, `/odeme`'den önce
  sıralanıyor) sonra ödemesiyle bulundu. Üçü de "BFLA - yönetici ucuna erişim" (API5) olarak raporlandı; durum
  ihlali olduğu söylenmiyor. Aynı sıralama B-07'yi de kaçırtıyor: kargo istekleri iptal edilmiş siparişe gidiyor.
- **Precision düşük, nedeni yöntemsel.** Hadrian REST'te kurbanın kimliğini kullanmıyor; her istek 1 numaralı kayda gidiyor.
  Düzeltilmiş sürümdeki 50 yanlış alarmın 38'i saldırganın zaten sahibi olduğu kaydı okuması ya da
  değiştirmesi, 12'si liste ucunun rolün kendi verisini döndürmesi. Hangi seviye sırası seçilirse seçilsin kaydın sahibi
  yöneticiden düşük kaldığı sürece bu yanlış alarmlar kalıyor. Bulguların bir kısmı aynı isteğin farklı kurbanlar için
  tekrarı (tekil sayılar tabloda).
- **Maliyet.** Hadrian açıklı sürümde 691 istek attı, Radde 2639 (yaklaşık 3,8 kat). Radde'nin fazlası,
  her hücre için kaydı istenen durumda yeniden hazırlamaktan geliyor; DURUM açıklarını bulmasını sağlayan da bu.

## Geçerlilik sınırları

- **Kurulum seçimleri sonucu etkiliyor.** Seviye sırası, hazırlanan kayıtlar ve durumları (sipariş 1 `odendi`, iade 1
  `acildi`) hangi çiftlerin ve durumların denendiğini belirliyor. Başka bir hazırlıkla Hadrian başka DURUM açıklarına
  rastlayabilir ya da bulduklarını kaçırabilir. Sonuç bu kurulum için belirli: iki çalıştırmada bulgu sayıları aynıydı.
- **LLM ayıklaması kullanılmadı.** `--llm-host` (ya da LLM ortam değişkenleri) verilirse Hadrian her bulguyu bir LLM'e
  gösterip `is_vulnerability` ve güven puanı atıyor (pkg/runner/rest.go); şablonlardaki `requires_llm_triage` alanı
  v1.0.0'da okunmuyor. Buradaki yanlış alarm sayıları bu adımsız; adımın onları ne kadar azalttığı ölçülmedi.
- **Açık listesi ve demo API bizim.** Radde'nin kuralları bu açıkları bilen ekip tarafından yazıldı (Deney 1). Hadrian'ın
  şablonları ise bu API'den bağımsız; bu açıdan karşılaştırma Hadrian'ın lehine değil, Radde'nin lehine yanlı.
- **Sınıf dışı bulgular.** API3 (aşırı veri) açık listemizde yok; bu bulgular hücresi bir açığa düşmüyorsa yanlış alarm
  sayıldı. Yalnız yetki kategorileriyle (API1, API5) precision ayrıca verildi.
- Radde sayıları Deney 1'den (yerel, TestClient); istek sayıları karşılaştırılabilir, süreler karşılaştırılamaz.
