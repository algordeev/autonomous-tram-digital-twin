// Flywheel energy saving as a share of traction energy only.
//
// The reported energy saving (energy_saving_pct) divides the grid energy the
// flywheels save by all grid energy, auxiliaries (heating, cooling, lighting)
// included. Braking energy cannot offset the auxiliary load, so this script
// also divides the same saving by the grid energy left after the auxiliary
// energy is taken out:
//
//   traction share saving = (G_none − G_storage) / (G_none − A_none)
//
// with G the state-of-charge-corrected grid energy and A the auxiliary energy
// of all trams, both per vehicle-km over the measured window. The saving
// itself, in Wh, is the same as in energy_saving_pct; only the denominator
// differs.
//
// Cases: the benchmark baseline (08:10–09:10, configured storage) over the
// four fleet phasings of the sweeps (warm-up 10, 15, 20, 25 min) for İzmir,
// and the baseline for both Nizhny networks. --full-day adds the İzmir
// service day (06:00–00:20), which takes about 15 min.
//
//   node scripts/traction-share-saving.mjs [--full-day] [--json out.json]
import { writeFile } from "node:fs/promises";
import { parseArgs } from "node:util";
import { BASELINE, gitCommit, initializeCore, runCase } from "./lib/energy-case.mjs";

const { values } = parseArgs({
  options: {
    "full-day": { type: "boolean", default: false },
    json: { type: "string" },
  },
});

const baseline = (scenario, overrides = {}) => ({
  scenario,
  strategies: ["none", "reactive"],
  startMinute: BASELINE.startMinute,
  warmupMinutes: BASELINE.warmupMinutes,
  windowMinutes: BASELINE.windowMinutes,
  storageScale: BASELINE.storageScale,
  etaScale: BASELINE.etaScale,
  timestepMs: BASELINE.timestepMs,
  ...overrides,
});

const CASES = [
  // Same phasings as the sweeps: a longer warm-up over the same window.
  ...[10, 15, 20, 25].map((warmupMinutes) => ({
    label: `izmir-konak baseline, warm-up ${warmupMinutes} min`,
    group: "izmir-baseline",
    input: baseline("izmir-konak", {
      warmupMinutes,
      startMinute: BASELINE.startMinute - (warmupMinutes - BASELINE.warmupMinutes),
    }),
  })),
  { label: "nizhny-route-2 baseline", group: "nizhny-route-2", input: baseline("nizhny-route-2") },
  { label: "nizhny-routes-2-21 baseline", group: "nizhny-routes-2-21", input: baseline("nizhny-routes-2-21") },
  ...(values["full-day"]
    ? [{
      label: "izmir-konak full service day",
      group: "izmir-day",
      input: baseline("izmir-konak", { startMinute: 350, warmupMinutes: 10, windowMinutes: 1100 }),
    }]
    : []),
];

await initializeCore();

const perKm = (kWh, km) => (km > 0 ? (kWh * 1000) / km : 0);
const results = [];
for (const item of CASES) {
  const { report } = runCase(item.input);
  const none = report.rows.find((row) => row.strategy === "no-storage");
  const reactive = report.rows.find((row) => row.strategy === "baseline");
  const gridNone = perKm(none.socCorrectedGridKWh, none.distanceKm);
  const gridReactive = perKm(reactive.socCorrectedGridKWh, reactive.distanceKm);
  const auxNone = perKm(none.auxiliaryKWh, none.distanceKm);
  const savedWhPerKm = gridNone - gridReactive;
  const result = {
    label: item.label,
    group: item.group,
    scenario: item.input.scenario,
    startMinute: item.input.startMinute,
    warmupMinutes: item.input.warmupMinutes,
    windowMinutes: item.input.windowMinutes,
    gridWhPerVkmNone: gridNone,
    gridWhPerVkmReactive: gridReactive,
    auxiliaryWhPerVkm: auxNone,
    auxiliarySharePct: (auxNone / gridNone) * 100,
    savedWhPerVkm: savedWhPerKm,
    energySavingPct: reactive.energySavingPercent,
    tractionShareSavingPct: (savedWhPerKm / (gridNone - auxNone)) * 100,
  };
  results.push(result);
  console.log(
    `${item.label}: grid ${gridNone.toFixed(1)} Wh/vkm, auxiliary ${auxNone.toFixed(1)} Wh/vkm ` +
    `(${result.auxiliarySharePct.toFixed(1)}%), saved ${savedWhPerKm.toFixed(1)} Wh/vkm: ` +
    `${result.energySavingPct.toFixed(2)}% of all grid energy, ` +
    `${result.tractionShareSavingPct.toFixed(2)}% of traction grid energy`,
  );
}

const mean = (list) => list.reduce((sum, value) => sum + value, 0) / list.length;
const sd = (list) => {
  const m = mean(list);
  return Math.sqrt(list.reduce((sum, value) => sum + (value - m) ** 2, 0) / (list.length - 1));
};
const phasings = results.filter((item) => item.group === "izmir-baseline");
const summary = {
  izmirBaselinePhasings: {
    energySavingPct: { mean: mean(phasings.map((item) => item.energySavingPct)), sd: sd(phasings.map((item) => item.energySavingPct)) },
    tractionShareSavingPct: { mean: mean(phasings.map((item) => item.tractionShareSavingPct)), sd: sd(phasings.map((item) => item.tractionShareSavingPct)) },
  },
};
console.log(
  `İzmir baseline over ${phasings.length} phasings: ` +
  `${summary.izmirBaselinePhasings.energySavingPct.mean.toFixed(2)} ± ${summary.izmirBaselinePhasings.energySavingPct.sd.toFixed(2)}% of all grid energy, ` +
  `${summary.izmirBaselinePhasings.tractionShareSavingPct.mean.toFixed(2)} ± ${summary.izmirBaselinePhasings.tractionShareSavingPct.sd.toFixed(2)}% of traction grid energy`,
);

if (values.json) {
  await writeFile(values.json, `${JSON.stringify({ gitCommit: gitCommit(), node: process.version, results, summary }, null, 2)}\n`);
  console.log(`Wrote ${values.json}`);
}
