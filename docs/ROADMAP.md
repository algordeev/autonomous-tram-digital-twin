# Roadmap

This roadmap follows the TÜBİTAK 2209-A project plan. Results so far are in
[RESULTS.md](RESULTS.md).

## Done

- **Reproducible headless experiments.** Deterministic C++/WebAssembly core,
  fixed-step headless runner, and scripted studies that record the core runtime
  and the git commit in every result row.
- **Safety oracle and fault injection (simulated).** An independent per-step
  oracle checks collisions, spacing, overtaking, conflict zones, crossings,
  exposed grants and locked points, under seeded detector and switch faults on
  İzmir and Nizhny Novgorod Routes 2 + 21.
- **Disturbance study.** Recovery of the İzmir line from a held tram or a
  passenger surge, with headway regulation on, off and partly off.
- **Energy sensitivity study.** Reactive and predictive wayside flywheels
  against no storage, by time of day, fleet size, storage size and flywheel
  efficiency, with sanity checks.
- **İzmir calibration** ([CALIBRATION.md](CALIBRATION.md)). The model is
  calibrated against the operator's monthly traction energy per km (3.04 kWh/km
  non-summer target). It runs the Hyundai Rotem vehicle, with empty mass and
  auxiliary power as the only fitted parameters, on the OpenStreetMap track
  alignment. Energy saving and peak reductions are reported as mean ± SD over
  four fleet phasings ([RESULTS.md](RESULTS.md)).

## Planned stages

### (a) Calibration: remaining items

- Gradients: no official longitudinal profile of the Konak line was found, so
  the line is level in the model;
- uncertainty ranges that cover the input data and the fitted parameters,
  not only fleet phasing.

### (b) Joint multi-objective optimisation (NSGA-II/III)

- **Decision variables:** ATO speed-profile parameters, interval-regulation
  parameters and flywheel dispatch setpoints.
- **Objectives:** grid energy, instantaneous and 15-min peak power, and headway
  regularity/punctuality.
- **Constraint:** 0 safety-oracle violations.

### (c) Hardware in the loop

- Raspberry Pi as the edge computer (dispatch and optimiser), ESP32 boards as
  the tram and wayside controllers; see
  [HARDWARE_INTEGRATION.md](HARDWARE_INTEGRATION.md).
- **Success criteria:**
  - control loop shorter than 50 ms in at least 99% of steps;
  - 0 safety-oracle violations under injected faults;
  - an operator reset procedure with a physical reset button.

### (d) Electrical network model

- DC load flow with cable and rail resistance;
- voltage sag and its limits on regeneration and storage.

### (e) Downgrade emergency braking

- Emergency braking of a full tram on a downgrade, where the level-track case
  already uses 96% of the available brake force.

### (f) All signalised crossings on the İzmir line

The İzmir model has three signalised road crossings. OpenStreetMap shows
traffic signals near about 22 of the 42 places where roads cross the track
(see [CALIBRATION.md](CALIBRATION.md#line-geometry)).

- Take every crossing from the OSM snapshot already in
  [data/izmir/osm-2026-12-06](../data/izmir/osm-2026-12-06/), and check each
  signal's position.
- Find a source for the signal timings (cycle, green time, tram priority).
  If none is public, use a clearly labelled assumption and test how much the
  results depend on it.
- Refit the two free parameters (empty mass, auxiliary power) to the
  3.04 kWh/km target, then rerun the commercial-speed check, the energy sweeps
  and the safety runs.
- Report how energy per km, peaks and commercial speed shift from the
  three-crossing model.

## Explicitly out of scope for now

- Photorealistic 3D visualization;
- replacement of calibrated traffic simulators;
- claims of safety certification;
- claims of real-operator energy savings without measurements;
- direct control of a full-size tram.
