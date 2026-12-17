// features/fitness-tools/utils/bmi.utils.ts

import {
  BMI_THRESHOLDS,
  BMI_REFERENCE_RANGE,
  VALIDATION_LIMITS,
} from "../constants/fitness-tools.constants";

import type {
  BMICategory,
  BMIInput,
  BMIResult,
  CalculationError,
  CalculationResult,
  UnitSystem,
} from "../types/fitness-tools.types";

import {
  normalizeWeightToKg,
  normalizeHeightToCm,
  centimetersToMeters,
  convertWeightFromKg,
  convertHeightFromCm,
} from "./unit-conversion.utils";


// =========================================================
// BMI CATEGORY
// =========================================================

export function getBMICategory(
  bmi: number,
): BMICategory {

  if (!Number.isFinite(bmi) || bmi <= 0) {
    throw new RangeError("Invalid BMI value.");
  }

  if (bmi < BMI_THRESHOLDS.UNDERWEIGHT) {
    return "underweight";
  }

  if (bmi < BMI_THRESHOLDS.OVERWEIGHT) {
    return "normal";
  }

  if (bmi < BMI_THRESHOLDS.OBESITY_CLASS_1) {
    return "overweight";
  }

  if (bmi < BMI_THRESHOLDS.OBESITY_CLASS_2) {
    return "obesity_class_1";
  }

  if (bmi < BMI_THRESHOLDS.OBESITY_CLASS_3) {
    return "obesity_class_2";
  }

  return "obesity_class_3";
}


// =========================================================
// VALIDATE BMI INPUT
// =========================================================

export function validateBMIInput(
  input: BMIInput,
): CalculationError[] {

  const errors: CalculationError[] = [];

  const {weight, height, unitSystem} = input;


  // =======================================================
  // UNIT SYSTEM
  // =======================================================

  if (
    unitSystem !== "metric" &&
    unitSystem !== "imperial"
  ) {

    errors.push({
      field: "unitSystem",
      code: "unsupported_value",
    });

    return errors;
  }


  // =======================================================
  // WEIGHT VALIDATION
  // =======================================================

  if (!Number.isFinite(weight)) {

    errors.push({
      field: "weight",
      code: "invalid_number",
    });

  } else {

    const weightKg = normalizeWeightToKg(
      weight,
      unitSystem,
    );

    const {min, max} = VALIDATION_LIMITS.weightKg;

    if (weightKg < min || weightKg > max) {

      errors.push({
        field: "weight",
        code: "out_of_range",
        min: convertWeightFromKg(min, unitSystem),
        max: convertWeightFromKg(max, unitSystem),
      });

    }

  }


  // =======================================================
  // HEIGHT VALIDATION
  // =======================================================

  if (!Number.isFinite(height)) {

    errors.push({
      field: "height",
      code: "invalid_number",
    });

  } else {

    const heightCm = normalizeHeightToCm(
      height,
      unitSystem,
    );

    const {min, max} = VALIDATION_LIMITS.heightCm;

    if (heightCm < min || heightCm > max) {

      errors.push({
        field: "height",
        code: "out_of_range",
        min: convertHeightFromCm(min, unitSystem),
        max: convertHeightFromCm(max, unitSystem),
      });

    }

  }

  return errors;
}


// =========================================================
// BMI REFERENCE WEIGHT RANGE
// =========================================================

export function calculateBMIReferenceWeightRange(
  heightCm: number,
  unitSystem: UnitSystem = "metric",
): {
  min: number;
  max: number;
} {

  if (!Number.isFinite(heightCm) || heightCm <= 0) {
    throw new RangeError("Invalid height.");
  }

  if (
    unitSystem !== "metric" &&
    unitSystem !== "imperial"
  ) {
    throw new RangeError("Unsupported unit system.");
  }

  const heightMeters = centimetersToMeters(
    heightCm,
  );

  const heightSquared =
    heightMeters * heightMeters;

  const minWeightKg =
    BMI_REFERENCE_RANGE.min * heightSquared;

  const maxWeightKg =
    BMI_REFERENCE_RANGE.max * heightSquared;

  return {
    min: convertWeightFromKg(
      minWeightKg,
      unitSystem,
    ),

    max: convertWeightFromKg(
      maxWeightKg,
      unitSystem,
    ),
  };
}


// =========================================================
// CALCULATE BMI
// =========================================================

export function calculateBMI(
  input: BMIInput,
): CalculationResult<BMIResult> {

  // Validate input before performing calculations.

  const errors = validateBMIInput(input);

  if (errors.length > 0) {

    return {
      success: false,
      errors,
    };

  }


  // =======================================================
  // NORMALIZE BODY MEASUREMENTS
  // =======================================================

  const weightKg = normalizeWeightToKg(
    input.weight,
    input.unitSystem,
  );

  const heightCm = normalizeHeightToCm(
    input.height,
    input.unitSystem,
  );

  const heightMeters = centimetersToMeters(
    heightCm,
  );


  // =======================================================
  // BMI FORMULA
  // =======================================================

  const bmi =
    weightKg / (heightMeters * heightMeters);


  // =======================================================
  // CLASSIFICATION
  // =======================================================

  const category = getBMICategory(bmi);


  // =======================================================
  // REFERENCE WEIGHT RANGE
  // =======================================================

  const referenceWeightRange =
    calculateBMIReferenceWeightRange(
      heightCm,
      input.unitSystem,
    );


  // =======================================================
  // RESULT
  // =======================================================

  return {
    success: true,

    data: {
      bmi,
      category,

      healthyWeightMin:
        referenceWeightRange.min,

      healthyWeightMax:
        referenceWeightRange.max,

      unitSystem: input.unitSystem,
    },
  };
}