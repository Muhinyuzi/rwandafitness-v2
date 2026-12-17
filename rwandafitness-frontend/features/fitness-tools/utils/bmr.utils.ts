// features/fitness-tools/utils/bmr.utils.ts

import {
  BMR_COEFFICIENTS,
  VALIDATION_LIMITS,
} from "../constants/fitness-tools.constants";

import type {
  BMRInput,
  BMRResult,
  CalculationError,
  CalculationResult,
} from "../types/fitness-tools.types";

import {
  normalizeWeightToKg,
  normalizeHeightToCm,
} from "./unit-conversion.utils";

import {
  validateBMIInput,
} from "./bmi.utils";


// =========================================================
// VALIDATE BMR INPUT
// =========================================================

export function validateBMRInput(
  input: BMRInput,
): CalculationError[] {

  const errors: CalculationError[] =
    validateBMIInput({
      weight: input.weight,
      height: input.height,
      unitSystem: input.unitSystem,
    });


  // =======================================================
  // AGE VALIDATION
  // =======================================================

  if (
    !Number.isFinite(input.age) ||
    !Number.isInteger(input.age)
  ) {

    errors.push({
      field: "age",
      code: "invalid_number",
    });

  } else {

    const {min, max} = VALIDATION_LIMITS.age;

    if (input.age < min || input.age > max) {

      errors.push({
        field: "age",
        code: "out_of_range",
        min,
        max,
      });

    }

  }


  // =======================================================
  // SEX VALIDATION
  // =======================================================

  if (
    input.sex !== "male" &&
    input.sex !== "female"
  ) {

    errors.push({
      field: "sex",
      code: "unsupported_value",
    });

  }

  return errors;
}


// =========================================================
// CALCULATE BMR
// Mifflin-St Jeor equation
// =========================================================

export function calculateBMR(
  input: BMRInput,
): CalculationResult<BMRResult> {

  // =======================================================
  // VALIDATE INPUT
  // =======================================================

  const errors = validateBMRInput(input);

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


  // =======================================================
  // SEX ADJUSTMENT
  // =======================================================

  const sexAdjustment =
    BMR_COEFFICIENTS.sexAdjustment[input.sex];


  // =======================================================
  // MIFFLIN-ST JEOR FORMULA
  // =======================================================

  const caloriesPerDay =
    BMR_COEFFICIENTS.weight * weightKg +
    BMR_COEFFICIENTS.height * heightCm -
    BMR_COEFFICIENTS.age * input.age +
    sexAdjustment;


  // =======================================================
  // VALIDATE CALCULATED RESULT
  // =======================================================

  if (
    !Number.isFinite(caloriesPerDay) ||
    caloriesPerDay <= 0
  ) {

    return {
      success: false,

      errors: [
        {
          field: "bmr",
          code: "out_of_range",
        },
      ],
    };

  }


  // =======================================================
  // RESULT
  // =======================================================

  return {
    success: true,

    data: {
      caloriesPerDay,
      formula: "mifflin_st_jeor",
    },
  };
}