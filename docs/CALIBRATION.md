# İzmir Konak Calibration

This page lists every source, access date and number used to calibrate the
İzmir Konak scenario against the operator's published traction energy, so a
reviewer can check each one. The calibrated model is in effect from `v0.2.0`;
`v0.1.0` is the uncalibrated reference.

## Sources

All sources were accessed on **5 December 2026**.

| # | Source | What is used | Checked value |
| --- | --- | --- | --- |
| S1 | İzmir Metro A.Ş., [Metro ve Tramvay Enerji Tüketimi](https://acikveri.bizizmir.com/tr/dataset/metro-ve-tramvay-enerji-tuketimi), resource `km_basina_cer_tuk.csv` (İzmir Açık Veri Portalı; metadata modified 2026-11-25) | Monthly traction (*cer*) energy per km, column `KONAK_TRAMVAYI` | See [Calibration target](#calibration-target) |
| S2 | İzmir Metro A.Ş., [Tramvay Hatları ve Bağlı İstasyonların Bilgileri](https://acikveri.bizizmir.com/en/dataset/izmir-tramvay-hatlari-ve-istasyonlari), `tramvay-konak-konumlar.csv` | Konak stop names and positions | 24 positions for 19 stops (six stops have a separate platform per direction); already the source of the map |
| S3 | İzmir Metro A.Ş., [İzmir Metrosu ve İzmir Tramvayı Duraklar Arası Mesafeler](https://acikveri.bizizmir.com/en/dataset/izmir-metro-tramvay-durak-mesafeleri), `tramvay-konak-durak-mesafeleri-sol.csv` and `-sag.csv` | Stop order and distance from each stop to the next, each direction | 12,341 m towards Fahrettin Altay (17 stops, Havagazı only in this direction), 12,196 m towards Halkapınar (18 stops, Alsancak Stadyumu and Üniversite only in this direction) |
| S4 | Railway Gazette International, [Izmir receives first tram](https://www.railwaygazette.com/izmir-receives-first-tram/43033.article), 22 August 2016 | Vehicle | Five-section low-floor tram, 32.2 m long, 2,650 mm wide, 285 passengers including 48 seated, eight 60 kW motors, 70 km/h maximum, restricted to 50 km/h in service, planned average commercial speed 24 km/h; 38 trams from Eurotem (Hyundai Rotem and Tüvasaş). It gives the Konak line as 12.9 km with 20 stops (before opening) and states no voltage, mass or on-board storage |
| S5 | T.C. Kalkınma Bakanlığı (2018), [Raylı Sistem Araçlarında Yerli Üretim Çalışma Grubu Raporu](https://www.sbb.gov.tr/wp-content/uploads/2020/04/RayliSistemAraclarindaYerliUretimCalismaGrubuRaporu.pdf), printed page 14 | Traction power | "38 adet 480 kW gücünde ROTEM aracı" (2016) |
| S6 | İzmir Metro A.Ş., [Güle güle kullan İzmir!](https://www.tramizmir.com/haberler/049dc644-322e-44ae-aec6-10770545824a), 24 March 2018 | Line and power supply | 12.8 km, 19 stops, 21 vehicles, 8 transformer buildings of which 2 at the depot, 803 catenary poles |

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

The stop order in the network configuration already matched S3 in both
directions: Havagazı is served only towards Fahrettin Altay, Alsancak
Stadyumu and Üniversite only towards Halkapınar. The platform-to-platform
distances did not:

| | Towards Fahrettin Altay | Towards Halkapınar |
| --- | ---: | ---: |
| S3 (official) | 12,341 m | 12,196 m |
| v0.1.0 model | 11,869 m (−3.8%) | 11,675 m (−4.3%) |
| Largest single-leg error in v0.1.0 | +48% (Güzelyalı → AASSM, 701 m against 474 m) | −32% (AASSM → Güzelyalı, 488 m against 720 m) |
| Calibrated model | 12,341 m | 12,196 m |

`python3 scripts/izmir_fit_geometry.py` moved each platform so that every leg
equals S3; approach detectors stay 160 m before their platforms and all other
positions move in proportion between neighbouring stops. Topology and the
drawn map are unchanged; the simulated cycle grows from 23,544 m to 24,537 m.
`--check` verifies the configuration against S3.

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
| Auxiliary power (non-summer mean) | 4.5 kW | **29.3 kW** | Fitted, see below |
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
storage (commit `3b70e9d`; about 17 min per case, 8 in parallel).
`python3 scripts/izmir_calibration_fit.py` fits

```text
E(m, a) = 150.71 + 38.872·m + 44.035·a − 0.0863·m·a + 0.0610·a²   [Wh/vkm; m in t, a in kW]
```

through the 12 cases; the largest residual is 6.2 Wh/vkm (0.2%). Results are
in [konak-calibration-fit.json](../data/izmir/konak-calibration-fit.json).

| Grid case (empty t, aux kW) | 0 kW | 30 kW | 60 kW |
| --- | ---: | ---: | ---: |
| 35 t | 1,514 | 2,792 | 4,197 |
| 40 t | 1,707 | 2,975 | 4,358 |
| 45 t | 1,899 | 3,161 | 4,525 |
| 50 t | 2,091 | 3,347 | 4,697 |

Simulated grid Wh/vkm, no storage, service day.

### Mass and auxiliary power are confounded

One energy figure cannot separate the two: each extra tonne adds about
39 Wh/vkm and each extra kilowatt of auxiliary load about 44 Wh/vkm, so about
0.9 kW of auxiliary power is worth one tonne. Every empty mass in the
plausible range reproduces the target with some auxiliary power:

| Empty mass | Auxiliary power for 3.04 kWh/km | Auxiliary range keeping 2.39–3.88 kWh/km |
| ---: | ---: | ---: |
| 35.0 t | 35.4 kW | 20.8 – 53.5 kW |
| 40.0 t | 31.4 kW | 16.5 – 49.8 kW |
| **42.5 t** | **29.3 kW** | 14.2 – 48.0 kW |
| 45.0 t | 27.3 kW | 12.0 – 46.1 kW |
| 50.0 t | 23.0 kW | 7.4 – 42.2 kW |

The model uses **42.5 t and 29.3 kW**: 42.5 t is the middle of the 35–50 t
range, a prior, not a measurement. Any pair on the line above fits the data
equally well. Over the whole plausible mass range the fitted auxiliary power
stays between 23 and 35 kW, a continuous mean over every service hour of
heating, ventilation, lighting, compressors and electronics on a 32 m tram,
and, because no line losses are modelled, of those losses as well.

**Residual.** The fitted point reproduces the 15-month mean by construction.
The model has no seasonal term, so its residual against single months equals
their spread: RMS 401 Wh/vkm (13%).

### Summer check (not fitted)

At 42.5 t, raising auxiliary power by **26.0 kW** (to 55.3 kW) raises the
simulated service-day energy from 3.04 to the observed summer mean of
4.22 kWh/km. The summer rise is therefore consistent with a constant extra
auxiliary load of that size. No published HVAC rating for this fleet was
found to confirm 26 kW; the check does not test mass.

## Checks with the calibrated vehicle

**Full service day.** With 42.5 t and 29.3 kW the model gives 3,037.0 Wh/vkm
over the service day with no storage (4,340 vehicle-km, commit `e5fa4b7`),
against the 3,040 target. With the configured flywheels it gives 2,635.1
Wh/vkm: an energy saving of 13.2%, with 15.1% instantaneous and 14.9% 15-min
peak reduction.

**Commercial speed (not fitted).** `node scripts/izmir-commercial-speed.mjs`
times every terminal-to-terminal trip, from departure to arrival, with
intermediate dwells and without terminal layovers. From 08:00 the model runs at
27.0 and 27.2 km/h over 120 min (19 trips per direction) and 26.0 and
26.1 km/h over 150 min (23 trips), against the 24 km/h planned before opening
(S4). The model is therefore 8–13% faster than planned. The planned figure is
not a measurement; neither the operator's actual timetable trip time nor its
dwell times were found. The mass and auxiliary fit does not depend on speed
directly, but a faster run means fewer auxiliary hours per vehicle-km, so if
the real line is slower, the fitted auxiliary power is slightly too high.

**Numerical checks** (morning-peak baseline, full table in
[RESULTS.md](RESULTS.md#sanity-checks)):

| Check | Target < 1% | Result |
| --- | --- | --- |
| Energy balance (grid + accepted regen = demand + flywheel losses + ΔE) | pass | residual ≤ 1.4·10⁻¹¹ kWh |
| Timestep 50 → 25 ms, Wh/vkm | pass | ≤ 0.02% |
| Timestep 50 → 25 ms, 15-min peak | pass | ≤ 0.11% |
| Timestep 50 → 25 ms, instantaneous peak | **fail** | 0.8–3.7% |
| Warm-up 10 → 20 min, same window, Wh/vkm | pass | 0.25–0.70% |
| Warm-up 10 → 20 min, same window, instantaneous peak | **fail** | 2.9–13.0% |

The service-day calibration runs exclude the first 10 min (05:50–06:00, trams
leaving their start positions). Energy per vehicle-km, the quantity that is
calibrated, meets every target. The instantaneous peak does not: it depends on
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
node scripts/izmir-calibration-grid.mjs --mass 35000,40000,45000,50000 --aux 0,30,60
python3 scripts/izmir_calibration_fit.py --json data/izmir/konak-calibration-fit.json
npm run benchmark:case -- --scenario izmir-konak --strategy none,reactive \
  --start-minute 350 --warmup-minutes 10 --window-minutes 1100
node scripts/izmir-commercial-speed.mjs --minutes 150
```

The grid takes about 35 min on 8 cores and can be resumed.
