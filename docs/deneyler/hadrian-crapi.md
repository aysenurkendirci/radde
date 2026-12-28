# Hadrian v1.0.0: crAPI

Hadrian, yerel OWASP crAPI v1.1.6-rc8 üzerinde yalnızca API1 BOLA read şablonuyla çalıştırıldı.
Hedef `127.0.0.1:8888` olarak sabitlendi; hız sınırı saniyede 1 istekti.

## Sonuç

- 44 OpenAPI işlemi incelendi; seçilen GET şablonu 4 ID'li uçta çalıştı.
- 6 yüksek önem dereceli API1 bulgu kaydı: araç konumu ve mağaza siparişini okuma uçlarında. Tekilleştirince 2 nesne (aşağıda).
- JSON raporunda JWT'ler, kimlik doğrulama başlıkları ve seed kullanıcı/veri alanları maskelendi.
- Token içermeyen Hadrian yapılandırmaları: [roles.yaml](../../ornekler/deney4/hadrian/roles.yaml) ve
  [auth.yaml](../../ornekler/deney4/hadrian/auth.yaml).
- Ham sonuç: [hadrian-crapi.json](./hadrian-crapi.json).

## Kayıtlar tekilleştirilince

Hadrian her rol çiftini ayrı bulgu olarak yazıyor. Aynı uçtaki üç kaydın yanıt özeti (`body_hash`) birebir aynı;
yani her rol çiftinde aynı nesne istendi:

| Uç | Kayıtlar (saldırgan → kurban) | Dönen nesne | Yanıt özeti |
|---|---|---|---|
| `GET /identity/api/v2/vehicle/{vehicleId}/location` | user→admin, user2→admin, user2→user | aynı araç konumu (`vehicleLocation.id: 4`) | `e59dd25c…` |
| `GET /workshop/api/shop/orders/{order_id}` | user→admin, user2→admin, user2→user | aynı sipariş (`order.id: 1`) | `1b8292ba…` |

Bir nesnenin tek sahibi olduğu için aynı nesne hem admin'in hem user'ın kaydı olamaz: her uçta kayıtlardan en az biri
kurbanı yanlış gösteriyor. 6 kayıt 2 nesneye, nesne başına en fazla 2 ayrı erişime (user ve user2) iniyor. Nesnelerin
sahibi raporda maskeli olduğundan hangi kaydın gerçek ihlal olduğu bu çıktıdan kesinleşmiyor; bu yüzden Deney 5'teki
gibi bir yanlış alarm oranı hesaplanmadı.

## Radde ile karşılaştırma

| Açık | Radde | Hadrian | Not |
|---|---|---|---|
| C-01 araç konumu | bulundu | uç bulundu | Kayıt–kurban eşleşmesi yukarıdaki nedenle doğrulanmadı |
| C-02 mekanik raporu | bulundu | bulunamadı | Kimlik sorgu parametresinde (`?report_id=`); Hadrian'ın okuma şablonu yalnızca yoldaki kimliği deniyor |
| Sipariş okuma | kural yok | kayıt var | `ornekler/deney4/crapi.yaml` başlığındaki belgelenmiş açık listesinde yok |

## Kapsam

Yalnızca `01-api1-bola-read.yaml` kullanıldı. Hadrian v1.0.0'ın sabitlenmiş crAPI OpenAPI fixture'ı
kullanıldı ve sunucu adresi `127.0.0.1` yapıldı; crAPI deposundaki OpenAPI dosyası Hadrian ayrıştırıcısında
geçersiz bir örnek alanı nedeniyle yüklenemedi. OTP denemesi, yazma, video güncelleme ve video silme
şablonları çalıştırılmadı. Dolayısıyla bu sonuç Hadrian'ın crAPI için tam şablon paketini veya düzeltilmiş
sürümdeki yanlış alarm oranını ölçmez; tokenlar yalnızca makinede işlem belleğinde tutuldu.

Hadrian v1.0.0 Windows x64 arşivi `e50e8b9073aa47cffbddd21def691975fd029357aa95a94e0aa2e69609bc69e8`
SHA-256 ile doğrulandı; kaynak şablonları `9513d9ee8df9148d6db58060ff287e05bed882fb` commit'inden alındı.
