# GitHub ve LinkedIn paylaşım rehberi

## Önce yerel kabul testlerini bitir

`BASLA_BURADAN.md` rehberindeki kurulum, tam talep senaryosu ve yeniden başlatma kontrolünü tamamla. `EVALUATION.md` listesinin gerçek sonuçlarını kaydet. Otomatik API testleri ile manuel model değerlendirmesini ayrı raporla.

## GitHub repository oluştur

1. GitHub'da sağ üstteki **+ → New repository** seç.
2. Ad: `riviera-concierge-ai`.
3. Açıklama: `Multilingual hotel agent prototype with NVIDIA Nemotron, n8n, Python tools and SQLite.`
4. Portföy için **Public** seçebilirsin. ZIP'te README ve lisans bulunduğu için yeni repo oluştururken bunları ayrıca üretme.
5. Repo oluşturulunca **uploading an existing file** veya **Add file → Upload files** seç.
6. Proje klasörünün içindeki kaynak dosyaları ve alt klasörleri birlikte yükle. ZIP'in kendisini repo kaynağı olarak yüklemek yerine içindeki proje dosyalarını kullan. `.github` test workflow'u da dahil olsun.
7. Commit mesajı: `Add Riviera Concierge agent prototype`.
8. About → Topics: `ai-agent`, `n8n`, `nvidia`, `nemotron`, `python`, `sqlite`, `tool-calling`, `hospitality`.

Veritabanını, gerçek çalışma kayıtlarını, hesabındaki anahtarları veya kimlik bilgisi içeren ekran görüntülerini yükleme. Pakette API anahtarı bulunmaz; n8n'e credential seçimini yerelde yaparsın. Daha önce paylaşılan bir anahtarı iptal etmeden kullanmaya devam etme.

Kendi workflow'unu sonradan dışa aktarırsan, önce yerelde incele. Referansları ve pinned veriyi kaldırmak için yardımcı script kullanılabilir:

```bash
python scripts/sanitize_workflow.py private-export.json public-workflow.json
```

Script tüm olası gizli bilgileri bulmayı garanti etmez; yaygın anahtar biçimlerini yakalarsa çıktı üretmez. Son dosyayı yine incele. Kimlik bilgisi içeren orijinal export'u repo içine koyma.

## 90-120 saniyelik demo kaydı

| Süre | Gösterilecek içerik |
|---|---|
| 0-10 sn | n8n akışı ve kısa proje amacı |
| 10-25 sn | Türkçe kahvaltı sorusu, Hotel_Info aracının çalışması |
| 25-40 sn | Almanca checkout sorusu |
| 40-60 sn | Tam tarihler ve iki kişi için server fiyatı; Check_Availability çıktısı |
| 60-75 sn | Kullanıcı onayıyla demo talep numarası; panelde aynı tam numarayı bulma |
| 75-100 sn | Resepsiyon panelinde not, karar özeti, onay ve işlem geçmişi |
| 100-115 sn | Aynı n8n sohbetinde güncel durum; Get_Demo_Request çıktısı |
| 115-120 sn | Yerel demo kapsamı ve repo bağlantısı |

Ekran kaydında credential penceresini açma. Bilinmeyen fiyat sorusunu önceden araç veri kaydıyla karşılaştır. Sonucu kayıt almadan önce doğrula.

## Paylaşım metinleri

İngilizce taslak: `LINKEDIN_EN.md`. Türkçe taslak: `LINKEDIN_TR.md`. Bunları yerel uçtan uca senaryoyu tamamladıktan sonra kullan ve repo bağlantısını kendi adresinle değiştir. Ölçmediğin hız, doğruluk veya maliyet sayılarını ekleme.

## Projeyi doğru konumlandır

[Farklılaşma planı](GELISTIRME_PLANI_TR.md) ve [mülakat anlatımı](INTERVIEW_TR.md), mevcut personel panelini henüz eklenmemiş belge araması ve PMS bağlantısından ayırır. [Panel-agent kabul listesi](RECEPTION_EVALUATION.md) ile kendi n8n/NVIDIA bağlantını doğrula. Personel anahtarı n8n'e verilmez; panelde giriş yaptıktan sonra adres çubuğunda anahtar kalmadığını kontrol ederek kayıt al.

Bu çalışma hazır bir LLM'nin araçlarla iş yapmasını sağlayan agent uygulamasıdır. Python API iş kurallarını uygular; SQLite yerel kayıt tutar. Modelin sıfırdan eğitildiği, gerçek bir otelde canlı kullanıldığı, DGX Spark'a deploy edildiği veya RAG içerdiği söylenmez. Bunlar ancak gerçekten eklendiğinde ve test edildiğinde paylaşılır.
