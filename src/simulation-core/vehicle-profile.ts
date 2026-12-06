import { REFERENCE_TRAM_PARAMETERS } from "./vehicle-dynamics.ts";

/**
 * Per-network vehicle description as written in a network config. Fields that
 * are not given take the reference (Nizhny Novgorod study) vehicle's value, so
 * a network without a `vehicle` block runs exactly as before.
 */
export interface VehicleProfileSpec {
  id: string;
  label: string;
  /** Body length, used for spacing, crossing clearance and the safety oracle. */
  lengthMeters?: number;
  /** Crush capacity (seated + standing). */
  passengerCapacity?: number;
  /** Empty (tare) mass. */
  emptyMassKg?: number;
  /** Constant on-board auxiliary demand (HVAC, lighting, compressors, electronics). */
  auxiliaryPowerW?: number;
  /** Total traction power, which also limits the electric brake. */
  maxTractionPowerW?: number;
  /**
   * Scale traction, wheel-brake and track-brake force by this vehicle's
   * full-load mass over the reference vehicle's, so it keeps the reference
   * acceleration and deceleration capability at full load.
   */
  scaleForcesToFullLoadMass?: boolean;
  /** Free text: where each value comes from. Not used by the model. */
  sources?: Record<string, string>;
}

/** Fully resolved vehicle parameters, shared by the C++ core and the TypeScript fallback. */
export interface VehicleProfile {
  id: string;
  label: string;
  lengthMeters: number;
  passengerCapacity: number;
  passengerMassKg: number;
  emptyMassKg: number;
  maxTractionForceN: number;
  maxTractionPowerW: number;
  maxBrakeForceN: number;
  trackBrakeForceN: number;
  drivetrainEfficiency: number;
  regenerationEfficiency: number;
  gridReceptivity: number;
  auxiliaryPowerW: number;
}

/** Overrides used by calibration runs; they win over the network config. */
export interface VehicleProfileOverrides {
  emptyMassKg?: number;
  auxiliaryPowerW?: number;
}

export const REFERENCE_PASSENGER_MASS_KG = 75;

/** The reference vehicle every network used before per-network profiles (v0.1.0). */
export const REFERENCE_VEHICLE_PROFILE: Readonly<VehicleProfile> = Object.freeze({
  id: "reference",
  label: "Reference city tram (study values)",
  lengthMeters: 15,
  passengerCapacity: 110,
  passengerMassKg: REFERENCE_PASSENGER_MASS_KG,
  emptyMassKg: REFERENCE_TRAM_PARAMETERS.massKg,
  maxTractionForceN: REFERENCE_TRAM_PARAMETERS.maxTractionForceN,
  maxTractionPowerW: REFERENCE_TRAM_PARAMETERS.maxTractionPowerW,
  maxBrakeForceN: REFERENCE_TRAM_PARAMETERS.maxBrakeForceN,
  trackBrakeForceN: REFERENCE_TRAM_PARAMETERS.trackBrakeForceN,
  drivetrainEfficiency: REFERENCE_TRAM_PARAMETERS.drivetrainEfficiency,
  regenerationEfficiency: REFERENCE_TRAM_PARAMETERS.regenerationEfficiency,
  gridReceptivity: REFERENCE_TRAM_PARAMETERS.gridReceptivity,
  auxiliaryPowerW: REFERENCE_TRAM_PARAMETERS.auxiliaryPowerW,
});

export const fullLoadMassKg = (profile: Pick<VehicleProfile, "emptyMassKg" | "passengerCapacity" | "passengerMassKg">) =>
  profile.emptyMassKg + profile.passengerCapacity * profile.passengerMassKg;

const positive = (value: unknown, name: string) => {
  if (value === undefined) return undefined;
  if (typeof value !== "number" || !Number.isFinite(value) || value <= 0) {
    throw new Error(`Vehicle profile ${name} must be a positive number`);
  }
  return value;
};

export function resolveVehicleProfile(
  spec?: VehicleProfileSpec | null,
  overrides: VehicleProfileOverrides = {},
): VehicleProfile {
  const reference = REFERENCE_VEHICLE_PROFILE;
  if (!spec && overrides.emptyMassKg === undefined && overrides.auxiliaryPowerW === undefined) {
    return { ...reference };
  }
  const lengthMeters = positive(spec?.lengthMeters, "lengthMeters") ?? reference.lengthMeters;
  const passengerCapacity = positive(spec?.passengerCapacity, "passengerCapacity") ?? reference.passengerCapacity;
  if (!Number.isInteger(passengerCapacity)) throw new Error("Vehicle profile passengerCapacity must be an integer");
  const emptyMassKg =
    positive(overrides.emptyMassKg, "emptyMassKg override") ??
    positive(spec?.emptyMassKg, "emptyMassKg") ??
    reference.emptyMassKg;
  const auxiliaryPowerW =
    (overrides.auxiliaryPowerW !== undefined && overrides.auxiliaryPowerW >= 0 ? overrides.auxiliaryPowerW : undefined) ??
    positive(spec?.auxiliaryPowerW, "auxiliaryPowerW") ??
    reference.auxiliaryPowerW;
  const maxTractionPowerW = positive(spec?.maxTractionPowerW, "maxTractionPowerW") ?? reference.maxTractionPowerW;
  const forceScale = spec?.scaleForcesToFullLoadMass
    ? fullLoadMassKg({ emptyMassKg, passengerCapacity, passengerMassKg: reference.passengerMassKg }) /
      fullLoadMassKg(reference)
    : 1;
  return {
    id: spec?.id ?? reference.id,
    label: spec?.label ?? reference.label,
    lengthMeters,
    passengerCapacity,
    passengerMassKg: reference.passengerMassKg,
    emptyMassKg,
    maxTractionForceN: reference.maxTractionForceN * forceScale,
    maxTractionPowerW,
    maxBrakeForceN: reference.maxBrakeForceN * forceScale,
    trackBrakeForceN: reference.trackBrakeForceN * forceScale,
    drivetrainEfficiency: reference.drivetrainEfficiency,
    regenerationEfficiency: reference.regenerationEfficiency,
    gridReceptivity: reference.gridReceptivity,
    auxiliaryPowerW,
  };
}
