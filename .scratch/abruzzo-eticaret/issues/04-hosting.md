# Demo ve Canlı için hosting nerede?

Type: research
Status: resolved
Blocked by: —

## Question

Django uygulaması (PostgreSQL, statik/medya dosyaları, HTTPS) için Demo'yu hızla ve ucuza, parola korumalı yayına alabileceğimiz; Canlı'da da KVKK (kişisel verilerin yurt dışına aktarımı) açısından sorun çıkarmayacak hosting seçenekleri neler? Render, Railway, Fly.io, Hetzner/DigitalOcean VPS ve Türkiye'de barındırma (ör. yerli bulut/VPS sağlayıcıları) karşılaştır: maliyet, kurulum hızı, yönetilen veritabanı, yedekleme, veri konumu ve KVKK yurtdışı aktarım kuralları (2024 değişikliği sonrası). Çıktı: Demo için öneri + Canlı için öneri (aynı olmayabilir).

## Answer

Ayrıntılar ve kaynaklar: [research/04-hosting.md](../research/04-hosting.md)

**Demo için öneri: Render, Frankfurt bölgesi, en küçük ücretli planlar.** Web servisi $7/ay ve Postgres Basic $6/ay, toplam yaklaşık **$13/ay**. Kurulum git push ile birkaç saatte biter ve PITR yedeği dahildir. Ücretsiz katman uygun değil: web servisi 15 dakikada uyuyor, ücretsiz veritabanı 30 günde siliniyor ve yedeği yok. Parola koruması için Django'da Basic Auth middleware, noindex için `X-Robots-Tag: noindex` + `robots.txt` kullanılır; ikisi de platformdan bağımsız. Demo'da yalnızca sahte veya ekip içi test hesapları tutulursa KVKK yurt dışı aktarım riski pratikte yok. Railway Hobby ($5 + kullanım, Amsterdam) eşdeğer bir alternatif.

**Canlı için öneri: Türkiye lokasyonlu barındırma.** Yurt dışındaki bulutta saklamak KVKK m.9 kapsamında aktarım sayılıyor (KVKK Rehberi). Hiçbir ülke için yeterlilik kararı yok. Açık rıza yalnızca arızi aktarımlarda geçerli, sürekli hosting için dayanak olamaz. Geriye kalan tek yol, sağlayıcıyla değiştirilmemiş Türkçe SS-2 imzalayıp 5 iş günü içinde Kurum'a bildirmek; yapılmazsa idari para cezası var. Railway SS-2'yi imzalamayı açıkça reddetti, diğer yabancı PaaS ve VPS'ler için imza belirsiz. Bu nedenle Canlı için iki seçenek var:
- Türk VPS'te Django + Postgres (ör. Natro XCloud TR, ~255–510 TL/ay). Yedekler de Türkiye içinde tutulmalı.
- Yönetilen DB isteniyorsa Huawei Cloud TR-Istanbul; RDS PostgreSQL'in bu bölgede bulunduğu ve fiyatı teyit edilmeli.

Her iki seçenekte de veri merkezinin konumu sözleşmede yazmalı. Türk markası verinin Türkiye'de olduğunu garanti etmez: örneğin Turhost'un VPS'leri Amsterdam'da. Demo'dan Canlı'ya geçişte sağlayıcı değişeceği için Demo'yu Docker ve ortam değişkenleriyle taşınabilir kurmak gerekir. E-posta, hata izleme, CDN gibi yurt dışı alt hizmetlerin aktarım envanteri "Canlı yasal uyum" kapsamına bırakıldı.
