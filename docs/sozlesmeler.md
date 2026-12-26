# Sözleşmeler

Motor, demo API ve panel bu belgedeki biçimler üzerinden buluşur. Bir taraf biçimi değiştirmek isterse önce bu belgeyi PR ile değiştirir ve ekip arkadaşı onaylar. Bulgu adlandırma kararları: [MIMARI-KARARLAR.md](MIMARI-KARARLAR.md) K-04. Uç ve kullanıcı adları: [demo-api.md](demo-api.md).

## 1. Kural biçimi (genişletilmiş)

Mevcut biçim (`roller`, `kaynaklar.<ad>.durumlar`, `kurallar[].izin`) aynen geçerlidir; yeni alanların hepsi **isteğe bağlıdır**. Yeni alanlar motorun kaynağı API üzerinden istenen aşamaya getirmesi ve işlemin gerçekten olup olmadığını yeniden okuyarak anlaması için gerekir.

```yaml
roller: [musteri, satici, admin]

kaynaklar:
  siparis:
    durumlar: [olusturuldu, odendi, kargolandi, teslim_edildi]   # ilki başlangıç durumu
    sahipler:                       # rol -> kaynağın o roldeki sahibini gösteren alan
      musteri: "$.musteri_id"
      satici: "$.satici_id"
    olustur: { uc: "POST /siparisler", rol: musteri, govde: { urun_id: 1 }, id: "$.id" }
    oku:     { uc: "GET /siparisler/{id}", rol: admin, durum_alani: "$.durum" }
    gecisler:                       # hedef durum -> nasıl ulaşılır
      odendi:        { onceki: olusturuldu, uc: "POST /siparisler/{id}/odeme",  rol: musteri, sahip: kendisi }
      kargolandi:    { onceki: odendi,      uc: "POST /siparisler/{id}/kargo",  rol: satici,  sahip: kendisi }
      teslim_edildi: { onceki: kargolandi,  uc: "POST /siparisler/{id}/teslim", rol: admin }

  iade:
    durumlar: [acildi, onaylandi, reddedildi]
    sahipler: { musteri: "$.acan_id", satici: "$.satici_id" }
    olustur:
      uc: "POST /siparisler/{siparis_id}/iade"
      rol: musteri
      id: "$.id"
      once: { kaynak: siparis, durum: teslim_edildi, parametre: siparis_id }   # önce bu kaynak hazırlanır
    oku: { uc: "GET /iadeler/{id}", rol: admin, durum_alani: "$.durum" }
    gecisler:
      onaylandi:  { onceki: acildi, uc: "POST /iadeler/{id}/onay", rol: satici, sahip: kendisi }
      reddedildi: { onceki: acildi, uc: "POST /iadeler/{id}/red",  rol: satici, sahip: kendisi }

kurallar:
  - kaynak: siparis
    islem: iptal
    uc: "POST /siparisler/{id}/iptal"
    govde: { neden: "radde testi" }         # isteğe bağlı
    basari: { durum: iptal_edildi }          # yeniden okumada bu durum görülürse işlem gerçekleşmiştir
    risk: yuksek                             # isteğe bağlı; yoksa T26 kuralıyla hesaplanır
    izin:
      - { rol: musteri, sahip: kendisi, durum: [olusturuldu, odendi] }
      - { rol: admin }

  - kaynak: siparis
    islem: goruntule
    uc: "GET /siparisler/{id}"
    basari: { kod: [200] }                   # okuma işlemlerinde yanıt kodu yeterli
    izin:
      - { rol: [musteri, satici], sahip: kendisi }
      - { rol: admin }
```

### Alanlar

