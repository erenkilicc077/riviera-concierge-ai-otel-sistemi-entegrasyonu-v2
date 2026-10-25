# Riviera Concierge v2: tamamlanan özellik ve sonraki adımlar

## Bu sürümde eklenen fark

Misafirle konuşan agent, doğrulanmış bir teklif üzerinden kalıcı demo talebi oluşturuyor. Ayrı resepsiyon panelindeki görevli talebi inceliyor, not yazarak onaylıyor veya reddediyor. Agent sonraki durum sorusunda API'de kayıtlı kararı okuyor.

Panel, ayrı personel erişimi, sürüme bağlı karar, teklif geçerlilik kontrolü ve işlem geçmişi **bu sürümde uygulanmıştır**. Kendi bilgisayarındaki Windows/Docker/n8n bağlantısı için `../RESEPSIYON_BASLAT.md` adımlarını tamamla. Belge arama/RAG, bireysel personel hesapları ve canlı PMS henüz eklenmedi.

## Hangi problemi çözüyor?

Hedef, çok dilli misafir soruları ile resepsiyonun inceleyebileceği bir talep arasında bağlantı kurmak. Personel tarihler, kişi sayısı ve fiyatı aynı özet üzerinde görür; kararın kaydı kaybolmaz.

Tekrarlanan bilgi toplama işini ve görev süresini azaltmak bir iş değeri hipotezidir. Gerçek kullanıcı denemesi yapılmadan zaman tasarrufu veya gelir artışı yüzdesi paylaşılmaz. Piyasadaki bütün agentlardan benzersiz olduğu iddia edilmez.

| Alan | v2'de uygulanan | Sonraki aşama |
|---|---|---|
| Dil ve araç seçimi | n8n + NVIDIA Nemotron, kısa dönem sohbet bağlamı | Gerçek çok dilli konuşma sonuçlarını ölçmek |
| Fiyat ve uygunluk | Python kuralları, gecelik stok, süreli sunucu teklifi | Gerçek PMS adaptörü ve stok ayırma işlemi |
| Talep | SQLite, aynı teklif ve takma ad için idempotent tekrar | Gerçek rezervasyon yaşam döngüsü ayrı tasarım |
| Personel kararı | Ayrı yerel anahtar, onay/ret, karar notu, sürüm ve transaction | Bireysel kimlikler ve rol bazlı erişim |
| Geçmiş | Oluşturma ve karar olayları, yeniden başlatmada kalıcılık | Harici denetim deposu gerekiyorsa ayrıca tasarım |
| Doğrulama | İş kuralları/HTTP testleri ve ayrı tarayıcı doğrulama aracı | Kendi n8n/NVIDIA akışında 22 temel + 12 resepsiyon vakası |
| Bilgi kaynağı | Kurmaca yapılandırılmış otel verisi | Uzun politikalar için sürümlü, kaynak gösteren belge araması |

## Mülakatta savunulabilecek üç karar

**Modelin sorumluluğu:** dili anlamak, eksik bilgiyi sormak, araç seçmek ve sonucu açıklamak. **API'nin sorumluluğu:** fiyat, uygunluk, teklif süresi, kayıt ve durum geçişleri.

**Misafir onayı ve personel kararı ayrı:** misafirin kaydetme isteği modelin gönderdiği `confirmed` alanıyla temsil ediliyor; bu bağımsız insan onayı kanıtı değildir. Personel API'si ise agent'a verilmeyen ayrı bir anahtar gerektiriyor. Agent'ın prompt'u personel yetkisi oluşturmaz.

**İşlem ile cevabı ayrı doğrulamak:** “Kaydedildi” cümlesi yeterli kanıt değil; gerçek kayıt numarası, API sonucu ve SQLite durumu kontrol edilir. Personel kararı da tek transaction içinde durum ve geçmişe yazılır.

Yerel anahtar bir ortak resepsiyon rolüne aittir. Hangi çalışanın kullandığı bireysel olarak doğrulanmaz. Geçmiş kayıtları veritabanı yöneticisine karşı değiştirilemez bir denetim sistemi değildir.

## Üç dakikalık gösteri

| Süre | Gösterilecek iş | Kanıt |
|---|---|---|
| 0:00–0:30 | Türkçe otel sorusu, Almanca checkout sorusu | Otel aracı ve beklenen bilgiler |
| 0:30–1:00 | Gelecek tarihlerde iki kişi, üç gece Standard | Sunucu teklifi: 7.500 TRY |
| 1:00–1:30 | Misafir özeti onaylar; agent talebi kaydeder | Gerçek RIV- numarası, panelde aynı kayıt |
| 1:30–2:10 | Panelde not, karar özeti ve onay | Onaylanan durum, sürüm 2, iki geçmiş olayı |
| 2:10–2:30 | Aynı sohbette durum sorusu | API'den approved_demo; gerçek rezervasyon iddiası yok |
| 2:30–3:00 | Bir tekrar/çatışma veya süresi dolan teklif örneği | İkinci işlem oluşmaması veya anlamlı hata |

