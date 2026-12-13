# İlçe sınırları — kaynak ve lisans

**Dosya:** `src/data/karabuk-districts.geo.json` (FeatureCollection, 6 özellik, WGS84, ~23 KB)
Özellikler: `id` (`/api/regions/compare` bölge kimliğiyle aynı: `karabuk-merkez`, `safranbolu`, `yenice`, `eskipazar`, `eflani`, `ovacik`), `nameTr`, `sourceShapeId`, `sourceShapeName`.

## Kaynak
- **Veri seti:** geoBoundaries gbOpen — Türkiye, ADM2 (ilçeler), `geoBoundaries-TUR-ADM2.geojson`
  (boundaryID `TUR-ADM2-54988432`, boundaryYear 2021, build 12 Aralık 2023).
- **Proje:** https://www.geoboundaries.org · depo: https://github.com/wmgeolab/geoBoundaries
- **Alınan dosya:** `releaseData/gbOpen/TUR/ADM2/geoBoundaries-TUR-ADM2.geojson`
  (Git LFS, 16 115 778 bayt, sha256 `8e7594ab12d916e3b93f920475a300c364dfb94a0e40bfa6d55f43aff0c7fd97` — depodaki LFS işaretçisindeki `oid` ile aynı).
- **Altta yatan veri:** OpenStreetMap, OSM Boundaries (https://osm-boundaries.com); metaveri `boundarySource: "OpenStreetMap, OSM Boundaries"`.

## Lisans
Metaveri (`geoBoundaries-TUR-ADM2-metaData.json`): `boundaryLicense: "Open Data Commons Open Database License 1.0"`, `licenseSource: https://www.openstreetmap.org/copyright`.
**ODbL 1.0 şartları:** atıf zorunlu → haritada "İlçe sınırları © OpenStreetMap katkıcıları (ODbL), geoBoundaries aracılığıyla" yazılır; türev veritabanı aynı lisansla paylaşılmalıdır (bu dosya ODbL altındadır). Ayrıntı: https://opendatacommons.org/licenses/odbl/1-0/
(Not: geoBoundaries web sitesi gbOpen için genel olarak CC BY 4.0 belirtir; dosyanın kendi metaverisi ODbL 1.0 diyor ve burada daha kısıtlayıcı olan, dosya metaverisi esas alınmıştır.)

## İşleme (elle çizim yok)
Tam çözünürlüklü ADM2 dosyasından yalnızca Karabük'ün 6 ilçesi süzüldü:
`shapeName` ∈ {Merkez, Safranbolu, Yenice, Eskipazar, Eflani, Ovacık} **ve** sınır kutusu merkezi 40.9–41.7°K / 31.9–33.2°D içinde
(aynı adlı başka illerin ilçeleri — örn. Çanakkale Yenice, Tunceli Ovacık, diğer "Merkez"ler — bu koşulla elenir; `Merkez` ayrıca 32.5–32.8°D / 41.1–41.3°K ile sınırlandı).
Koordinatlar 5 ondalığa yuvarlandı (~1 m); geometri başka şekilde değiştirilmedi.

## Sınırlamalar
- OSM tabanlı 2021 yapısıdır; idari değişikliklerde güncel olmayabilir. Resmî (Harita Genel Müdürlüğü/TÜİK) sınır dosyası değildir.
- Çözünürlük harita gösterimi içindir; hukuki/kadastral kullanım için uygun değildir.