| Alan | Anlamı |
|---|---|
| `kaynaklar.<k>.durumlar` | Sıralı durum listesi. **İlki**, `olustur` sonrası durumdur. Yazılmazsa kaynak **durumsuzdur**; bkz. aşağıdaki **Durumsuz kaynak**. |
| `kaynaklar.<k>.sahipler` | Rol başına, kaynağın sahibinin kullanıcı id'sini veren JSON yolu. Listede olmayan rolün sahipliği yoktur (ör. admin); bkz. aşağıdaki **Sahipliği olmayan roller**. |
| `olustur` | Kaynağı oluşturan istek. `id`: yanıttan kaynak id'sinin yolu. `once`: önce hazırlanacak üst kaynak; id'si `parametre` adıyla yola konur. |
| `oku` | Kaynağın güncel durumunu okuyan istek. `durum_alani`: yanıtta durumun yolu (durumsuz kaynakta yazılmaz). |
| `gecisler.<hedef>` | `onceki` durumdan `hedef`e geçiren istek ve onu yapan rol. `sahip: kendisi` ise isteği kaynağın sahibi yapar. |
| `kurallar[].koleksiyon` | `kaynak` yerine: kuralın bir kayda değil koleksiyona yapıldığını belirtir; bkz. aşağıdaki **Kaynaksız işlem**. |
| `kurallar[].uc` | Test edilen işlemin isteği, `"METOT /yol"` biçiminde. `{id}` kaynak id'siyle doldurulur. |
| `kurallar[].basari` | İşlemin gerçekleştiğini gösteren: `durum` (yeniden okuma) ya da `kod` (yanıt kodları listesi). |
| `kurallar[].risk` | `yuksek`, `orta`, `dusuk`. Yazılmazsa T26 kuralı uygulanır. |

### Sahipliği olmayan roller

`sahipler`'de yer almayan bir rol (ör. admin) için "kendi kaydı" yoktur. Haritada bu rol için de `kendisi` ve `baskasi` hücreleri bulunur, ama motor ikisini de **başka bir kullanıcının** kaydıyla dener; iki hücrenin beklenen değeri de aynı olmalıdır. Bu yüzden böyle bir rolün koşulunda `sahip` yazılmaz (`herhangi`). Kural dosyasında `sahipler` tanımlıysa, listede olmayan bir rol için `sahip: kendisi` ya da `sahip: baskasi` yazmak doğrulama hatasıdır.

### Durumsuz kaynak

Durumu olmayan bir kaynak (ör. ürün: oluşturulur, güncellenir, ama bir yaşam döngüsü yoktur) `durumlar` yazılmadan tanımlanır. Kaynağın tek, örtük bir durumu olur ve bu durum her yerde `-` ile gösterilir.

```yaml
kaynaklar:
  urun:
    sahipler: { satici: "$.satici_id" }
    olustur: { uc: "POST /urunler", rol: satici, id: "$.id", govde: { ad: "Test ürünü", fiyat: 100 } }
    oku:     { uc: "GET /urunler/{id}", rol: musteri }     # isteğe bağlı; durum_alani yok
kurallar:
  - kaynak: urun
    islem: guncelle
    uc: "PATCH /urunler/{id}"
    govde: { fiyat: 150 }
    basari: { kod: 200 }
    izin: { rol: satici, sahip: kendisi }
```

- Haritada her rol ve sahiplik için **tek hücre** vardır (durum `-`). Parmak izinin biçimi değişmez, durumun yerinde `-` durur: `urun.guncelle/satici/baskasi/-`. Yok sayma kayıtları ve `--yalniz-yeni` aynı biçimle çalışır.
- Hazırlayıcı yalnızca `olustur`'u çağırır; geçiş ve durum doğrulaması yoktur. `oku` verilmişse kaydın okunabildiği doğrulanır ve sahiplik okuma yanıtından çıkarılır; verilmemişse sahiplik oluşturma yanıtından çıkarılır.
- `gecisler`, `oku.durum_alani`, koşulda `durum` ve `basari.durum` yazılamaz (doğrulama hatası). Başarı yalnızca `basari.kod` ile tanımlanır; bu yüzden `kod+govde+okuma` yöntemi bu kurallarda `kod+govde` gibi karar verir.
- Durumsuz bir kaynak başka bir kaynağın `olustur.once`'u olabilir; o zaman `once.durum` yazılmaz.
- Aşama boyutu olmadığı için durumsuz kaynaktaki bulgular normalde `BOLA` ya da `BFLA`'dır. Tek istisna: rol yalnızca başkasının kaydında izinliyse (ör. `izin: { rol: satici, sahip: baskasi }`), kendi kaydındaki ihlal K-04 önceliğinde `DURUM` olarak sınıflanır; sınıf bu durumda aşamadan değil sahiplikten gelir.
- Markdown ve HTML raporda durumsuz kaynağın aşama sütununda `-` yerine `durumsuz` yazar.

### Var olan kaynak

