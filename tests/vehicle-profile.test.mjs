import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import test from "node:test";
import {
  REFERENCE_VEHICLE_PROFILE,
  configureCppAuthority,
  cppStepVehicleAuthority,
  fullLoadMassKg,
  initializeCppRuntimeFromBytes,
  resetCppRuntimeForTests,
  resolveVehicleProfile,
} from "../src/simulation-core/index.ts";

const emptyState = () => ({
  speedMps: 0,
  accelerationMps2: 0,
  consumedEnergyWh: 0,
  tractionEnergyWh: 0,
  auxiliaryEnergyWh: 0,
  mechanicalBrakeEnergyWh: 0,
  grossRegeneratedEnergyWh: 0,
  regeneratedEnergyWh: 0,
  rejectedRegenerationEnergyWh: 0,
  downhillPotentialEnergyWh: 0,
  climbPotentialEnergyWh: 0,
});

const heavyTram = resolveVehicleProfile({
  id: "test-heavy",
  label: "Heavy test tram",
  lengthMeters: 32.2,
  passengerCapacity: 285,
  emptyMassKg: 40_000,
  auxiliaryPowerW: 30_000,
  maxTractionPowerW: 480_000,
  scaleForcesToFullLoadMass: true,
});

/** Accelerate to 40 km/h, cruise, brake to rest; return the cumulative state. */
function runCycle(profile, passengers) {
  configureCppAuthority(1, profile);
  let state = emptyState();
  const legs = [[40 / 3.6, 40], [40 / 3.6, 20], [0, 30]];
  for (const [target, seconds] of legs) {
    for (let step = 0; step < seconds / 0.05; step += 1) {
      const result = cppStepVehicleAuthority(0, state, { targetSpeedMps: target, grade: 0, passengerCount: passengers }, 0.05);
      state = result.cumulative;
    }
  }
  return state;
}

test("a network without a vehicle block gets the reference vehicle", () => {
  assert.deepEqual(resolveVehicleProfile(undefined), { ...REFERENCE_VEHICLE_PROFILE });
  assert.equal(REFERENCE_VEHICLE_PROFILE.lengthMeters, 15);
  assert.equal(fullLoadMassKg(REFERENCE_VEHICLE_PROFILE), 35_750);
});

test("forces scale with full-load mass so a heavier tram keeps the reference capability", () => {
  const scale = (40_000 + 285 * 75) / 35_750;
  assert.ok(Math.abs(heavyTram.maxTractionForceN - 32_000 * scale) < 1e-9);
  assert.ok(Math.abs(heavyTram.maxBrakeForceN - 52_000 * scale) < 1e-9);
  assert.ok(Math.abs(heavyTram.trackBrakeForceN - 36_000 * scale) < 1e-9);
  // Emergency deceleration at full load: same as the reference tram at full load.
  const reference = (52_000 + 36_000) / 35_750;
  const heavy = (heavyTram.maxBrakeForceN + heavyTram.trackBrakeForceN) / fullLoadMassKg(heavyTram);
  assert.ok(Math.abs(reference - heavy) < 1e-12);
});

test("calibration overrides win over the network vehicle", () => {
  const profile = resolveVehicleProfile({ id: "x", label: "x", emptyMassKg: 40_000, auxiliaryPowerW: 30_000 },
    { emptyMassKg: 45_000, auxiliaryPowerW: 0 });
  assert.equal(profile.emptyMassKg, 45_000);
  assert.equal(profile.auxiliaryPowerW, 0);
  assert.throws(() => resolveVehicleProfile({ id: "x", label: "x", emptyMassKg: -1 }), /positive/);
});

test("the C++ core and the TypeScript fallback agree on a non-reference vehicle", async () => {
  resetCppRuntimeForTests();
  const fallback = runCycle(heavyTram, 150);
  await initializeCppRuntimeFromBytes(await readFile(new URL("../public/wasm/tram-core.wasm", import.meta.url)));
  const core = runCycle(heavyTram, 150);
  for (const key of Object.keys(fallback)) {
    assert.ok(Math.abs(core[key] - fallback[key]) <= 1e-6 * Math.max(1, Math.abs(fallback[key])), `${key}: ${core[key]} vs ${fallback[key]}`);
  }
  // A heavier tram with more auxiliary load uses more energy than the reference.
  const reference = runCycle(REFERENCE_VEHICLE_PROFILE, 150);
  assert.ok(core.consumedEnergyWh > reference.consumedEnergyWh * 1.5);
  assert.ok(Math.abs(core.auxiliaryEnergyWh - 30_000 * 90 / 3600) < 1e-6);
  configureCppAuthority(1);
  resetCppRuntimeForTests();
});
