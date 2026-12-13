# POST /api/simulation/analyze — sözleşme (frontend v2: 13 değişken + hedef ilçe)

Tipler: `src/lib/contracts.ts` → `SimulationInput`, `SimulationAnalysisRequest`, `SimulationAnalysisResponse`.
Zarf: diğer uçlarla aynı `ApiResponse { ok, data, error, usedFallback }`. JSON anahtarları **camelCase**, kirleticiler mevcut `AirPoint` adlarıyla (`pm2_5`, `pm10`, `no2`, `so2`, `co`, `o3`).

> `POST /api/simulation` (meteorolojik, mevcut) ayrı bir sözleşmedir: `SimulationRequest` yalnızca
> `temperature`, `windSpeed`, `precipitation` (+ kaydedilen `trafficFactor`/`industryFactor`) kabul eder ve `extra="forbid"` ile
> diğer alanları reddeder. Frontend bu uca **yalnızca değiştirilen 3 hava alanını** gönderir.

## JSON istek örneği
```json
{
  "contractVersion": "0.1.0",
  "language": "tr",
  "district": { "id": "safranbolu", "nameTr": "Safranbolu", "coordinates": { "lat": 41.25083, "lon": 32.69417 }, "sameGridWith": ["Karabük Merkez", "Yenice", "Eskipazar", "Eflani", "Ovacık"] },
  "input": {
    "temperature": -4, "humidity": 85, "windSpeed": 1.5, "windDirection": 180, "precipitation": 0,
    "pm2_5": 65, "pm10": 90, "no2": 55, "so2": 30, "co": 900, "o3": 10,
    "trafficFactor": 3, "industryFactor": null,
    "activity": "walking"
  },
  "baseline": {
    "dataTime": "2026-12-13T09:00+03:00",
    "weather": { "temperature": 6.4, "apparentTemperature": 4.1, "windSpeed": 9, "windDirection": 255, "precipitation": 0 },
    "humidity": 78,
    "pollutants": { "pm2_5": 21.3, "pm10": 34.2, "no2": 29.1, "so2": null, "co": 305, "o3": null },
    "eaqi": 42,
    "eaqiCategoryId": "moderate"
  },
  "localResult": null
}
```

## `input` alanları (13 sayısal + etkinlik)
| Alan | Tip | Birim | Kabul aralığı | Not |
|---|---|---|---|---|
| `temperature` | number \| null | °C | −60 … 60 | /api/simulation'da da var |
| `humidity` | number \| null | % | 0 … 100 | **yeni** (WeatherPoint.humidity adı) |
| `windSpeed` | number \| null | km/sa | 0 … 200 | var |
| `windDirection` | number \| null | ° (geldiği yön) | 0 … 360 | **yeni** (WeatherPoint.windDirection adı) |
| `precipitation` | number \| null | mm | 0 … 500 | var |
| `pm2_5` | number \| null | µg/m³ | 0 … 1000 | **yeni**; JSON adı `pm2_5` (camelCase üretici `pm25` yapar → açık alias gerekir) |
| `pm10` | number \| null | µg/m³ | 0 … 2000 | **yeni** |
| `no2` | number \| null | µg/m³ | 0 … 2000 | **yeni** |
| `so2` | number \| null | µg/m³ | 0 … 2000 | **yeni** |
| `co` | number \| null | µg/m³ | 0 … 50000 | **yeni** (Open-Meteo birimiyle aynı: µg/m³) |
| `o3` | number \| null | µg/m³ | 0 … 1000 | **yeni** |
| `trafficFactor` | number \| null | 0–10 ölçek | 0 … 10 | var; kullanıcı varsayımı |
| `industryFactor` | number \| null | 0–10 ölçek | 0 … 10 | var; kullanıcı varsayımı |
| `activity` | `"default"\|"walking"\|"running"\|"cycling"` | — | — | **zorunlu** |

Kurallar: 14 anahtarın **hepsi her istekte bulunur**. `null` = kullanıcı değiştirmedi (canlı `baseline` değeri geçerli); `0` geçerli bir değerdir ve null ile karıştırılmamalıdır. Aralık dışı/NaN → 422. Bilinmeyen alan → 422 (`extra="forbid"`).
`baseline.humidity`, `baseline.pollutants` **yenidir** (isteğe bağlı bağlam; eksikse null). `localResult` yalnızca `/api/simulation` yanıtıdır ve yalnızca 3 hava alanını yansıtır.

