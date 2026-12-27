# Demo senaryosu (T45)

3–5 dakikalık video ve sunumda canlı gösterim için akış: **açıklı demo API → tarama → Radde Haritası → bulgu ayrıntısı → açığı kapatan PR → kapının yeşile dönmesi.**

> Gösterim yalnızca bu repodaki demo API'ye, yerelde yapılır (SECURITY.md). Ekranda parola ya da token görünmemeli: `.env` dosyasını açmayın, terminal geçmişinde parola bırakmayın.

## Hazırlık (sunumdan önce, bir kez)

```bash
cp .env.example .env            # parolaları ve anahtarı değiştir; RADDE_DB_SEMA'ya kendi şemanı yaz
pip install -e ".[dev]"
(cd panel && npm ci)
docker build -t radde .         # motor imajı (isteğe bağlı)
```

- Ortak Neon veritabanına bağlanılamazsa yerel yedek: `.env`'de `RADDE_DB_URL=sqlite:////tmp/demo.db`, `RADDE_DB_SEMA=` (boş).
- Yedek görüntüler: önceden alınmış bir `raporlar/rapor.json` ve kapının yeşil/kırmızı çalıştırmalarının ekran görüntüleri (bkz. `docs/ci-kullanimi.md`, "Yeşil ve kırmızı senaryo"). Canlı adım aksarsa bunlarla devam edilir.
- Terminal yazı tipini büyütün; tarayıcıda panel ve GitHub PR sayfası ayrı sekmelerde açık olsun.

## Akış ve süre planı

| # | Süre | Ne gösterilir | Komut / ekran |
|---|---|---|---|
| 1 | 0:00–0:30 | **Sorun:** "Kim, hangi kayıtta, hangi aşamada?" Örnek kural ve beklenen harita | `ornekler/kurallar/siparis.yaml`; `radde harita ornekler/kurallar/siparis.yaml --kural siparis.iptal --rol musteri` |
| 2 | 0:30–1:00 | **Açıklı demo API** ayağa kalkar | `RADDE_DEMO_MOD=acikli docker compose up --build -d` · `curl -s localhost:8000/test/aciklar` (20 açık) |
| 3 | 1:00–1:45 | **Tarama** | aşağıdaki "Tarama" komutu; sonuç satırı: 168 kombinasyon, 21 ihlal, kapı kapalı, çıkış `1`. Hız sınırı 10'da tarama ~2,5 dk sürer, bu adıma sığmaz: aşağıdaki hızlı hedefi kullanın |
| 4 | 1:45–2:30 | **Radde Haritası** (panel) | `cd panel && npm run dev` → "Dosya seç" → `raporlar/rapor.json` → Radde Haritası, `siparis.iptal` · `musteri`: **ilk kırılma `kargolandi`** |
| 5 | 2:30–3:15 | **Bulgu ayrıntısı** | 🔴 hücreye tıkla: sınıf (DURUM), en kısa ihlal yolu, kanıt, **yeniden okuma** (`kargolandi` → `iptal_edildi`), yeniden üretme komutu (token yerine `$TOKEN_MUSTERI1`) |
| 6 | 3:15–4:15 | **CI kapısı** | GitHub'da açık getiren bir PR: kapı ❌ kırmızı ve PR yorumu; açığı kapatan commit → kapı ✅ yeşil |
| 7 | 4:15–4:45 | **Sonuçlar** | `docs/deneyler/deney1.md`: kural biçiminin kapsayabildiği açıklarda %100 tespit, düzeltilmiş sürümde 0 yanlış alarm |

### Tarama (adım 3)

```bash
set -a; . ./.env; set +a        # parolalar ortam değişkenine; ekranda gösterilmez
radde tara --hedef ornekler/hedef-demo.yaml --kurallar ornekler/kurallar/siparis.yaml --cikti raporlar/
echo $?                          # 1: kapıyı kapatan bulgu var
```

Tarama 1.380 istek atar ve `ornekler/hedef-demo.yaml`'daki hız sınırı (`saniyede_istek: 10`) yüzünden **~2,5 dakika** sürer (yerelde 158 sn, CI'da 140 sn). Canlı sunumda beklememek için:

- **Hızlı hedef (önerilen):** CI kapısının hedefini kullanın: `ornekler/hedef-ci.yaml`, `hedef-demo.yaml` ile aynı, yalnızca hızı 100. Sonuç aynı (168 kombinasyon, 21 ihlal, çıkış `1`), süre ~55 sn. Yalnızca kendi makinenizdeki demo API için; gerçek ortamlarda hız düşük tutulur.
  ```bash
  radde tara --hedef ornekler/hedef-ci.yaml --kurallar ornekler/kurallar/siparis.yaml --cikti raporlar/
  ```
- **Yedek:** komutu çalıştırıp ilk satırları gösterin, sonra Hazırlık'taki önceden alınmış `raporlar/rapor.json` ile 4. adıma geçin.

Docker ile aynı tarama (motor imajı, T36):

```bash
docker run --rm --network host -v "$PWD:/calisma" --env-file .env radde \
  tara --hedef ornekler/hedef-demo.yaml --kurallar ornekler/kurallar/siparis.yaml --cikti raporlar/
```

Windows ve macOS'ta Docker Desktop için ağ ayarı: `docs/motor-docker.md`.

### CI kapısı (adım 6)

Sunumdan önce iki dal hazırlayın, PR'ı sunumda açın:

1. `main`'den bir dal açıp `demo-api/app/durum.py`'de müşterinin iptal edebildiği durumlara `"kargolandi"` ekleyin (kasıtlı açık). PR'ı **taslak** olarak açın, başlığa "BİRLEŞTİRİLMEYECEK" yazın.
2. Kapı ~1,5 dakikada **kırmızı** yanar. Kapı tam kural setiyle (327 kombinasyon) taradığı halde PR yorumunda tek bulgu çıkar: `siparis.iptal/musteri/kendisi/kargolandi` (DURUM, yüksek).
3. Aynı dala açığı geri alan commit'i atın: kapı **yeşile** döner, yorum güncellenir.
4. Sunumdan sonra PR'ı kapatın ve dalı silin.

Kapı ~3 dakika sürdüğü için sunumda canlı beklemek yerine önceden açılmış PR'ın iki çalıştırmasını gösterin ya da 2–5. adımları anlatırken arka planda çalışsın.

## Kapanış

```bash
docker compose down
```

## Video çekimi

- Çözünürlük 1920×1080, terminal ve tarayıcı yakınlaştırması en az %125.
- Her adımın başında bir cümlelik başlık; komut çıktısı beklenirken kesme yapılabilir (tarama ~2,5 dk, hızlı hedefle ~1 dk; kapı ~1,5 dk).
- Video dosyası repoya eklenmez; bağlantısı README'ye yazılır.
