# Render'daki mevcut Demo hâlâ ayakta mı?

Type: task
Status: claimed
Blocked by: —

## Question

HITL. `abruzzo.onrender.com` 60 saniyede yanıt vermedi. Render free Postgres 30 gün sonra silindiği için, Haziran'da kurulan veritabanı büyük olasılıkla yok. Render panelinde kontrol edilecekler: (1) servis ve veritabanı duruyor mu, (2) R2 bucket ve görseller duruyor mu, (3) servisin gerçek URL'si. Çıktı: mevcut durum + yeniden ayağa kaldırmak için ne gerektiği (07'nin girdisi).

## Comments

**2026-12-08, dışarıdan yapılan kontrol (panel erişimi olmadan):**
- `abruzzo.onrender.com` DNS'te çözülüyor; bölge `gcp-us-west1` (Oregon), Frankfurt değil.
- `/robots.txt` → 200, `Disallow: /`. Uygulama ayakta ve veritabanına dokunmayan view'lar çalışıyor; arama motorları zaten engelli.
- `/`, `/hakkimizda/`, `/sitemap.xml` → 100 sn'de yanıt yok. Veritabanına (ve/veya R2'ye) dokunan her sayfa takılıyor.
- `DATABASE_URL` boşsa `config/settings.py` SQLite'a düşüyor; free Postgres silinmiş olabilir. Ama startCommand'da `migrate &&` zinciri olduğu için gunicorn'un çalışması, açılışta bir veritabanına ulaşıldığını gösteriyor. Kesin neden panel/log görmeden belirlenemez.
- R2'nin public domain'i repoda yok (yalnız Render env'inde), bu yüzden görseller dışarıdan kontrol edilemedi.
- Kalan iş (HITL): Render panelinde servis log'ları + veritabanı durumu; Cloudflare panelinde R2 bucket ve `pub-*.r2.dev` domain'i.
