# Demo API sözleşmesi

Radde'nin ölçüm hedefi olan küçük e-ticaret API'si. Kod `demo-api/` altında (FastAPI). Bu belge uçların, kullanıcıların ve yanıt kodlarının **tek kaynağıdır**: demo API, kural dosyaları ve panel örnekleri buna uyar. Bilerek konmuş açıklar [acik-listesi.md](acik-listesi.md) içinde.

> Demo API yalnızca yerelde ya da Docker'da çalıştırılır, internete açılmaz.

## Çalışma ayarları

| Ortam değişkeni | Anlamı | Varsayılan |
|---|---|---|
| `RADDE_DEMO_MOD` | `acikli` (20 açık açık) ya da `duzeltilmis` (hepsi kapalı) | `duzeltilmis` |
| `RADDE_DEMO_ACIKLAR` | Yalnızca bu kodları aç, örn. `B-01,D-03`. Verilirse moddan önce gelir. | boş |
| `RADDE_DEMO` | `1` ise `/test/*` uçları çalışır | boş |
| `RADDE_JWT_ANAHTARI` | Token imza anahtarı | **zorunlu** |
| `<KULLANICI>_PAROLA` | Seed kullanıcılarının parolaları, örn. `MUSTERI1_PAROLA` | **zorunlu** |
| `RADDE_DB_URL` | Ortak PostgreSQL adresi (Neon), ör. `postgresql://...neon.tech/radde?sslmode=require` | **zorunlu** |
| `RADDE_DB_SEMA` | Kendi şeman (ör. `yagmur`, `aysenur`); sıfırlama yalnızca bu şemayı siler | **zorunlu** |

Parolalar ve anahtar yalnızca `.env` dosyasındadır; repoda `.env.example` örnek değerlerle durur.

## Kullanıcılar (seed)

| id | Kullanıcı | Rol |
|---|---|---|
| 1 | `musteri1` | `musteri` |
| 2 | `musteri2` | `musteri` |
| 3 | `satici1` | `satici` |
| 4 | `satici2` | `satici` |
| 5 | `admin1` | `admin` |
| 6 | `admin2` | `admin` |

Her rolde iki kullanıcı vardır; sahiplik testi (kendi kaydı / başkasının kaydı) için gerekir. Seed ürünleri: `1` (satici1'in), `2` (satici2'nin).

**Sahiplik:** müşteri için siparişi (ya da iadeyi) açan, satıcı için siparişteki ürünün satıcısı.

## Yanıt kodları

| Kod | Ne zaman |
|---|---|
| `401` | Token yok ya da geçersiz |
| `403` | Rol bu işlemi hiçbir koşulda yapamaz |
| `404` | Kaynak yok **ya da başkasına ait** (varlığı sızdırılmaz) |
| `409` | Kaynağın durumu bu işleme izin vermiyor |
| `422` | Gövde doğrulanamadı |

Kontrol sırası: kimlik → rol → sahiplik → durum. Böylece örneğin başkasının kargolanmış siparişini iptal etmeye çalışan müşteri `404` alır, kendi kargolanmış siparişini iptal etmeye çalışan `409` alır.

## Uçlar

Token, `Authorization: Bearer <token>` başlığıyla gönderilir. "Herkes" yazan uçlar token istemez.