Bazı kayıtlar test sırasında oluşturulamaz, hedefte zaten vardır (ör. kullanıcı hesabı: her rolün kullanıcısı kendi kaydının sahibidir). Böyle bir kaynak `olustur` yerine `var_olan` ile tanımlanır. Var olan kaynak her zaman durumsuzdur.

```yaml
kaynaklar:
  kullanici:
    var_olan: kimlik                        # kayıt id'si = rolün kullanıcısının giriş kimliği
    oku: { uc: "GET /kullanicilar/{id}", rol: admin }   # isteğe bağlı
  magaza:
    var_olan:                               # ya da rol başına kayıt id'leri
      satici: [10, 11]                      # rolün 1. kullanıcısının kaydı 10, 2.'sinin 11
      musteri: [20, 21]
      admin: [30, 31]
```

- `var_olan: kimlik`: kayıt id'si, rolün kullanıcısının girişte alınan kimliğidir; bunun için hedefte `giris.kimlik` tanımlı olmalı. Sözlük biçiminde her rol için, kullanıcı sırasıyla kayıt id'leri verilir.
- Her rol kendi kaydının sahibidir; `sahipler` yazılmaz. `kendisi` hücresinde rolün ilk kullanıcısı kendi kaydını, `baskasi` hücresinde aynı roldeki ikinci kullanıcı bu kaydı dener.
- Haritada durumsuz kaynaktaki gibi tek durum vardır (`-`); `olustur`, `durumlar` ve `gecisler` yazılamaz. Var olan kaynak başka bir kaynağın `olustur.once`'u olamaz.
- `oku` verilmişse hazırlıkta kaydın okunabildiği doğrulanır.
- Okuma dışı (`GET`, `HEAD` dışında) bir işlem kaydı kalıcı olarak değiştirir (silme, rol değiştirme); bu yüzden motor her hücreden önce hedefi `sifirla` ile geri alır. Hedefte `sifirla` tanımlı değilse böyle bir kuralın hücreleri `denenemedi` olur ve nedeni yazılır; okuma kuralları yine denenir.
- Yeniden üretme betiği kaydı oluşturmaz; başına `KULLANICI_ID=1` gibi bir satırla hangi kaydın kullanıldığını yazar.
- Sınır: model "aynı roldeki başka kullanıcının kaydı" ile çalışır. Bir rolün başka bir rolün kaydına erişimi (ör. satıcının müşteri kaydını silmesi) bu tanımla denenmez.

### Kaynaksız işlem

Bazı işlemler tek bir kayda değil bir koleksiyona yapılır (ör. kullanıcı listesi, ürün ekleme, satış raporu). Bunlarda sahiplik ve durum yoktur; yalnızca "bu rol bu işlemi yapabilir mi" sorusu vardır. Böyle bir kural `kaynak` yerine `koleksiyon` ile yazılır.

```yaml
kurallar:
  - koleksiyon: kullanici
    islem: listele
    uc: "GET /admin/kullanicilar"
    izin: { rol: admin }
  - koleksiyon: urun                 # bir kaynakla aynı ad olabilir; kural adı urun.ekle
    islem: ekle
    uc: "POST /urunler"
    govde: { ad: "Test ürünü", fiyat: 100 }
    basari: { kod: 201 }
    izin: { rol: satici }
```

- Koleksiyon adı `kaynaklar`'da tanımlanmaz; yalnızca kural adının ilk parçasıdır (`kullanici.listele`). Aynı adlı bir kaynak varsa (ör. `urun`) iki kural birbirinden bağımsızdır, yalnız `<ad>.<islem>` tekil olmalıdır. Yalnızca kaynaksız işlemlerden oluşan bir dosyada `kaynaklar: {}` yazılır.
- Haritada her rol için **tek hücre** vardır; parmak izinde sahip ve durumun yerinde `-` durur: `kullanici.listele/musteri/-/-`. Yasak bir hücre ihlal verirse sınıfı her zaman `BFLA`'dır.
- Hazırlık yoktur: işlemi rolün ilk test kullanıcısı dener, en kısa yol tek adımdır.
- Koşulda `sahip` ve `durum`, uçta `{parametre}` ve `basari.durum` yazılamaz (doğrulama hatası). Uç bir kayda bağlıysa (`{id}`) kural `kaynak` ile yazılmalıdır.
- Yazma işlemi (ör. `POST /urunler`) her denemede yeni kayıt oluşturur; hedefte `sifirla` tanımlıysa her hücreden önce çağrılır.

