# Senaryo AQI'si — önerilen hesaplama yöntemi (backend ekibi için)

Durum: **backend'de yok.** Frontend yalnızca `scenarioEaqi` / `scenarioEaqiCategoryId` alanlarını bekler ve bunlar gelince ilçeyi yeniden renklendirir.
**Hiçbir AQI değeri frontend'de veya GPT'de hesaplanmaz.** Alan yoksa/null ise harita "Senaryo AQI'si bekleniyor" der; canlı AQI senaryo sonucu gibi gösterilmez.

## İstek (`POST /api/simulation`, mevcut uca isteğe bağlı alanlar)
Mevcut alanlar değişmez (`temperature`, `windSpeed`, `precipitation`, `trafficFactor`, `industryFactor`).
Eklenmesi önerilen, hepsi isteğe bağlı, **µg/m³**: `pm2_5` (0–1000), `pm10` (0–2000), `no2` (0–2000), `so2` (0–2000), `co` (0–50000), `o3` (0–1000).
Bugünkü şema `extra="forbid"` → bu alanlar 422 alır. Frontend bunları **yalnızca kullanıcı bir kirleticiyi değiştirdiyse** gönderir ve 422'de bunlarsız yeniden dener (eski davranış bozulmaz). Frontend, değiştirmediği kirleticiler için ilçenin canlı model değerini açıkça gönderir.
(İlçe bazlı hesap için `districtId` eklenmesi de önerilir; bkz. simulation-analyze-contract.md.)

## Yanıt (`SimulationResult` içine isteğe bağlı eklemeler)
```json
{ "scenarioEaqi": 72.4, "scenarioEaqiCategoryId": "poor",
  "scenarioEaqiMethodTr": "EEA Avrupa Hava Kalitesi İndeksi; …",
  "scenarioEaqiNotesTr": ["CO indekse dahil değildir.", "…"] }
```
`scenarioEaqiCategoryId`, `scenarioEaqi` değerinin mevcut kategori tablosundaki (0–20 iyi, 20–40 makul, 40–60 orta, 60–80 kötü, 80–100 çok kötü, ≥100 aşırı kötü) karşılığı olmalıdır; **tutarsızsa frontend sonucu "geçersiz" sayar ve boyamaz.**

## Önerilen yöntem (backend'in netleştirip belgelemesi gerekenler)
1. **İndeks:** EEA European Air Quality Index. Kirleticiler: **PM2.5, PM10, NO₂, O₃, SO₂**. **CO, EAQI'ya dahil değildir**; CO değişse de indeks etkilenmez (not olarak dönülmeli).
2. **Alt indeks ve toplam:** her kirletici için konsantrasyon, EEA'nın yayımlanmış sınıf eşiklerine göre alt indekse çevrilir; toplam indeks, **en kötü (en yüksek) alt indekstir**. Mevcut canlı `eaqi` değeri (Open-Meteo `european_aqi`) ile **aynı yöntem ve aynı eşik tablosu sürümü** kullanılmalı; sürüm (EEA eşik tablosunun yılı) `scenarioEaqiMethodTr` içinde belirtilmelidir. Eşik sayıları bu belgede **yazılı değildir**: backend, EEA'nın güncel yayımını kaynak alıp doğrulamalıdır.
3. **Ortalama süreleri:** EAQI'da PM2.5 ve PM10 için **24 saatlik** ortalama, NO₂, O₃ ve SO₂ için **saatlik** değer kullanılır. Manuel girilen tek bir sayı, ilgili kirleticinin bu ortalama süresindeki konsantrasyonu olarak yorumlanmalıdır (PM için "24 saatlik ortalama", gazlar için "saatlik"). Frontend bunu kullanıcıya açıkça yazar.
4. **Standart koşullar:** µg/m³ değerleri AB hava kalitesi yönergesinin (2008/50/EC) referans koşullarına (293 K, 101,3 kPa; gazlar için) göre yorumlanmalı; backend bunu doğrulayıp belgelemelidir.
5. **Eksik veri:** değiştirilmeyen kirleticiler ilçenin canlı model değerinden alınır. Beş EAQI kirleticisinin hiçbiri yoksa `scenarioEaqi = null` ve gerekçe `scenarioEaqiNotesTr`'de. Hesaba giren kirleticiler `notes`'ta listelenmeli.
6. **Etiketleme:** `provenance.origin = "simulation"`; sonuç ölçüm/tahmin değildir. Aynı model hücresindeki ilçeler aynı girdiyle aynı sonucu verir.
7. GPT bu hesapta yer almaz; yalnızca sonucu yorumlar (`/api/simulation/analyze`).

## Frontend davranışı
- Senaryo AQI'si geçerliyse: ilçenin dolgu rengi kategori rengine döner, harita metni "Senaryo AQI N" olur; diğer ilçeler canlı kalır.
- Kirletici değiştirilmiş (veya hazır senaryo seçilmiş) ama sonuç yok/geçersiz: ilçe nötr tonla boyanır, metin "Senaryo AQI'si bekleniyor"; canlı AQI senaryo gibi gösterilmez.
- Yalnızca hava durumu değiştirildiyse AQI bekleyen bir durum yoktur (canlı değer, canlı olarak kalır).
- Sıfırla → ilçe canlı model değerine ve rengine döner.
