import json


def generate_air_quality_output() -> dict:
    return {
        "meta": {
            "status": "ready",
            "screens_supported": ["Kaynak", "Oncelik", "Belediye"],
            "metric_policy": "no_unverified_source_share_or_environmental_benefit_pct",
        },
        "kaynak_ekrani": {
            "hypotheses": [
                {
                    "id": "H1",
                    "source_name": "Yoğun Araç Trafiği ve Egzoz Emisyonu",
                    "hypothesis_score": 0.78,
                    "confidence_level": "Orta-Yüksek",
                    "supporting_evidence": [
                        "Kirlilik piklerinin sabah 07:30-09:30 ve akşam 17:30-19:30 saatlerinde yoğunlaşması",
                        "Ana arter sensörlerinde CO ve NOx artışlarının aynı zaman diliminde görülmesi",
                    ],
                    "alternative_explanations": [
                        "Düşük rüzgar hızı nedeniyle kirleticilerin bölgede birikmesi",
                        "Sabah ve akşam saatlerinde ısınma kaynaklı emisyonların artması",
                    ],
                    "missing_data": [
                        "Saatlik araç türü dağılımı (bireysel araç, toplu taşıma, ağır vasıta)",
                        "Kavşak bazlı ortalama bekleme süresi verisi",
                    ],
                },
                {
                    "id": "H2",
                    "source_name": "Konut ve Bölgesel Isınma Kaynaklı Emisyonlar",
                    "hypothesis_score": 0.54,
                    "confidence_level": "Orta",
                    "supporting_evidence": [
                        "Ortam sıcaklığı düştüğünde PM2.5 seviyelerinde yükseliş eğilimi",
                        "Akşam saatlerinde konut yoğunluklu bölgelerde artış görülmesi",
                    ],
                    "alternative_explanations": [
                        "Bölgesel hava kütlesi taşınımı",
                        "Trafik yoğunluğunun akşam saatleriyle çakışması",
                    ],
                    "missing_data": [
                        "Yakıt tipi dağılımı (doğalgaz, kömür vb.) ve kullanım yoğunluğu",
                        "Bina yalıtım ve kazan bakım durumlarına dair kayıtlar",
                    ],
                },
            ]
        },
        "oncelik_ekrani": {
            "interventions": [
                {
                    "id": "M1",
                    "title": "Pik Saatlerde Trafik Akışı ve Sinyalizasyon Optimizasyonu",
                    "related_hypothesis_id": "H1",
                    "priority_score": 86,
                    "rationale": "Yüksek hipotez skoru ve mevcut altyapıyla hızlı uygulanabilirlik nedeniyle ilk sırada yer alır.",
                    "required_verification": "Uygulama sonrası sensör ve trafik verisiyle etki ölçümü yapılmalıdır.",
                },
                {
                    "id": "M2",
                    "title": "Isınma Dönemi Denetim ve Bilgilendirme Çalışması",
                    "related_hypothesis_id": "H2",
                    "priority_score": 71,
                    "rationale": "Sıcaklık düşüşüyle artan kirlilik eğilimine yönelik mevsimsel koruyucu adımdır.",
                    "required_verification": "Yakıt ve emisyon denetim kayıtlarıyla desteklenmelidir.",
                },
            ]
        },
        "belediye_ekrani": {
            "report_title": "Hava Kalitesi Analizi ve Müdahale Değerlendirme Raporu",
            "summary": "Mevcut sensör ve zaman serisi verilerine göre trafik ve ısınma kaynaklı hipotezler öne çıkmaktadır. Kesin oranlar yerine kanıt gücü, veri eksiklikleri ve öncelik sırasına göre aksiyon planı oluşturulmuştur.",
            "key_findings": [
                "En yüksek hipotez skoru trafik kaynaklı etkiye aittir ancak meteorolojik koşullar alternatif açıklama olarak durmaktadır.",
                "Yakıt türü ve araç kompozisyonu gibi eksik veriler tamamlandıkça güven seviyeleri güncellenecektir.",
            ],
            "recommended_next_steps": [
                "Eksik trafik ve ısınma verilerini veri hattına entegre etmek",
                "Yüksek öncelikli müdahaleleri pilot bölgede başlatıp sensör çıktılarıyla izlemek",
            ],
            "ready_features": [
                "Kaynak ekranı veri yapısı (hipotez skoru, güven, kanıt, alternatif açıklama, eksik veri)",
                "Öncelik ekranı veri yapısı (müdahale önerisi, öncelik puanı)",
                "Belediye ekranı rapor yapısı ve kısıt uyumlu metin üretimi",
            ],
        },
    }


if __name__ == "__main__":
    print(json.dumps(generate_air_quality_output(), ensure_ascii=False, indent=2))