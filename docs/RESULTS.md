# Preliminary Results

Two sets of results from the deterministic C++/WebAssembly core:
[automation and safety](#part-1-automation-and-safety) (fault injection,
disturbance recovery, braking) and [energy](#part-2-energy) (the wayside
flywheel benchmark of [EXPERIMENTS.md](EXPERIMENTS.md) and its sensitivity
study). All numbers are simulator outputs. The safety results are simulator
checks, not certified signalling; the energy results compare strategies with
each other and are not measured savings for either operator (see
[Limitations](#limitations)).

## How to reproduce

```bash
git checkout main
npm ci                            # Node ≥ 22.13 (results produced with Node v24.19.0)
# Part 1: automation and safety
npm run automation:safety         # outputs/automation/safety-stress.csv, ~15 min on 8 cores
npm run automation:safety -- --ablation   # safety-stress-ablation.csv, each fault type alone, ~20 min
npm run automation:disturbance    # disturbance.csv and disturbance-series.json, ~10 min
npm run automation:braking        # braking.csv, seconds
# Part 2: energy
npm run benchmark:sweeps          # outputs/sweeps/results.csv, ~10 min, resumable
npm run benchmark:sanity          # outputs/sweeps/sanity.json and sanity.md, ~4 min
# İzmir calibration (target, geometry, mass × auxiliary grid, fit): see CALIBRATION.md
# Figures 1–7
python3 -m pip install pandas matplotlib
python3 scripts/plot_results.py   # docs/assets/results/fig*.png and .svg
```

Every row records `core_runtime` and `git_commit`, and the scripts stop if the
TypeScript fallback is used. The energy study, the disturbance study and the
braking study are deterministic, so they have no seeds and no
"mean ± std over seeds". The safety stress test injects faults at random times,
so it uses seeds; the seeds (1–8 per network, 0 for the fault-free reference)
are recorded in every row. The data behind this page is committed in
[assets/results](assets/results/): `safety-stress.csv`,
`safety-stress-ablation.csv`, `disturbance.csv`, `disturbance-series.json`,
`braking.csv`, `results.csv` and `izmir-baseline-grid-power.csv`.

One energy case on its own:

```bash
npm run benchmark:case -- --scenario izmir-konak --tram-count 12 --start-minute 1020 \
  --strategy reactive --csv outputs/my-cases.csv
```

Options: `--scenario`, `--tram-count`, `--start-minute`, `--warmup-minutes`,
`--window-minutes`, `--storage-scale` (multiplies every flywheel bank's power
and energy; 0 removes the banks), `--eta-scale` (multiplies charge and
discharge efficiency; a result above 1 is rejected), `--timestep-ms`,
`--strategy none|reactive|predictive` (repeatable or comma-separated),
`--csv`, `--json` (full schemaVersion 2 report) and
`--grid-power-sample-seconds`. Saving and peak reduction are always computed
against a no-storage run with exactly the same other parameters, with the
ΔE-corrected formulas in [EXPERIMENTS.md](EXPERIMENTS.md#energy-comparison).

## Part 1. Automation and safety

These studies add an independent safety oracle, fault and disturbance
injection hooks and two experiment switches (below), all off by default. They
run on the control logic after the liveness fixes described
[below](#liveness-gaps-found-and-fixed): an earlier run of the same stress test
found three gaps that needed an operator to clear, and all numbers on this page
come from the fixed logic (Nizhny `cddcca2`; İzmir, rerun with the calibrated
vehicle and geometry, `470c807`).

### Safety stress test

Each session runs 4 simulated hours from 07:00 with the configured fleet
(İzmir 14 trams, Nizhny Novgorod Routes 2 + 21 10 trams). After a 10 min
warm-up, faults arrive at random (exponential spacing, mean 60 s):

- **dropped detector**: all entry and clear observations of one signal are
  lost for 5–60 s;
- **duplicate entry**: the next entry observation of a signal is sent twice,
  and the owner's entry is sent again 1–20 s later;
- **wrong-tram clear**: a clear observation for an occupied crossing arrives
  with another tram's identity;
- **missing rear-clear**: clear observations of one signal are lost for
  30–120 s, against clearance timeouts of 25–115 s that scale with each
  crossing's configured length;
- **foreign switch request** (Nizhny only; İzmir has no switches): a switch
  reader reports a tram that is not there, or an operator requests the points.

Detector faults are injected where the browser layer hands observations to the
C++ core, so the core and its TypeScript mirror see exactly what a faulty
detector sends. On every 50 ms step an oracle checks, from vehicle positions
and track geometry rather than from the controllers' own bookkeeping:
collisions (a front inside the body ahead), front-to-front spacing below the
physical minimum of one tram body plus 7 m between the trams (0.5 m
tolerance; 22 m for the 15 m Nizhny trams, 39.2 m for the 32.2 m İzmir trams),
overtaking, more than one tram in a
junction conflict zone, a tram inside a crossing while road traffic has green
or amber, an entered tram grant under a road phase, and points moving while
locked or under a tram. A lock that lapses before its owner reaches the points
counts as released only if the owner could still stop short of them with the
service brake. The oracle's own tests plant each of these violations and check
that it is counted ([automation.test.mjs](../tests/automation.test.mjs)). It
also times how long trams wait at a junction or at points whose phase or owner
does not change, from the moment the first tram starts waiting.

| Network, 8 seeds × 4 h | Faults injected | Safety violations | Closest spacing, front to front (gap between bodies) | All-red latches per session | Longest recovered latch | Vehicle-km per session | On-time |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| İzmir Konak | 1,820 | **0** | 39.22 m (7.02 m) | 3–13 (fault-free 0) | 67–169 s (fault-free: none) | 1,122–1,135 (fault-free 1,135) | 92.5–97.0% (98.1%) |
| Nizhny Routes 2 + 21 | 1,837 | **0** | 25.55 m (10.55 m) | 15–24 (fault-free 8) | 73–155 s (fault-free 2 s) | 824–828 (fault-free 828) | 95.4–97.2% (97.2%) |

Every latch recovered by itself, and no junction or points were blocked at the
end of any session. The longest wait at a junction was 108–287 s on İzmir and
53–140 s on Nizhny (fault-free 63 s and 51 s); the longest wait at points was
32–60 s, the lapse time of a phantom approach lock. The İzmir rows use the
calibrated vehicle and geometry (`470c807`); the Nizhny rows are identical to
v0.1.0 (`cddcca2`). On İzmir, 6 of the 8 faulted seeds wait at most 126 s at a
junction, but seeds 4 and 7 wait 287 s once, which recovers by itself. The
oracle does not record where; v0.1.0 had at most 134 s.

Each fault type alone (3 seeds × 4 h per type and network):

| Fault type | İzmir Konak | Nizhny Routes 2 + 21 |
| --- | --- | --- |
| Duplicate entry | no effect: identical to the fault-free run | no effect: identical to the fault-free run |
| Wrong-tram clear | no effect: identical to the fault-free run | no effect: identical to the fault-free run |
| Missing rear-clear | latches 26–46 (fault-free 0), longest 203–376 s; vehicle-km −2.3 to −3.5% | latches 44–57 (fault-free 8), longest 233–343 s; vehicle-km −1.2 to −3.6% |
| Dropped detector | 0–1 latches, longest 24 s; no service effect | 1–4 more latches, longest 50 s; vehicle-km 0.0 to +0.5% |
| Foreign switch request | not applicable | no service effect: each phantom approach lock lapses after 60 s |

In all 45 sessions (about 9,900 faults over 172 faulted simulated hours plus
two fault-free references) the oracle found **no safety violation**: no
collision, overtaking, conflict-zone or crossing violation, exposed grant or
points moved while locked. The closest spacing was 38.82 m front to front
(missing rear-clear on İzmir), so the bodies of the two 32.2 m trams were still
6.6 m apart. The 39.2 m limit is itself a front-to-front distance (a 32.2 m
body plus a 7 m gap), and 38.82 m is within the oracle's 0.5 m tolerance of
it; on Nizhny the closest was 24.07 m against 22 m. Duplicate entries and
wrong-tram clears are rejected by the core outright. A missing rear-clear
latches all-red, as specified, and the crossing reopens once the clear is
observed; in seed 1 on each network one such latch was still open when the
4 h session ended. A lost entry is re-reported from the owner's odometer once
the detector works again, so a dropped detector costs at most a short latch.

#### Liveness gaps found and fixed

The first run of this stress test (`a034f20`) found three **liveness gaps**.
They were fail-safe, since every affected movement stayed at red, but none
recovered without an operator:

1. **Stale crossing grant.** When the entry of the tram holding a crossing grant
   was lost while it passed, the crossing stayed reserved for a tram that had
   gone (dropped detector: Nizhny vehicle-km −66 to −92%, İzmir −75% in one
   seed). The browser now records the owner's passage from its odometer and
   re-reports the entry, and the rear clear once the odometer puts the rear past
   the crossing. The core still requires an entry before any clear.
2. **Stale switch lock.** A spurious switch request locked the points for a
   tram that was not coming, and the Nizhny network deadlocked (foreign switch
   request: vehicle-km −91 to −93%). An approach lock now lapses after 60 s
   while its owner is not past, over or within braking distance of the points.
   The lapse never moves the points, and passage itself needs the lock.
3. **No keep-clear check.** Even without faults, an İzmir tram queueing for the
   full Fahrettin Altay terminal stopped inside the Üçkuyular road crossing and
   latched it all-red until the terminal freed up. A tram now enters a crossing
   only if it can clear it, past a stopped leader or into a terminal with a free
   platform. While it waits at the stop line it gives back any grant, and a
   grant goes only to the first tram in line on its approach.

In the same run the 25 s clearance timeout also expired about 30 times per hour
in normal service on İzmir, mostly at Konak and Gazi, and 89 times in 4 h on
Nizhny: several configured crossing zones are 90–270 m long, which a tram
approaching the stop beyond them cannot clear in 25 s. The timeout now scales
with the zone (at least 25 s, otherwise the zone plus one tram length at
2.5 m/s). The fault-free İzmir run now has no latch at all; the fault-free
Nizhny run has 8, each cleared within 2.3 s by a tram crossing slightly slower
than 2.5 m/s.

### Disturbance recovery

İzmir, configured fleet of 14 trams, evening peak (planned headway 4.6 min).
Service starts at 16:30; after a 70 min warm-up one tram is held at Konak
İskele (towards Fahrettin Altay) for 2, 5 or 10 min, or 250 extra passengers
arrive there, and the run continues for 105 min, all inside one timetable
window. Regulation means terminal holding (timetable slots and interval holds
at the terminals) plus en-route interval restoration (speed reduction when a
tram closes on its leader). Both are switched off through two experiment
switches, `terminalHolding` and `intervalRestoration`, which do not relax
separation: the 30 m safety headway, the no-passing lock and signal protection
stay active. The engine's older `collisionAvoidance=false` would also lower the
safety headway to the physical minimum, so it is not used. Every run is
checked by the safety oracle: **0 violations** in all 14 runs, closest spacing
39.24 m front to front (39.2 m minimum for the 32.2 m İzmir tram). These runs
use the calibrated vehicle (285 passengers) and geometry (`121af19`).

Headways come from the exact departure times of every stop. Recovery time runs
from the start of the disturbance to the moment after which, until the end of
the run, the 10-min rolling headway CV stays within 0.10 of the undisturbed run
with the same regulation (headway spread within 10% of the mean headway) and the
10-min rolling on-time share stays within 10% of it. Back on pattern uses the
stricter |ΔCV| ≤ 0.01. A band of 10% *of* the CV cannot be used, because the
regulated line runs at CV ≈ 0.001, where that band is narrower than rounding.

Undisturbed, 17:40–19:25:

| Regulation | Headway CV | Mean \|headway − planned\| | Longest gap | Busiest-stop wait | On-time |
| --- | ---: | ---: | ---: | ---: | ---: |
| On | 0.000 | 0 s | 276 s | 430 s | 100% |
| Terminal holding off | 0.071 | 43 s | 308 s | 390 s | 100% |
| Interval restoration off | 0.000 | 0 s | 277 s | 432 s | 100% |
| Off | 0.840 | 163 s | 725 s | 849 s | 85.7% |

Disturbed, compared with the undisturbed run of the same regulation:

| Disturbance | Regulation | Recovery | Back on pattern | Longest gap | Shortest headway | Wait change | Left behind |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Hold 2 min | on | 23 min | 65 min | 392 s | 171 s | +13 s | 0 |
| Hold 2 min | off | not within 105 min | not reached | 844 s | 6 s | +116 s | 0 |
| Hold 5 min | on | 60 min | 73 min | 586 s | 112 s | +46 s | 0 |
| Hold 5 min | off | not within 105 min | not reached | 1,081 s | 1 s | +428 s | 0 |
| Hold 5 min | terminal holding off | not within 105 min | not reached | 544 s | 103 s | +185 s | 0 |
| Hold 5 min | interval restoration off | 29 min | 54 min | 589 s | 27 s | +40 s | 0 |
| Hold 10 min | on | 69 min | not reached | 914 s | 67 s | +205 s | 0 |
| Hold 10 min | off | not within 105 min | not reached | 1,491 s | 3 s | +1,013 s | 0 |
| 250-passenger surge | on | 48 min | 62 min | 364 s | 206 s | +198 s | +1 |
| 250-passenger surge | off | not within 105 min | not reached | 844 s | 2 s | +547 s | +41 |

v0.1.0, with the 15 m, 110-passenger reference tram, recovered from the same
holds in 48, 57 and 60 min and absorbed the surge without leaving the band; the
calibrated trams carry 285 passengers, so far fewer are left behind.

- **Regulation keeps the line regular.** With regulation on, the undisturbed
  line runs exactly to the planned 4.6 min headway (CV 0.000). With it off, the
  line bunches by itself (CV 0.84), trams leave stops as little as 9 s apart,
  and the busiest-stop wait is 2.0 times longer.
- **A hold is absorbed within about one cycle.** With regulation on, a 2, 5 or
  10 min hold is back within the recovery band after 23, 60 and 69 min. The
  2 and 5 min holds are back on the exact pattern after 65 and 73 min, about
  one round trip; after the 10 min hold the line is within the band but not yet
  on the exact pattern when the run ends. No passenger is left behind. With
  regulation off, the line does not recover from any hold within 105 min, and
  the gaps grow to 14, 18 and 25 min.
- **Terminal holding does the recovery; interval restoration slows it.** With
  terminal holding off, a 5 min hold never recovers. With interval restoration
  off, it recovers in 29 min instead of 60 min, because restoration slows the
  trams closing up behind the gap and spreads the delay over more of them; the
  price is closer bunching on the way (shortest headway 27 s against 112 s).
- **A passenger surge** costs waiting time (+198 s at the busiest stop) and
  leaves the band for a while: the longer dwells of a crowded stop (up to the
  45 s maximum) push the headways out, and regulation brings them back within
  48 min. Only one passenger is left behind with regulation on, 41 with it off.
- **On-time share is a weak metric here.** It counts trams more than 60 s late
  on their interval; on a bunched line only the platoon leaders count, so it
  stays at 85.7% while the headway CV rises from 0.84 to 1.38 after a 10 min
  hold. The headway CV and the gaps are the informative measures.

![Headway deviation after a 5-minute hold, regulation on and off](assets/results/fig5_disturbance_recovery.png)

**Figure 5.** Mean absolute deviation of stop headways from the planned 4.6 min
(10-min rolling) after one tram is held 5 min at Konak İskele, with regulation
on and off; dotted lines are the undisturbed runs. With regulation on, the
undisturbed line deviates by 0 s and the held line returns to it after about an
hour; with regulation off, the undisturbed line is itself bunched and the hold
makes it worse. Calibrated İzmir vehicle and geometry.

![Recovery time against hold length](assets/results/fig6_recovery_vs_size.png)

**Figure 6.** Recovery time against the length of the hold, with regulation on
(solid; dotted: back on the exact headway pattern) and off. Crosses at the
horizon mark runs that did not recover within 105 min; with regulation off
no hold recovers. Calibrated İzmir vehicle and geometry.

### Braking

Stopping distance of the two vehicle models (the 15 m reference tram used on
Nizhny and the calibrated 32.2 m İzmir tram) on level track, from steady
cruise to standstill, computed by the C++ vehicle authority at the 50 ms
control step.
No driver or system reaction time is included. The service brake tracks a zero
target with a 1.4 s time constant below 1.75 m/s, so the stop is counted at
0.1 m/s (at most 0.14 m before rest).

| Initial speed | Service brake | Emergency brake | Time to stop (service / emergency) | Closed-form check (service / emergency) |
| ---: | ---: | ---: | ---: | ---: |
| 20 km/h | 17.0 m | 7.6 m | 7.7 / 2.5 s | 16.1 / 7.7 m |
| 40 km/h | 57.8 m | 28.1 m | 12.1 / 4.9 s | 57.0 / 28.4 m |
| 50 km/h | 87.4 m | 43.2 m | 14.4 / 6.0 s | 86.7 / 43.5 m |
| 70 km/h | 165.2 m | 82.9 m | 18.8 / 8.3 s | 164.6 / 83.4 m |

- **Limits hold.** The deceleration never exceeds 1.25 m/s² (service) or
  2.4 m/s² (emergency), and its build-up never exceeds the 0.9 m/s³ comfort
  jerk (service) or 5 m/s³ (emergency, when the track brakes apply), in all 32
  cases (2 vehicles × 2 loads × 2 modes × 4 speeds). The table holds for both
  vehicles: the distances are identical.
- **Load and vehicle do not change the distance.** The model commands a
  deceleration, and the brakes reach it at both loads. A full reference tram
  (110 passengers, 35.75 t) needs 43.2 kN of the 52 kN service brake and, in
  an emergency, 84.4 kN of the 88 kN wheel and track brakes (96%); empty, 33.2
  and 64.9 kN. A full İzmir tram (285 passengers, 63.9 t) needs 77.2 kN of
  92.9 kN and 150.7 kN of 157.2 kN (96%); empty (42.5 t), 51.4 and 100.3 kN.
  Its brake forces are not published and are scaled from the reference tram by
  full-load mass ([CALIBRATION.md](CALIBRATION.md#vehicle)), so it uses the
  same share of them. Load therefore changes how much of the brake force is
  used, not the stopping distance.
- **The closed-form check** (jerk-limited ramp to constant deceleration) agrees
  within 1 m; service braking is slightly longer because of the speed-tracking
  tail.
- The line speed limit is 40 km/h by default; 50 and 70 km/h are vehicle-model
  cases. Stops in service are planned on a gentler 0.72 m/s² approach envelope,
  so these service distances are the vehicle's capability, not its normal stop.

![Stopping distance against initial speed](assets/results/fig7_stopping_distance.png)

**Figure 7.** Stopping distance of the reference tram against initial speed
for service and emergency braking; filled markers empty, open markers full
(110 passengers), which coincide. The İzmir tram gives the same distances.

## Part 2. Energy

The İzmir model is calibrated against the operator's published traction energy
per vehicle-km ([CALIBRATION.md](CALIBRATION.md)): it now runs the Hyundai
Rotem vehicle (32.2 m, 285 passengers, 480 kW, 42.5 t empty, 29.3 kW
auxiliary) on line geometry fitted to the official stop distances. The Nizhny
networks keep the reference 15 m vehicle; their results are unchanged from
v0.1.0 (all 30 sweep rows identical).

### İzmir before and after calibration

Baseline case (14 trams, 08:10–09:10, configured storage), v0.1.0 against this
version. The instantaneous peak reduction depends on how the fleet happens to
be phased (see [Sanity checks](#sanity-checks)), so it is also given as the
mean ± SD and range over four fleet phasings (warm-up 10, 15, 20 and 25 min
over the same window).

| Metric | v0.1.0 (reference vehicle) | Calibrated |
| --- | ---: | ---: |
| No storage, Wh/vkm | 1,349.3 | 2,763.2 |
| Reactive flywheels, Wh/vkm | 1,052.5 | 2,379.0 |
| Energy saving | 22.0% | 13.9% (13.6 ± 0.4%) |
| Energy saving, kWh/vkm | 0.297 | 0.384 |
| 15-min peak reduction | 22.6% | 14.9% (14.0 ± 0.7%) |
| Instantaneous peak reduction | 12.4% | 17.7% (21.3 ± 3.0%, 17.7–25.1%) |
| No-storage peak / 15-min peak, kW | 1,500.7 / 440.6 | 2,643.5 / 918.6 |
| Full service day, no storage, Wh/vkm | not run | 3,037.0 (operator 3,040) |

- **Energy per vehicle-km doubles.** The calibrated tram is 1.55 times as heavy
  empty and its auxiliary load is 6.5 times larger. The full service day
  (06:00–00:20, no storage) now gives 3,037 Wh/vkm against the operator's
  3,040 (non-summer mean, Oct 2024–Sep 2026); the morning-peak hour is lower
  (2,763) because the line runs at its shortest headway, with the most direct
  reuse of braking energy between trams.
- **The relative saving falls, the absolute saving rises.** The auxiliary load
  is drawn all the time and storage cannot reduce it, so it dilutes the
  percentage: 22.0% becomes 13.9%. Per vehicle-km the flywheels save more than
  before (0.384 against 0.297 kWh/vkm), because heavier trams brake with more
  energy.
- **The instantaneous peak reduction rises** from 12.4% to 17.7%, and to 21.3%
  on average over four phasings. It is the least robust number in this table.
- Over the full service day the reactive flywheels save 13.2% (2,635.1
  Wh/vkm), with 15.1% instantaneous and 14.9% 15-min peak reduction.

### Baseline

Each network's default fleet, service from 08:00, 10 min warm-up, 60 min
measured window, configured storage, 50 ms step. The Nizhny rows reproduce
v0.1.0 exactly.

| Network, fleet | Strategy | Grid Wh/vkm | Energy saving | Peak kW | Peak reduction | 15-min peak kW | 15-min peak reduction | On-time | Interventions |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| İzmir Konak, 14 | none | 2763.2 | — | 2643.5 | — | 918.6 | — | 92.9% | 0 |
| İzmir Konak, 14 | reactive | 2379.0 | 13.9% | 2175.9 | 17.7% | 781.8 | 14.9% | 92.9% | 0 |
| İzmir Konak, 14 | predictive | 2377.8 | 13.9% | 2092.0 | 20.9% | 781.0 | 15.0% | 92.9% | 182 |
| Nizhny Route 2, 10 | none | 1353.2 | — | 1487.2 | — | 367.5 | — | 91.2% | 0 |
| Nizhny Route 2, 10 | reactive | 1029.9 | 23.9% | 949.3 | 36.2% | 277.7 | 24.5% | 91.2% | 0 |
| Nizhny Route 2, 10 | predictive | 1029.9 | 23.9% | 949.3 | 36.2% | 277.7 | 24.5% | 91.2% | 0 |
| Nizhny Routes 2+21, 10 | none | 1507.2 | — | 1216.4 | — | 407.6 | — | 90.0% | 0 |
| Nizhny Routes 2+21, 10 | reactive | 1158.7 | 23.1% | 1110.5 | 8.7% | 309.1 | 24.2% | 90.0% | 0 |
| Nizhny Routes 2+21, 10 | predictive | 1158.7 | 23.1% | 1110.5 | 8.7% | 309.1 | 24.2% | 90.0% | 0 |

Peak kW is the highest network grid power at any single 50 ms step of the
window. 15-min peak kW is the highest mean network grid power over any 15 min
interval inside the window, from the core's per-step grid-energy integral
(metered supply, no ΔE correction); 15 min is a common averaging interval
for billed demand. On-time is the time mean of the share of in-service trams within ±60 s of
their interval (`onTimePercent`), sampled every 60 s without disturbing the run.
On Nizhny the predictive rows are identical to the reactive ones: its traction
guidance never intervenes there. On the calibrated İzmir line it intervenes 182
times in the hour and differs from reactive only in the instantaneous peak, by
less than the spread between fleet phasings (see
[Predictive against reactive](#sensitivity)).

### Sensitivity

One factor at a time around the baseline, plus fleet phasings for the İzmir
storage sizes; 34 distinct cases × 3 strategies.

- **Time of day** (06:00, 08:00, 12:00, 17:00, 21:00). Reactive energy saving
  ranges from 8.3% to 13.9% on İzmir, 23.8% to 24.3% on Nizhny Route 2 and
  21.5% to 23.1% on Nizhny 2+21, while its peak reduction ranges more widely:
  13.2% to 21.4%, 17.4% to 36.2% and 8.7% to 30.5%. On İzmir the saving is
  lowest early and late (10.0% at 06:00, 8.3% at 21:00), when fewer trams
  run, each vehicle-km carries more auxiliary energy and there is less braking
  energy per hour to store.
- **Fleet size** (İzmir, 8–16 trams). Reactive saving is 14.7%, 12.9%, 13.1%,
  13.9% and 13.1% with 8, 10, 12, 14 and 16 trams, with no clear trend once
  more than 8 trams run; peak reduction varies non-monotonically between 14.8%
  and 25.8%. From 14 trams on the terminal headway stays at 4.6 min: the
  timetable, not the fleet, sets it.
- **Storage size** (İzmir, 0, 0.5, 1.0, 1.5 × the configured banks, each over
  four fleet phasings). Reactive saving rises from 0% to 11.0 ± 0.4%,
  13.6 ± 0.4% and 13.9 ± 0.4%, with strongly diminishing returns beyond the
  configured size. The instantaneous peak reduction is 15.0 ± 1.6%,
  21.3 ± 3.0% and 19.8 ± 4.3%: the 1.0× and 1.5× values overlap within the
  phasing spread, and in the baseline phasing both are exactly 17.7%. The
  reactive rule only discharges above a fixed per-section grid setpoint (24%
  of substation rating, at most 420 kW), so beyond the configured size the peak
  is set by the dispatch rule, not by the stored energy.
- **Efficiency** (İzmir, η scale 0.9, 0.95, 1.0 of the nominal 0.95 per
  direction, i.e. η = 0.855, 0.9025, 0.95). Reactive saving is 11.5%, 12.7% and
  13.9%; the peak reduction does not change (17.7%).
- **15-min rolling-average peak.** Averaged over 15 minutes, the reactive
  peak reduction follows the energy saving rather than the single-step peak:
  8.3–15.6% across time of day and fleet size on İzmir, 17.2–24.8% on the
  Nizhny networks, and 11.5 ± 0.4%, 14.0 ± 0.7% and 14.4 ± 0.6% at 0.5×, 1.0×
  and 1.5× İzmir storage. Over 15 minutes the flywheels lower grid draw by
  reusing braking energy, and a bank of 0.5 kWh modules is far too small to
  shift demand between intervals.
- **Fleet phasing.** Starting the same fleet 5–15 min earlier, with the
  measured window fixed at 08:10–09:10, changes the no-storage İzmir peak from
  2,643 to 2,988 kW (13%) while Wh/vkm moves by at most 1.3%. Energy saving
  and the 15-min peak reduction vary by under ±1 point between phasings; the
  instantaneous peak reduction varies by ±3 to ±4 points.
- **Predictive against reactive.** The predictive strategy is the reactive
  flywheel logic plus one traction-guidance rule: when a section draws more
  than its grid setpoint, accelerating trams are limited. On Nizhny the
  flywheels hold each section at that setpoint and the rule never acts. On the
  calibrated İzmir line the trams draw more, and with storage installed it
  acts 5 to 507 times per hour. Its energy saving and 15-min peak reduction
  stay within 0.13 and 0.21 points of reactive in every case. Its instantaneous peak
  reduction at the configured size is 23.1 ± 3.0% against 21.3 ± 3.0% for
  reactive over the four phasings, and it is lower than reactive in one of
  them (20.5% against 21.2%): the difference is within the phasing spread. With
  no storage it acts 879 times, cuts the instantaneous peak by 14.3% and grid
  energy by 1.3%, but the 15-min peak only by 1.1%, and the on-time share falls
  from 92.9% to 90.8%. The predictive strategy therefore provides no clear
  benefit over reactive flywheels.
- **Service.** Reactive storage does not change any service metric:
  trajectories, vehicle-km, on-time share and waits are identical to the
  no-storage run in every case. The predictive guidance changes the İzmir
  trajectories slightly (vehicle-km within 0.1%, on-time share within
  1.3 points with storage).

### Sanity checks

İzmir baseline (calibrated vehicle), all strategies. Target < 1% for each
item. Regenerate with `npm run benchmark:sanity`.

| Check | Result | Detail |
| --- | --- | --- |
| 1. Energy balance: grid + accepted regen = vehicle demand + flywheel losses + ΔE | pass | Residual ≤ 1.4·10⁻¹¹ kWh (≤ 1.3·10⁻¹² %) for all three strategies |
| 2. Timestep 50 ms → 25 ms | **fail** (peak only) | Wh/vkm ≤ 0.02%, 15-min peak ≤ 0.11%, but peak +1.5% (no storage 2643.5 → 2682.3 kW), −0.8% (reactive) and +3.7% (predictive); saving 13.9% → 13.9%, peak reduction 17.7% → 19.5% (reactive) |
| 3a. Warm-up 10 → 20 min (window moves to 08:20–09:20) | **fail** | Wh/vkm +1.1 to +1.9%; no-storage and reactive peak and every 15-min peak unchanged; saving 13.9% → 14.6% |
| 3b. Warm-up 10 → 20 min, same 08:10–09:10 window | **fail** | Wh/vkm −0.7 to +0.3% (within target), but peak +13.0% (no storage 2643.5 → 2988.0 kW), +2.9% (reactive), +4.7% (predictive); peak reduction 17.7% → 25.1% (reactive) |
| 3b. Same comparison, 15-min peak | **fail** (narrowly) | 15-min peak −0.75% (no storage 918.6 → 911.7 kW), +1.2% (reactive 781.8 → 791.0 kW); 15-min peak reduction 14.9% → 13.2% |

What these mean:

1. The closure is an identity of the core's bookkeeping. It shows that no
   energy is lost or created between the vehicle, section and flywheel
   counters. It does not validate the physical model.
2. The 50 ms step is converged for energy and the 15-min peak. The
   instantaneous peak moves by up to 3.7% at 25 ms (1.0–1.2% in v0.1.0): as a
   single-step maximum it depends on exactly when trams accelerate together,
   and the calibrated trams draw up to 480 kW each instead of 240 kW.
3. Energy per vehicle-km is robust to the warm-up: in 3a the extra 1–2% comes
   from measuring a later hour, and with the window held fixed (3b) the change
   is under 1%. The **instantaneous peak is not**: starting the fleet 10
   minutes earlier changes how trams are phased when they accelerate together.
   In this one comparison the no-storage peak moved by 13% and the reactive
   peak reduction by 7.4 points. This is why the storage sweep is repeated over
   four phasings and the peak reduction is quoted as mean ± SD (21.3 ± 3.0% at
   the configured size): differences of a few points between strategies or
   cases are not significant. The 15-min peak moves by about 1% and its
   reduction by 1.7 points, so it is the more robust peak metric.

Grid energy per vehicle-km against published values. The operator figure is
İzmir Metro A.Ş.'s monthly traction energy per vehicle-km for the Konak line,
non-summer months Oct 2024–Sep 2026 without Jan 2025 (n = 15, range
2.39–3.88 kWh/km; [CALIBRATION.md](CALIBRATION.md#calibration-target)). It
covers the full service day with no storage, so only the first row is a like-
for-like comparison; it is the calibration target, not an independent
validation.

| Network | Case | Simulated Wh/vkm | Published reference |
| --- | --- | ---: | --- |
| İzmir Konak | full service day, none | 3037.0 | 3040 (operator, non-summer mean) |
| İzmir Konak | 08:10–09:10, none | 2763.2 | — |
| İzmir Konak | 08:10–09:10, reactive | 2379.0 | — (no storage installed) |
| İzmir Konak | 08:10–09:10, predictive | 2377.8 | — (no storage installed) |

### Energy figures

Each figure is also available as SVG next to the PNG.

![Grid-energy saving and peak reduction by network](assets/results/fig1_savings_by_network.png)

**Figure 1.** Grid-energy saving, 15-min peak reduction (highest 15 min mean
grid power) and instantaneous peak reduction (highest 50 ms grid power) of
reactive flywheels against no storage, baseline case on each network (İzmir
with the calibrated vehicle). The 15-min peak falls about as much as energy;
the instantaneous peak reduction varies from 8.7% to 36.2% between networks.
İzmir saves a smaller share than Nizhny mainly because its auxiliary load,
which storage cannot reduce, is a much larger part of its energy.²

![İzmir network grid power with and without flywheels](assets/results/fig2_izmir_grid_power.png)

**Figure 2.** İzmir network grid power over the 08:10–09:10 measured window
(a) and a 5 min zoom around the no-storage peak (b), with and without reactive
flywheels; curves are 1 s samples, horizontal lines are each run's window peak
recorded at the 50 ms step.

![Energy saving against İzmir fleet size](assets/results/fig3_sensitivity_fleet.png)

**Figure 3.** Grid-energy saving against İzmir fleet size, with the measured
mean terminal headway under each fleet size; from 14 trams on the timetable,
not the fleet, sets the headway.²

![Energy saving and peak reduction against İzmir storage size](assets/results/fig4_storage_size.png)

**Figure 4.** Reactive grid-energy saving, 15-min peak reduction and
instantaneous peak reduction on İzmir against flywheel storage size, as a
multiple of the configured banks (power and energy scaled together). Markers
are the mean over four fleet phasings, error bars their range. Energy saving
and the 15-min peak reduction rise together and level off above the
configured size (13.6% and 14.0% at 1×, 13.9% and 14.4% at 1.5×). The
instantaneous peak reduction scatters by several points between phasings and
does not grow beyond 1×: the fixed per-section discharge setpoint, not the
stored energy, limits how far short demand spikes are shaved.²

² The rule-based predictive variant is within the phasing spread of reactive
in these cases (see [Sensitivity](#sensitivity)), so it is not drawn.

## Automation ↔ energy link

The two parts meet in the speed profile. Automatic train operation decides how
hard each tram accelerates, how fast it cruises, when it coasts and how long it
dwells; the flywheel dispatch decides when braking energy is stored and when it
is returned to the line. Today they are separate rules: the speed profile only
follows the timetable and the regulation holds, and the dispatch only follows
each section's grid setpoint. The results show what that separation costs. The
instantaneous peak is fixed by the setpoint, not by the storage size; the
energy left to win is mostly rejected braking energy and flywheel losses, which
depend on when trams brake and accelerate relative to each other; and every
change to a speed profile or dwell also moves headways and punctuality, which
regulation restores only over a full cycle. Treated as one multi-objective
problem, with speed profiles (ATO) and flywheel dispatch as joint decision
variables and energy, instantaneous and 15-min peak power and punctuality as
objectives, an NSGA-II/III search can show the trade-offs among the three
that the current separate rules cannot reach. The safety oracle and the
disturbance study above are the constraints and test cases such an optimiser
would have to pass before hardware-in-the-loop (HIL) verification.

## Limitations

Automation and safety:

- **Simulator checks, not certified signalling.** The oracle is independent of
  the controllers' bookkeeping but uses the same geometry and detector model.
  Faults are injected where observations enter the core; there is no detector
  physics, communication delay, message loss between subsystems or safety
  integrity (SIL) analysis. Finding no violation in 172 faulted hours is
  evidence, not proof: formal verification is out of scope.
- **Liveness is tested, not proven.** The three gaps of the first run are fixed
  and no session now needs an operator, but these are the fault types and
  seeds that were run. The 60 s approach-lock lapse, the 2.5 m/s crossing
  traversal speed and the keep-clear distances are design assumptions, and
  several configured crossing zones (90–270 m) are much longer than a real
  road crossing.
- **Narrow disturbance scope.** One network (İzmir), one timetable window (the
  evening peak), one stop and one fleet size. The regulation-off reference is
  itself unstable, and the on-time share does not reflect bunching.
- **Braking on level track only**, without reaction time, adhesion limits (wet
  rail) or gradients. A full tram uses 96% of the available emergency brake
  force on level track, so a downgrade would exceed it; that case is not
  tested. The jump in deceleration at the instant of standstill is not jerk
  limited.

Energy:

- **Calibrated on one number.** The İzmir vehicle mass and auxiliary power
  are fitted to the operator's mean traction energy per vehicle-km, so the
  model reproduces that mean by construction; it is not an independent
  validation. One energy figure cannot separate mass from auxiliary power:
  any empty mass from 35 to 50 t fits with 35.4 to 23.0 kW, and the observed
  monthly range (2.39–3.88 kWh/km) allows 7–54 kW
  ([CALIBRATION.md](CALIBRATION.md#fit)). The track is level (no gradient
  data), the auxiliary load is constant (no seasonal heating or cooling; summer
  would need about 26 kW more), and the operator figure may include depot and
  substation consumption that the model does not. The Nizhny networks keep the
  uncalibrated reference vehicle, and five İzmir substation positions and the
  Nizhny feeder boundaries are reconstructed
  ([DATA_AND_ASSUMPTIONS.md](DATA_AND_ASSUMPTIONS.md)). Absolute Nizhny Wh/vkm
  and all absolute kW should not be quoted as real values.
- **No electrical network model.** There is no cable or rail resistance, no
  voltage sag and no DC load flow. Regenerated energy is shared within a
  section without losses or voltage limits, which favours both direct reuse and
  storage.
- **The predictive controller is not a clear benefit.** With flywheels
  installed its traction guidance has no effect on energy or the 15-min peak,
  and its effect on the instantaneous peak is within the phasing spread. Its
  SOC and forecast
  dispatch also runs in the reactive strategy, so the two strategies differ
  only by that guidance rule. Earlier versions of this page reported
  predictive differences of up to ±10 points in peak reduction. They came from
  two errors in the guidance threshold, fixed in `f2e75e0`: the rule
  throttled trams while a flywheel was holding the grid exactly at the
  threshold (a floating-point tie), and a cap undid the raised threshold for
  depleted flywheels.
- **Peaks depend on fleet phasing.** The instantaneous peak (highest 50 ms
  grid power) moves by 13% when only the warm-up changes (sanity check 3b) and
  by up to 3.7% when only the timestep is halved (check 2). Four phasings are a
  small sample: the ± values are their spread, not a confidence interval. The
  15-min peak is much less sensitive (about 1%), so it is the peak metric to
  quote.
- **Service metrics are model metrics.** Terminal holding makes the İzmir
  terminal headway CV close to zero by construction; Nizhny Route 2 has no
  dispatch-controlled terminal, so no headway CV or departure adherence is
  reported there. Waits are a Little's-law estimate at each route's busiest
  stop under synthetic demand.

## Ön Bulgular (2209-A)

Geliştirilen deterministik dijital ikizde (C++17 çekirdek, WebAssembly) önce
otomasyon ve güvenlik işlevleri sınanmıştır. İzmir Konak ve Nijniy Novgorod
2+21 hatlarında, toplam 172 saatlik arızalı oturumlarda yaklaşık 9.900
tekrarlanabilir rastgele dedektör ve makas arızası altında bağımsız bir
güvenlik doğrulayıcısı çarpışma, takip mesafesi,
sollama, hemzemin geçit veya kilitli makas ihlali saptamamıştır. İlk denemede
kaçırılan giriş algılaması ve yabancı makas talebinin yol açtığı güvenli fakat
kendiliğinden çözülmeyen kilitlenmeler giderilmiş; düzeltilmiş mantıkla hiçbir
oturum operatör müdahalesi gerektirmemiştir. İzmir'de bir tramvay 2–10 dakika
bekletildiğinde, aralık düzenlemesi açıkken hat 23–69 dakikada toparlanma
bandına dönmüş; 2 ve 5 dakikalık bekletmeden sonra 65 ve 73 dakikada planlanan
sefer düzenine tam olarak oturmuştur. Düzenleme kapalıyken hat hiçbir
bekletmeden 105 dakika içinde toparlanamamış, seferler arasındaki boşluk 14,
18 ve 25 dakikaya çıkmıştır; bekletme olmadan da hat kendiliğinden yığılmakta
ve en yoğun duraktaki bekleme süresi 2,0 katına çıkmaktadır. Toparlanmayı
terminal bekletmesi sağlamaktadır: yol boyunca aralık düzeltmesi
kapatıldığında 5 dakikalık bekletmeden sonra hat 60 yerine 29 dakikada
toparlanmış, ancak en kısa sefer aralığı 112 saniyeden 27 saniyeye düşmüştür. Acil frenleme 2,4 m/s² sınırını aşmamış,
40 km/sa hızdan durma mesafesi 28 m bulunmuştur. Enerji tarafında İzmir
modelinin araç kütlesi ve yardımcı gücü, İzmir Metro A.Ş.'nin açık verisindeki
araç-km başına çekiş enerjisine (yaz dışı ortalama 3,04 kWh/km) göre kalibre
edilmiştir. Kalibre edilmiş modelde reaktif volan depolama, araç-km başına
şebeke enerjisini İzmir'de %13,9 (0,38 kWh/araç-km), Nijniy hatlarında
%23,1–23,9, İzmir'de 15 dakikalık ortalama tepe talebi %14,9 azaltmıştır.
Anlık tepe güç azaltımı dört farklı filo fazlamasında %21,3 ± 3,0'dır; bu değer
tramvayların fazlamasına güçlü biçimde bağlıdır ve yapılandırılmış kapasitenin
üzerinde depolama arttıkça artmamaktadır. Hız profillerinin (ATO), aralık düzenleme parametrelerinin ve volan dağıtımının enerji, tepe güç ve
dakiklik için tek bir NSGA-II/III problemi olarak birlikte eniyilenmesi ve
Donanım-Döngüde (HIL) doğrulanması bu çalışmanın araştırma boşluğunu
oluşturmaktadır. Sonuçlar simülatör denetimleridir; sertifikalı sinyalizasyon
veya ölçülmüş işletme tasarrufu yerine geçmez.