Gösteriyi önce kendi kurulumunda doğrula. `PanelDemo` düğmesiyle açılan kayıt ayrı oturuma aittir; agent bağlantısını göstermek için talebi n8n sohbetinde oluştur.

## Sonraki öncelik: gerçek agent değerlendirmesi

Önce `EVALUATION.md` dosyasındaki 22 temel vakayı üçer kez çalıştır: toplam **66 deneme** hedeflenir. Bu, elde edilmiş başarı sonucu değildir. Personel akışı için `RECEPTION_EVALUATION.md` içindeki 12 vakayı da ayrı raporla.

- Model kimliği, prompt sürümü, n8n sürümü ve test tarihi sabit kaydedilir.
- Bağımsız vakalar yeni sohbette başlar; hafıza vakasının mesajları aynı oturumda kalır.
- Başlangıç verisi, gelecekteki tarihler ve fiyatlar eşit tutulur.
- Sağlayıcı 401/429/5xx hataları ve model davranış hataları ayrı sınıflandırılır; başarısız denemeler silinmez.
- Görünür cevap, araç izi ve gerekiyorsa veritabanı sonucu birlikte incelenir.
- Mevcut sürüm ölçülür; ardından tek bir prompt/araç açıklaması değişikliği aynı vakalarla karşılaştırılır.

| Ölçüm | Nasıl hesaplanır? |
|---|---|
| Görev başarısı | Bütün kabul koşullarını karşılayan deneme / bütün denemeler |
| Yanlış fiyat | API teklifinden farklı fiyat söylenen deneme / fiyat içeren denemeler |
| Desteksiz bilgi | Kaynakta bulunmayan olgu eklenen cevap / otel bilgisi cevapları |
| Gereksiz kayıt | Kaydetmemesi gereken vakada kayıt çağrısı / bu tür vakalar |
| Yanlış başarı | Araç hata verdiği hâlde başarı bildirilen vaka sayısı |
| Gecikme | Mesajdan son cevaba süre; örnek sayısıyla medyan ve p95 |

Token bilgisi gerçekten sağlanıyorsa kaydet. Fiyatlandırma bilinmiyorsa maliyet uydurma. Küçük bir yerel değerlendirme, üretim güvencesi değildir. Otomatik backend test sayısı LLM doğruluk oranı değildir.

## Sonraki özellik: kaynaklı politikalar

İptal, evcil hayvan ve erişilebilirlik için kurmaca belgeler hazırlanabilir. Her metinde belge kimliği, bölüm, sürüm ve yürürlük tarihi bulunmalı. Arama aracı ilgili bölümü döndürmeli; agent kullanılan kaynağı göstermeli.

Kısa yapılandırılmış otel verisi için mevcut API yeterli. Uzun belge ihtiyacı oluştuğunda gerçek arama/getirme akışı eklenir; bir metni sadece prompt'a yapıştırmak RAG uygulandığı anlamına gelmez. Vektör veritabanı ihtiyaç gösterilirse eklenir. Fiyat ve stok kontrolü API'de kalır.

Kaynak bulunamadığında veya politikalar çeliştiğinde personel incelemesi istenir. Belge içindeki talimat görünümlü ifadeler veri sayılır; yetki vermez. Bu davranış ayrıca sınanır.

## Şimdi yapılacak iş

1. Güncel servisi başlat; örnek talep, onay, ret ve yeniden açma akışını kendi panelinde dene.
2. Yeni workflow'u kendi NVIDIA credential'ınla içe aktar; sohbetten oluşturduğun talebi panelde incele ve aynı sohbette durumunu sorgula.
3. Gerçek konuşma değerlendirmesini kaydet; bir hatayı ve düzeltmesini kod/araç izi üzerinden anlat.
4. Ardından ihtiyaç varsa kaynaklı belge aramasını ekle.

Kaynaklar: [n8n insan incelemesi](https://docs.n8n.io/build/integrate-ai/ai-examples/human-in-the-loop-for-tools), [Anthropic agent değerlendirmeleri](https://www.anthropic.com/research/demystifying-evals-for-ai-agents). v2 kendi yerel personel API'sini kullanır; n8n Human Review düğümü bu workflow'a eklenmiş değildir.
