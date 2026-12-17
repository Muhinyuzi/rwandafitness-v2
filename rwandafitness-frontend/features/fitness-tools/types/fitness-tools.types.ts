// features/fitness-tools/types/fitness-tools.types.ts

// =========================================================
// GENERAL TYPES
// =========================================================

export type FitnessToolLanguage = "en" | "rw";

export type UnitSystem = "metric" | "imperial";

export type FitnessToolId =
  | "bmi"
  | "bmr"
  | "tdee"
  | "macros"
  | "one-rep-max";

export type BiologicalSex = "male" | "female";


// =========================================================
// FITNESS TOOL
// =========================================================

export interface FitnessTool {
  id: FitnessToolId;
  slug: string;
  available: boolean;
  displayOrder: number;
}


// =========================================================
// BMI — BODY MASS INDEX
// =========================================================

export type BMICategory =
  | "underweight"
  | "normal"
  | "overweight"
  | "obesity_class_1"
  | "obesity_class_2"
  | "obesity_class_3";

export interface BMIInput {
  weight: number;
  height: number;
  unitSystem: UnitSystem;
}

export interface BMIResult {
  bmi: number;
  category: BMICategory;
  healthyWeightMin: number;
  healthyWeightMax: number;
  unitSystem: UnitSystem;
}


// =========================================================
// BMR — BASAL METABOLIC RATE
// =========================================================

export interface BMRInput {
  age: number;
  sex: BiologicalSex;
  weight: number;
  height: number;
  unitSystem: UnitSystem;
}

export interface BMRResult {
  caloriesPerDay: number;
  formula: "mifflin_st_jeor";
}


// =========================================================
// TDEE — TOTAL DAILY ENERGY EXPENDITURE
// =========================================================

export type ActivityLevel =
  | "sedentary"
  | "lightly_active"
  | "moderately_active"
  | "very_active"
  | "extra_active";

export interface TDEEInput extends BMRInput {
  activityLevel: ActivityLevel;
}

export interface TDEEResult {
  bmr: number;
  tdee: number;
  activityLevel: ActivityLevel;
  activityMultiplier: number;
}


// =========================================================
// MACRONUTRIENTS
// =========================================================

export type FitnessGoal =
  | "maintain_weight"
  | "lose_weight"
  | "gain_weight";

export interface MacroDistribution {
  protein: number;
  carbohydrates: number;
  fat: number;
}

export interface MacroInput {
  dailyCalories: number;
  distribution: MacroDistribution;
}

export interface MacronutrientResult {
  grams: number;
  calories: number;
  percentage: number;
}

export interface MacroResult {
  dailyCalories: number;
  protein: MacronutrientResult;
  carbohydrates: MacronutrientResult;
  fat: MacronutrientResult;
}


// =========================================================
// ONE REP MAX
// =========================================================

export type OneRepMaxFormula =
  | "epley"
  | "brzycki";

export interface OneRepMaxInput {
  weight: number;
  repetitions: number;
  unitSystem: UnitSystem;
  formula: OneRepMaxFormula;
}

export interface OneRepMaxTrainingLoad {
  percentage: number;
  weight: number;
}

export interface OneRepMaxResult {
  estimatedOneRepMax: number;
  formula: OneRepMaxFormula;
  unitSystem: UnitSystem;
  trainingLoads: OneRepMaxTrainingLoad[];
}


// =========================================================
// CALCULATION VALIDATION
// =========================================================

export type CalculationErrorCode =
  | "required"
  | "invalid_number"
  | "out_of_range"
  | "invalid_distribution"
  | "unsupported_value";

export interface CalculationError {
  field: string;
  code: CalculationErrorCode;
  min?: number;
  max?: number;
}

export type CalculationResult<T> =
  | {
      success: true;
      data: T;
    }
  | {
      success: false;
      errors: CalculationError[];
    };