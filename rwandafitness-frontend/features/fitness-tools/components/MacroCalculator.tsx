"use client";

import {
  useId,
  useState,
  type FormEvent,
} from "react";

import {useTranslations} from "next-intl";

import FitnessToolLayout from "./FitnessToolLayout";
import CalculatorActions from "./CalculatorActions";
import CalculatorDisclaimer from "./CalculatorDisclaimer";

import type {
  MacroDistribution,
  MacroResult,
  CalculationError,
} from "../types/fitness-tools.types";

import {
  DEFAULT_MACRO_DISTRIBUTION,
  MACRO_COLORS,
  MACRO_CALORIES_PER_GRAM,
  MACRO_DISTRIBUTION_TOTAL,
  MACRO_DISTRIBUTION_TOLERANCE,
  VALIDATION_LIMITS,
  DISPLAY_PRECISION,
} from "../constants/fitness-tools.constants";

import {
  calculateMacros,
} from "../utils/macros.utils";


// =========================================================
// TYPES
// =========================================================

type MacroKey = keyof MacroDistribution;

type MacroFormValues = Record<MacroKey, string>;

interface MacroFormErrors {
  dailyCalories?: string;
  protein?: string;
  carbohydrates?: string;
  fat?: string;
  distribution?: string;
  general?: string;
}


// =========================================================
// CONSTANTS
// =========================================================

const MACRO_KEYS: readonly MacroKey[] = [
  "protein",
  "carbohydrates",
  "fat",
];

const INITIAL_DISTRIBUTION: MacroFormValues = {
  protein: String(DEFAULT_MACRO_DISTRIBUTION.protein),
  carbohydrates: String(
    DEFAULT_MACRO_DISTRIBUTION.carbohydrates,
  ),
  fat: String(DEFAULT_MACRO_DISTRIBUTION.fat),
};


// =========================================================
// HELPERS
// =========================================================

function parseNumber(value: string): number {

  if (value.trim() === "") {
    return Number.NaN;
  }

  return Number(value);
}


function formatNumber(
  value: number,
  precision: number = 1,
): string {

  return value.toFixed(precision);
}


// =========================================================
// MACRO DONUT CHART
// =========================================================

interface MacroChartProps {
  result: MacroResult;
  label: string;
  caloriesLabel: string;
}

function MacroChart({
  result,
  label,
  caloriesLabel,
}: MacroChartProps) {

  const radius = 78;

  const circumference =
    2 * Math.PI * radius;

  let cumulativePercentage = 0;

  const segments = MACRO_KEYS.map((key) => {

    const percentage = result[key].percentage;

    const length =
      (percentage / 100) * circumference;

    const offset =
      -(cumulativePercentage / 100) *
      circumference;

    cumulativePercentage += percentage;

    return {
      key,
      length,
      offset,
      color: MACRO_COLORS[key],
    };

  });

  return (
    <div
      role="img"
      aria-label={label}
      className="relative mx-auto aspect-square w-full max-w-[240px]"
    >

      <svg
        aria-hidden="true"
        viewBox="0 0 200 200"
        className="h-full w-full"
      >

        {/* BACKGROUND RING */}

        <circle
          cx="100"
          cy="100"
          r={radius}
          fill="none"
          stroke="#E2E8F0"
          strokeWidth="24"
        />


        {/* MACRO SEGMENTS */}

        <g transform="rotate(-90 100 100)">

          {segments.map((segment) => (

            <circle
              key={segment.key}
              cx="100"
              cy="100"
              r={radius}
              fill="none"
              stroke={segment.color}
              strokeWidth="24"
              strokeDasharray={
                `${segment.length} ${
                  circumference - segment.length
                }`
              }
              strokeDashoffset={segment.offset}
            />

          ))}

        </g>

      </svg>


      {/* CENTER VALUE */}

      <div
        aria-hidden="true"
        className="
          pointer-events-none
          absolute
          inset-0
          flex
          flex-col
          items-center
          justify-center
          px-12
          text-center
        "
      >

        <span
          className="
            text-3xl
            font-extrabold
            tabular-nums
            text-slate-900
          "
        >
          {formatNumber(
            result.dailyCalories,
            DISPLAY_PRECISION.calories,
          )}
        </span>

        <span className="mt-1 text-xs text-slate-500">
          {caloriesLabel}
        </span>

      </div>

    </div>
  );
}


