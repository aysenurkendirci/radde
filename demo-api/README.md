# demo-api

Radde'nin ölçüm hedefi: bilerek açık bırakılmış küçük bir e-ticaret API'si (FastAPI, SQLite). **Yalnızca yerelde ya da Docker'da çalıştırılır, internete açılmaz.**

- Uçlar, kullanıcılar, yanıt kodları: [docs/demo-api.md](../docs/demo-api.md)
- 20 açık (8 BOLA, 6 BFLA, 6 DURUM) ve koddaki yerleri: [docs/acik-listesi.md](../docs/acik-listesi.md), makinece okunabilir hali [aciklar.yaml](aciklar.yaml)

## Ortak veritabanı

Ekip tek bir PostgreSQL sunucusu kullanır (Neon); yerel veritabanı dosyası yoktur. Herkes kendi **şemasında** çalışır:

| Şema | Kim |
|---|---|
| `yagmur` | Yağmur'un taramaları |
| `aysenur` | Ayşenur'un taramaları |
| `ortak` | Birlikte bakılan, deney sonuçlarının alındığı veri |

Radde her taramadan önce `POST /test/sifirla` çağırır; bu yalnızca `RADDE_DB_SEMA` şemasındaki tabloları silip kurar, öbür kişinin verisine dokunmaz. Şema ilk bağlantıda kendiliğinden oluşur.

Kurulum (bir kez): Neon'da bir proje ve `radde` veritabanı aç, bağlantı adresini (`postgresql://...?sslmode=require`) ekip arkadaşınla güvenli bir yoldan paylaş. Adres yalnızca `.env`'e yazılır, repoya ve sohbetlere girmez.

## Çalıştırma

```bash
cp .env.example .env                      # repo kökünde; RADDE_DB_URL, RADDE_DB_SEMA, parolalar, anahtar
docker compose up --build                 # düzeltilmiş sürüm, http://127.0.0.1:8000
RADDE_DEMO_MOD=acikli docker compose up --build        # 20 açığın hepsi açık
RADDE_DEMO_ACIKLAR=B-01,D-03 docker compose up --build # yalnızca seçilen açıklar
```

Docker olmadan (`demo-api/` içinde):

```bash
pip install -r requirements.txt
set -a; . ../.env; set +a
RADDE_DEMO=1 uvicorn app.main:app --port 8000
```

`/saglik` sağlık ucu, `/openapi.json` şema, `/docs` etkileşimli belge. `RADDE_DEMO=1` iken `POST /test/sifirla` veritabanını seed durumuna döndürür, `GET /test/aciklar` açık olan kodları listeler.

## Kod düzeni

| Dosya | İçerik |
|---|---|
| `app/durum.py` | Durum makinesi: hangi işlemi kim, hangi durumda yapar. Düzeltilmiş sürümün tek kaynağı. |
| `app/aciklar.py` | `acik("D-01")`: açıklı / düzeltilmiş mod |
| `app/routers/` | Uçlar. Her açık ilgili satırda `acik("<kod>")` ile işaretli. |
| `app/guvenlik.py` | Parola özeti, JWT, `aktif_kullanici`, `rol_gerekli` |
| `app/seed.py` | Seed kullanıcıları (parolalar `.env`'den) ve ürünler |
| `tests/test_aciklar.py` | 20 açığın her biri için iki yönlü test |

## Test

```bash
pip install -r requirements.txt pytest ruff
ruff check . && pytest -q
```

Açık eklenince ya da kod satırları kayınca: `python demo-api/aciklar_uret.py` (açık listesindeki kod yerlerini ve `aciklar.yaml`'ı günceller). Uçlar değişince: `python demo-api/sema_kaydet.py` (motor testlerindeki şemayı günceller). İkisini de testler denetler.
