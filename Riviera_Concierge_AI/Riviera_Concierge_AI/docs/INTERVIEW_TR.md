# Projeyi teknik görüşmede anlatmak

Bu rehberdeki uygulama açıklamaları hazırlanan proje paketine aittir. Kendi bilgisayarında çalıştırmadığın bir akışı başarıyla test ettiğini söyleme. [Geliştirme planı](GELISTIRME_PLANI_TR.md), mevcut özellikleri henüz uygulanmamış önerilerden ayırır.

## Yaklaşık bir dakikalık anlatım

> Bootcamp çalışmamı, farklı dillerde misafir sorularını yanıtlayan ve konaklama talebi hazırlayan bir otel asistanına dönüştürüyorum. n8n konuşmayı ve araç çağrılarını yönetiyor; dil modeli NVIDIA Nemotron. Fiyat, uygunluk ve kayıt kuralları Python API'de; talepler SQLite'ta saklanıyor. Agent talebi oluşturuyor; ayrı personel erişimi olan resepsiyon panelinde görevli onay veya ret veriyor. Karar, incelenen talebin sürümüyle birlikte kontrol ediliyor ve işlem geçmişine kaydediliyor. Aynı isteğin tekrarı ikinci kayıt üretmiyor. Misafir durum sorunca agent gerçek kayıtlı sonucu okuyor. Bu sentetik verili yerel bir prototip; gerçek rezervasyon yapmıyor. Sonraki adımım, backend testlerinden ayrı çok dilli konuşma değerlendirmesini tamamlayıp görev başarısını ve gecikmeyi ölçmek.

Metni kendi yerel kurulumunda uçtan uca akışı çalıştırdıktan sonra kullan. Ölçüm yapıldığında tam deneme sayısını ve gerçek sonuçları ekle. Personel paneli pakette var; RAG ve gerçek PMS yok. AI desteğini ve bizzat yaptığın işleri doğru ifade et.

## Sık sorulabilecek sorular

**Bunu normal bir chatbot'tan ayıran ne?**

Sadece metin yanıtlamakla kalmayan, uygunluk sorgulayıp geçerli teklif üzerinden kalıcı bir demo talebi oluşturabilen bir uygulama. Araç seçimini model yapıyor; işlemin geçerliliğini API denetliyor. Bu, bütün benzer projelerden benzersiz olduğu iddiası değil; tasarımın somut özelliği.

**Neden n8n kullandın?**

Konuşma, model, hafıza ve HTTP araçları arasındaki akışı hızlı kurup adım adım gözlemleyebilmek için. İş kurallarının Python'da kalması bunların LLM ve n8n dışında da test edilmesini sağlıyor. Görsel akışın kullanılması bu kuralları ortadan kaldırmıyor.

**Model yanlış aracı seçerse ne olur?**

API geçersiz alan, tarih ve teklifleri reddedebilir; ama modelin her niyet yorumunu denetlemez. Örneğin yalnızca fiyat soran bir kullanıcı için kayıt aracının çağrılması ayrıca agent değerlendirmesinde yakalanmalıdır. Backend doğrulaması tek başına doğru agent davranışını garanti etmez.

**Kullanıcı onayını nasıl kanıtlıyorsun?**

Misafirin kaydetme isteği için `confirmed` hâlâ model tarafından gönderiliyor; bu bağımsız insan onayı kanıtı değil. Personel kararı ise ayrı erişim anahtarı gerektiren API'den geliyor. Agent'ta bu anahtar ve karar aracı yok. Sunucu beklenen sürümü, teklif süresini ve uygunluğu kontrol edip durum ile geçmişi aynı transaction'a yazıyor. Anahtar ortak yerel resepsiyon rolünü temsil ediyor; bireysel çalışan hesabı değil.

**Model seçimini nasıl savunursun?**

Bu prototipte çalışan NVIDIA API bağlantısını ve araç kullanımını temel aldım. En iyi model olduğunu iddia etmiyorum. Sonraki seçimde aynı görevleri farklı adaylarda çalıştırıp görev başarısı, gecikme ve erişilebiliyorsa token/maliyet verilerini karşılaştırırım. Ölçmediğim üstünlüğü söylemem.

**Neden RAG veya çok sayıda agent eklemedin?**

Mevcut otel bilgisi küçük ve yapılandırılmış; HTTP aracıyla doğrudan almak yeterli. Uzun politika belgeleri eklendiğinde kaynak ve sürüm döndüren arama anlamlı olabilir. Yeni mimari parçaları açık bir ihtiyaç ve ölçülebilir fayda olduğunda eklerim.

**“Otomatik testler geçti” agent doğruluğunu mu gösteriyor?**

Hayır. `VALIDATION.md` içindeki sayı Python kuralları, gerçek yerel HTTP, personel yetkisi, migration, eşzamanlı kararlar ve workflow kontrolleri içindir. Tarayıcı kontrolünün kaydı da ayrıdır. Canlı n8n/NVIDIA konuşma değerlendirmesi ayrıca yapılmalıdır; backend test sayısını agent başarı oranı olarak sunmam.

**Yapay zekâ desteği aldın mı, senin katkın neydi?**

