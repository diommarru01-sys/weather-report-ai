/**
 * Health messages per European AQI category.
 *
 * SOURCE (verified): European Environment Agency, "European Air Quality Index",
 * section "3. Health messages" — https://airindex.eea.europa.eu/AQI/index.html
 * The EEA publishes messages for only TWO audiences: the general population and
 * "sensitive populations" (EEA text: adults and children with respiratory
 * problems, and adults with heart conditions). It does not publish separate
 * messages for elderly people, asthma or children specifically.
 *
 * `en` is the EEA wording; `tr` is OUR Turkish translation (not an official
 * Turkish EEA text). Nothing here is invented: texts that could not be verified
 * were removed and are NOT shown.
 */
import type { EaqiCategoryId } from "@/lib/contracts";

export interface EeaMessage {
  en: string;
  tr: string;
}
export interface EeaCategoryAdvice {
  general: EeaMessage;
  sensitive: EeaMessage;
}

const usual: EeaMessage = { en: "Enjoy your usual outdoor activities", tr: "Her zamanki açık hava etkinliklerinizin keyfini çıkarın." };
const poorGeneral: EeaMessage = {
  en: "Consider reducing intense activities outdoors, if you experience symptoms such as sore eyes, a cough or sore throat",
  tr: "Gözlerde yanma, öksürük veya boğaz ağrısı gibi belirtiler yaşıyorsanız açık havadaki yoğun etkinlikleri azaltmayı düşünün.",
};

export const EEA_ADVICE: Record<EaqiCategoryId, EeaCategoryAdvice> = {
  good: {
    general: { en: "The air quality is good. Enjoy your usual outdoor activities.", tr: "Hava kalitesi iyi. Her zamanki açık hava etkinliklerinizin keyfini çıkarın." },
    sensitive: { en: "The air quality is good. Enjoy your usual outdoor activities.", tr: "Hava kalitesi iyi. Her zamanki açık hava etkinliklerinizin keyfini çıkarın." },
  },
  fair: { general: usual, sensitive: usual },
  moderate: {
    general: usual,
    sensitive: { en: "Consider reducing intense outdoor activities, if you experience symptoms.", tr: "Belirti yaşıyorsanız açık havadaki yoğun etkinlikleri azaltmayı düşünün." },
  },
  poor: {
    general: poorGeneral,
    sensitive: { en: "Consider reducing physical activities, particularly outdoors, especially if you experience symptoms.", tr: "Özellikle belirti yaşıyorsanız, özellikle açık havada olmak üzere fiziksel aktiviteleri azaltmayı düşünün." },
  },
  very_poor: {
    general: poorGeneral,
    sensitive: { en: "Reduce physical activities, particularly outdoors, especially if you experience symptoms.", tr: "Özellikle belirti yaşıyorsanız, özellikle açık havada olmak üzere fiziksel aktiviteleri azaltın." },
  },
  extremely_poor: {
    general: { en: "Reduce physical activities outdoors.", tr: "Açık havada fiziksel aktiviteleri azaltın." },
    sensitive: { en: "Avoid physical activities outdoors.", tr: "Açık havada fiziksel aktivitelerden kaçının." },
  },
};

export type GroupKey = "children" | "elderly" | "asthma" | "heart";

/** How each UI group maps to the EEA's two audiences. `null` = EEA gives no statement for it. */
export const GROUPS: Array<{ id: GroupKey; label: string; icon: string; audience: "sensitive" | null; scopeTr: string }> = [
  { id: "children", label: "Çocuklar", icon: "🧒", audience: "sensitive", scopeTr: "EEA: solunum sorunu olan çocuklar hassas grup sayılır. Diğer çocuklar için genel nüfus mesajı geçerlidir." },
  { id: "elderly", label: "Yaşlılar", icon: "🧓", audience: null, scopeTr: "EEA rehberi yaşlıları ayrı bir grup olarak belirtmiyor." },
  { id: "asthma", label: "Astım hastaları", icon: "🫁", audience: "sensitive", scopeTr: "EEA: solunum sorunu olan yetişkin ve çocuklar hassas grup sayılır." },
  { id: "heart", label: "Kalp hastaları", icon: "❤️", audience: "sensitive", scopeTr: "EEA: kalp rahatsızlığı olan yetişkinler hassas grup sayılır." },
];

export const EEA_URL = "https://airindex.eea.europa.eu/AQI/index.html";
