// features/fitness-tools/utils/one-rep-max.utils.ts

import {
  VALIDATION_LIMITS,
  ONE_REP_MAX_COEFFICIENTS,
  ONE_REP_MAX_PERCENTAGES,
} from "../constants/fitness-tools.constants";

import type {
  OneRepMaxInput,
  OneRepMaxResult,
  OneRepMaxFormula,
  OneRepMaxTrainingLoad,
  CalculationError,
  CalculationResult,
} from "../types/fitness-tools.types";

import {
  normalizeWeightToKg,
  convertWeightFromKg,
} from "./unit-conversion.utils";


// =========================================================
// FORMULA VALIDATION
// =========================================================

export function isValidOneRepMaxFormula(
  value: unknown,
): value is OneRepMaxFormula {

  return (
    value === "epley" ||
    value === "brzycki"
  );
}


// =========================================================
// VALIDATE ONE REP MAX INPUT
// =========================================================

export function validateOneRepMaxInput(
  input: OneRepMaxInput,
): CalculationError[] {

  const errors: CalculationError[] = [];

  const {
    weight,
    repetitions,
    unitSystem,
    formula,
  } = input;


  // =======================================================
  // UNIT SYSTEM VALIDATION
  // =======================================================

  const validUnitSystem =
    unitSystem === "metric" ||
    unitSystem === "imperial";

  if (!validUnitSystem) {

    errors.push({
      field: "unitSystem",
      code: "unsupported_value",
    });

  }


  // =======================================================
  // WEIGHT VALIDATION
  // =======================================================

  if (!Number.isFinite(weight)) {

    errors.push({
      field: "weight",
      code: "invalid_number",
    });

  } else if (validUnitSystem) {

    const weightKg = normalizeWeightToKg(
      weight,
      unitSystem,
    );

    const {min, max} =
      VALIDATION_LIMITS.liftingWeightKg;

    if (weightKg < min || weightKg > max) {

      errors.push({
        field: "weight",
        code: "out_of_range",

        min: convertWeightFromKg(
          min,
          unitSystem,
        ),

        max: convertWeightFromKg(
          max,
          unitSystem,
        ),
      });

    }

  }


  // =======================================================
  // REPETITIONS VALIDATION
  // =======================================================

  if (
    !Number.isFinite(repetitions) ||
    !Number.isInteger(repetitions)
  ) {

    errors.push({
      field: "repetitions",
      code: "invalid_number",
    });

  } else {

    const {min, max} =
      VALIDATION_LIMITS.repetitions;

    if (
      repetitions < min ||
      repetitions > max
    ) {

      errors.push({
        field: "repetitions",
        code: "out_of_range",
        min,
        max,
      });

    }

  }


  // =======================================================
  // FORMULA VALIDATION
  // =======================================================

  if (!isValidOneRepMaxFormula(formula)) {

    errors.push({
      field: "formula",
      code: "unsupported_value",
    });

  }

  return errors;
}


// =========================================================
// EPLEY FORMULA
// =========================================================

function calculateEpley(
  weight: number,
  repetitions: number,
): number {

  if (repetitions === 1) {
    return weight;
  }

  return (
    weight *
    (
      1 +
      repetitions /
      ONE_REP_MAX_COEFFICIENTS.epley.divisor
    )
  );
}


// =========================================================
// BRZYCKI FORMULA
// =========================================================

function calculateBrzycki(
  weight: number,
  repetitions: number,
): number {

  if (repetitions === 1) {
    return weight;
  }

  const {
    numerator,
    denominator,
  } = ONE_REP_MAX_COEFFICIENTS.brzycki;

  return (
    weight *
    numerator /
    (denominator - repetitions)
  );
}


// =========================================================
// GENERATE TRAINING LOADS
// =========================================================

function generateTrainingLoads(
  estimatedOneRepMax: number,
): OneRepMaxTrainingLoad[] {

  return ONE_REP_MAX_PERCENTAGES.map(
    (percentage) => ({
      percentage,

      weight:
        estimatedOneRepMax *
        (percentage / 100),
    }),
  );
}


// =========================================================
// CALCULATE ONE REP MAX
// =========================================================

export function calculateOneRepMax(
  input: OneRepMaxInput,
): CalculationResult<OneRepMaxResult> {

  // =======================================================
  // VALIDATE INPUT
  // =======================================================

  const errors = validateOneRepMaxInput(input);

  if (errors.length > 0) {

    return {
      success: false,
      errors,
    };

  }


  // =======================================================
  // NORMALIZE WEIGHT
  // =======================================================

  const weightKg = normalizeWeightToKg(
    input.weight,
    input.unitSystem,
  );


  // =======================================================
  // CALCULATE ESTIMATED ONE REP MAX
  // =======================================================

  const estimatedOneRepMaxKg =
    input.formula === "epley"
      ? calculateEpley(
          weightKg,
          input.repetitions,
        )
      : calculateBrzycki(
          weightKg,
          input.repetitions,
        );


  // =======================================================
  // VALIDATE RESULT
  // =======================================================

  if (
    !Number.isFinite(estimatedOneRepMaxKg) ||
    estimatedOneRepMaxKg <= 0
  ) {

    return {
      success: false,

      errors: [
        {
          field: "estimatedOneRepMax",
          code: "out_of_range",
        },
      ],
    };

  }


  // =======================================================
  // CONVERT RESULT TO SELECTED UNIT SYSTEM
  // =======================================================

  const estimatedOneRepMax =
    input.repetitions === 1
      ? input.weight
      : convertWeightFromKg(
          estimatedOneRepMaxKg,
          input.unitSystem,
        );


  // =======================================================
  // GENERATE TRAINING LOADS
  // =======================================================

  const trainingLoads = generateTrainingLoads(
    estimatedOneRepMax,
  );


  // =======================================================
  // RESULT
  // =======================================================

  return {
    success: true,

    data: {
      estimatedOneRepMax,
      formula: input.formula,
      unitSystem: input.unitSystem,
      trainingLoads,
    },
  };
}