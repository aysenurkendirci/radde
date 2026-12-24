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
| `kaynaklar.<k>.durumlar` | Sıralı durum listesi. **İlki**, `olustur` sonrası durumdur. |
| `kaynaklar.<k>.sahipler` | Rol başına, kaynağın sahibinin kullanıcı id'sini veren JSON yolu. Listede olmayan rolün sahipliği yoktur (ör. admin); bkz. aşağıdaki **Sahipliği olmayan roller**. |
| `olustur` | Kaynağı oluşturan istek. `id`: yanıttan kaynak id'sinin yolu. `once`: önce hazırlanacak üst kaynak; id'si `parametre` adıyla yola konur. |
| `oku` | Kaynağın güncel durumunu okuyan istek. `durum_alani`: yanıtta durumun yolu. |
| `gecisler.<hedef>` | `onceki` durumdan `hedef`e geçiren istek ve onu yapan rol. `sahip: kendisi` ise isteği kaynağın sahibi yapar. |
| `kurallar[].uc` | Test edilen işlemin isteği, `"METOT /yol"` biçiminde. `{id}` kaynak id'siyle doldurulur. |
| `kurallar[].basari` | İşlemin gerçekleştiğini gösteren: `durum` (yeniden okuma) ya da `kod` (yanıt kodları listesi). |
| `kurallar[].risk` | `yuksek`, `orta`, `dusuk`. Yazılmazsa T26 kuralı uygulanır. |

### Sahipliği olmayan roller

`sahipler`'de yer almayan bir rol (ör. admin) için "kendi kaydı" yoktur. Haritada bu rol için de `kendisi` ve `baskasi` hücreleri bulunur, ama motor ikisini de **başka bir kullanıcının** kaydıyla dener; iki hücrenin beklenen değeri de aynı olmalıdır. Bu yüzden böyle bir rolün koşulunda `sahip` yazılmaz (`herhangi`). Kural dosyasında `sahipler` tanımlıysa, listede olmayan bir rol için `sahip: kendisi` ya da `sahip: baskasi` yazmak doğrulama hatasıdır.

### Yeniden okuma

Doğrulama isteği kaynağın `oku` tanımındaki rolle yapılır (demo API'de `admin1`); böylece işlemi yapan kullanıcının okuma yetkisinden bağımsızdır. Panel ve örnek rapor da bu kullanıcıyı gösterir.

### Doğrulama kuralları

- `uc` değerleri `"METOT /yol"` biçiminde olmalı; OpenAPI şeması verilirse şemada bulunmalı.
- `gecisler` tanımlıysa her durum, başlangıç durumundan geçişlerle **ulaşılabilir** olmalı.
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
| `bulgular[].parmak_izi` | `<kaynak>.<islem>/<rol>/<sahip>/<durum>` (K-04) |
| `bulgular[].sinif` | `BOLA`, `BFLA`, `DURUM`; öncelik BFLA → BOLA → DURUM (K-04) |
| `bulgular[].risk` | `yuksek`, `orta`, `dusuk` |
| `tarama.karsilastirma_yontemi` | `durum_kodu`, `govde_farki`, `yeniden_okuma` |

### Kurallar

- Haritada her kural × rol × sahiplik (`kendisi`, `baskasi`) × durum için bir hücre vardır.
- `sonuc: ihlal` olan her hücre için tam olarak bir bulgu vardır; eşleşme parmak iziyle yapılır.
- **Token ve parola raporda hiç yer almaz.** `Authorization` başlığı yalnızca `Bearer $TOKEN_<KULLANICI>` biçiminde olabilir; şema başka bir değeri reddeder. `yeniden_uretme` komutları da aynı değişkenleri ve hedef için `$HEDEF`'i kullanır.
- Yok sayılan bulgu raporda kalır: `yok_sayildi: true` ve `yok_sayma` alanı `.radde-yoksay.yaml` kaydını taşır.
