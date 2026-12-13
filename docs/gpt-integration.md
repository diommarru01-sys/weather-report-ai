# GPT entegrasyonu — POST /api/simulation/analyze

Sözleşme: `docs/simulation-analyze-contract.md` (feature/frontend @febfda3) ve `src/lib/contracts.ts`
(`SimulationInput`, `SimulationAnalysisRequest`, `SimulationAnalysisResponse`). Alan adları birebir uygulanmıştır.

- OpenAI Python SDK, **Responses API** (`client.responses.parse`) + **Structured Outputs** (`GptAnalysis` şeması).
- GPT yalnızca `summaryTr, impacts, assumptionsTr, uncertaintiesTr, recommendationsTr` üretir. `contractVersion, generatedAt, inputEcho, generator, numbersVerified, disclaimerTr, provenance` sunucudan gelir.
- `numbersVerified`: metindeki her sayı girdide/temel veride yoksa `false`.
- Hata kodları: 422 geçersiz girdi · 429 hız sınırı (yerel veya OpenAI) · 502 OpenAI hatası / bozuk çıktı · 503 `OPENAI_API_KEY` yok · 504 zaman aşımı. Hata durumunda `data: null`; sahte yanıt üretilmez.
- Ortam değişkenleri: `OPENAI_API_KEY` (yalnızca sunucu), `OPENAI_MODEL`, `OPENAI_TIMEOUT_SECONDS`, `OPENAI_MAX_RETRIES`, `OPENAI_MAX_OUTPUT_TOKENS`, `ANALYZE_RATE_LIMIT_PER_MINUTE` (bkz. `backend/.env.example`).
- Sözleşme notu: tipte ayrı "hassas gruplar" / "belediye önerisi" alanı yok. Hassas gruplar `impacts[topic=health]` içinde, vatandaş/belediye önerileri `recommendationsTr` içinde "Vatandaş:" / "Belediye:" önekiyle verilir.
