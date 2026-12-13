<div align="center">

# NEFES AI

### Karabük için yapay zekâ destekli hava kalitesi ve karar destek platformu

**Havayı anlamak, olası riskleri görünür kılmak ve daha bilinçli kararlar almak için.**

[Projenin Amacı](#-problem-ve-amaç) · [Özellikler](#-neler-geliştirdik) · [Yapay Zekâ](#-yapay-zekâyı-nasıl-kullanıyoruz) · [Kurulum](#-yerel-kurulum) · [Sınırlamalar](#-veri-güvenilirliği-ve-sınırlamalar)

</div>

## 🌍 Problem ve amaç

Hava kirliliği, günlük yaşamı ve yerel yönetimlerin çevresel kararlarını etkileyen önemli bir sorundur. Ancak farklı kirleticilerin, meteorolojik koşulların ve belirsizliklerin tek bir ekranda anlaşılması kolay değildir.

**NEFES AI**, Karabük ve ilçelerine yönelik geliştirilmiş bir **hava kalitesi karar destek prototipidir**. Amacımız, bölgesel hava kalitesi model verilerini anlaşılır görselleştirmelere ve açıklanabilir önerilere dönüştürmek; vatandaşların ve yerel yönetimlerin veriye dayalı düşünmesini kolaylaştırmaktır.

Proje, çevre ve sürdürülebilirlik temasına **hava kalitesi farkındalığı, şeffaf veri sunumu, koruyucu bilgilendirme ve müdahale önceliklerinin tartışılmasını destekleyerek** katkı sunmayı hedefler.

## ✨ Neler geliştirdik?

| Modül | Kullanıcıya sunduğu değer |
| --- | --- |
| **Bugün / İlçe haritası** | Karabük Merkez, Safranbolu, Yenice, Eskipazar, Eflani ve Ovacık için renkli coğrafi gösterim; uygun olduğunda hava kalitesi ve meteoroloji bilgileri. |
| **Hava kalitesi takibi** | PM2.5, PM10, NO₂, SO₂, CO ve O₃ ile European AQI kategorileri; zaman ve veri kaynağı bilgileri. |
| **Geçmiş veri analizi** | 14 günlük saatlik hava kalitesi ve meteoroloji geçmişi üzerinde analiz; yeterli veri gerektiren işlemlerde en az 168 geçerli saat kontrolü. |
| **Kaynak hipotezleri** | Trafik, ısınma, sanayi ve diğer olası kaynaklar için deneysel hipotez puanları; bunlar ölçülmüş emisyon katkı yüzdeleri değildir. |
| **Müdahale öncelikleri** | Olası çevresel iyileştirme adımlarının gerekçeli ve sınırlamaları belirtilmiş şekilde sıralanması. |
| **Sağlık ve günlük yaşam rehberi** | European AQI kategorileri ve hava koşullarıyla ilişkili genel uyarılar, dış ortam etkinliklerine yönelik bilgilendirme. |
| **Belediye raporu** | Hava kalitesi, kaynak hipotezleri ve önerileri bir araya getiren okunabilir karar destek raporu. |
| **İlçe bazlı simülasyon** | Sıcaklık, nem, rüzgâr, yağış, kirleticiler ve kullanıcı varsayımlarıyla farklı senaryoları inceleme. |
| **GPT destekli yorum** | Seçilen ilçe ve girilen senaryo için Türkçe açıklama, belirsizlik ve öneriler; sayısal AQI hesabı GPT'ye bırakılmaz. |

## 🗺️ İlçe bazlı yaklaşım

Karabük'ün altı ilçesi haritada gerçek ilçe sınırları üzerinden ayrı seçilebilir. İlçe merkezinin coğrafi konumu, hava kalitesi modelinin temsil ettiği hücreden **farklı bir kavramdır**. Open-Meteo/CAMS aynı model hücresini birden fazla ilçe için döndürdüğünde sistem bunu belirtir; ilçeler arasında yapay kirletici veya AQI farkı oluşturmaz.

İlçelerin ayrı gösterilmesi, **her ilçede bağımsız ölçüm istasyonu bulunduğu** anlamına gelmez.

## 🤖 Yapay zekâyı nasıl kullanıyoruz?

**1. Kaynak ve öncelik analizi:** Python tabanlı analiz motoru, hava kalitesi ve meteorolojik verilerden *olası* kirlilik kaynağı hipotezlerini ve müdahale önceliklerini üretir. Sonuçlar açıklanabilir deneysel puanlardır; nedensellik kanıtı veya gerçek emisyon payı değildir.

**2. GPT ile senaryo yorumlama:** Kullanıcı bir ilçe seçip sıcaklık, nem, rüzgâr, yağış, altı kirletici ve trafik/sanayi varsayımlarını değiştirebilir. Backend, seçilen ilçe ve girdileri OpenAI tabanlı analiz servisine aktarır. GPT bu senaryoyu **yorumlar**; doğrulanmamış gelecek kirliliği, kesin emisyon payı ya da sayısal AQI üretmekle görevlendirilmez.

**3. Yapay zekâdan bağımsız değerlendirme:** Haritanın kullanıcının manuel kirletici girdilerine tepki verebilmesi için ayrı bir **deterministik senaryo değerlendirme servisi** geliştirdik. Bu servis GPT anahtarı gerektirmez. Gerekli standart ortalama süreleri olmadan gerçek European AQI hesaplamaz; bunun yerine, uygun olduğunda, **"deneysel, AQI değil"** etiketi taşıyan ayrı bir gösterge sunar.

> **Neden bu ayrım?** Üretken yapay zekâ doğal dilde açıklama yapmak için yararlıdır; standartlara dayalı sayısal değerlendirme ise doğrulanabilir kurallar ve yeterli veri gerektirir. NEFES AI bu iki görevi birbirinden ayırır.

## 🌱 Beklenen toplumsal ve çevresel etki

- **Farkındalık:** Hava kalitesi ve kirleticileri teknik olmayan kullanıcılar için anlaşılır kılmak.
- **Yerel görünürlük:** İlçeleri aynı arayüzde karşılaştırırken model çözünürlüğünü ve belirsizliği gizlememek.
- **Bilinçli günlük kararlar:** Hava koşullarına ve genel sağlık uyarılarına erişimi kolaylaştırmak.
- **Yönetim desteği:** Belediyeler için kaynak hipotezlerini ve müdahale seçeneklerini tartışılabilir, raporlanabilir hâle getirmek.
- **Senaryo okuryazarlığı:** Kullanıcıların "koşullar değişirse ne olabilir?" sorusunu gerçek tahmin ile varsayımsal değerlendirmeyi ayırarak keşfetmesi.

Bunlar **hedeflenen faydalardır**; sahada doğrulanmış sağlık iyileşmesi, emisyon azalması veya ölçülmüş kullanıcı etkisi iddiasında bulunmuyoruz.

## 🧰 Teknik mimari

```text
Kullanıcı / Web arayüzü
       │
       ▼
Next.js + React + TypeScript
       │  HTTP / JSON
       ▼
Python FastAPI backend
       ├── Open-Meteo Air Quality / Weather (CAMS bölgesel model verileri)
       ├── Hava kalitesi, geçmiş veri, ilçe karşılaştırması ve cache
       ├── Python kaynak hipotezi / öncelik analizi
       ├── Deterministik senaryo değerlendirmesi (GPT'siz)
       └── OpenAI API ile seçili ilçe senaryosunun Türkçe yorumu
```

**Teknolojiler:** Next.js, React, TypeScript, Tailwind CSS, Python, FastAPI, Pydantic, HTTPX, Open-Meteo, OpenAI API ve pytest.

### Önemli API uçları

| İstek | Endpoint | Görev |
| --- | --- | --- |
| GET | `/api/air/current` | Güncel hava kalitesi |
| GET | `/api/air/history` | Geçmiş hava kalitesi |
| GET | `/api/air/forecast` | Hava kalitesi tahmini |
| GET | `/api/weather/current` | Güncel meteoroloji |
| GET | `/api/regions/compare` | Altı ilçe karşılaştırması |
| GET | `/api/analysis/sources` | Kaynak hipotezleri |
| GET | `/api/analysis/priorities` | Müdahale öncelikleri |
| GET | `/api/report` | Belediye raporu |
| POST | `/api/simulation` | İlçe bazlı meteoroloji simülasyonu |
| POST | `/api/simulation/scenario` | GPT'den bağımsız deneysel senaryo değerlendirmesi |
| POST | `/api/simulation/analyze` | GPT destekli senaryo yorumu |
| GET | `/api/health` | Backend sağlık kontrolü |

Ayrıntılı veri sözleşmeleri: [`simulation-analyze-contract.md`](https://github.com/diommarru01-sys/weather-report-ai/blob/feature/frontend/docs/simulation-analyze-contract.md) ve [`scenario-aqi-method.md`](https://github.com/diommarru01-sys/weather-report-ai/blob/feature/frontend/docs/scenario-aqi-method.md) (frontend dalındaki güncel belgeler).

## 🚀 Yerel kurulum

**Gereksinimler:** Node.js (projeyle uyumlu güncel sürüm), Python 3.10+ ve internet erişimi. Kodun Python sürüm uyumluluğu dağıtım ortamında ayrıca doğrulanmalıdır.

### 1. Projeyi edinme

```bash
git clone https://github.com/diommarru01-sys/weather-report-ai.git
cd weather-report-ai
```

> **Dal notu:** Backend'in son geliştirmeleri `feature/backend` dalındadır (commit: `f5f1386`). Frontend'in son geliştirmeleri ayrı `feature/frontend` dalında tutulmuştur. İki dalın **uyumlu birleşimi tamamlanmadan** varsayılan dalın bütün özellikleri içerdiği varsayılmamalıdır.

### 2. Backend

```bash
cd backend
python -m venv .venv
```

Windows PowerShell:

```powershell
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m uvicorn app.main:app --reload
```

Backend: `http://127.0.0.1:8000` · API dokümantasyonu: `http://127.0.0.1:8000/docs`

GPT analizi için backend ortamında `OPENAI_API_KEY` tanımlanmalıdır. Gerekirse `OPENAI_MODEL` ayarlanabilir. **Anahtarı koda, GitHub'a veya `NEXT_PUBLIC_` değişkenlerine koymayın.** GPT anahtarı olmadan diğer servislerin ve deterministik senaryo değerlendirmesinin ilgili bölümleri çalışabilir.

### 3. Frontend

Proje kök dizininde ayrı terminal açın:

```bash
npm install
npm run dev
```

Frontend: `http://localhost:3000`

Frontend'in backend'e erişmek için kullandığı API proxy / ortam değişkeni ayarını, birleşik sürümün bağlantı yapılandırmasına göre kontrol edin. Kod tabanı şu aşamada geliştirme dallarına ayrıldığı için tek komutla uçtan uca çalışma **henüz doğrulanmış olarak sunulmamaktadır**.

### 4. Testler

Backend klasöründe:

```bash
python -m pytest -q
```

Son backend geliştirme raporunda **156 başarılı, 1 atlanan test** bildirilmiştir. Bu, yerel otomatik test sonucudur; **gerçek OpenAI API çağrısıyla uçtan uca testin tamamlandığı anlamına gelmez**.

## 🔎 Veri güvenilirliği ve sınırlamalar

1. **Model verisi ≠ yer istasyonu ölçümü.** Open-Meteo üzerinden alınan CAMS hava kalitesi verileri bölgesel model analizidir; sokak veya mahalle ölçeğinde kesin ölçüm değildir.
2. **Aynı model hücresindeki ilçeler** aynı veya benzer değerleri gösterebilir. Yapay ilçe farkı üretilmez.
3. **Kaynak hipotezleri ≠ emisyon yüzdesi.** Trafik, sanayi ve diğer kaynak puanları deneysel değerlendirmedir; ölçülmüş nedensel katkı değildir.
4. **Manuel tek anlık değer ≠ geçerli EAQI.** European AQI hesaplaması için ilgili kirleticilerin standart ortalama süreleri gerekir. Bu koşullar yoksa `scenarioEaqi` değeri `null` olur; gösterilen alternatif `scenarioIndicator` açıkça **deneysel ve AQI dışıdır**.
5. **GPT yorumu ≠ bilimsel ölçüm / tıbbi görüş.** Üretilen metinler bilgilendirme ve karar desteği amaçlıdır; kesin sağlık, kirlilik yayılımı veya gelecek konsantrasyon garantisi vermez.
6. **Eksik veriler** sıfırla doldurulmaz; uygun alanlarda `null`, yetersiz veri veya fallback durumu belirtilir.

## 📌 Proje durumu ve sonraki adımlar

- [x] Next.js arayüzü ve altı ilçe haritası geliştirme çalışmaları
- [x] FastAPI veri, analiz ve simülasyon servisleri
- [x] İlçe destekli GPT istek modeli ve deterministik senaryo endpoint'i
- [x] Backend otomatik testleri (son bildirilen: 156 geçti, 1 atlandı)
- [ ] Frontend ve backend'in aynı dağıtım dalında birleştirilmesi ve uçtan uca doğrulanması
- [ ] Gerçek OpenAI API anahtarıyla canlı senaryo testleri
- [ ] Herkese açık dağıtım ve üretim ortamı güvenlik kontrolleri

## 📚 Veri kaynakları ve referanslar

- [Open-Meteo Air Quality API](https://open-meteo.com/en/docs/air-quality-api)
- [Open-Meteo Weather API](https://open-meteo.com/en/docs)
- [European Environment Agency — European Air Quality Index](https://airindex.eea.europa.eu/)

---

<div align="center">

**NEFES AI — Veriyi görünür, belirsizliği anlaşılır, kararları daha bilinçli kılmak için.**

*Hackathon kapsamında geliştirilmiş karar destek prototipi.*

</div>
