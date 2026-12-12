/**
 * SYNTHETIC mock analysis data (same types as contracts.ts).
 * Invented for UI development; NOT engine output, NOT real data.
 */
import type {
  ApiResponse,
  MunicipalReport,
  PriorityList,
  Provenance,
  SourceAnalysis,
} from "@/lib/contracts";
import { CONTRACT_VERSION } from "@/lib/contracts";

const NOW = "2026-01-15T08:05:00+03:00";
const prov: Provenance[] = [
  {
    origin: "fallback",
    source: "Frontend sentetik örnek",
    fetchedAt: NOW,
    note: "Uydurma değerler; analiz motoru çıktısı değildir.",
  },
];
const quality = {
  completeness: 0.83,
  expectedPoints: 336,
  presentPoints: 279,
  missing: ["o3" as const],
  invalidValuesDropped: 0,
  warnings: ["Örnek veri: 14 günlük serinin %17'si eksik varsayıldı."],
};

export function mockSources(): ApiResponse<SourceAnalysis> {
  const data: SourceAnalysis = {
    contractVersion: CONTRACT_VERSION,
    generatedAt: NOW,
    disclaimerTr:
      "Bu skorlar emisyon kaynağı payı değildir; mevcut verilerden üretilmiş deneysel ve açıklanabilir hipotez skorlarıdır. Kesin kaynak tespiti için emisyon envanteri ve yerinde ölçüm gerekir.",
    insufficientData: false,
    hypotheses: [
      {
        id: "heating",
        labelTr: "Isınma",
        score: 0.42,
        confidence: "medium",
        evidence: [
          { id: "h1", descriptionTr: "PM2.5 akşam ve gece saatlerinde (19:00–02:00) gün ortasına göre yükseliyor.", metrics: { geceOrtalamasi: 29.4, gunOrtalamasi: 17.1 }, direction: "supports", strength: 0.7 },
          { id: "h2", descriptionTr: "Düşük sıcaklıkta PM2.5 daha yüksek (negatif korelasyon).", metrics: { r: -0.46, n: 279 }, direction: "supports", strength: 0.5 },
          { id: "h3", descriptionTr: "Sınır tabaka yüksekliği geceleri düşük; kirleticiler yerde birikmiş olabilir.", metrics: { geceM: 120, gunduzM: 380 }, direction: "weakens", strength: 0.3 },
        ],
        alternativesTr: ["Gece yükselişi, düşük karışım yüksekliğinden de kaynaklanıyor olabilir; kaynak artışı olmadan da görülür."],
        missingDataTr: ["Yakıt türü ve konut ısıtma envanteri", "Yerinde PM2.5 ölçümü"],
      },
      {
        id: "traffic",
        labelTr: "Trafik",
        score: 0.31,
        confidence: "low",
        evidence: [
          { id: "t1", descriptionTr: "NO₂ hafta içi 07:00–09:00 arasında yükseliyor.", metrics: { sabahPikiOrt: 32.0, digerSaatlerOrt: 18.5 }, direction: "supports", strength: 0.55 },
          { id: "t2", descriptionTr: "Hafta sonu NO₂ hafta içine göre daha düşük.", metrics: { haftaIci: 24.1, haftaSonu: 19.8 }, direction: "supports", strength: 0.4 },
        ],
        alternativesTr: ["NO₂ yalnızca trafikten gelmez; ısınma ve sanayi yanma kaynakları da NO₂ üretir."],
        missingDataTr: ["Trafik sayımı", "Yol kenarı ölçümü"],
      },
      {
        id: "industry",
        labelTr: "Sanayi",
        score: 0.19,
        confidence: "low",
        evidence: [
          { id: "i1", descriptionTr: "SO₂ rüzgârın belirli sektöründen eserken hafifçe yüksek.", metrics: { baskinRuzgarDerece: 250, r: 0.21, n: 279 }, direction: "supports", strength: 0.25 },
        ],
        alternativesTr: ["SO₂ yalnızca sanayiden gelmez; kömür ısınması da SO₂ kaynağıdır.", "Bu ipucu belirli bir tesisi göstermez."],
        missingDataTr: ["Emisyon envanteri", "Rüzgâr yönüne göre istasyon ölçümleri"],
      },
      {
        id: "waste",
        labelTr: "Atık",
        score: null,
        confidence: "insufficient",
        evidence: [],
        alternativesTr: [],
        missingDataTr: ["Atık sahası çevresinde ölçüm", "Koku/metan verisi"],
      },
      {
        id: "unknown",
        labelTr: "Belirsiz",
        score: 0.08,
        confidence: "low",
        evidence: [],
        alternativesTr: ["Uzak mesafeli taşınım veya modelin çözemediği yerel kaynaklar."],
        missingDataTr: ["Daha uzun veri serisi"],
      },
    ],
    features: {
      hourlyProfile: { pm2_5: [], pm10: [], no2: [], so2: [], co: [], o3: [] },
      weekdayMean: {},
      weekendMean: {},
      correlations: [],
      dominantWindDirection: 250,
      sampleHours: 279,
    },
    quality,
    provenance: prov,
  };
  return { ok: true, data, error: null, usedFallback: true };
}

