// features/fitness-tools/utils/unit-conversion.utils.ts

import {
  UNIT_CONVERSIONS,
} from "../constants/fitness-tools.constants";

import type {
  UnitSystem,
} from "../types/fitness-tools.types";


// =========================================================
// WEIGHT CONVERSIONS
// =========================================================

export function poundsToKilograms(
  pounds: number,
): number {
  return pounds * UNIT_CONVERSIONS.POUNDS_TO_KILOGRAMS;
}


export function kilogramsToPounds(
  kilograms: number,
): number {
  return kilograms / UNIT_CONVERSIONS.POUNDS_TO_KILOGRAMS;
}


// =========================================================
// HEIGHT CONVERSIONS
// =========================================================

export function inchesToCentimeters(
  inches: number,
): number {
  return inches * UNIT_CONVERSIONS.INCHES_TO_CENTIMETERS;
}


export function centimetersToInches(
  centimeters: number,
): number {
  return centimeters / UNIT_CONVERSIONS.INCHES_TO_CENTIMETERS;
}


export function centimetersToMeters(
  centimeters: number,
): number {
  return centimeters / UNIT_CONVERSIONS.CENTIMETERS_PER_METER;
}


export function metersToCentimeters(
  meters: number,
): number {
  return meters * UNIT_CONVERSIONS.CENTIMETERS_PER_METER;
}


// =========================================================
// FEET AND INCHES
// =========================================================

export function feetAndInchesToInches(
  feet: number,
  inches: number,
): number {
  return (
    feet * UNIT_CONVERSIONS.FEET_TO_INCHES +
    inches
  );
}


export function feetAndInchesToCentimeters(
  feet: number,
  inches: number,
): number {
  return inchesToCentimeters(
    feetAndInchesToInches(feet, inches),
  );
}


export function inchesToFeetAndInches(
  totalInches: number,
): {
  feet: number;
  inches: number;
} {

  const feet = Math.floor(
    totalInches / UNIT_CONVERSIONS.FEET_TO_INCHES,
  );

  const inches =
    totalInches -
    feet * UNIT_CONVERSIONS.FEET_TO_INCHES;

  return {
    feet,
    inches,
  };
}


export function centimetersToFeetAndInches(
  centimeters: number,
): {
  feet: number;
  inches: number;
} {
  return inchesToFeetAndInches(
    centimetersToInches(centimeters),
  );
}


// =========================================================
// NORMALIZE WEIGHT
// Convert user input to kilograms.
// Metric: kg
// Imperial: lb
// =========================================================

export function normalizeWeightToKg(
  weight: number,
  unitSystem: UnitSystem,
): number {

  return unitSystem === "imperial"
    ? poundsToKilograms(weight)
    : weight;
}


// =========================================================
// NORMALIZE HEIGHT
// Convert user input to centimeters.
// Metric: cm
// Imperial: total inches
// =========================================================

export function normalizeHeightToCm(
  height: number,
  unitSystem: UnitSystem,
): number {

  return unitSystem === "imperial"
    ? inchesToCentimeters(height)
    : height;
}


// =========================================================
// CONVERT WEIGHT FROM METRIC
// =========================================================

export function convertWeightFromKg(
  weightKg: number,
  unitSystem: UnitSystem,
): number {

  return unitSystem === "imperial"
    ? kilogramsToPounds(weightKg)
    : weightKg;
}


// =========================================================
// CONVERT HEIGHT FROM METRIC
// =========================================================

export function convertHeightFromCm(
  heightCm: number,
  unitSystem: UnitSystem,
): number {

  return unitSystem === "imperial"
    ? centimetersToInches(heightCm)
    : heightCm;
}


// =========================================================
// SWITCH WEIGHT UNIT SYSTEM
// =========================================================

export function convertWeightBetweenSystems(
  weight: number,
  from: UnitSystem,
  to: UnitSystem,
): number {

  if (from === to) {
    return weight;
  }

  const weightKg = normalizeWeightToKg(
    weight,
    from,
  );

  return convertWeightFromKg(
    weightKg,
    to,
  );
}


// =========================================================
// SWITCH HEIGHT UNIT SYSTEM
// =========================================================

export function convertHeightBetweenSystems(
  height: number,
  from: UnitSystem,
  to: UnitSystem,
): number {

  if (from === to) {
    return height;
  }

  const heightCm = normalizeHeightToCm(
    height,
    from,
  );

  return convertHeightFromCm(
    heightCm,
    to,
  );
}