AI desteğini açıkla ve yalnızca gerçekten yaptığın işleri söyle. Örnek ifade: “Bu projeyi geliştirirken yapay zekâdan destek aldım. Benim bizzat yaptığım kurulum, hata giderme, değişiklik ve test adımlarını gösterebilirim.” Ardından gerçekten uyguladığın somut bir örneği anlat. Yazmadığın kodu baştan sona tek başına yazmış gibi sunma; anlamadığın bölümü çalışıp kendi değişikliğini ve doğrulamasını yap.

## Görüşme öncesi yapabildiğini kontrol et

- Mesajdan API isteğine ve SQLite kaydına kadar bir akışı göstermek.
- `chatInput` ile `sessionId` alanlarının neden gerekli olduğunu açıklamak.
- Bir testin hangi hatayı engellediğini göstermek; yalnızca test sayısını söylememek.
- Bir örnek fiyat veya doğrulama kuralını değiştirip ilgili kontrolü çalıştırmak.
- Gerçekten karşılaştığın bir hatayı, teşhisini ve çözümünü anlatmak.

## Projenin problemi

Antalya'daki bir otelde misafirler farklı dillerde saat, hizmet, fiyat ve uygunluk soruları sorabilir. Bu prototipte model misafirin mesajını yorumluyor; doğrulanabilir otel verileri ve işlem sonuçları Python API'den geliyor.

## Bir örnekle uçtan uca akış

Misafir iki kişi için üç gecelik konaklama soruyor. Agent tarih ve yıl eksikse bunları soruyor, ardından HTTP aracıyla API'ye istek gönderiyor. API tarihleri, kişi sayısını ve her gecenin doluluğunu kontrol ediyor; fiyatı kuruş cinsinden hesaplayıp süreli teklif numarası döndürüyor. Agent seçenekleri misafirin dilinde açıklıyor.

Misafir demo talebi kaydetmek istediğinde agent özeti sunup onay istiyor. API geçerli teklif üzerinden kaydı SQLite'a yazıp gerçek bir kayıt numarası döndürüyor. Bu kayıt bağlayıcı otel rezervasyonu değil; yerel demo talebidir.

## Modelin ve yazılımın sorumlulukları

| Bileşen | Sorumluluk |
|---|---|
| NVIDIA Nemotron | Dil anlama, eksik bilgi için soru sorma, araç seçme ve açıklama üretme |
| n8n | Mesaj, hafıza, model ve araç bağlantılarını yönetme |
| Python | Girdi doğrulama, doluluk ve fiyat hesabı, teklif süresi ve kayıt kuralları |
| SQLite | Teklif ve talep kayıtlarını kalıcı saklama |

## Neden Python standard library

Bu sürümde ek pip bağımlılığı olmadan çalışabilen küçük, incelenebilir bir REST API seçildi. Kod `http.server` ve `sqlite3` kullanır. Bu seçim yerel portföy demosunun kurulumunu basitleştirir. Üretime geçişte bir uygulama sunucusu, kimlik doğrulama ve yük gereksinimleri ayrıca ele alınmalıdır.

## Neden fiyatı model hesaplamıyor

Bir işlem sonucunun kaynağı belirsiz olmamalı. Oda fiyatı örnek veri dosyasında tanımlı; API gece sayısıyla çarpıyor. Agent oluşturma isteğine başka bir fiyat eklemeye çalışırsa API beklenmeyen alanı reddediyor.

## Tekrarlanan istek nasıl ele alınıyor

Aynı sohbet ve teklif numarası için tekrar gelen kayıt çağrıları aynı kayıt numarasını döndürüyor. Bu davranış yalnızca prompt'a bırakılmadı: SQLite transaction ve unique constraint ile uygulanıyor. Farklı tekliflerle oluşturulan benzer talepler global olarak tekilleştirilmiyor.

## Testler neyi kanıtlıyor

Backend testleri tarih, fiyat, stok, süre sonu, kalıcılık ve eşzamanlı tekrarlar gibi kuralları kontrol ediyor. Gerçek yerel HTTP testleri de var. Bunlar LLM'nin her durumda doğru aracı seçeceğini kanıtlamaz. Bunun için n8n üzerinde çok dilli ve hata senaryolu kabul testleri ayrıca yürütülür.

## Henüz yapılmayanlar

Bu projede modeli ben eğitmedim; hazır NVIDIA modelini araçlarla birleştiren uygulamayı geliştirdim. Bu sürümde vektör veritabanı veya RAG yok. API bulut yapılandırmasında NVIDIA'ya gider; DGX Spark üzerinde çalıştırıldığı iddia edilmez. Gerçek otel sistemine entegrasyon ve bağlayıcı rezervasyon da bu demo kapsamında değildir.

## Sonraki geliştirme seçenekleri

Gerçek projeye geçerken öncelik bireysel kullanıcı/personel kimliği, kalıcı konuşma deposu, üretim sunucusu ve gerçek PMS erişimidir. Yerel personel onayı eklendi; gerçek rezervasyonda kullanıcı kimliği, stok ayırma ve işlem yetkisi ayrıca tasarlanmalıdır. Gerçek veriyle performans ölçümü ve gerekiyorsa belge tabanlı RAG daha sonra eklenebilir.
