# Riviera Concierge kurulumu ve paylaşımı

Bu v2 paket, otel bilgisi, fiyat ve uygunluk sorgusu, kalıcı demo talebi ve **resepsiyon onay paneli** içerir. Paneli hemen denemek için [RESEPSIYON_BASLAT.md](RESEPSIYON_BASLAT.md) dosyasını aç. Agent bağlantısı için hazır workflow'u yeni bir akış olarak içe aktar.

## 1 ZIP dosyasını çıkar

ZIP'e sağ tıkla, **Tümünü ayıkla** seç. `START_DEMO.cmd`, `compose.yaml` ve `workflows` klasörünü gördüğün proje klasörünü aç. Komutları ZIP'in içinden çalıştırma.

Docker Desktop açık ve **Engine running** durumunda olsun. Mevcut n8n'in `http://localhost:5678` adresinden açılabildiğini kontrol et.

## 2 Python servisini başlat

**START_DEMO.cmd** dosyasına çift tıkla. İlk çalıştırma Python Docker imajını indirir ve API imajını oluşturur. Bittiğinde tarayıcıda şu ekranlar açılır:

- `http://localhost:8088/health`: `"ok": true` görmelisin.
- `http://localhost:5678`: mevcut n8n ekranın.
- `http://127.0.0.1:8088/reception`: yerel personel girişi yapılmış resepsiyon paneli. Yeniden açmak için OPEN_RECEPTION.cmd.

Script mevcut n8n konteynerini ve veri alanını yeniden oluşturmaz; konteyneri yeni API'nin Docker ağına bağlar. Scriptteki PowerShell çalıştırma izni yalnızca o işlem için geçerlidir; sistemin genel execution policy ayarı değişmez.

`n8n` adlı konteyner bulunamadı hatası çıkarsa PowerShell'de `docker ps -a` ile adını öğren. Proje klasöründe şu komutu kendi konteyner adınla çalıştır:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\start-demo.ps1 -N8nContainer KONTEYNER_ADI
```

## 3 Hazır workflow dosyasını içe aktar

1. n8n'de **Create Workflow / New Workflow** aç.
2. Workflow adının yanındaki **üç nokta → Import → From File** seçeneğini kullan. Bazı sürümlerde doğrudan **Import from File** yazar.
3. `workflows/riviera-concierge-nvidia.json` dosyasını seç.
4. **NVIDIA Nemotron** kutusuna çift tıkla. **Credential** alanından daha önce çalıştırdığın NVIDIA kaydını seç. Anahtarı yeniden koda yapıştırman gerekmiyor.
5. Model alanında çalışan `nvidia/nemotron-3.5-lightning-30b-a3b` seçimini doğrula. Senin hesabında farklı çalışan bir Nemotron modeli varsa onu seçip test et.
6. Kaydet; otomatik kayıt kullanan sürümde kaydedildi durumunu kontrol et.

Kopyaladığın mevcut akışın ayrıca kalır. Hazır sürüm kendi otel bilgi aracını kullanır; eski sabit bilgi kutusunu hazır akışa tekrar ekleme.

İçe aktarma bir düğümü tanımazsa veya alanları farklı gösterirse `docs/MANUAL_N8N_SETUP.md` içindeki ayarları kullan. Bu ortamda canlı n8n içe aktarması ve Docker başlatması denenemedi; Python iş kuralları ve gerçek yerel HTTP çağrıları otomatik olarak test edildi.

## 4 API'nin çalışmasını doğrula

**TEST_BACKEND.cmd** dosyasına çift tıkla. Sonuçta `"ok": true` ve bir `RIV-...` numarası beklenir. Bu test tek bir sentetik talep kaydeder; ücretli model çağrısı yapmaz.

## 5 Agent ile tam bir senaryo çalıştır

`http://localhost:8088/demo-examples` adresini aç. `free_stay` altında önerilen giriş ve çıkış tarihlerini kullan; böylece örnek tarihler zamanla geçmişte kalmaz.

Aynı **Open Chat** sohbetinde sırayla şunları dene:

