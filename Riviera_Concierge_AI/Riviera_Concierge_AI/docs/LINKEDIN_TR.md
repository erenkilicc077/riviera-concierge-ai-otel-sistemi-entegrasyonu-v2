Antalya'daki otel iş akışlarından ilham alarak Riviera Concierge AI adlı yerel bir otel asistanı prototipi geliştiriyorum.

Proje NVIDIA Nemotron, n8n, Python ve SQLite'ı bir araya getiriyor. Asistan araç kullanarak otel bilgilerini sorguluyor, örnek oda uygunluğunu kontrol ediyor, sunucuda hesaplanan fiyatları açıklıyor ve bağlayıcı olmayan demo taleplerini kaydediyor.

Çalışırken özellikle dil modeli ile uygulama kuralları arasındaki bağlantıya odaklandım: tarih doğrulama, eksik bilgiyi sorma, fiyatı model dışında hesaplama ve tekrarlanan kayıt çağrılarını aynı sonuçla karşılama.

Yeni resepsiyon panelinde personel, agent'ın oluşturduğu talebi inceleyip onay veya ret verebiliyor. Personel erişimi agent araçlarından ayrı tutuluyor; karar, talep sürümü ve işlem geçmişiyle birlikte kaydediliyor. Agent sonraki durum sorusunda API'deki gerçek sonucu okuyor.

Repository'de workflow dosyası, Python API, personel paneli, otomatik backend testleri ve çok dilli agent değerlendirme listesi bulunuyor.

Otel verileri ve fiyatlar sentetiktir. Proje portföy prototipidir; gerçek rezervasyon veya ödeme entegrasyonu içermez.

GitHub: [kendi repository bağlantını ekle]

#YapayZeka #AIAgents #NVIDIA #n8n #Python #TurizmTeknolojileri