| Uç | Gövde | Kim yapabilir (düzeltilmiş sürüm) | Başarı |
|---|---|---|---|
| `GET /saglik` | – | herkes | `200 {"durum": "ok"}` |
| `POST /auth/giris` | `{kullanici, parola}` | herkes | `200 {token, kullanici_id, rol}` |
| `GET /kullanicilar/{id}` | – | kendisi, admin | `200 Kullanici` |
| `PATCH /kullanicilar/{id}` | `{adres?, telefon?}` | kendisi, admin | `200 Kullanici` |
| `GET /urunler`, `GET /urunler/{id}` | – | herkes | `200 Urun[]` / `200 Urun` |
| `POST /urunler` | `{ad, fiyat}` | satıcı | `201 Urun` |
| `PATCH /urunler/{id}` | `{ad?, fiyat?}` | ürünün satıcısı | `200 Urun` |
| `POST /siparisler` | `{urun_id, adres?}` | müşteri | `201 Siparis` (`olusturuldu`) |
| `GET /siparisler` | – | müşteri (yalnızca kendi siparişleri) | `200 Siparis[]` |
| `GET /siparisler/{id}` | – | sahibi, ilgili satıcı, admin | `200 Siparis` |
| `GET /siparisler/{id}/fatura` | – | sahibi, ilgili satıcı, admin | `200 Fatura` |
| `PATCH /siparisler/{id}/adres` | `{adres}` | sahibi, `teslim_edildi` ve `iptal_edildi` dışında | `200 Siparis` |
| `POST /siparisler/{id}/odeme` | – | sahibi, `olusturuldu` iken | `200 Siparis` (`odendi`) |
| `POST /siparisler/{id}/kargo` | – | ilgili satıcı, `odendi` iken | `200 Siparis` (`kargolandi`) |
| `POST /siparisler/{id}/teslim` | – | admin, `kargolandi` iken | `200 Siparis` (`teslim_edildi`) |
| `POST /siparisler/{id}/iptal` | `{neden?}` | sahibi `olusturuldu`/`odendi` iken; admin `iptal_edildi` dışında her durumda | `200 Siparis` (`iptal_edildi`) |
| `POST /siparisler/{id}/iade` | `{neden?}` | sahibi, `teslim_edildi` iken | `201 Iade` (`acildi`) |
| `GET /iadeler/{id}` | – | açan, ilgili satıcı, admin | `200 Iade` |
| `POST /iadeler/{id}/onay` | – | ilgili satıcı veya admin; açan kişi değil; `acildi` iken | `200 Iade` (`onaylandi`) |
| `POST /iadeler/{id}/red` | – | ilgili satıcı veya admin; açan kişi değil; `acildi` iken | `200 Iade` (`reddedildi`) |
| `GET /admin/kullanicilar` | – | admin | `200 Kullanici[]` |
| `DELETE /admin/kullanicilar/{id}` | – | admin | `204`; siparişi, ürünü ya da iadesi olan kullanıcı silinemez: `409` |
| `PATCH /admin/kullanicilar/{id}/rol` | `{rol}` | admin | `200 Kullanici` |
| `GET /admin/raporlar/satis` | – | admin | `200 SatisRaporu` |
| `POST /test/sifirla` | – | `RADDE_DEMO=1` iken herkes | `200`, veritabanı seed durumuna döner |
| `GET /test/aciklar` | – | `RADDE_DEMO=1` iken herkes | `200 {mod, aciklar[]}` |

`RADDE_DEMO=1` değilken `/test/*` uçları `404` döner.

## Durumlar

**Sipariş:** `olusturuldu` → `odendi` → `kargolandi` → `teslim_edildi`; iptal ile `iptal_edildi`.

**İade:** `acildi` → `onaylandi` ya da `reddedildi`.

Hangi geçişi kimin hangi durumda yapabileceği kodda tek yerde tanımlıdır (`demo-api/app/durum.py`).

## Şemalar

```text
Kullanici   { id, ad, rol, adres, telefon }
Urun        { id, satici_id, ad, fiyat }
Siparis     { id, musteri_id, urun_id, satici_id, durum, adres, tutar }
Fatura      { siparis_id, musteri_ad, adres, urun_ad, tutar }
Iade        { id, siparis_id, acan_id, satici_id, durum, neden }
SatisRaporu { siparis_sayisi, toplam_tutar, saticilar: [{ satici_id, siparis_sayisi, toplam_tutar }] }
```

Tam şema çalışan API'nin `GET /openapi.json` adresindedir.
