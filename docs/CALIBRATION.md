# İzmir Konak Calibration

This page lists every source, access date and number used to calibrate the
İzmir Konak scenario against the operator's published traction energy, so a
reviewer can check each one. The calibrated model is in effect from `v0.2.0`;
`v0.1.0` is the uncalibrated reference.

## Sources

S1–S6 were accessed on **5 December 2026**, S7 on **6 December 2026**.

| # | Source | What is used | Checked value |
| --- | --- | --- | --- |
| S1 | İzmir Metro A.Ş., [Metro ve Tramvay Enerji Tüketimi](https://acikveri.bizizmir.com/tr/dataset/metro-ve-tramvay-enerji-tuketimi), resource `km_basina_cer_tuk.csv` (İzmir Açık Veri Portalı; metadata modified 2026-11-25) | Monthly traction (*cer*) energy per km, column `KONAK_TRAMVAYI` | See [Calibration target](#calibration-target) |
| S2 | İzmir Metro A.Ş., [Tramvay Hatları ve Bağlı İstasyonların Bilgileri](https://acikveri.bizizmir.com/en/dataset/izmir-tramvay-hatlari-ve-istasyonlari), `tramvay-konak-konumlar.csv` | Konak stop names and positions | 24 positions for 19 stops (Köprü, Sadıkbey, Göztepe, Güzelyalı and AASSM have a separate platform per direction) |
| S3 | İzmir Metro A.Ş., [İzmir Metrosu ve İzmir Tramvayı Duraklar Arası Mesafeler](https://acikveri.bizizmir.com/en/dataset/izmir-metro-tramvay-durak-mesafeleri), `tramvay-konak-durak-mesafeleri-sol.csv` and `-sag.csv` | Stop order and distance from each stop to the next, each direction | 12,341 m towards Fahrettin Altay (17 stops, Havagazı only in this direction), 12,196 m towards Halkapınar (18 stops, Alsancak Stadyumu and Üniversite only in this direction) |
| S4 | Railway Gazette International, [Izmir receives first tram](https://www.railwaygazette.com/izmir-receives-first-tram/43033.article), 22 August 2016 | Vehicle | Five-section low-floor tram, 32.2 m long, 2,650 mm wide, 285 passengers including 48 seated, eight 60 kW motors, 70 km/h maximum, restricted to 50 km/h in service, planned average commercial speed 24 km/h; 38 trams from Eurotem (Hyundai Rotem and Tüvasaş). It gives the Konak line as 12.9 km with 20 stops (before opening) and states no voltage, mass or on-board storage |
| S5 | T.C. Kalkınma Bakanlığı (2018), [Raylı Sistem Araçlarında Yerli Üretim Çalışma Grubu Raporu](https://www.sbb.gov.tr/wp-content/uploads/2020/04/RayliSistemAraclarindaYerliUretimCalismaGrubuRaporu.pdf), printed page 14 | Traction power | "38 adet 480 kW gücünde ROTEM aracı" (2016) |
| S6 | İzmir Metro A.Ş., [Güle güle kullan İzmir!](https://www.tramizmir.com/haberler/049dc644-322e-44ae-aec6-10770545824a), 24 March 2018 | Line and power supply | 12.8 km, 19 stops, 21 vehicles, 8 transformer buildings of which 2 at the depot, 803 catenary poles |
| S7 | OpenStreetMap contributors (ODbL), Overpass API extracts of the T2 route relations [12342706](https://www.openstreetmap.org/relation/12342706) and [12342705](https://www.openstreetmap.org/relation/12342705), accessed 6 December 2026 | Track alignment per direction, road crossings and traffic signals | See [Line geometry](#line-geometry); files in [data/izmir/osm-2026-12-06](../data/izmir/osm-2026-12-06/) |

The raw files of S1–S3 are stored byte-for-byte in
[data/izmir/raw-2026-12-05](../data/izmir/raw-2026-12-05/) with SHA-256
checksums ([data/izmir/README.md](../data/izmir/README.md)). The S6 page is
rendered by JavaScript; its text was read from the site's own API
(`https://metrotramapi.iztek.tr/api/v1/tramnews/049dc644-322e-44ae-aec6-10770545824a`).

**Not used.** The 750 V DC supply is the value already in the network
configuration (see [DATA_AND_ASSUMPTIONS.md](DATA_AND_ASSUMPTIONS.md)); none of
S4–S6 states it, and voltage does not enter the energy model. No source
publishes the vehicle mass. A figure of 43.1 t circulates in one secondary
article that could not be verified; it is not used. Data for the Antalya
variant of the Rotem tram, which has on-board storage, is not used.

## Calibration target

`python3 scripts/izmir_energy_target.py` reproduces these numbers from S1
([konak-energy-target.json](../data/izmir/konak-energy-target.json)).

| Quantity | Value |
| --- | ---: |
| Window | October 2024 – September 2026 (24 months) |
| Non-summer months used (October–May) | 15 |
| **Non-summer mean (fit target)** | **3.04 kWh/km** (SD 0.42) |
| Observed non-summer range | 2.39 – 3.88 kWh/km |
| Excluded: January 2025 | 1.38 kWh/km |
| Non-summer mean if January 2025 were kept | 2.94 kWh/km |
| Summer mean (June–September, 8 months; check only) | 4.22 kWh/km (3.60 – 4.86), +39% |

January 2025 is the lowest value in the line's history (the next lowest,
since July 2018, is 2.09) and 3.5 standard deviations below its non-summer
mean. It is treated as a data error and excluded from the fit.

### What is compared

- **Quantity.** S1 is "kilometre başına CER tüketimi": traction energy per
  km. The dataset does not say where it is metered. Its sister resource splits
  the operator's total into CER, AUX and W/S, so station auxiliaries and
  workshop loads are not in CER. The summer rise of 39% shows that on-board
  auxiliaries (air conditioning) are in CER.
- **Per vehicle-km.** Konak runs single five-section vehicles, so vehicle-km
  and train-km are the same.
- **Simulated quantity.** Grid energy per vehicle-km of the `none` strategy
  (no wayside storage, as on the real line): traction after drivetrain losses
  plus auxiliaries, less braking energy taken directly by other trams in the
  same section. Measured over a whole service day (06:00–24:20, after a
  10 min warm-up from 05:50) with the default fleet of 14 trams, because S1 is
  a monthly average over all service hours, not a peak hour.
- **Losses.** The model has no feeder, rail, rectifier or substation losses
  (see [ENERGY_MODEL.md](ENERGY_MODEL.md#not-yet-modelled)). If S1 is metered
  at the substations, these losses are in the target but not in the model, and
  the fitted auxiliary power and mass absorb them. No loss factor is added,
  because no source for one was found.
- **Not separable.** Passenger load comes from the model's synthetic demand
  (75 kg per passenger); depot movements inside the depot are not simulated.

## Line geometry

**Stop order and distances.** The stop order in the network configuration
matched S3 in both directions: Havagazı is served only towards Fahrettin
Altay, Alsancak Stadyumu and Üniversite only towards Halkapınar. The
platform-to-platform distances did not:

| | Towards Fahrettin Altay | Towards Halkapınar |
| --- | ---: | ---: |
| S3 (official) | 12,341 m | 12,196 m (12,379 m corrected, below) |
| v0.1.0 model | 11,869 m (−3.8%) | 11,675 m (−4.3%) |
| Largest single-leg error in v0.1.0 | +48% (Güzelyalı → AASSM, 701 m against 474 m) | −32% (AASSM → Güzelyalı, 488 m against 720 m) |
| Calibrated model | 12,341 m | 12,379 m |

`python3 scripts/izmir_fit_geometry.py` moves each platform so that every leg
equals S3; approach detectors stay 160 m before their platforms. The
simulated cycle grows from 23,544 m to 24,720 m. `--check` verifies the
configuration against S3.

**One official distance is wrong.** S3 gives Atatürk Spor Salonu → Alsancak
Gar (towards Halkapınar) as 374 m. The two stops are 552 m apart in a straight
line (S2), the OSM track between them is 576 m (S7), and S3 itself gives
557 m for the same stops in the other direction. The model uses 557 m. Every
other leg agrees with the OSM track within −2.5% to +3.9%, except three
curving legs towards Fahrettin Altay: Halkapınar → Havagazı (+7.7%), Alsancak
Gar → Atatürk Spor Salonu (+6.4%) and Atatürk Spor Salonu → Hocazade Camii
(+10.9%). S3 is kept for those.

**Track alignment.** v0.1.0 drew straight lines between stops and ran both
directions along one path. S7 shows that they differ in two places:

- In Alsancak the two directions use different streets for about 1.6 km, up
  to 278 m apart: towards Fahrettin Altay Halkapınar → Havagazı → Alsancak
  Gar; towards Halkapınar Alsancak Gar → Alsancak Stadyumu → Üniversite →
  Halkapınar. The model sent the Fahrettin Altay direction past Üniversite and
  Alsancak Stadyumu without stopping.
- From Karantina to Üçkuyular the two tracks run on opposite sides of the
  road, up to 46 m apart, and the model had them the wrong way round: trams
  towards Fahrettin Altay use the northern (coast-side) platforms, the "sol"
  platforms of S2.

`python3 scripts/izmir_osm_geometry.py` redraws each direction along its own
OSM route relation without changing any physical length or position: within
each stretch up to a platform, physical metres map linearly to drawn metres,
so every platform is drawn within 1 m of its OSM stop (`--check`). The drawn
track is resampled every 20 m. Telemetry checkpoints on a street their
direction does not use are removed. The Halkapınar depot is drawn as in OSM
(display only): stabling tracks beside the terminus, reached past the platform
ends over the yard loop; where trams enter and leave service is unchanged.
At each terminus the script also records where the four scissors switches
are, measured back from the stop along the track (`crossoverMeters`), and
the map uses them to draw the double-ended trams leaving from the other cab
and changing track there. The second platform is drawn wider apart than the
real tracks so two trams stay readable, so its junction is drawn longer
than the real scissors (at least five times its sideways offset) and ends
before the approach detector, 160 m out, where the platform is assigned. The engine still runs the reversal as a short loop
along the other platform track, so its distances are unchanged.

**Curves.** The engine takes curve speed limits from the drawn track (comfort
lateral acceleration 0.65 m/s²). With the real alignment trams slow for the
real curves, and the simulated commercial speed drops from 26–27 km/h to
about 24 km/h, the speed planned for the line (S4); see
[Checks](#checks-with-the-calibrated-vehicle).

**Signalised crossings.** The model has three signalised road crossings. Their
positions came from the schematic and were up to 560 m from the real
intersections; they are now at the OSM intersections, with the stop line
10 m before the first road centreline and the clearance point 10 m after the
last (an assumption: OSM has no stop lines). The zones are 31–61 m long
instead of 90–270 m.

| Crossing | Road crossed (S7) | Outbound (towards F. Altay) | Inbound |
| --- | --- | --- | --- |
| Gazi | Cumhuriyet Bulvarı | 418–429 m after Gazi Bulvarı | 421–432 m before Gazi Bulvarı |
| Konak | Konak junction (unnamed links) | 388–400 m after Konak İskele | 381–393 m before Konak İskele |
| Üçkuyular | Mustafa Kemal Sahil Bulvarı | 115–74 m before Üçkuyular | none: the inbound track crosses no signalised road here, so this approach was removed |

S7 shows traffic signals within 40 m of about 22 of the 42 places where
roads cross the T2 track. Only these three are modelled; the others are a
known limitation, and adding them would lower the commercial speed further.

**Gradient.** No official longitudinal profile of the Konak line was found;
the line stays level in the model. This is a known limitation: the line runs
along the waterfront, but any grade would change both traction and
regeneration.

## Vehicle

| Parameter | v0.1.0 | Calibrated | Basis |
| --- | ---: | ---: | --- |
| Length | 15 m | 32.2 m | S4 |
| Capacity | 110 | 285 | S4 |
| Traction power (also the electric-brake limit) | 240 kW | 480 kW | S4 (8 × 60 kW), S5 |
| Empty mass | 27.5 t | **42.5 t** | Fitted, see below |
| Auxiliary power (non-summer mean) | 4.5 kW | **30.7 kW** | Fitted, see below |
| Traction force | 32 kN | 57.2 kN | Reference × full-load mass ratio |
| Wheel brake force | 52 kN | 92.9 kN | Reference × full-load mass ratio |
| Track brake force (emergency) | 36 kN | 64.3 kN | Reference × full-load mass ratio |
| Drivetrain efficiency | 88% | 88% | Unchanged assumption |
| Regeneration conversion | 86% | 86% | Unchanged assumption |
| Section receptivity | 82% | 82% | Unchanged assumption |
| Running resistance | 1,100 N per 27.5 t + 32·v + 2.1·v² | same form | Unchanged assumption |
| Passenger mass | 75 kg | 75 kg | Unchanged assumption |
| Line speed limit | 40 km/h | 40 km/h | Unchanged; below the 50 km/h in-service limit of S4 |

Traction and brake forces are not published. They are the reference values
scaled by full-load mass (42.5 t + 285 × 75 kg = 63.9 t, against
27.5 t + 110 × 75 kg = 35.75 t for the reference tram, a factor of 1.787), so
force per tonne at full load is the same as for the reference tram: traction
0.90 m/s² before running resistance, service brake 1.45 m/s² and emergency
brakes 2.46 m/s², enough for the 1.25 and 2.4 m/s² targets. Empty, the
traction force allows 1.35 m/s², so the 1.15 m/s² acceleration limit applies
(reference tram: 1.16 m/s²). Without the scaling, a 42.5 t tram with the
reference 32 kN would reach only 0.75 m/s² empty and the brakes would miss
their targets. Efficiencies,
receptivity and running resistance are not published for this fleet and are
kept, so that only mass and auxiliary power are fitted.

## Fit

Free parameters: **empty mass** and **auxiliary power**, nothing else.
`node scripts/izmir-calibration-grid.mjs` ran 12 cases, empty mass
35/40/45/50 t × auxiliary power 0/30/60 kW, each a full service day with no
storage, on the OSM track geometry (commit `b16266f`; about 9 min per case,
8 in parallel). A first fit on the schematic track (commit `3b70e9d`) gave
29.3 kW at 42.5 t; the real curves change the service-day energy, so the fit
was repeated.
`python3 scripts/izmir_calibration_fit.py` fits

```text
E(m, a) = 147.35 + 37.633·m + 44.121·a − 0.1063·m·a + 0.0798·a²   [Wh/vkm; m in t, a in kW]
```

through the 12 cases; the largest residual is 5.6 Wh/vkm (0.2%). Results are
in [konak-calibration-fit.json](../data/izmir/konak-calibration-fit.json).

| Grid case (empty t, aux kW) | 0 kW | 30 kW | 60 kW |
| --- | ---: | ---: | ---: |
| 35 t | 1,466 | 2,743 | 4,181 |
| 40 t | 1,655 | 2,918 | 4,331 |
| 45 t | 1,841 | 3,095 | 4,486 |
| 50 t | 2,025 | 3,271 | 4,644 |

Simulated grid Wh/vkm, no storage, service day.

### Mass and auxiliary power are confounded

One energy figure cannot separate the two: each extra tonne adds about
34 Wh/vkm and each extra kilowatt of auxiliary load about 44 Wh/vkm (at the
fitted point), so about 0.8 kW of auxiliary power is worth one tonne. Every empty mass in the
plausible range reproduces the target with some auxiliary power:

| Empty mass | Auxiliary power for 3.04 kWh/km | Auxiliary range keeping 2.39–3.88 kWh/km |
| ---: | ---: | ---: |
| 35.0 t | 36.4 kW | 22.0 – 54.0 kW |
| 40.0 t | 32.7 kW | 17.9 – 50.7 kW |
| **42.5 t** | **30.7 kW** | 15.7 – 49.0 kW |
| 45.0 t | 28.8 kW | 13.6 – 47.3 kW |
| 50.0 t | 24.8 kW | 9.1 – 43.8 kW |

The model uses **42.5 t and 30.7 kW**: 42.5 t is the middle of the 35–50 t
range, a prior, not a measurement. Any pair on the line above fits the data
equally well. Over the whole plausible mass range the fitted auxiliary power
stays between 25 and 36 kW, a continuous mean over every service hour of
heating, ventilation, lighting, compressors and electronics on a 32 m tram,
and, because no line losses are modelled, of those losses as well.

**Residual.** The fitted point reproduces the 15-month mean by construction.
The model has no seasonal term, so its residual against single months equals
their spread: RMS 401 Wh/vkm (13%).

### Summer check (not fitted)

At 42.5 t, raising auxiliary power by **25.4 kW** (to 56.2 kW) raises the
simulated service-day energy from 3.04 to the observed summer mean of
4.22 kWh/km. The summer rise is therefore consistent with a constant extra
auxiliary load of that size. No published HVAC rating for this fleet was
found to confirm 25 kW; the check does not test mass.

## Checks with the calibrated vehicle

**Full service day.** With 42.5 t and 30.7 kW the model gives 3,038.0 Wh/vkm
over the service day with no storage (4,327 vehicle-km, commit `8c7a021`),
against the 3,040 target. With the configured flywheels it gives 2,704.5
Wh/vkm: an energy saving of 11.0%, with 26.9% instantaneous and 12.3% 15-min
peak reduction.

**Commercial speed (not fitted).** `node scripts/izmir-commercial-speed.mjs`
times every terminal-to-terminal trip, from departure to arrival, with
intermediate dwells and without terminal layovers. From 08:00 the model runs at
25.4 km/h towards Fahrettin Altay and 25.5 km/h towards Halkapınar over 120 min
(18 and 19 trips), and at 24.3 and 25.6 km/h over 150 min (22 and 23 trips),
against the 24 km/h planned before opening (S4). The model is 1–7% faster than
planned; on the schematic track it was 8–13% faster. The planned figure is not
a measurement; neither the operator's actual timetable trip time nor its dwell
times were found. The mass and auxiliary fit does not depend on speed
directly, but a faster run means fewer auxiliary hours per vehicle-km, so if
the real line is slower, the fitted auxiliary power is slightly too high.

**Numerical checks** (morning-peak baseline, commit `8c7a021`, full table in
[RESULTS.md](RESULTS.md#sanity-checks)):

| Check | Target < 1% | Result |
| --- | --- | --- |
| Energy balance (grid + accepted regen = demand + flywheel losses + ΔE) | pass | residual ≤ 2.2·10⁻¹¹ kWh |
| Timestep 50 → 25 ms, Wh/vkm | pass | ≤ 0.05% |
| Timestep 50 → 25 ms, 15-min peak | pass | ≤ 0.08% |
| Timestep 50 → 25 ms, instantaneous peak | **fail** | 0.0–1.5% |
| Warm-up 10 → 20 min, same window, Wh/vkm | **fail** | 1.1–1.7% |
| Warm-up 10 → 20 min, same window, 15-min peak | **fail** | 0.6–1.1% |
| Warm-up 10 → 20 min, same window, instantaneous peak | **fail** | 0.8–9.4% |

The service-day calibration runs exclude the first 10 min (05:50–06:00, trams
leaving their start positions); over the 1,100 min calibration window the
start-up has little weight. The 60 min benchmark window is more sensitive:
with a 20 min instead of a 10 min warm-up, energy per vehicle-km in the same
window rises by 1.1–1.7%, against 0.25–0.70% on the schematic track, so a
60 min result carries about that much start-up uncertainty. The relative
energy saving moves less (11.0% → 11.5%). The instantaneous peak depends on
how trams are phased. Peak results are therefore repeated over four fleet
phasings and reported as mean ± SD.

## Effect on the other networks

The vehicle profile is per network. The Nizhny networks have no `vehicle`
block and keep the reference tram: with the new core and the same inputs, all
30 Nizhny energy sweep rows are identical to `v0.1.0`.

## Reproduce

```bash
python3 scripts/izmir_energy_target.py --json data/izmir/konak-energy-target.json
python3 scripts/izmir_fit_geometry.py --check
python3 scripts/izmir_osm_geometry.py --check
node scripts/izmir-calibration-grid.mjs --mass 35000,40000,45000,50000 --aux 0,30,60
python3 scripts/izmir_calibration_fit.py --json data/izmir/konak-calibration-fit.json
npm run benchmark:case -- --scenario izmir-konak --strategy none,reactive \
  --start-minute 350 --warmup-minutes 10 --window-minutes 1100
node scripts/izmir-commercial-speed.mjs --minutes 150
```

The grid takes about 35 min on 8 cores and can be resumed.
