// features/fitness-tools/constants/fitness-tools.constants.ts

import type {
  ActivityLevel,
  BMICategory,
  FitnessTool,
  FitnessToolLanguage,
  MacroDistribution,
  UnitSystem,
} from "../types/fitness-tools.types";


// =========================================================
// DEFAULT CONFIGURATION
// =========================================================

export const DEFAULT_FITNESS_TOOL_LANGUAGE: FitnessToolLanguage =
  "en";

export const DEFAULT_UNIT_SYSTEM: UnitSystem =
  "metric";

export const SUPPORTED_FITNESS_TOOL_LANGUAGES = [
  "en",
  "rw",
] as const;


// =========================================================
// FITNESS TOOLS REGISTRY
// =========================================================

export const FITNESS_TOOLS: readonly FitnessTool[] = [

  {
    id: "bmi",
    slug: "bmi",
    available: true,
    displayOrder: 1,
  },

  {
    id: "bmr",
    slug: "bmr",
    available: true,
    displayOrder: 2,
  },

  {
    id: "tdee",
    slug: "tdee",
    available: true,
    displayOrder: 3,
  },

  {
    id: "macros",
    slug: "macros",
    available: true,
    displayOrder: 4,
  },

  {
    id: "one-rep-max",
    slug: "one-rep-max",
    available: true,
    displayOrder: 5,
  },

];


// =========================================================
// UNIT CONVERSIONS
// =========================================================

export const UNIT_CONVERSIONS = {
  POUNDS_TO_KILOGRAMS: 0.45359237,
  INCHES_TO_CENTIMETERS: 2.54,
  FEET_TO_INCHES: 12,
  CENTIMETERS_PER_METER: 100,
} as const;


// =========================================================
// VALIDATION LIMITS
// All body measurements are validated in metric units.
// =========================================================

export const VALIDATION_LIMITS = {
  age: {
    min: 18,
    max: 120,
  },

  weightKg: {
    min: 20,
    max: 500,
  },

  heightCm: {
    min: 100,
    max: 250,
  },

  dailyCalories: {
    min: 1,
    max: 15000,
  },

  liftingWeightKg: {
    min: 0.1,
    max: 1000,
  },

  repetitions: {
    min: 1,
    max: 10,
  },

  macroPercentage: {
    min: 0,
    max: 100,
  },
} as const;


// =========================================================
// BMI — BODY MASS INDEX
// Standard adult BMI classification.
// Upper boundaries are exclusive.
// =========================================================

export const BMI_THRESHOLDS = {
  UNDERWEIGHT: 18.5,
  OVERWEIGHT: 25,
  OBESITY_CLASS_1: 30,
  OBESITY_CLASS_2: 35,
  OBESITY_CLASS_3: 40,
} as const;


export const BMI_REFERENCE_RANGE = {
  min: 18.5,
  max: 24.9,
} as const;


export const BMI_CATEGORIES: readonly BMICategory[] = [
  "underweight",
  "normal",
  "overweight",
  "obesity_class_1",
  "obesity_class_2",
  "obesity_class_3",
];


export const BMI_CATEGORY_COLORS: Record<
  BMICategory,
  string
> = {
  underweight: "#38BDF8",
  normal: "#22C55E",
  overweight: "#EAB308",
  obesity_class_1: "#F97316",
  obesity_class_2: "#EF4444",
  obesity_class_3: "#B91C1C",
};


// =========================================================
// BMR — MIFFLIN-ST JEOR EQUATION
// =========================================================

export const BMR_COEFFICIENTS = {
  weight: 10,
  height: 6.25,
  age: 5,

  sexAdjustment: {
    male: 5,
    female: -161,
  },
} as const;


// =========================================================
// TDEE — ACTIVITY MULTIPLIERS
// =========================================================

export const ACTIVITY_MULTIPLIERS: Readonly<
  Record<ActivityLevel, number>
> = {
  sedentary: 1.2,
  lightly_active: 1.375,
  moderately_active: 1.55,
  very_active: 1.725,
  extra_active: 1.9,
};


export const ACTIVITY_LEVELS: readonly ActivityLevel[] = [
  "sedentary",
  "lightly_active",
  "moderately_active",
  "very_active",
  "extra_active",
];


// =========================================================
// MACRONUTRIENTS
// Energy values in kcal per gram.
// =========================================================

export const MACRO_CALORIES_PER_GRAM = {
  protein: 4,
  carbohydrates: 4,
  fat: 9,
} as const;


export const DEFAULT_MACRO_DISTRIBUTION: Readonly<
  MacroDistribution
> = {
  protein: 25,
  carbohydrates: 45,
  fat: 30,
};


export const MACRO_DISTRIBUTION_TOTAL = 100;

export const MACRO_DISTRIBUTION_TOLERANCE = 0.01;


export const MACRO_COLORS = {
  protein: "#007D36",
  carbohydrates: "#EAB308",
  fat: "#078DB2",
} as const;


// =========================================================
// ONE REP MAX
// =========================================================

export const ONE_REP_MAX_COEFFICIENTS = {
  epley: {
    divisor: 30,
  },

  brzycki: {
    numerator: 36,
    denominator: 37,
  },
} as const;


export const ONE_REP_MAX_PERCENTAGES = [
  100,
  95,
  90,
  85,
  80,
  75,
  70,
  65,
  60,
  55,
  50,
] as const;


// =========================================================
// DISPLAY PRECISION
// =========================================================

export const DISPLAY_PRECISION = {
  bmi: 1,
  bodyWeight: 1,
  height: 1,
  calories: 0,
  macros: 1,
  liftingWeight: 1,
  percentage: 1,
} as const;