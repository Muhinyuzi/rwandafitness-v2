// features/fitness-tools/utils/tdee.utils.ts

import {
  ACTIVITY_MULTIPLIERS,
  ACTIVITY_LEVELS,
} from "../constants/fitness-tools.constants";

import type {
  ActivityLevel,
  TDEEInput,
  TDEEResult,
  CalculationError,
  CalculationResult,
} from "../types/fitness-tools.types";

import {
  calculateBMR,
  validateBMRInput,
} from "./bmr.utils";


// =========================================================
// ACTIVITY LEVEL VALIDATION
// =========================================================

export function isValidActivityLevel(
  value: unknown,
): value is ActivityLevel {

  return (
    typeof value === "string" &&
    ACTIVITY_LEVELS.some(
      (level) => level === value,
    )
  );
}


// =========================================================
// GET ACTIVITY MULTIPLIER
// =========================================================

export function getActivityMultiplier(
  activityLevel: ActivityLevel,
): number {

  if (!isValidActivityLevel(activityLevel)) {
    throw new RangeError(
      "Unsupported activity level.",
    );
  }

  return ACTIVITY_MULTIPLIERS[activityLevel];
}


// =========================================================
// VALIDATE TDEE INPUT
// =========================================================

export function validateTDEEInput(
  input: TDEEInput,
): CalculationError[] {

  const errors: CalculationError[] =
    validateBMRInput(input);

  if (!isValidActivityLevel(input.activityLevel)) {

    errors.push({
      field: "activityLevel",
      code: "unsupported_value",
    });

  }

  return errors;
}


// =========================================================
// CALCULATE TDEE
// =========================================================

export function calculateTDEE(
  input: TDEEInput,
): CalculationResult<TDEEResult> {

  // =======================================================
  // VALIDATE ACTIVITY LEVEL
  // =======================================================

  if (!isValidActivityLevel(input.activityLevel)) {

    return {
      success: false,
      errors: validateTDEEInput(input),
    };

  }


  // =======================================================
  // CALCULATE BMR
  // =======================================================

  const bmrResult = calculateBMR(input);

  if (!bmrResult.success) {

    return {
      success: false,
      errors: bmrResult.errors,
    };

  }

  const bmr = bmrResult.data.caloriesPerDay;


  // =======================================================
  // ACTIVITY MULTIPLIER
  // =======================================================

  const activityMultiplier =
    getActivityMultiplier(
      input.activityLevel,
    );


  // =======================================================
  // TDEE FORMULA
  // =======================================================

  const tdee = bmr * activityMultiplier;


  // =======================================================
  // VALIDATE CALCULATED RESULT
  // =======================================================

  if (
    !Number.isFinite(tdee) ||
    tdee <= 0
  ) {

    return {
      success: false,

      errors: [
        {
          field: "tdee",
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
      bmr,
      tdee,
      activityLevel: input.activityLevel,
      activityMultiplier,
    },
  };
}