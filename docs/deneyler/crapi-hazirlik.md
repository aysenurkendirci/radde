# Deney 4: crAPI hazırlığı

crAPI ölçümü ayrı olarak çalıştırılır; mevcut crAPI konteynerini başlatmaz, durdurmaz veya sıfırlamaz.
Yalnızca `127.0.0.1` / `localhost` hedeflerine izin verilir.

## Ön koşullar

- OWASP crAPI yerelde `http://127.0.0.1:8888` adresinde çalışıyor olmalı.
- Yerel crAPI sürümünün seed ettiği `test@example.com`, `pogba006@example.com` ve `admin@example.com` hesapları kullanılmalı.
- `test@example.com` için seed araç hazırdır; ayrıca UI'dan araç/video eklemek gerekmez.
- Rapor kuralının altı hazırlık hücresinde `contact_mechanic` POST isteği çalışır; başarılı istekler yeni mekanik raporu kayıtları oluşturur.

Parolaları repoya yazmayın. PowerShell'de yalnızca bu terminal oturumu için tanımlayın:

```powershell
$env:CRAPI_KULLANICI1_PAROLA = "<test@example.com seed parolası>"
$env:CRAPI_KULLANICI2_PAROLA = "<pogba006@example.com seed parolası>"
$env:CRAPI_ADMIN_PAROLA = "<crAPI admin parolası>"
python .\deneyler\deney4.py --crapi
```

Betik `docs/deneyler/deney4-crapi.json` ve `docs/deneyler/deney4-crapi.md` çıktısını üretir. Bu mod yalnızca
araç konumu ve mekanik raporu için GET tabanlı BOLA kontrollerini çalıştırır; rapor testi için yukarıdaki POST hazırlığı yapılır. Video silen C-07 kuralı
çalıştırılmaz; C-14 kimliksiz uç da oturum açmış roller kullanan mevcut ölçüm biçiminin dışındadır.
crAPI'nin düzeltilmiş modu kullanılmadığından bu ölçüm yanlış alarm karşılaştırması içermez.
