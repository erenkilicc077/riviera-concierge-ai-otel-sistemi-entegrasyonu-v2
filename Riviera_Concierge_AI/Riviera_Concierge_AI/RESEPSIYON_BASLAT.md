# Yeni resepsiyon panelini çalıştır

Bu sürüm paneli, personel onay/ret API'sini ve işlem geçmişini içerir. Kaynak kod hazırdır; kendi Windows/Docker/n8n ortamında aşağıdaki adımları uygula. Testlerin gerçekten çalıştırıldığı kapsam `docs/VALIDATION.md` dosyasında belirtilir.

## 1 Paketi çıkar ve servisi güncelle

ZIP dosyasına sağ tıkla → **Tümünü ayıkla**. İçindeki `Riviera_Concierge_AI` klasörünü aç. Docker Desktop açık olsun. **START_DEMO.cmd** dosyasına çift tıkla.

Bu işlem güncel Python servisini oluşturur ve mevcut n8n konteynerini ortak ağa bağlar. Aynı Compose proje adı ve veri alanı kullanılır; v1 veritabanına gerekli alanlar eklenir, eski talepler korunur.

`http://localhost:8088/health` çıktısında `"version": "2.0.0"` ve `"ok": true` görmelisin.

## 2 Paneli aç ve tek başına dene

Başlatma dosyası paneli otomatik açar. Yeniden açmak için **OPEN_RECEPTION.cmd** dosyasına çift tıkla.

1. Panelde **Örnek talep ekle** düğmesine bas.
2. Sağda `PanelDemo` takma adlı talep görünür.
3. Tarihleri, kişi sayısını ve toplam fiyatı incele.
4. Not alanına `Demo teklif ve tarihler kontrol edildi.` yaz.
5. **Demo talebini onayla** → açılan özeti incele → **Kararı kaydet**.
6. Sağda **Onaylandı** ve işlem geçmişinde iki olay görmelisin: oluşturma ve onay.
7. İkinci bir örnek talep ekle; bu kez not yazarak **Reddet** seçeneğini dene.
8. Üstteki sayaçlar ve durum filtreleriyle kayıtları kontrol et.

Bu deneme NVIDIA çağrısı yapmaz. Onaylanan demo talebi gerçek rezervasyon değildir.

Sayfa yenilendiğinde personel anahtarı tarayıcı belleğinden silinir. **OPEN_RECEPTION.cmd** ile tekrar giriş yap. Anahtar n8n'e veya NVIDIA'ya eklenmez.

## 3 Agent ile bağla

n8n'de **yeni workflow** aç → workflow adının yanındaki **üç nokta → Import → From File** → `workflows/riviera-concierge-nvidia.json`.

**NVIDIA Nemotron** kutusunda mevcut çalışan credential'ını seç ve kaydet. Başka bir anahtar üretmen gerekmiyor. Tam ilk kurulum için `BASLA_BURADAN.md` dosyasını kullan.

1. `http://localhost:8088/demo-examples` içindeki `free_stay` tarihlerini al.
2. n8n **Open Chat** içinde yıl dahil bu tarihler ve iki kişi için Standard teklif iste.
3. `DemoGuest` adıyla demo talebi oluşturmak istediğini belirt.
4. Agent'ın özetini onayla; dönen tam `RIV-...` numarasını sakla.
5. Panelde **Yenile** seç; numarası aynı olan talebi incele.
6. Teklifin 20 dakikalık süresi içinde bir karar ver.
7. **Aynı n8n sohbetinde** `Bu talebimin güncel durumu nedir?` diye sor.
8. `Get_Demo_Request` çıktısının paneldeki kararla eşleştiğini kontrol et.

Panelde eklenen `PanelDemo`, başka bir sohbet oturumuna aittir. Bu kaydı kendi n8n sohbetinden sorgulayamaman beklenen davranıştır. Agent bağlantısını doğrulamak için talebi önce kendi sohbetinde oluştur.

## 4 Kalıcılığı dene

Proje klasöründe PowerShell aç ve çalıştır:

```powershell
docker compose restart riviera-api
```

**OPEN_RECEPTION.cmd** ile tekrar giriş yap. Karar ve geçmiş korunur. Eski kayıtların oluşturma olayları `Önceki sürümden aktarıldı` olarak görünür; eski sistemde kaydedilmeyen bir personel olayı uydurulmaz.

## Sık takılınan yerler

| Durum | Yapılacak işlem |
|---|---|
| Panel boş | Örnek talep ekle veya agent üzerinden bir talep oluştur; doğru filtreyi seç |
| Onay düğmesi pasif | Önce karar notu yaz; teklif süresi dolduysa misafirden yeni teklif ve talep al |
| `quote_expired` | Eski talebi yeni fiyatla sessizce değiştirme; misafire yeni teklifi onaylat |
| `decision_conflict` | Başka karar zaten kaydedilmiştir; ayrıntıları yenile |
| Sayfa yenileyince giriş istiyor | OPEN_RECEPTION.cmd dosyasını tekrar aç |
| Health sürümü 1.x | Güncel klasörden START_DEMO.cmd çalıştır; servisin yeniden oluşturulduğunu kontrol et |
| n8n konteyneri bulunamıyor | BASLA_BURADAN.md içindeki farklı konteyner adı komutunu kullan |

`docs/RECEPTION_EVALUATION.md` dosyası panel-agent kabul senaryolarını içerir. Teknik tasarım ve API sözleşmesi `docs/RECEPTION.md` dosyasındadır.