// =========================================================
// MACRO CALCULATOR
// =========================================================

export default function MacroCalculator() {

  const t = useTranslations("FitnessTools.macros");

  const common = useTranslations(
    "FitnessTools.common",
  );

  const formId = useId();


  // =======================================================
  // STATE
  // =======================================================

  const [dailyCalories, setDailyCalories] =
    useState("");

  const [distribution, setDistribution] =
    useState<MacroFormValues>({
      ...INITIAL_DISTRIBUTION,
    });

  const [errors, setErrors] =
    useState<MacroFormErrors>({});

  const [result, setResult] =
    useState<MacroResult | null>(null);


  // =======================================================
  // DISTRIBUTION HELPERS
  // =======================================================

  const parsedDistribution: MacroDistribution = {
    protein: parseNumber(distribution.protein),
    carbohydrates: parseNumber(
      distribution.carbohydrates,
    ),
    fat: parseNumber(distribution.fat),
  };

  const hasValidPercentages = MACRO_KEYS.every(
    (key) => {

      const value = parsedDistribution[key];

      return (
        Number.isFinite(value) &&
        value >= VALIDATION_LIMITS.macroPercentage.min &&
        value <= VALIDATION_LIMITS.macroPercentage.max
      );

    },
  );

  const distributionTotal = MACRO_KEYS.reduce(
    (total, key) => {

      const value = parsedDistribution[key];

      return total + (
        Number.isFinite(value) ? value : 0
      );

    },
    0,
  );

  const isDistributionValid =
    hasValidPercentages &&
    Math.abs(
      distributionTotal - MACRO_DISTRIBUTION_TOTAL,
    ) <= MACRO_DISTRIBUTION_TOLERANCE;


  // =======================================================
  // CALORIES CHANGE
  // =======================================================

  function handleCaloriesChange(value: string) {

    setDailyCalories(value);

    setErrors((previous) => {

      const next = {...previous};

      delete next.dailyCalories;
      delete next.general;

      return next;

    });

    setResult(null);
  }


  // =======================================================
  // DISTRIBUTION CHANGE
  // =======================================================

  function handleDistributionChange(
    key: MacroKey,
    value: string,
  ) {

    setDistribution((previous) => ({
      ...previous,
      [key]: value,
    }));

    setErrors((previous) => {

      const next = {...previous};

      delete next[key];
      delete next.distribution;
      delete next.general;

      return next;

    });

    setResult(null);
  }


  // =======================================================
  // RESTORE DEFAULT DISTRIBUTION
  // =======================================================

  function handleRestoreDistribution() {

    setDistribution({
      ...INITIAL_DISTRIBUTION,
    });

    setErrors((previous) => {

      const next = {...previous};

      delete next.protein;
      delete next.carbohydrates;
      delete next.fat;
      delete next.distribution;
      delete next.general;

      return next;

    });

    setResult(null);
  }


  // =======================================================
  // TRANSLATE ERRORS
  // =======================================================

  function translateError(
    error: CalculationError,
  ): string {

    switch (error.code) {

      case "required":
        return common("errors.required");

      case "invalid_number":
        return common("errors.invalidNumber");

      case "invalid_distribution":
        return t("errors.invalidDistribution");

      case "out_of_range":

        if (
          error.min !== undefined &&
          error.max !== undefined
        ) {

          return common("errors.outOfRange", {
            min: error.min,
            max: error.max,
          });

        }

        return common("errors.invalidValue");

      default:
        return common("errors.invalidValue");

    }
  }


  // =======================================================
  // CALCULATE MACROS
  // =======================================================

  function handleCalculate(
    event: FormEvent<HTMLFormElement>,
  ) {

    event.preventDefault();

    const nextErrors: MacroFormErrors = {};

    const calories = parseNumber(dailyCalories);


    // =====================================================
    // CALORIES VALIDATION
    // =====================================================

    if (dailyCalories.trim() === "") {

      nextErrors.dailyCalories =
        common("errors.required");

    } else if (!Number.isFinite(calories)) {

      nextErrors.dailyCalories =
        common("errors.invalidNumber");

    } else if (
      calories < VALIDATION_LIMITS.dailyCalories.min ||
      calories > VALIDATION_LIMITS.dailyCalories.max
    ) {

      nextErrors.dailyCalories =
        common("errors.outOfRange", {
          min: VALIDATION_LIMITS.dailyCalories.min,
          max: VALIDATION_LIMITS.dailyCalories.max,
        });

    }


    // =====================================================
    // PERCENTAGE VALIDATION
    // =====================================================

    for (const key of MACRO_KEYS) {

      const value = parsedDistribution[key];

      if (distribution[key].trim() === "") {

        nextErrors[key] =
          common("errors.required");

      } else if (!Number.isFinite(value)) {

        nextErrors[key] =
          common("errors.invalidNumber");

      } else if (
        value < VALIDATION_LIMITS.macroPercentage.min ||
        value > VALIDATION_LIMITS.macroPercentage.max
      ) {

        nextErrors[key] =
          common("errors.outOfRange", {
            min: VALIDATION_LIMITS.macroPercentage.min,
            max: VALIDATION_LIMITS.macroPercentage.max,
          });

      }

    }


    // =====================================================
    // DISTRIBUTION TOTAL VALIDATION
    // =====================================================

    if (
      hasValidPercentages &&
      !isDistributionValid
    ) {

      nextErrors.distribution =
        t("errors.invalidDistribution");

    }


    // =====================================================
    // CHECK FORM ERRORS
    // =====================================================

    if (Object.keys(nextErrors).length > 0) {

      setErrors(nextErrors);
      setResult(null);

      return;
    }


    // =====================================================
    // EXECUTE CALCULATION
    // =====================================================

    const calculation = calculateMacros({
      dailyCalories: calories,
      distribution: parsedDistribution,
    });


    if (!calculation.success) {

      for (const error of calculation.errors) {

        switch (error.field) {

          case "dailyCalories":

            nextErrors.dailyCalories =
              translateError(error);

            break;

          case "distribution.protein":

            nextErrors.protein =
              translateError(error);

            break;

          case "distribution.carbohydrates":

            nextErrors.carbohydrates =
              translateError(error);

            break;

          case "distribution.fat":

            nextErrors.fat =
              translateError(error);

            break;

          case "distribution":

            nextErrors.distribution =
              translateError(error);

            break;

          default:

            nextErrors.general =
              translateError(error);

        }

      }

      setErrors(nextErrors);
      setResult(null);

      return;
    }


    // =====================================================
    // SUCCESS
    // =====================================================

    setErrors({});
    setResult(calculation.data);
  }


  // =======================================================
  // RESET
  // =======================================================

  function handleReset() {

    setDailyCalories("");

    setDistribution({
      ...INITIAL_DISTRIBUTION,
    });

    setErrors({});
    setResult(null);
  }


  // =======================================================
  // RENDER
  // =======================================================

  return (
    <FitnessToolLayout

      title={t("title")}
      description={t("description")}

      backLabel={common("actions.backToTools")}
      eyebrow={common("eyebrow")}

      calculatorTitle={t("calculator.title")}

      calculatorDescription={
        t("calculator.description")
      }

      resultTitle={t("results.title")}

      icon={

        <svg
          xmlns="http://www.w3.org/2000/svg"
          width="30"
          height="30"
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          strokeWidth="1.8"
          strokeLinecap="round"
          strokeLinejoin="round"
        >
          <path d="M21.2 15.89A10 10 0 1 1 8.11 2.8"/>
          <path d="M22 12A10 10 0 0 0 12 2v10Z"/>
        </svg>

      }

      results={

        <div
          aria-live="polite"
          aria-atomic="true"
        >

          {!result ? (

            <div
              className="
                flex
                min-h-[360px]
                flex-col
                items-center
                justify-center
                gap-4
                px-4
                py-10
                text-center
              "
            >

              <div
                className="
                  flex
                  h-16
                  w-16
                  items-center
                  justify-center
                  rounded-2xl
                  bg-green-50
                  text-green-700
                "
              >

                <svg
                  aria-hidden="true"
                  xmlns="http://www.w3.org/2000/svg"
                  width="30"
                  height="30"
                  viewBox="0 0 24 24"
                  fill="none"
                  stroke="currentColor"
                  strokeWidth="1.8"
                  strokeLinecap="round"
                  strokeLinejoin="round"
                >
                  <path d="M21.2 15.89A10 10 0 1 1 8.11 2.8"/>
                  <path d="M22 12A10 10 0 0 0 12 2v10Z"/>
                </svg>

              </div>

              <h3 className="text-lg font-bold text-slate-800">
                {t("results.emptyTitle")}
              </h3>

              <p className="max-w-xs text-sm leading-relaxed text-slate-500">
                {t("results.emptyDescription")}
              </p>

            </div>

          ) : (

            <div className="space-y-6">

              {/* DONUT CHART */}

              <MacroChart
                result={result}
                label={t("results.chartLabel")}
                caloriesLabel={common("units.kcalPerDay")}
              />


              {/* MACRONUTRIENT CARDS */}

              <div className="space-y-3">

                {MACRO_KEYS.map((key) => {

                  const nutrient = result[key];

                  return (

                    <div
                      key={key}
                      className="
                        overflow-hidden
                        rounded-xl
                        border
                        border-slate-200
                        bg-white
                      "
                    >

                      <div className="flex">

                        <div
                          aria-hidden="true"
                          className="w-1.5 shrink-0"
                          style={{
                            backgroundColor:
                              MACRO_COLORS[key],
                          }}
                        />

                        <div className="min-w-0 flex-1 space-y-4 p-4">

                          <div className="flex items-center justify-between gap-3">

                            <div className="flex items-center gap-2">

                              <span
                                aria-hidden="true"
                                className="h-3 w-3 shrink-0 rounded-full"
                                style={{
                                  backgroundColor:
                                    MACRO_COLORS[key],
                                }}
                              />

                              <h3 className="font-semibold text-slate-800">
                                {t(`nutrients.${key}.label`)}
                              </h3>

                            </div>

                            <span className="text-sm font-semibold text-slate-500">

                              {formatNumber(
                                nutrient.percentage,
                                DISPLAY_PRECISION.percentage,
                              )}%

                            </span>

                          </div>


                          {/* GRAMS AND CALORIES */}

                          <div className="grid grid-cols-2 gap-3">

                            <div>

                              <p className="text-xs text-slate-500">
                                {t("results.gramsLabel")}
                              </p>

                              <p className="mt-1 text-2xl font-bold tabular-nums text-slate-900">

                                {formatNumber(
                                  nutrient.grams,
                                  DISPLAY_PRECISION.macros,
                                )}

                                <span className="ml-1 text-sm font-medium">
                                  g
                                </span>

                              </p>

                            </div>


                            <div>

                              <p className="text-xs text-slate-500">
                                {t("results.caloriesLabel")}
                              </p>

                              <p className="mt-1 text-2xl font-bold tabular-nums text-slate-900">

                                {formatNumber(
                                  nutrient.calories,
                                  DISPLAY_PRECISION.calories,
                                )}

                                <span className="ml-1 text-sm font-medium">
                                  kcal
                                </span>

                              </p>

                            </div>

                          </div>

                        </div>

                      </div>

                    </div>

                  );

                })}

              </div>


              {/* RESULT EXPLANATION */}

              <div
                className="
                  space-y-2
                  rounded-xl
                  border
                  border-green-100
                  bg-green-50/50
                  p-5
                "
              >

                <h3 className="font-semibold text-green-900">
                  {t("results.meaningTitle")}
                </h3>

                <p className="text-sm leading-relaxed text-slate-600">
                  {t("results.meaningDescription")}
                </p>

              </div>

            </div>

          )}

        </div>

      }

      disclaimer={

        <CalculatorDisclaimer
          title={t("disclaimer.title")}
        >

          <p>{t("disclaimer.description")}</p>

          <p>{t("disclaimer.limitations")}</p>

        </CalculatorDisclaimer>

      }

      additionalContent={

        <section
          className="
            space-y-6
            rounded-2xl
            border
            border-slate-200
            bg-white
            p-6
            sm:p-8
          "
        >

          <h2 className="text-2xl font-bold text-[#064E3B]">
            {t("information.title")}
          </h2>

          <p className="leading-relaxed text-slate-600">
            {t("information.description")}
          </p>


          {/* MACRONUTRIENT INFORMATION */}

          <div className="grid grid-cols-1 gap-4 md:grid-cols-3">

            {MACRO_KEYS.map((key) => (

              <div
                key={key}
                className="
                  space-y-3
                  rounded-xl
                  border
                  border-slate-200
                  bg-slate-50
                  p-5
                "
              >

                <div className="flex items-center gap-2">

                  <span
                    aria-hidden="true"
                    className="h-3 w-3 shrink-0 rounded-full"
                    style={{
                      backgroundColor:
                        MACRO_COLORS[key],
                    }}
                  />

                  <h3 className="font-bold text-slate-800">
                    {t(`nutrients.${key}.label`)}
                  </h3>

                </div>

                <p className="text-2xl font-bold text-slate-900">

                  {MACRO_CALORIES_PER_GRAM[key]}

                  <span className="ml-1 text-sm font-medium text-slate-500">
                    kcal/g
                  </span>

                </p>

                <p className="text-sm leading-relaxed text-slate-600">
                  {t(`nutrients.${key}.description`)}
                </p>

              </div>

            ))}

          </div>


          {/* FORMULA */}

          <div
            className="
              space-y-3
              rounded-xl
              border
              border-slate-200
              bg-slate-50
              p-5
            "
          >

            <h3 className="font-semibold text-slate-800">
              {t("information.formulaTitle")}
            </h3>

            <p className="break-words font-mono text-sm leading-relaxed text-slate-700">
              {t("information.formula")}
            </p>

            <p className="text-sm leading-relaxed text-slate-600">
              {t("information.formulaDescription")}
            </p>

          </div>


          {/* RELATIONSHIP WITH TDEE */}

          <div
            className="
              space-y-3
              rounded-xl
              border
              border-green-100
              bg-green-50/50
              p-5
            "
          >

            <h3 className="text-lg font-bold text-[#064E3B]">
              {t("information.tdeeTitle")}
            </h3>

            <p className="text-sm leading-relaxed text-slate-600">
              {t("information.tdeeDescription")}
            </p>

          </div>

        </section>

      }

    >

      {/* =================================================
          CALCULATOR FORM
      ================================================= */}

      <form
        noValidate
        onSubmit={handleCalculate}
        className="space-y-6"
      >

        {/* DAILY CALORIES */}

        <div className="space-y-2">

          <label
            htmlFor={`${formId}-calories`}
            className="block text-sm font-semibold text-slate-700"
          >
            {t("fields.dailyCalories")}
          </label>

          <div className="relative">

            <input
              id={`${formId}-calories`}
              type="number"
              inputMode="decimal"
              min={VALIDATION_LIMITS.dailyCalories.min}
              max={VALIDATION_LIMITS.dailyCalories.max}
              step="any"
              value={dailyCalories}
              placeholder="2500"
              autoComplete="off"
              aria-invalid={
                Boolean(errors.dailyCalories)
              }
              aria-describedby={
                errors.dailyCalories
                  ? `${formId}-calories-help ${formId}-calories-error`
                  : `${formId}-calories-help`
              }
              onChange={(event) => {
                handleCaloriesChange(
                  event.target.value,
                );
              }}
              className={`
                block
                w-full
                rounded-xl
                border
                bg-white
                py-3.5
                pl-4
                pr-24
                text-base
                text-slate-900
                outline-none
                transition-colors

                [appearance:textfield]
                [&::-webkit-inner-spin-button]:appearance-none
                [&::-webkit-outer-spin-button]:appearance-none

                ${
                  errors.dailyCalories
                    ? "border-red-400 focus:border-red-500 focus:ring-2 focus:ring-red-100"
                    : "border-slate-200 focus:border-green-600 focus:ring-2 focus:ring-green-100"
                }
              `}
            />

            <span
              aria-hidden="true"
              className="
                pointer-events-none
                absolute
                inset-y-0
                right-4
                flex
                items-center
                text-sm
                text-slate-500
              "
            >
              {common("units.kcalPerDay")}
            </span>

          </div>

          <p
            id={`${formId}-calories-help`}
            className="text-xs leading-relaxed text-slate-500"
          >
            {t("fields.dailyCaloriesHelp")}
          </p>

          {errors.dailyCalories && (

            <p
              id={`${formId}-calories-error`}
              className="text-sm font-medium text-red-600"
            >
              {errors.dailyCalories}
            </p>

          )}

        </div>


        {/* =================================================
            MACRO DISTRIBUTION
        ================================================= */}

        <fieldset
          aria-describedby={
            errors.distribution
              ? `${formId}-distribution-help ${formId}-distribution-error`
              : `${formId}-distribution-help`
          }
          className="space-y-4"
        >

          <legend className="text-sm font-semibold text-slate-700">
            {t("fields.distribution")}
          </legend>

          <p
            id={`${formId}-distribution-help`}
            className="text-sm leading-relaxed text-slate-500"
          >
            {t("fields.distributionHelp")}
          </p>


          {/* PERCENTAGE INPUTS */}

          {MACRO_KEYS.map((key) => {

            const fieldId = `${formId}-${key}`;

            const error = errors[key];

            return (

              <div
                key={key}
                className="space-y-2"
              >

                <label
                  htmlFor={fieldId}
                  className="flex items-center gap-2 text-sm font-semibold text-slate-700"
                >

                  <span
                    aria-hidden="true"
                    className="h-3 w-3 shrink-0 rounded-full"
                    style={{
                      backgroundColor:
                        MACRO_COLORS[key],
                    }}
                  />

                  {t(`nutrients.${key}.label`)}

                </label>


                <div className="relative">

                  <input
                    id={fieldId}
                    type="number"
                    inputMode="decimal"
                    min={VALIDATION_LIMITS.macroPercentage.min}
                    max={VALIDATION_LIMITS.macroPercentage.max}
                    step="any"
                    value={distribution[key]}
                    autoComplete="off"
                    aria-invalid={Boolean(error)}
                    aria-describedby={
                      error
                        ? `${fieldId}-error`
                        : undefined
                    }
                    onChange={(event) => {

                      handleDistributionChange(
                        key,
                        event.target.value,
                      );

                    }}
                    className={`
                      block
                      w-full
                      rounded-xl
                      border
                      bg-white
                      py-3.5
                      pl-4
                      pr-12
                      text-base
                      text-slate-900
                      outline-none
                      transition-colors

                      [appearance:textfield]
                      [&::-webkit-inner-spin-button]:appearance-none
                      [&::-webkit-outer-spin-button]:appearance-none

                      ${
                        error
                          ? "border-red-400 focus:border-red-500 focus:ring-2 focus:ring-red-100"
                          : "border-slate-200 focus:border-green-600 focus:ring-2 focus:ring-green-100"
                      }
                    `}
                  />

                  <span
                    aria-hidden="true"
                    className="
                      pointer-events-none
                      absolute
                      inset-y-0
                      right-4
                      flex
                      items-center
                      text-sm
                      text-slate-500
                    "
                  >
                    %
                  </span>

                </div>

                {error && (

                  <p
                    id={`${fieldId}-error`}
                    className="text-sm font-medium text-red-600"
                  >
                    {error}
                  </p>

                )}

              </div>

            );

          })}


          {/* ===============================================
              DISTRIBUTION TOTAL
          =============================================== */}

          <div
            className={`
              space-y-3
              rounded-xl
              border
              p-4

              ${
                isDistributionValid
                  ? "border-green-200 bg-green-50"
                  : "border-amber-200 bg-amber-50"
              }
            `}
          >

            <div className="flex items-center justify-between gap-3">

              <span className="text-sm font-semibold text-slate-700">
                {t("fields.totalDistribution")}
              </span>

              <span
                className={`
                  text-lg
                  font-bold
                  tabular-nums

                  ${
                    isDistributionValid
                      ? "text-green-700"
                      : "text-amber-700"
                  }
                `}
              >

                {formatNumber(
                  distributionTotal,
                  DISPLAY_PRECISION.percentage,
                )}%

              </span>

            </div>


            {/* DISTRIBUTION PREVIEW */}

            <div
              aria-hidden="true"
              className="
                flex
                h-3
                overflow-hidden
                rounded-full
                bg-white
              "
            >

              {MACRO_KEYS.map((key) => {

                const value = parsedDistribution[key];

                const safeValue =
                  Number.isFinite(value)
                    ? Math.min(100, Math.max(0, value))
                    : 0;

                const denominator = Math.max(
                  100,
                  MACRO_KEYS.reduce(
                    (total, macroKey) => {

                      const percentage =
                        parsedDistribution[macroKey];

                      return total + (
                        Number.isFinite(percentage)
                          ? Math.min(
                              100,
                              Math.max(0, percentage),
                            )
                          : 0
                      );

                    },
                    0,
                  ),
                );

                return (

                  <div
                    key={key}
                    className="shrink-0 transition-all duration-200"
                    style={{
                      width: `${
                        (safeValue / denominator) * 100
                      }%`,
                      backgroundColor:
                        MACRO_COLORS[key],
                    }}
                  />

                );

              })}

            </div>

            <p
              aria-live="polite"
              className={`
                text-xs
                font-medium

                ${
                  isDistributionValid
                    ? "text-green-700"
                    : "text-amber-700"
                }
              `}
            >
              {isDistributionValid
                ? t("fields.distributionValid")
                : t("fields.distributionInvalid")}
            </p>

          </div>


          {/* DISTRIBUTION ERROR */}

          {errors.distribution && (

            <p
              id={`${formId}-distribution-error`}
              className="text-sm font-medium text-red-600"
            >
              {errors.distribution}
            </p>

          )}


          {/* RESTORE DEFAULT DISTRIBUTION */}

          <button
            type="button"
            onClick={handleRestoreDistribution}
            className="
              inline-flex
              items-center
              gap-2
              rounded-md
              text-sm
              font-semibold
              text-green-700
              hover:text-green-900
              focus-visible:outline-none
              focus-visible:ring-2
              focus-visible:ring-green-600
              focus-visible:ring-offset-2
            "
          >

            <svg
              aria-hidden="true"
              xmlns="http://www.w3.org/2000/svg"
              width="16"
              height="16"
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              strokeWidth="1.8"
              strokeLinecap="round"
              strokeLinejoin="round"
            >
              <path d="M3 12a9 9 0 1 1 9 9"/>
              <path d="M3 12V5"/>
              <path d="M3 12h7"/>
            </svg>

            {t("actions.restoreDistribution")}

          </button>

          <p className="text-xs leading-relaxed text-slate-500">
            {t("fields.defaultDistributionNote")}
          </p>

        </fieldset>


        {/* GENERAL ERROR */}

        {errors.general && (

          <p
            role="alert"
            className="
              rounded-xl
              border
              border-red-200
              bg-red-50
              p-4
              text-sm
              text-red-700
            "
          >
            {errors.general}
          </p>

        )}


        {/* ACTIONS */}

        <CalculatorActions
          calculateLabel={common("actions.calculate")}
          resetLabel={common("actions.reset")}
          onReset={handleReset}
        />

      </form>

    </FitnessToolLayout>
  );
}