This is a [Next.js](https://nextjs.org) project bootstrapped with [`create-next-app`](https://nextjs.org/docs/app/api-reference/cli/create-next-app).

## Getting Started

First, run the development server:

```bash
npm run dev
# or
yarn dev
# or
pnpm dev
# or
bun dev
```

Open [http://localhost:3000](http://localhost:3000) with your browser to see the result.

You can start editing the page by modifying `app/page.tsx`. The page auto-updates as you edit the file.

This project uses [`next/font`](https://nextjs.org/docs/app/building-your-application/optimizing/fonts) to automatically optimize and load [Geist](https://vercel.com/font), a new font family for Vercel.

## Learn More

To learn more about Next.js, take a look at the following resources:

- [Next.js Documentation](https://nextjs.org/docs) - learn about Next.js features and API.
- [Learn Next.js](https://nextjs.org/learn) - an interactive Next.js tutorial.

You can check out [the Next.js GitHub repository](https://github.com/vercel/next.js) - your feedback and contributions are welcome!

## Deploy on Vercel

The easiest way to deploy your Next.js app is to use the [Vercel Platform](https://vercel.com/new?utm_medium=default-template&filter=next.js&utm_source=create-next-app&utm_campaign=create-next-app-readme) from the creators of Next.js.

Check out our [Next.js deployment documentation](https://nextjs.org/docs/app/building-your-application/deploying) for more details.

## Backend (Python / FastAPI)

Backend, Karabük'ün hava kalitesi verilerini **Open-Meteo Air Quality API** üzerinden çeker ([dokümantasyon](https://open-meteo.com/en/docs/air-quality-api)). Entegrasyon `backend/app/services/open_meteo.py` içindeki asenkron HTTPX servisiyle yapılır; API anahtar gerektirmez.

> **Önemli:** Veriler doğrudan istasyon ölçümü **değil**, Open-Meteo'nun sunduğu CAMS Europe bölgesel model analizleridir (~11 km grid). API yanıtlarındaki `provenance` bölümü bunu her zaman açıkça belirtir.

### Endpoint'ler

| Endpoint | Açıklama |
| --- | --- |
| `GET /api/air/current` | Karabük'ün güncel hava kalitesi (sözleşme yolu) |
| `GET /api/air-quality/current` | Aynı servisin geriye dönük uyumluluk yolu |
| `GET /api/health` | Servis sağlık kontrolü |

`/api/air/current` yanıtı; PM2.5, PM10, NO₂, SO₂, CO, European AQI güncel değerlerini, son 24 saatlik seriyi, ölçüm birimlerini ve veri kalitesi bilgilerini `src/lib/contracts.ts` sözleşmesindeki `ApiResponse` zarfıyla döndürür. Eksik değerler `null` olarak gelir; asla 0 veya uydurma değer kullanılmaz.

### Backend'i başlatma (Windows PowerShell)

```powershell
cd C:\Users\Pc\Desktop\weather-report-ai
.\.venv\Scripts\Activate.ps1
cd backend
uvicorn app.main:app --reload
```

Sunucu `http://127.0.0.1:8000` adresinde çalışır; Swagger dokümantasyonu: `http://127.0.0.1:8000/docs`

### Testleri çalıştırma

Sanal ortam etkinleştirilmişken:

```powershell
cd backend
pytest -v
```

Testler dış API çağrılarını taklit eder (MockTransport), gerçek istek göndermez. Open-Meteo'ya **canlı bağlantı testi** için:

```powershell
$env:LIVE_API_TESTS = "1"
pytest -v
```

Canlı test tek gerçek API isteği yapar ve varsayılan olarak atlanır.
