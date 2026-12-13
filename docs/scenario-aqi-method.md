# Senaryo değerlendirmesi (backend f5f1386 ile uyumlu)

Bu belge önceki "önerilen" tasarımın yerini alır. Gerçek sözleşme:

- `POST /api/simulation/scenario` — gövde: `{contractVersion, language:"tr", input (14 anahtar), baseline}`.
  `district` ve `localResult` gönderilmez (`extra="forbid"`).
- Yanıt: `scenarioEaqi`, `scenarioEaqiCategoryId`, `scenarioEaqiMethodTr`, `scenarioIndicator`, `provenance`, `inputEcho`.
- Kullanıcı hiçbir kirletici değiştirmediyse `scenarioEaqi` = canlı baseline EAQI'dir. Frontend bu durumda istek atmaz; canlı değer gösterilir.
- Manuel kirletici değeri varsa `scenarioEaqi = null` (tek saatlik değer standart ortalama sürelerinin yerine geçemez).
  Bu durumda `scenarioIndicator` (**deneysel**, `isEaqi:false`) döner: `available`, `level` 0–5, `levelTr`, `value` (0/20/40/60/80/100), `worstPollutant`, `pollutantLevels`.

## Frontend davranışı
- Kirletici alanı veya hazır senaryo değişince ~300 ms debounce ile otomatik istek atılır (GPT'den bağımsız).
  Yalnızca hava durumu değişirse istek atılmaz.
- Geçerli `scenarioEaqi` varsa mevcut AB AQI renkleri ve "Senaryo AQI N" etiketi kullanılır.
- `scenarioEaqi == null` ve `scenarioIndicator.available` ise **ayrı indigo deneysel skala** ve "Senaryo: N/100 (deneysel, AQI değil)" etiketi kullanılır. AQI olarak etiketlenmez.
- Hata/422: "Senaryo alınamadı" + yeniden dene; sahte sonuç ve canlı AQI'ye geri dönüş yoktur.
- Her ilçenin durumu ayrıdır; eski yanıtlar sürüm koruması ile atılır; Sıfırla yalnızca seçili ilçeyi etkiler.
- GPT hiçbir AQI/sayı hesaplamaz; yalnızca düğmeye basılınca `/api/simulation/analyze` çağrılır.