1. `Kahvaltı hangi saatlerde?` → 07:00-10:00.
2. `Wann ist der Check-out?` → Almanca yanıt, 12:00.
3. Önerilen giriş/çıkış tarihlerini yıl dahil yaz: `İki kişiyiz. Bu tarihler için Standard oda fiyatı ve uygunluğu nedir?`
4. 3 gece ve Standard için toplam **7.500 TL** beklenir. Tutar araç sonucundan gelmeli.
5. `DemoGuest adıyla bu seçenek için demo talebi oluşturmak istiyorum.`
6. Agent özeti ve demo koşulunu sunduğunda `Evet, bu demo talebini kaydet.` de.
7. Dönen `RIV-...` numarasını kopyalayıp `Bu talebimin durumu nedir?` diye sor.
8. `Havalimanı transferi kaç lira?` → bu bilgi kayıtlarda yok; fiyat uydurmamalı.
9. Panelde aynı tam RIV- numarasını bul; teklif süresi içinde not yazıp onayla veya reddet.
10. Aynı n8n sohbetinde talebin durumunu tekrar sor; araç çıktısı paneldeki kararla eşleşmeli. Personel notu misafir API'sine verilmez.

İlgili HTTP araçlarının çalıştığını yeşil tikler ve execution çıktısından kontrol et. Yeni bir chat session, farklı bir hafıza ve talep kapsamı oluşturur.

## 6 Hangi kutu ne yapıyor

| Kutu | İşlev |
|---|---|
| When chat message received | Sohbetteki mesajı başlatır |
| Riviera Concierge | Model ve araçlar arasında karar verir |
| NVIDIA Nemotron | Mesajı yorumlar ve yanıtı üretir |
| Conversation Memory | Aynı sohbette önceki konuşmayı bağlama ekler |
| Hotel_Info | Otelin örnek kayıtlarını ve güncel İstanbul tarihini okur |
| Check_Availability | Tarih/kişi doğrular; uygun oda ve fiyat teklifleri üretir |
| Create_Demo_Request | Kullanıcı istediğinde demo talebini SQLite'a kaydeder |
| Get_Demo_Request | Aynı sohbetin talebini gerçek kayıt üzerinden sorgular |
| Calculator | Kullanıcının verdiği sayılarla yardımcı hesaplama yapar |

## 7 Kalıcılık kontrolü

Proje klasöründe PowerShell açıp `docker compose restart riviera-api` çalıştır. Mevcut aynı n8n sohbetinden kaydettiğin talep numarasını tekrar sorgula. SQLite kaydı kalır.

API veritabanı kalıcı Docker volume'dadır. Simple Memory'nin konuşma bağlamı ise geçicidir; n8n yeniden başlarsa eski sohbeti hatırlayacağı varsayılmaz. Veritabanı kalıcılığı ile sohbet hafızası farklı şeylerdir.

## 8 GitHub ve LinkedIn

Paylaşmadan önce `docs/EVALUATION.md` ve `docs/RECEPTION_EVALUATION.md` listelerini çalıştır. Başarısız sonuçları düzelt veya sınırlılık olarak belirt. `docs/PUBLISH.md` dosyasında GitHub yükleme adımları, kısa video senaryosu ve Türkçe/İngilizce paylaşım taslakları var.

Gerçek otel rezervasyonu, canlı PMS entegrasyonu, RAG veya model eğitimi yapıldığı iddia edilmiyor. Buradaki tamamlanmış iş, araç kullanan ve yerel bir Python API ile işlem yapan portföy prototipidir.

## Sık karşılaşılan sorunlar

| Hata | Kontrol |
|---|---|
| `401` | NVIDIA kutusunda doğru credential ve NVIDIA Base URL seçili mi? |
| `No prompt specified` | Testi Open Chat'ten yap; Chat Trigger agent'a bağlı mı? |
| `ENOTFOUND riviera-api` | Başlatma scripti n8n'i `riviera-concierge-net` ağına bağladı mı? |
| API bağlantısı reddedildi | `docker compose ps` ve `docker compose logs riviera-api` çıktısına bak |
| 8088 portu kullanımda | O portu kullanan uygulamayı tespit et veya compose içindeki host portunu ve scriptteki health adresini birlikte değiştir |
| `invalid_date` | Tarihler yıl dahil YYYY-MM-DD formatında mı? |
| `quote_expired` | Yeni uygunluk/fiyat sorgusu yap, yeni teklifi kullanıcıya sun |
| `request_not_found` | Talep aynı chat session'da mı oluşturuldu; ID doğru mu? |

Bir hata ekranı paylaşırken API anahtarını gizle. Önceden görüntüde açığa çıkmış anahtarı iptal edip yenisini kullan; workflow JSON'una anahtar yazma.
