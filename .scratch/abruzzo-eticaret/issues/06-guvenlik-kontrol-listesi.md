# Demo'nun güvenlik kontrol listesi neler içerir?

Type: grilling
Status: open
Blocked by: 02, 03, 04

## Question

'Gerekli güvenlik önlemleri' Demo'da somut olarak neyi kapsar ve Canlı öncesi neler eklenir? Seçilen çatı, ödeme sağlayıcısı ve hosting üzerinden: Django sıkılaştırma (DEBUG, SECRET_KEY, ALLOWED_HOSTS, güvenli çerezler, CSRF), HTTPS/HSTS ve güvenlik başlıkları (CSP), parola politikası ve hesap güvenliği (brute-force/hız sınırlama, e-posta doğrulama), ödeme callback doğrulaması, gizli anahtar yönetimi, bağımlılık taraması, yedekleme, günlükleme ve izleme. Çıktı: Demo için zorunlu liste + Canlı öncesi liste.


Not (08'den): mevcut `config/settings.py` zaten SSL redirect, HSTS (3600), secure cookie, nosniff ve parola doğrulayıcılarını uyguluyor. Liste bunun üzerine, eksikleri hedefleyerek kurulmalı: giriş hız sınırlama, CSP, CDN script'leri için SRI, e-posta doğrulama vb.
