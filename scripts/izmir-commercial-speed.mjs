// Commercial speed of the İzmir Konak model: one-way trip time from departure
// at one terminal to arrival at the other, intermediate dwells included,
// terminal layovers excluded. Compared with the ≈ 24 km/h average commercial
// speed planned for the line (Railway Gazette International, 22 Aug 2016).
//
//   node scripts/izmir-commercial-speed.mjs [--start-minute 480] [--minutes 120]
//     [--empty-mass-kg N] [--aux-power-kw N] [--json out.json]
import { writeFile } from "node:fs/promises";
import { parseArgs } from "node:util";
import { SimulationEngine } from "../src/simulation-core/index.ts";
import { initializeCore } from "./lib/energy-case.mjs";

const { values } = parseArgs({
  options: {
    "start-minute": { type: "string", default: "480" },
    minutes: { type: "string", default: "120" },
    "empty-mass-kg": { type: "string" },
    "aux-power-kw": { type: "string" },
    json: { type: "string" },
  },
});

// Official stop-to-stop sums (data/izmir, Konak Tramvayı Durak Mesafeleri).
const TRIPS = [
  { from: "IZK-RI18", to: "IZK-RO18", label: "Halkapınar → Fahrettin Altay", km: 12.341 },
  { from: "IZK-RO18", to: "IZK-RI18", label: "Fahrettin Altay → Halkapınar", km: 12.196 },
];
const STEP_SECONDS = 0.05;

await initializeCore();
const vehicle = {};
if (values["empty-mass-kg"]) vehicle.emptyMassKg = Number(values["empty-mass-kg"]);
if (values["aux-power-kw"]) vehicle.auxiliaryPowerW = Number(values["aux-power-kw"]) * 1000;
const engine = new SimulationEngine("izmir-konak", undefined, { vehicle });
engine.setEnergyStrategy("no-storage");
engine.setServiceClockMinutes(Number(values["start-minute"]));
engine.setRunning(true);

const phase = new Map();
const dwellReader = new Map(); // the reader is cleared on the step a tram departs
const departedAt = new Map(); // tram id -> { reader, time }
const trips = TRIPS.map((trip) => ({ ...trip, seconds: [] }));
const steps = Math.round((Number(values.minutes) * 60) / STEP_SECONDS);
for (let step = 0; step < steps; step += 1) {
  engine.stepFixed(STEP_SECONDS);
  for (const tram of engine.trams) {
    const previous = phase.get(tram.id) ?? "none";
    const reader = tram.pendingStationReaderId;
    const departedFrom = dwellReader.get(tram.id);
    // Only a departure from a terminal starts a trip; intermediate stops do not.
    if (previous === "dwell" && tram.stationPhase !== "dwell" && trips.some((item) => item.from === departedFrom)) {
      departedAt.set(tram.id, { reader: departedFrom, time: engine.simulationTime });
    }
    if (tram.stationPhase === "dwell" && reader) dwellReader.set(tram.id, reader);
    if (previous !== "dwell" && tram.stationPhase === "dwell" && reader) {
      const start = departedAt.get(tram.id);
      const trip = start && trips.find((item) => item.from === start.reader && item.to === reader);
      if (trip) trip.seconds.push(engine.simulationTime - start.time);
      // Any other terminal arrival ends the measured trip.
      if (trips.some((item) => item.to === reader)) departedAt.delete(tram.id);
    }
    phase.set(tram.id, tram.stationPhase);
  }
}

const summary = trips.map(({ seconds, ...trip }) => {
  const mean = seconds.reduce((sum, value) => sum + value, 0) / Math.max(1, seconds.length);
  return {
    ...trip,
    trips: seconds.length,
    meanMinutes: Math.round((mean / 60) * 100) / 100,
    commercialSpeedKmh: seconds.length ? Math.round((trip.km / (mean / 3600)) * 10) / 10 : null,
  };
});
for (const item of summary) {
  console.log(`${item.label}: ${item.trips} trips, mean ${item.meanMinutes} min, ${item.commercialSpeedKmh} km/h`);
}
console.log(`Vehicle: ${engine.vehicleProfile.id}, ${engine.vehicleProfile.emptyMassKg} kg, line speed ${engine.getSnapshot().options?.speedLimit ?? "?"} km/h`);
if (values.json) {
  await writeFile(values.json, `${JSON.stringify({ vehicle: engine.vehicleProfile, trips: summary }, null, 2)}\n`);
}
