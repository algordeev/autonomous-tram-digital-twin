# İzmir open data used for calibration

Files in `raw-2026-12-05/` were downloaded on **5 December 2026** from the
İzmir Açık Veri Portalı (İzmir Büyükşehir Belediyesi) and are stored
byte-for-byte as served. All three datasets are published by İzmir Metro A.Ş.

| File | Dataset | Resource URL |
| --- | --- | --- |
| `km_basina_cer_tuk.csv` | [Metro ve Tramvay Enerji Tüketimi](https://acikveri.bizizmir.com/tr/dataset/metro-ve-tramvay-enerji-tuketimi) (portal metadata modified 2026-11-25) | [download](https://acikveri.bizizmir.com/dataset/8c7e0e1a-c24c-4ec1-a723-379612facd22/resource/45f1ad87-900b-4519-911d-5dc1cc4c917f/download/km_basina_cer_tuk.csv) |
| `tep_deg._toncer_aux_ws.csv` | same | [download](https://acikveri.bizizmir.com/dataset/8c7e0e1a-c24c-4ec1-a723-379612facd22/resource/6332d638-2cfc-4968-84fe-76b101189493/download/tep_deg._toncer_aux_ws.csv) |
| `yolcu_bas._top.enerji_tuk.kwh.csv` | same | [download](https://acikveri.bizizmir.com/dataset/8c7e0e1a-c24c-4ec1-a723-379612facd22/resource/3984882c-d611-4a4a-ad97-39ed2af52dcb/download/yolcu_bas._top.enerji_tuk.kwh.csv) |
| `tramvay-konak-konumlar.csv` | [Tramvay Hatları ve Bağlı İstasyonların Bilgileri](https://acikveri.bizizmir.com/en/dataset/izmir-tramvay-hatlari-ve-istasyonlari) | [download](https://acikveri.bizizmir.com/dataset/9447be73-ecc1-4715-b6be-f0cbe915aed9/resource/0385dc35-9b9f-4f95-9369-5e5af4cf83ed/download/tramvay-konak-konumlar.csv) |
| `tramvay-konak-durak-mesafeleri-sol.csv` | [İzmir Metrosu ve İzmir Tramvayı Duraklar Arası Mesafeler](https://acikveri.bizizmir.com/en/dataset/izmir-metro-tramvay-durak-mesafeleri) | [download](https://acikveri.bizizmir.com/dataset/b43d973e-8b98-4572-a944-dc39373ab7cb/resource/33480acc-873b-43e5-aa3d-2bd6d5fb2134/download/tramvay-konak-durak-mesafeleri-sol.csv) |
| `tramvay-konak-durak-mesafeleri-sag.csv` | same | [download](https://acikveri.bizizmir.com/dataset/b43d973e-8b98-4572-a944-dc39373ab7cb/resource/32930780-fd3a-4b9d-a1b5-a299440a1d6c/download/tramvay-konak-durak-mesafeleri-sag.csv) |

SHA-256 checksums are in [`SHA256SUMS`](SHA256SUMS); check with
`cd data/izmir/raw-2026-12-05 && shasum -a 256 -c ../SHA256SUMS`.

## Reading the energy data

- Semicolon-separated, decimal comma, one row per month, columns
  `IZMIR_METROSU`, `KARSIYAKA_TRAMVAYI`, `KONAK_TRAMVAYI`; `-` means no data.
  Only `KONAK_TRAMVAYI` is used. The dataset notes say Çiğli tram TEP values
  are included in the Karşıyaka column, so the Konak column is the Konak line
  alone.
- `km_basina_cer_tuk` is "kilometre başına CER tüketimi (kWh/km)": traction
  (*cer*) energy per km. The dataset describes no metering point. Its sister
  resource splits the total into CER, AUX and W/S, so station auxiliaries
  and workshop loads are **not** in CER. The rise of about 39% in summer
  shows that on-board auxiliaries (air conditioning) **are** in CER.
- Konak runs single five-section vehicles, so vehicle-km and train-km are the
  same here.

`python3 scripts/izmir_energy_target.py --json data/izmir/konak-energy-target.json`
prints the monthly series and writes the summary in `konak-energy-target.json`.

## OpenStreetMap track and crossings

Files in `osm-2026-12-06/` are Overpass API responses, stored as served, for
the two Konak T2 route relations: [12342706](https://www.openstreetmap.org/relation/12342706)
(Halkapınar → Fahrettin Altay) and [12342705](https://www.openstreetmap.org/relation/12342705)
(Fahrettin Altay → Halkapınar). Data © OpenStreetMap contributors, available
under the [Open Database License](https://www.openstreetmap.org/copyright).

| File | Query | OSM data as of |
| --- | --- | --- |
| `t2-tracks-overpass.json` | `t2-tracks.overpassql`: tram route relations, track ways with geometry, stops, crossings and signals on the track | 2026-12-06 13:54 UTC |
| `t2-signals-overpass.json` | `t2-signals.overpassql`: traffic signals within 30 m of the T2 track | 2026-12-06 13:57 UTC |
| `t2-crossing-roads-overpass.json` | `t2-crossing-roads.overpassql`: roads through each tram level crossing, with geometry | 2026-12-06 14:13 UTC |
| `halkapinar-yard-overpass.json` | `halkapinar-yard.overpassql`: tram tracks, platforms, switches and buffer stops around Halkapınar terminus and depot | 2026-12-06 16:57 UTC |

Re-run a query with
`curl --data-urlencode data@osm-2026-12-06/t2-tracks.overpassql https://overpass-api.de/api/interpreter`;
OSM changes over time, so a new response will differ. Checksums are in
[`osm-2026-12-06/SHA256SUMS`](osm-2026-12-06/SHA256SUMS).

`python3 scripts/izmir_osm_geometry.py` draws the İzmir track from these files,
draws the Halkapınar depot leads and stabling tracks from the yard file, and
places the three signalised crossings at their OSM intersections;
`--check` verifies that every platform is drawn at its OSM stop.
