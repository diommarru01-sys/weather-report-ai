# POST /api/simulation/analyze — önerilen sözleşme (taslak)

Durum: **backend'de yok**; frontend hazır. Tipler: `src/lib/contracts.ts` (`SimulationAnalysisRequest`, `SimulationAnalysisResponse`).
Zarf: diğer uçlarla aynı `ApiResponse { ok, data, error, usedFallback }`.

## İstek
```json
{
  "contractVersion": "0.1.0",
  "language": "tr",
  "input": { "temperature": -5, "windSpeed": null, "precipitation": 3, "activity": "walking", "trafficFactor": null, "industryFactor": null },
  "baseline": { "dataTime": "2026-12-13T09:00+03:00", "weather": { "temperature": 6.4, "apparentTemperature": 4.1, "windSpeed": 9, "windDirection": 255, "precipitation": 0 }, "eaqi": 42, "eaqiCategoryId": "moderate" },
  "localResult": { "...": "POST /api/simulation yanıtı veya null" }
}
```
`null` alan = kullanıcı değiştirmedi. Sınırlar `/api/simulation` ile aynı (sıcaklık −60..60, rüzgâr 0..200, yağış 0..500, katsayılar 0..10).

## Yanıt (`data`)
`contractVersion, generatedAt, inputEcho, generator{provider:"openai",model}, summaryTr, impacts[{topic,textTr,confidence}], assumptionsTr[], uncertaintiesTr[], recommendationsTr[], numbersVerified, disclaimerTr, provenance[]` (provenance.origin = `"simulation"`).

## Kurallar (backend ekibi için)
1. OpenAI anahtarı yalnızca sunucuda; istemciye asla gönderilmez.
2. GPT sayısal değer üretmez/değiştirmez; sayılar `baseline`/`localResult`'tan gelir, `numbersVerified` kontrolü yapılır.
3. Kirlilik (trafik/sanayi) projeksiyonu, analiz motoru desteklemedikçe üretilmez; `trafficFactor`/`industryFactor` yalnızca kullanıcı varsayımıdır.
4. Sağlık metinleri EEA mesajlarıyla çelişmemeli; kişisel tıbbi tavsiye yok; "güvenlik garantisi" verilmez.
5. Hatalar: 422 geçersiz girdi, 502 `UPSTREAM_UNAVAILABLE` (OpenAI erişilemez), 503 anahtar tanımsız. Sonuç gerçek ölçüm/tahmin olarak etiketlenmez.
