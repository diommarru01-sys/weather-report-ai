/**
 * Plain-Turkish pollutant explanations for the ⓘ buttons.
 * Based on the public WHO fact sheet "Ambient (outdoor) air pollution" and the
 * European Environment Agency air-pollutant pages. These are OUR general-audience
 * summaries (not official translations) and general information, not medical advice.
 */
import type { Pollutant } from "@/lib/contracts";

export interface PollutantInfo {
  whatTr: string;
  sourcesTr: string;
  healthTr: string;
  sensitiveTr: string;
  noteTr?: string;
}

export const INFO_SOURCES: ReadonlyArray<{ label: string; url: string }> = [
  { label: "WHO — Ambient (outdoor) air pollution", url: "https://www.who.int/news-room/fact-sheets/detail/ambient-(outdoor)-air-quality-and-health" },
  { label: "EEA — Air pollution", url: "https://www.eea.europa.eu/en/topics/in-depth/air-pollution" },
];

const SENSITIVE = "Çocuklar, yaşlılar, astım ve diğer akciğer hastalıkları olanlar ile kalp hastaları daha duyarlıdır.";

export const POLLUTANT_INFO: Record<Pollutant, PollutantInfo> = {
  pm2_5: {
    whatTr: "Çapı 2,5 mikrometreden küçük, gözle görülmeyen çok ince toz parçacıklarıdır.",
    sourcesTr: "Yakıt yanması (taşıt egzozu, kömür/odun ile ısınma, sanayi, enerji üretimi) ve atmosferde gazlardan oluşan ikincil parçacıklar. Tek bir kaynağa özgü değildir.",
    healthTr: "Akciğerlerin derinlerine ve kan dolaşımına geçebilir; solunum ve kalp-damar hastalıkları ile akciğer kanseri riskinin artmasıyla ilişkilidir.",
    sensitiveTr: SENSITIVE,
  },
  pm10: {
    whatTr: "Çapı 10 mikrometreden küçük toz parçacıklarıdır (PM2.5'i de içerir).",
    sourcesTr: "Yanma, yol tozu ile lastik/fren aşınması, inşaat ve toprak tozu, sanayi; doğal kaynaklı toz da olabilir.",
    healthTr: "Burun, boğaz ve hava yollarını tahriş edebilir; astım belirtilerini artırabilir; solunum ve kalp-damar sağlığı ile ilişkilidir.",
    sensitiveTr: SENSITIVE,
  },
  no2: {
    whatTr: "Yüksek sıcaklıktaki yanma süreçlerinde oluşan bir gazdır.",
    sourcesTr: "Karayolu trafiği (özellikle dizel), ısınma, enerji üretimi ve sanayi. Yalnızca trafikten kaynaklanmaz.",
    healthTr: "Hava yollarında iltihaplanmaya yol açabilir; astım ve solunum yolu belirtilerini artırabilir.",
    sensitiveTr: "Çocuklar ve astım hastaları başta olmak üzere akciğer hastalığı olanlar daha duyarlıdır.",
  },
  so2: {
    whatTr: "Kükürt içeren yakıtların yanmasıyla oluşan, keskin kokulu bir gazdır.",
    sourcesTr: "Kömür ve fuel-oil ile ısınma, enerji santralleri ve sanayi; ayrıca doğal kaynaklar (ör. volkanlar). Yalnızca sanayiden kaynaklanmaz.",
    healthTr: "Göz, burun, boğaz ve hava yollarını tahriş eder; astımlılarda hava yollarının daralmasına ve nefes darlığına yol açabilir.",
    sensitiveTr: "Astım hastaları ve diğer akciğer hastalığı olanlar ile çocuklar daha duyarlıdır.",
  },
  co: {
    whatTr: "Renksiz, kokusuz bir gazdır; yakıtların eksik yanmasıyla oluşur.",
    sourcesTr: "Taşıt egzozu, soba ve kazan gibi ısınma sistemleri, sanayi süreçleri. Dış ortam değerleri genellikle düşüktür; kapalı alanda arızalı soba/kazan asıl tehlikedir.",
    healthTr: "Kandaki hemoglobine bağlanarak dokulara oksijen taşınmasını azaltır; yüksek miktarda baş ağrısı, baş dönmesi ve ağır durumlarda zehirlenmeye yol açabilir.",
    sensitiveTr: "Kalp hastaları, gebeler, bebekler ve solunum hastalığı olanlar daha duyarlıdır.",
  },
  o3: {
    whatTr: "Yer seviyesinde, doğrudan salınmayan; güneş ışığı altında NO₂ ve uçucu organik bileşiklerin tepkimesiyle oluşan ikincil bir gazdır.",
    sourcesTr: "Kaynağı doğrudan emisyon değil, trafik/sanayi/ısınma kaynaklı öncül gazlardır. Sıcak, güneşli havalarda artar; kışın ve gece genellikle düşüktür.",
    healthTr: "Hava yollarını tahriş ederek öksürük, göğüste sıkışma ve akciğer işlevinde azalmaya yol açabilir; astımı kötüleştirebilir.",
    sensitiveTr: "Çocuklar, astım hastaları ve dışarıda yoğun efor harcayanlar daha duyarlıdır.",
    noteTr: "Yoğun trafikli yerde O₃ yerel olarak düşük çıkabilir; bu temiz hava anlamına gelmez.",
  },
};

/** Display names (Turkish name + abbreviation) shared by the Today cards and the simulation panel. */
export const POLLUTANT_NAMES: Record<Pollutant, string> = {
  pm2_5: "İnce toz parçacıkları (PM2.5)",
  pm10: "Toz parçacıkları (PM10)",
  no2: "Azot dioksit (NO₂)",
  so2: "Kükürt dioksit (SO₂)",
  co: "Karbonmonoksit (CO)",
  o3: "Ozon (O₃)",
};

/** Always show the micro sign form "µg/m³" (the backend sends the Greek-mu form "μg/m³"). */
export const displayUnit = (u: string | undefined): string => (u ?? "µg/m³").replace(/μ/g, "µ");

/** Splits "Azot dioksit (NO₂)" into the Turkish name (primary) and the scientific symbol (secondary). */
export function pollutantTitle(id: Pollutant): { name: string; symbol: string } {
  const m = /^(.*) \((.*)\)$/.exec(POLLUTANT_NAMES[id]);
  return { name: m ? m[1] : POLLUTANT_NAMES[id], symbol: m ? m[2] : "" };
}