export function mockPriorities(): ApiResponse<PriorityList> {
  const base = { benefitNoteTr: "Fayda potansiyeldir; gerçekleşmiş bir iyileşme değildir." };
  const data: PriorityList = {
    contractVersion: CONTRACT_VERSION,
    generatedAt: NOW,
    insufficientData: false,
    provenance: prov,
    actions: [
      { id: "a1", titleTr: "Gece saatlerinde PM2.5 için hızlı yerinde ölçüm başlatın", relatedSource: "heating", horizon: "immediate", evidenceStrength: 0.6, environmentalBenefitPotential: 0.5, urgency: 0.7, feasibility: 0.9, priorityScore: 0.68, rationaleTr: "Isınma hipotezi en yüksek skora sahip ancak güven orta; ölçüm kanıtı güçlendirir.", ...base },
      { id: "a2", titleTr: "Kalitesiz yakıt kullanımına karşı bilgilendirme ve denetim planı", relatedSource: "heating", horizon: "immediate", evidenceStrength: 0.5, environmentalBenefitPotential: 0.6, urgency: 0.6, feasibility: 0.7, priorityScore: 0.6, rationaleTr: "Akşam PM2.5 artışı ısınma hipoteziyle uyumlu.", ...base },
      { id: "a3", titleTr: "Sabah yoğun saatlerde trafik sayımı ve NO₂ ölçümü", relatedSource: "traffic", horizon: "immediate", evidenceStrength: 0.4, environmentalBenefitPotential: 0.4, urgency: 0.5, feasibility: 0.8, priorityScore: 0.5, rationaleTr: "NO₂ sabah pikini destekleyen ipucu zayıf-orta; sayım eksik veriyi kapatır.", ...base },
      { id: "a4", titleTr: "Konutlarda ısı yalıtımı ve temiz ısınma dönüşüm programı", relatedSource: "heating", horizon: "long_term", evidenceStrength: 0.5, environmentalBenefitPotential: 0.8, urgency: 0.4, feasibility: 0.4, priorityScore: 0.5, rationaleTr: "Uzun vadede ısınma kaynaklı birikimi azaltma potansiyeli yüksek.", ...base },
      { id: "a5", titleTr: "Sanayi çevresi rüzgâr yönlü SO₂ izleme istasyonu", relatedSource: "industry", horizon: "long_term", evidenceStrength: 0.25, environmentalBenefitPotential: 0.5, urgency: 0.3, feasibility: 0.5, priorityScore: 0.36, rationaleTr: "İpucu zayıf; belirli bir tesisi işaret etmez, ölçüm ağı önerilir.", ...base },
    ],
  };
  return { ok: true, data, error: null, usedFallback: true };
}

export function mockReport(): ApiResponse<MunicipalReport> {
  const sec = (id: MunicipalReport["sections"][number]["id"], titleTr: string, bodyTr: string) => ({ id, titleTr, bodyTr });
  const data: MunicipalReport = {
    contractVersion: CONTRACT_VERSION,
    generatedAt: NOW,
    generator: "template",
    numbersVerified: true,
    disclaimerTr: "Bu rapor örnek (sentetik) veriyle oluşturulmuş bir taslaktır; resmî değerlendirme yerine geçmez.",
    sections: [
      sec("current_status", "Mevcut durum", "EU AQI 45 (Orta). PM2.5 22 µg/m³, PM10 35 µg/m³, NO₂ 28 µg/m³. Değerler bölgesel model verisidir, sokak ölçeğinde ölçüm değildir."),
      sec("possible_sources", "Olası kirlilik kaynakları", "Deneysel hipotez skorlarına göre ısınma (0,42, orta güven), trafik (0,31, düşük güven) ve sanayi (0,19, düşük güven) öne çıkıyor. Atık için veri yetersiz. Bu skorlar emisyon payı değildir."),
      sec("evidence", "Destekleyici kanıtlar", "1) Akşam/gece PM2.5 yükselişi. 2) Düşük sıcaklıkta daha yüksek PM2.5. 3) Hafta içi sabah NO₂ piki."),
      sec("uncertainties", "Belirsizlikler", "Gece yükselişi düşük karışım yüksekliğinden de kaynaklanabilir. NO₂ yalnızca trafikten, SO₂ yalnızca sanayiden gelmez."),
      sec("priority_actions", "Öncelikli müdahaleler", "Önce gece PM2.5 ölçümü ve yakıt kullanımı denetim planı, ardından sabah trafik sayımı önerilir."),
      sec("missing_data", "Eksik veriler", "Resmî istasyon ölçümü, ısınma yakıtı envanteri, trafik sayımı, emisyon envanteri, ozon verisi."),
      sec("action_plan", "Eylem planı", "Kısa vade: yerinde ölçüm, bilgilendirme. Uzun vade: yalıtım ve temiz ısınma dönüşümü, rüzgâr yönlü SO₂ izleme ağı."),
    ],
  };
  return { ok: true, data, error: null, usedFallback: true };
}
