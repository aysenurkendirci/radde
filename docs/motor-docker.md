# Motoru Docker ile çalıştırma

Kökteki `Dockerfile` Radde motorunun imajını üretir; giriş noktası `radde` komutudur (T36). CI güvenlik kapısı (T38) bu imajı kullanır.

```bash
docker build -t radde .
docker run --rm radde --version
```

## Tarama

Kural, hedef ve rapor dosyaları konteynerdeki `/calisma` klasörüne bağlanır. Parolalar `.env`'den ortam değişkeni olarak verilir; dosyalara yazılmaz.

**Linux** (hedef aynı makinede, `localhost:8000`):

```bash
docker run --rm --network host -v "$PWD:/calisma" --env-file .env radde \
  tara --hedef ornekler/hedef-demo.yaml --kurallar ornekler/kurallar/siparis.yaml --cikti raporlar/
```

**Docker Desktop (Windows, macOS)** ya da demo API `docker compose` ile çalışıyorsa motoru aynı ağa bağlayın ve hedef adresi servis adı yapın (`http://demo-api:8000`; `demo-api` izin listesinde zaten var):

```bash
docker compose up -d                       # demo API
sed 's|http://localhost:8000|http://demo-api:8000|' ornekler/hedef-demo.yaml > raporlar/hedef-compose.yaml
docker run --rm --network radde_default -v "$PWD:/calisma" --env-file .env radde \
  tara --hedef raporlar/hedef-compose.yaml --kurallar ornekler/kurallar/siparis.yaml --cikti raporlar/
```

## Güvenlik

- Konteyner **root olmayan** `radde` kullanıcısıyla çalışır.
- İmaja yalnızca `pyproject.toml`, `README.md` ve `radde/` girer; `.env`, raporlar ve diğer klasörler `.dockerignore` ile dışarıda kalır.
- Temel imaj özetle (digest) sabittir; güncelleme `Dockerfile`'daki yorumda.
- Motorun **izin listesi konteynerde de geçerlidir**: `izinli_hostlar` dışındaki bir hedef taramadan önce reddedilir. `--network host` motoru başka hostlara açmaz, yalnızca yerel ağa erişim verir.
- Yalnızca okunacak dosyalar için bağlamayı salt okunur yapabilirsiniz (`-v "$PWD:/calisma:ro"`) ve raporları ayrı bir klasöre yazdırabilirsiniz (`-v "$PWD/raporlar:/raporlar" ... --cikti /raporlar`).
