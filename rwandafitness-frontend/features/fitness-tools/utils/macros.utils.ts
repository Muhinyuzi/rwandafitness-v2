// features/fitness-tools/utils/macros.utils.ts

import {
  VALIDATION_LIMITS,
  MACRO_CALORIES_PER_GRAM,
  MACRO_DISTRIBUTION_TOTAL,
  MACRO_DISTRIBUTION_TOLERANCE,
} from "../constants/fitness-tools.constants";

import type {
  MacroInput,
  MacroResult,
  MacroDistribution,
  MacronutrientResult,
  CalculationError,
  CalculationResult,
} from "../types/fitness-tools.types";


// =========================================================
// MACRONUTRIENT TYPES
// =========================================================

type Macronutrient = keyof MacroDistribution;

const MACRONUTRIENTS: readonly Macronutrient[] = [
  "protein",
  "carbohydrates",
  "fat",
];


// =========================================================
// TOTAL MACRO PERCENTAGE
// =========================================================

export function getMacroDistributionTotal(
  distribution: MacroDistribution,
): number {

  return (
    distribution.protein +
    distribution.carbohydrates +
    distribution.fat
  );
}


// =========================================================
// VALIDATE MACRO DISTRIBUTION
// =========================================================

export function validateMacroDistribution(
  distribution: MacroDistribution,
): CalculationError[] {

  const errors: CalculationError[] = [];

  const {min, max} =
    VALIDATION_LIMITS.macroPercentage;


  // =======================================================
  // VALIDATE INDIVIDUAL PERCENTAGES
  // =======================================================

  for (const nutrient of MACRONUTRIENTS) {

    const value = distribution[nutrient];

    if (!Number.isFinite(value)) {

      errors.push({
        field: `distribution.${nutrient}`,
        code: "invalid_number",
      });

      continue;
    }

    if (value < min || value > max) {

      errors.push({
        field: `distribution.${nutrient}`,
        code: "out_of_range",
        min,
        max,
      });

    }

  }


  // =======================================================
  // VALIDATE TOTAL PERCENTAGE
  // =======================================================

  if (errors.length === 0) {

    const total = getMacroDistributionTotal(
      distribution,
    );

    const difference = Math.abs(
      total - MACRO_DISTRIBUTION_TOTAL,
    );

    if (difference > MACRO_DISTRIBUTION_TOLERANCE) {

      errors.push({
        field: "distribution",
        code: "invalid_distribution",
      });

    }

  }

  return errors;
}


// =========================================================
// VALIDATE MACRO INPUT
// =========================================================

export function validateMacroInput(
  input: MacroInput,
): CalculationError[] {

  const errors: CalculationError[] = [];

  const {dailyCalories, distribution} = input;


  // =======================================================
  // VALIDATE DAILY CALORIES
  // =======================================================

  if (!Number.isFinite(dailyCalories)) {

    errors.push({
      field: "dailyCalories",
      code: "invalid_number",
    });

  } else {

    const {min, max} =
      VALIDATION_LIMITS.dailyCalories;

    if (
      dailyCalories < min ||
      dailyCalories > max
    ) {

      errors.push({
        field: "dailyCalories",
        code: "out_of_range",
        min,
        max,
      });

    }

  }


  // =======================================================
  // VALIDATE DISTRIBUTION
  // =======================================================

  errors.push(
    ...validateMacroDistribution(distribution),
  );

  return errors;
}


// =========================================================
// CALCULATE INDIVIDUAL MACRONUTRIENT
// =========================================================

function calculateMacronutrient(
  dailyCalories: number,
  percentage: number,
  nutrient: Macronutrient,
): MacronutrientResult {

  const calories =
    dailyCalories * (percentage / 100);

  const caloriesPerGram =
    MACRO_CALORIES_PER_GRAM[nutrient];

  const grams =
    calories / caloriesPerGram;

  return {
    grams,
    calories,
    percentage,
  };
}


// =========================================================
// CALCULATE MACRONUTRIENTS
// =========================================================

export function calculateMacros(
  input: MacroInput,
): CalculationResult<MacroResult> {

  // =======================================================
  // VALIDATE INPUT
  // =======================================================

  const errors = validateMacroInput(input);

  if (errors.length > 0) {

    return {
      success: false,
      errors,
    };

  }

  const {dailyCalories, distribution} = input;


  // =======================================================
  // NORMALIZE DISTRIBUTION
  // Ensure the calculated energy total remains consistent.
  // =======================================================

  const total = getMacroDistributionTotal(
    distribution,
  );

  const normalizedDistribution: MacroDistribution = {
    protein:
      (distribution.protein / total) * 100,

    carbohydrates:
      (distribution.carbohydrates / total) * 100,

    fat:
      (distribution.fat / total) * 100,
  };


  // =======================================================
  // CALCULATE PROTEIN
  // =======================================================

  const protein = calculateMacronutrient(
    dailyCalories,
    normalizedDistribution.protein,
    "protein",
  );


  // =======================================================
  // CALCULATE CARBOHYDRATES
  // =======================================================

  const carbohydrates = calculateMacronutrient(
    dailyCalories,
    normalizedDistribution.carbohydrates,
    "carbohydrates",
  );


  // =======================================================
  // CALCULATE FAT
  // =======================================================

  const fat = calculateMacronutrient(
    dailyCalories,
    normalizedDistribution.fat,
    "fat",
  );


  // =======================================================
  // RESULT
  // =======================================================

  return {
    success: true,

    data: {
      dailyCalories,
      protein,
      carbohydrates,
      fat,
    },
  };
}