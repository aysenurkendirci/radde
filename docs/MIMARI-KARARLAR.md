# Mimari kararlar

Önemli teknik kararlar burada kısa kayıtlar halinde tutulur. Yeni karar en alta, sıradaki numarayla eklenir. Bir karar değişirse eskisi silinmez; "Yerini K-NN aldı" diye işaretlenir.

Biçim:

```
## K-NN: Başlık
Tarih: YYYY-AA-GG · Durum: Kabul / Önerildi / Yerini K-NN aldı
Bağlam: Neden karar vermek gerekti?
Karar: Ne seçildi?
Sonuç: Neyi kolaylaştırıyor, neyi zorlaştırıyor?
```

---

## K-01: Tek ana dal ve onaylı PR

Tarih: 2026-12-24 · Durum: Kabul
Bağlam: Ekip iki kişi; `dev` dalı ek yük getirir.
Karar: Yalnızca `main` var. Her değişiklik dalda yapılır, ekip arkadaşının onayı ve yeşil CI ile squash edilerek `main`'e girer.
Sonuç: Basit akış; `main` her zaman çalışır durumda olmalı, bu yüzden CI zorunlu.

## K-02: Motor dili Python, kurallar YAML

Tarih: 2026-12-24 · Durum: Kabul
Bağlam: OpenAPI ayrıştırma, HTTP istemcisi ve test için olgun kütüphaneler gerekiyor; kuralları güvenlik uzmanı olmayan biri de okuyabilmeli.
Karar: Motor Python 3.11 paketi (`radde`), CLI komutu `radde`. İş kuralları YAML dosyaları.
Sonuç: Demo API (FastAPI) ile aynı dil; Türkçe doğal dilden kural üretimi ileride YAML'a çeviri olarak eklenebilir.

## K-03: Karar kural tabanlı motordan çıkar

Tarih: 2026-12-24 · Durum: Kabul
Bağlam: Senaryo önermek için LLM kullanılabilir; ancak bulguların tekrarlanabilir olması gerekiyor.
Karar: Bir isteğin ihlal olup olmadığına yalnızca kural tabanlı motor karar verir. LLM kullanılırsa yalnızca öneri üretir ve kullanıcı onaylar.
Sonuç: Aynı girdiyle aynı sonuç; precision/recall ölçümü anlamlı olur.

## K-04: Bulgu parmak izi, risk, sınıf önceliği ve yok sayma biçimi

Tarih: 2026-12-24 · Durum: Kabul (PR onayıyla)
Bağlam: Panel ekran tasarımları (harita, özet, bulgu ayrıntısı, sürüm farkı) yazılırken bulguların nasıl adlandırılacağı, sınıflanacağı ve yok sayılacağı netleşmeliydi. T26 ve T27 kartları bunların bir kısmını belirliyordu; parmak izinin biçimi açıktı. Bu karar T02'deki rapor sözleşmesinin (`docs/sozlesmeler.md`) bağlayıcı girdisidir.
Karar:
- **Parmak izi** okunabilir metindir, özet (hash) değildir: `<kaynak>.<islem>/<rol>/<sahip>/<durum>`. Örnek: `siparis.iptal/musteri/baskasi/kargolandi`. Raporda `bulgular[].parmak_izi`, sürüm farkı ve yok sayma bu anahtarla eşleşir. Sıra numarası (ör. `RAD-2026-042`) kullanılmaz.
- **Sınıf önceliği** (T26): rol hiçbir durumda izinli değilse `BFLA`; rol izinli ama sahip `baskasi` ise `BOLA`; rol ve sahip izinli ama durum yasaksa `DURUM`. Bir hücre birden çok koşulu bozuyorsa ilk eşleşen sınıf yazılır.
- **Risk seviyeleri** (T26): `yuksek`, `orta`, `dusuk`. Yazma işlemi ve kişisel veri ifşası `yuksek`, okuma `orta`, kimliksiz bilgi `dusuk`; kural dosyasında `risk:` ile ezilebilir. **Kişisel veri ifşası okumadan önce gelir:** kişisel veri (ad, adres, telefon) döndüren bir okuma işlemindeki ihlal `yuksek` olur; örneğin `GET /siparisler/{id}` adres döndürdüğü için `siparis.goruntule` BOLA'ları `yuksek`tir. Panel bunları "Yüksek / Orta / Düşük" diye gösterir.
- **Yok sayma kaydı** (`.radde-yoksay.yaml`, T27):

  ```yaml
  - parmak_izi: siparis.iptal/musteri/baskasi/kargolandi
    gerekce: "Zorunlu, boş olamaz."
    ekleyen: yagmur
    tarih: 2026-12-24
    bitis: 2027-03-01   # isteğe bağlı; geçince bulgu yeniden raporlanır
  ```

- **Kanıtta gizli bilgi**: token raporda hiç yer almaz, yerine `$TOKEN_<KULLANICI>` yazılır (ör. `$TOKEN_MUSTERI2`). Yeniden üretme komutları da aynı değişkenleri ve hedef için `$HEDEF` kullanır.
- **Uç ve kullanıcı adları**: T03'teki taslak esastır (`/siparisler/{id}/iptal`, seed kullanıcıları `musteri1`, `musteri2`, `satici1`, `satici2`, `admin1`, `admin2`; her rolde iki kullanıcı, sahiplik testi için gerekli). Uç listesi `docs/demo-api.md`'de kesinleşince örnekler ona göre güncellenir.
Sonuç: Bulgu kimliği taramalar arasında değişmez; sürüm farkı ve yok sayma ek eşleştirme gerektirmez. Parmak izi uzun olduğundan panelde tek satıra sığmayabilir, kırılarak gösterilir.

## K-05: Demo API yanıt kodları ve kontrol sırası

Tarih: 2026-12-24 · Durum: Kabul (PR onayıyla)
Bağlam: Radde bir isteğin izinli olup olmadığını yanıt kodu ve yeniden okumayla anlar. Demo API'nin yasak istekleri tutarlı kodlarla reddetmesi gerekiyordu (T06).
Karar: Kontrol sırası kimlik → rol → sahiplik → durum. Kimliksiz `401`; rol işlemi hiçbir koşulda yapamıyorsa `403`; kaynak yoksa ya da başkasına aitse `404` (varlığı sızdırılmaz); durum izin vermiyorsa `409`; gövde geçersizse `422`. Kurallar `demo-api/app/durum.py`'de tek tabloda.
Sonuç: Başkasının kaydına erişim (BOLA) ile yanlış aşama (DURUM) yanıt kodundan da ayırt edilebilir; ancak Radde kararı yalnızca koda değil yeniden okumaya dayandırır, çünkü gerçek API'ler bu ayrımı yapmayabilir.