### Yeniden okuma

Doğrulama isteği kaynağın `oku` tanımındaki rolle yapılır (demo API'de `admin1`); böylece işlemi yapan kullanıcının okuma yetkisinden bağımsızdır. Panel ve örnek rapor da bu kullanıcıyı gösterir.

### Doğrulama kuralları

- `uc` değerleri `"METOT /yol"` biçiminde olmalı; OpenAPI şeması verilirse şemada bulunmalı.
- `gecisler` tanımlıysa her durum, başlangıç durumundan geçişlerle **ulaşılabilir** olmalı.
- `-` durum adı olarak kullanılamaz; durumsuz kaynağa ayrılmıştır.
- `gecisler.<hedef>.onceki` ve `basari.durum` kaynakta tanımlı durumlar olmalı. İstisna: `basari.durum` kaynağın durum listesinde olmayan bir bitiş durumu olabilir (ör. `iptal_edildi`); bu durumda harita o aşamayı denemez.

## 2. Rapor biçimi (`rapor.json`)

`radde tara` tek bir JSON dosyası üretir. Şema: [`radde/rapor.schema.json`](../radde/rapor.schema.json) (motorla birlikte kurulur; `radde.rapor.dogrula()` kullanır). Örnek: [`ornekler/rapor-ornek.json`](../ornekler/rapor-ornek.json). Panel bu örnekle geliştirilir; `tests/test_sozlesmeler.py` örneğin şemaya ve kural dosyasına uyduğunu her CI çalışmasında denetler.

```text
{
  sema_surumu: 1,
  tarama:   { hedef, openapi, kural_dosyasi, baslangic, sure_sn, istek_sayisi,
              motor_surumu, karsilastirma_yontemi, kullanicilar: { kullanici: rol } },
  harita:   [ { kural, rol, sahip, durum, beklenen, gercek, sonuc } ],
  bulgular: [ { parmak_izi, sinif, risk, kural, rol, sahip, durum, beklenen, gercek,
                kanit: { istek, yanit, dogrulama? },
                en_kisa_yol: [ { sira, islem, uc, kullanici, ihlal? } ],
                yeniden_uretme, yok_sayildi, yok_sayma? } ]
}
```

| Alan | Değerler |
|---|---|
| `harita[].beklenen`, `gercek` | `izinli`, `yasak`; `gercek` denenemediyse `null` |
| `harita[].sonuc` | `uyumlu`; `ihlal` (kural yasak, API izin verdi: bulgu); `kisitli` (kural izinli, API reddetti: güvenlik bulgusu değil, kural ya da API hatası); `belirsiz` (yanıt karşılaştırması karar veremedi, ör. gövde yapısı izinli yanıttan farklı; nedeni `aciklama`'da); `denenemedi` (kaynak o aşamaya getirilemedi; nedeni `aciklama`'da) |
| `bulgular[].parmak_izi` | `<kaynak>.<islem>/<rol>/<sahip>/<durum>` (K-04); durumsuz kaynakta durum `-`, kaynaksız işlemde sahip ve durum `-` |
| `bulgular[].sinif` | `BOLA`, `BFLA`, `DURUM`; öncelik BFLA → BOLA → DURUM (K-04) |
| `bulgular[].risk` | `yuksek`, `orta`, `dusuk` |
| `tarama.karsilastirma_yontemi` | `durum_kodu`, `govde_farki`, `yeniden_okuma` |

### Kurallar

- Haritada her kural × rol × sahiplik (`kendisi`, `baskasi`) × durum için bir hücre vardır (durumsuz kaynakta tek durum: `-`; kaynaksız işlemde rol başına tek hücre, sahip ve durum `-`).
- `sonuc: ihlal` olan her hücre için tam olarak bir bulgu vardır; eşleşme parmak iziyle yapılır.
- **Token ve parola raporda hiç yer almaz.** `Authorization` başlığı yalnızca `Bearer $TOKEN_<KULLANICI>` biçiminde olabilir; şema başka bir değeri reddeder. `yeniden_uretme` komutları da aynı değişkenleri ve hedef için `$HEDEF`'i kullanır.
- Yok sayılan bulgu raporda kalır: `yok_sayildi: true` ve `yok_sayma` alanı `.radde-yoksay.yaml` kaydını taşır.