## JSON yanıt (`data`)
```json
{
  "contractVersion": "0.1.0",
  "generatedAt": "2026-12-13T10:00:00+03:00",
  "inputEcho": { "...": "istekteki input, aynen" },
  "generator": { "provider": "openai", "model": "<model>" },
  "summaryTr": "…",
  "impacts": [{ "topic": "clothing|outdoor|air_quality|health|other", "textTr": "…", "confidence": "insufficient|low|medium|high" }],
  "assumptionsTr": ["…"], "uncertaintiesTr": ["…"], "recommendationsTr": ["…"],
  "numbersVerified": true,
  "disclaimerTr": "…",
  "provenance": [{ "origin": "simulation", "source": "…", "sourceUrl": null, "fetchedAt": "…", "spatialResolutionKm": null, "note": "…" }]
}
```
Hata: `ok:false`, `error{code, messageTr}` (422 geçersiz girdi, 429 hız sınırı, 502 `UPSTREAM_UNAVAILABLE`/`INVALID_DATA`, 503 anahtar tanımsız, 504 zaman aşımı).

## Kurallar
1. OpenAI anahtarı yalnızca sunucuda; istemciye/URL'ye/yanıta girmez.
2. GPT **doğrulanmamış AQI, emisyon payı veya gelecek kirlilik konsantrasyonu üretmez**; sayılar yalnızca `input`/`baseline`/`localResult`'tan gelir; `numbersVerified` bunu denetler (frontend ek olarak AQI / µg/m³ / % / "emisyon payı" ifadelerini girdilerle karşılaştırıp uyarır).
3. Kirletici, trafik ve sanayi girdileri kullanıcı **varsayımıdır**; ölçüm/tahmin değildir. Sonuç gerçek veri veya tahmin olarak etiketlenmez (`provenance.origin = "simulation"`).
4. Sağlık metinleri EEA mesajlarıyla çelişmemeli; kişisel tıbbi tavsiye ve "güvenlidir" garantisi yok.
5. Analiz yalnızca düğmeyle çağrılır; girdi değişince frontend eski sonucu temizler ve uçuştaki yanıtı yok sayar.

## v2 eklemesi: hedef ilçe (ÖNERİLEN, backend'de yok)
Simülasyon artık altı ilçeden birini hedefler; her ilçenin girdileri bağımsızdır.
| Alan | Tip | Kural |
|---|---|---|
| istek `district.id` | `"karabuk-merkez"\|"safranbolu"\|"yenice"\|"eskipazar"\|"eflani"\|"ovacik"` | **zorunlu** (`/api/regions/compare` kimlikleriyle aynı); bilinmeyen → 422 |
| istek `district.nameTr` | string | zorunlu |
| istek `district.coordinates` | `{lat, lon}` | zorunlu |
| istek `district.sameGridWith` | string[] | zorunlu (boş olabilir); aynı model hücresini paylaşan ilçeler |
| yanıt `district` | `{id, nameTr}` | **önerilir**: istekteki ilçe aynen geri verilir. Farklıysa frontend yanıtı göstermez |

- `baseline`, **seçilen ilçenin** `/api/regions/compare` değerleridir (`baseline.humidity` ilçe bazında yok → null).
- Mevcut uç nokta `extra="forbid"` olduğundan `district` gönderen istek bugünkü backend'de 422 alır; v2 backend'de kabul edilmelidir. Frontend 422'de "şema uyumsuz olabilir" mesajı gösterir ve sahte sonuç üretmez.
- GPT yalnızca seçilen ilçenin **varsayımsal senaryosunu** yorumlar. İlçe sınırları boyunca kesin kirlilik yayılımı, komşu ilçelere etki, doğrulanmamış AQI, emisyon payı veya gelecek konsantrasyonu üretmez. (Frontend "yayılım / komşu ilçe / ilçe sınırı" ifadelerini ek olarak işaretler.)
- Senaryo AQI'sı: backend **doğrulanmış** bir senaryo AQI değeri üretmedikçe harita yalnızca canlı model rengini gösterir. Üretirse önerilen alanlar (yanıt `data` içinde, hepsi null olabilir): `scenarioEaqi: number|null`, `scenarioEaqiCategoryId: EaqiCategoryId|null`, `scenarioEaqiMethodTr: string` (yöntem açıklaması), `provenance.origin = "simulation"`. Frontend bu alanlar gelene kadar ilçeyi yeniden renklendirmez.
- `POST /api/simulation` (meteorolojik) ilçe parametresi almaz ve baz hava durumunu il merkezinden alır; frontend 3 hava alanını seçilen ilçenin kendi canlı değerleriyle açıkça gönderir. İlçe bazlı `baseline` için backend'in bu uca `districtId` eklemesi önerilir.


## Güncelleme (backend f5f1386)
Aşağıdaki "önerilen/backend'de yok" ifadeleri geçersizdir: backend `district` nesnesini (id, nameTr, coordinates ±0.01° doğrulama, sameGridWith),
14 anahtarlı `input`'u ve `baseline.humidity`'yi kabul eder. `POST /api/simulation` isteğe bağlı `districtId` alır (ilçenin kendi hava durumu);
kirletici alanlarını **kabul etmez**. `GET /api/regions/compare` `weather.humidity` döndürür. Senaryo haritası için bkz. `docs/scenario-aqi-method.md`.
