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
  UnitSystem,
  OneRepMaxFormula,
  OneRepMaxResult,
  CalculationError,
} from "../types/fitness-tools.types";

import {
  DEFAULT_UNIT_SYSTEM,
  DISPLAY_PRECISION,
  VALIDATION_LIMITS,
} from "../constants/fitness-tools.constants";

import {
  calculateOneRepMax,
} from "../utils/one-rep-max.utils";

import {
  convertWeightBetweenSystems,
  convertWeightFromKg,
} from "../utils/unit-conversion.utils";


// =========================================================
// TYPES
// =========================================================

interface OneRepMaxFormErrors {
  weight?: string;
  repetitions?: string;
  formula?: string;
  general?: string;
}


// =========================================================
// CONSTANTS
// =========================================================

const FORMULAS: readonly OneRepMaxFormula[] = [
  "epley",
  "brzycki",
];

const DEFAULT_FORMULA: OneRepMaxFormula = "epley";


// =========================================================
// HELPERS
// =========================================================

function parseNumber(value: string): number {
  if (value.trim() === "") {
    return Number.NaN;
  }

  return Number(value);
}


function formatInput(value: number): string {
  if (!Number.isFinite(value)) {
    return "";
  }

  return String(Number(value.toFixed(4)));
}


function formatWeight(value: number): string {
  return value.toFixed(
    DISPLAY_PRECISION.liftingWeight,
  );
}


// =========================================================
// DUMBBELL ICON
// =========================================================

function DumbbellIcon({
  size = 30,
}: {
  size?: number;
}) {

  return (
    <svg
      aria-hidden="true"
      xmlns="http://www.w3.org/2000/svg"
      width={size}
      height={size}
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.8"
      strokeLinecap="round"
      strokeLinejoin="round"
    >
      <path d="m6.5 6.5 11 11"/>
      <path d="m21 21-1-1"/>
      <path d="m3 3 1 1"/>
      <path d="m18 22 4-4"/>
      <path d="m2 6 4-4"/>
      <path d="m3 10 7-7"/>
      <path d="m14 21 7-7"/>
    </svg>
  );
}


// =========================================================
// ONE REP MAX CALCULATOR
// =========================================================

export default function OneRepMaxCalculator() {

  const t = useTranslations(
    "FitnessTools.oneRepMax",
  );

  const common = useTranslations(
    "FitnessTools.common",
  );

  const formId = useId();


  // =======================================================
  // STATE
  // =======================================================

  const [unitSystem, setUnitSystem] =
    useState<UnitSystem>(DEFAULT_UNIT_SYSTEM);

  const [weight, setWeight] =
    useState("");

  const [repetitions, setRepetitions] =
    useState("");

  const [formula, setFormula] =
    useState<OneRepMaxFormula>(DEFAULT_FORMULA);

  const [errors, setErrors] =
    useState<OneRepMaxFormErrors>({});

  const [result, setResult] =
    useState<OneRepMaxResult | null>(null);


  // =======================================================
  // DERIVED VALUES
  // =======================================================

  const weightUnit =
    unitSystem === "metric" ? "kg" : "lb";

  const minimumWeight = convertWeightFromKg(
    VALIDATION_LIMITS.liftingWeightKg.min,
    unitSystem,
  );

  const maximumWeight = convertWeightFromKg(
    VALIDATION_LIMITS.liftingWeightKg.max,
    unitSystem,
  );


  // =======================================================
  // CLEAR FIELD ERROR
  // =======================================================

  function clearFieldError(
    field: keyof OneRepMaxFormErrors,
  ) {

    setErrors((previous) => {

      const next = {...previous};

      delete next[field];
      delete next.general;

      return next;

    });

    setResult(null);
  }


  // =======================================================
  // WEIGHT CHANGE
  // =======================================================

  function handleWeightChange(value: string) {

    setWeight(value);

    clearFieldError("weight");
  }


  // =======================================================
  // REPETITIONS CHANGE
  // =======================================================

  function handleRepetitionsChange(value: string) {

    setRepetitions(value);

    clearFieldError("repetitions");
  }


  // =======================================================
  // FORMULA CHANGE
  // =======================================================

  function handleFormulaChange(
    nextFormula: OneRepMaxFormula,
  ) {

    setFormula(nextFormula);

    clearFieldError("formula");
  }


  // =======================================================
  // UNIT SYSTEM CHANGE
  // =======================================================

  function handleUnitSystemChange(
    nextUnitSystem: UnitSystem,
  ) {

    if (nextUnitSystem === unitSystem) {
      return;
    }

    const parsedWeight = parseNumber(weight);

    if (
      Number.isFinite(parsedWeight) &&
      parsedWeight > 0
    ) {

      const convertedWeight =
        convertWeightBetweenSystems(
          parsedWeight,
          unitSystem,
          nextUnitSystem,
        );

      setWeight(
        formatInput(convertedWeight),
      );

    } else {

      setWeight("");

    }

    setUnitSystem(nextUnitSystem);

    setErrors({});

    setResult(null);
  }


  // =======================================================
  // TRANSLATE CALCULATION ERROR
  // =======================================================

  function translateError(
    error: CalculationError,
  ): string {

    switch (error.code) {

      case "required":

        return common("errors.required");

      case "invalid_number":

        return common("errors.invalidNumber");

      case "out_of_range":

        if (
          error.min !== undefined &&
          error.max !== undefined
        ) {

          return common("errors.outOfRange", {
            min: Number(error.min.toFixed(4)),
            max: Number(error.max.toFixed(4)),
          });

        }

        return common("errors.invalidValue");

      default:

        return common("errors.invalidValue");

    }
  }


  // =======================================================
  // CALCULATE ONE REP MAX
  // =======================================================

  function handleCalculate(
    event: FormEvent<HTMLFormElement>,
  ) {

    event.preventDefault();

    const nextErrors: OneRepMaxFormErrors = {};

    const parsedWeight = parseNumber(weight);

    const parsedRepetitions =
      parseNumber(repetitions);


    // =====================================================
    // WEIGHT VALIDATION
    // =====================================================

    if (weight.trim() === "") {

      nextErrors.weight =
        common("errors.required");

    } else if (!Number.isFinite(parsedWeight)) {

      nextErrors.weight =
        common("errors.invalidNumber");

    }


    // =====================================================
    // REPETITIONS VALIDATION
    // =====================================================

    if (repetitions.trim() === "") {

      nextErrors.repetitions =
        common("errors.required");

    } else if (
      !Number.isFinite(parsedRepetitions) ||
      !Number.isInteger(parsedRepetitions)
    ) {

      nextErrors.repetitions =
        common("errors.invalidNumber");

    } else if (
      parsedRepetitions <
        VALIDATION_LIMITS.repetitions.min ||
      parsedRepetitions >
        VALIDATION_LIMITS.repetitions.max
    ) {

      nextErrors.repetitions =
        common("errors.outOfRange", {
          min: VALIDATION_LIMITS.repetitions.min,
          max: VALIDATION_LIMITS.repetitions.max,
        });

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

    const calculation = calculateOneRepMax({
      weight: parsedWeight,
      repetitions: parsedRepetitions,
      unitSystem,
      formula,
    });


    if (!calculation.success) {

      for (const error of calculation.errors) {

        switch (error.field) {

          case "weight":

            nextErrors.weight =
              translateError(error);

            break;

          case "repetitions":

            nextErrors.repetitions =
              translateError(error);

            break;

          case "formula":

            nextErrors.formula =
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

    setWeight("");

    setRepetitions("");

    setFormula(DEFAULT_FORMULA);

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

      icon={<DumbbellIcon/>}

      results={

        <div
          aria-live="polite"
          aria-atomic="true"
        >

          {!result ? (

            <div
              className="
                flex
                min-h-[320px]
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
                <DumbbellIcon/>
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

              {/* ===========================================
                  ESTIMATED ONE REP MAX
              =========================================== */}

              <div
                className="
                  rounded-2xl
                  border
                  border-green-100
                  bg-green-50/60
                  px-5
                  py-8
                  text-center
                "
              >

                <p className="text-sm font-semibold text-green-800">
                  {t("results.oneRepMaxLabel")}
                </p>

                <p
                  className="
                    mt-3
                    text-5xl
                    font-extrabold
                    tabular-nums
                    text-[#064E3B]
                    sm:text-6xl
                  "
                >
                  {formatWeight(
                    result.estimatedOneRepMax,
                  )}
                </p>

                <p className="mt-2 text-lg font-medium text-green-700">
                  {weightUnit}
                </p>

                <p className="mx-auto mt-4 max-w-xs text-sm leading-relaxed text-slate-600">
                  {t("results.oneRepMaxDescription")}
                </p>

              </div>


              {/* ===========================================
                  INPUT SUMMARY
              =========================================== */}

              <div className="grid grid-cols-2 gap-3">

                <div className="rounded-xl border border-slate-200 bg-white p-4">

                  <p className="text-xs text-slate-500">
                    {t("fields.weight")}
                  </p>

                  <p className="mt-2 text-2xl font-bold tabular-nums text-slate-900">

                    {formatWeight(Number(weight))}

                    <span className="ml-1 text-sm font-medium">
                      {weightUnit}
                    </span>

                  </p>

                </div>


                <div className="rounded-xl border border-slate-200 bg-white p-4">

                  <p className="text-xs text-slate-500">
                    {t("fields.repetitions")}
                  </p>

                  <p className="mt-2 text-2xl font-bold tabular-nums text-slate-900">
                    {repetitions}
                  </p>

                </div>

              </div>


              {/* FORMULA USED */}

              <div className="flex items-center justify-between gap-4 rounded-xl border border-slate-200 p-4">

                <span className="text-sm text-slate-500">
                  {t("results.formulaLabel")}
                </span>

                <span className="font-semibold text-slate-800">
                  {t(`formulas.${result.formula}.label`)}
                </span>

              </div>


              {/* ===========================================
                  TRAINING LOAD TABLE
              =========================================== */}

              <section className="overflow-hidden rounded-xl border border-slate-200">

                <div className="space-y-2 border-b border-slate-200 bg-slate-50 p-5">

                  <h3 className="font-bold text-slate-800">
                    {t("results.trainingLoadsTitle")}
                  </h3>

                  <p className="text-xs leading-relaxed text-slate-500">
                    {t("results.trainingLoadsDescription")}
                  </p>

                </div>

                <div className="overflow-x-auto">

                  <table className="w-full text-sm">

                    <thead>

                      <tr className="border-b border-slate-200 bg-white text-left">

                        <th
                          scope="col"
                          className="px-4 py-3 font-semibold text-slate-600"
                        >
                          {t("results.percentage")}
                        </th>

                        <th
                          scope="col"
                          className="px-4 py-3 text-right font-semibold text-slate-600"
                        >
                          {t("results.estimatedLoad")}
                        </th>

                      </tr>

                    </thead>

                    <tbody>

                      {result.trainingLoads.map(
                        (load) => (

                          <tr
                            key={load.percentage}
                            className={`
                              border-b
                              border-slate-100
                              last:border-0

                              ${
                                load.percentage === 100
                                  ? "bg-green-50"
                                  : "bg-white"
                              }
                            `}
                          >

                            <td className="px-4 py-3.5">

                              <div className="flex items-center gap-3">

                                <span
                                  className={`
                                    w-12
                                    shrink-0
                                    font-semibold
                                    tabular-nums

                                    ${
                                      load.percentage === 100
                                        ? "text-green-800"
                                        : "text-slate-700"
                                    }
                                  `}
                                >
                                  {load.percentage}%
                                </span>

                                <div
                                  aria-hidden="true"
                                  className="
                                    hidden
                                    h-2
                                    w-20
                                    overflow-hidden
                                    rounded-full
                                    bg-slate-100
                                    sm:block
                                  "
                                >

                                  <div
                                    className="h-full rounded-full bg-green-600"
                                    style={{
                                      width: `${load.percentage}%`,
                                    }}
                                  />

                                </div>

                              </div>

                            </td>


                            <td
                              className={`
                                px-4
                                py-3.5
                                text-right
                                font-semibold
                                tabular-nums

                                ${
                                  load.percentage === 100
                                    ? "text-green-800"
                                    : "text-slate-800"
                                }
                              `}
                            >

                              {formatWeight(load.weight)}

                              <span className="ml-1 text-xs font-normal">
                                {weightUnit}
                              </span>

                            </td>

                          </tr>

                        ),
                      )}

                    </tbody>

                  </table>

                </div>

              </section>


              {/* SAFETY INFORMATION */}

              <div
                className="
                  space-y-2
                  rounded-xl
                  border
                  border-amber-200
                  bg-amber-50
                  p-5
                "
              >

                <h3 className="font-semibold text-amber-900">
                  {t("results.safetyTitle")}
                </h3>

                <p className="text-sm leading-relaxed text-amber-900/80">
                  {t("results.safetyDescription")}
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


          {/* =============================================
              FORMULA COMPARISON
          ============================================= */}

          <div className="grid grid-cols-1 gap-4 md:grid-cols-2">

            {/* EPLEY */}

            <div className="space-y-4 rounded-xl border border-slate-200 bg-slate-50 p-5">

              <h3 className="text-lg font-bold text-slate-800">
                {t("formulas.epley.label")}
              </h3>

              <p className="break-words font-mono text-sm leading-relaxed text-slate-700">
                1RM = W × (1 + R / 30)
              </p>

              <p className="text-sm leading-relaxed text-slate-600">
                {t("formulas.epley.description")}
              </p>

            </div>


            {/* BRZYCKI */}

            <div className="space-y-4 rounded-xl border border-slate-200 bg-slate-50 p-5">

              <h3 className="text-lg font-bold text-slate-800">
                {t("formulas.brzycki.label")}
              </h3>

              <p className="break-words font-mono text-sm leading-relaxed text-slate-700">
                1RM = W × 36 / (37 − R)
              </p>

              <p className="text-sm leading-relaxed text-slate-600">
                {t("formulas.brzycki.description")}
              </p>

            </div>

          </div>


          {/* FORMULA VARIABLES */}

          <div className="space-y-2 text-sm text-slate-600">

            <p>
              <strong>W:</strong>{" "}
              {t("information.weightVariable")}
            </p>

            <p>
              <strong>R:</strong>{" "}
              {t("information.repetitionsVariable")}
            </p>

            <p>
              {t("information.singleRepNote")}
            </p>

          </div>


          {/* USING THE ESTIMATE */}

          <div className="space-y-3 rounded-xl border border-green-100 bg-green-50/50 p-5">

            <h3 className="text-lg font-bold text-[#064E3B]">
              {t("information.usageTitle")}
            </h3>

            <p className="text-sm leading-relaxed text-slate-600">
              {t("information.usageDescription")}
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

        {/* =================================================
            UNIT SYSTEM
        ================================================= */}

        <fieldset className="space-y-2">

          <legend className="text-sm font-semibold text-slate-700">
            {common("fields.unitSystem")}
          </legend>

          <div className="grid grid-cols-2 gap-2 rounded-xl border border-slate-200 bg-slate-50 p-1.5">

            {(["metric", "imperial"] as const).map(
              (option) => (

                <label
                  key={option}
                  className={`
                    flex
                    cursor-pointer
                    flex-col
                    items-center
                    justify-center
                    gap-1
                    rounded-lg
                    border
                    px-3
                    py-3
                    text-center
                    transition-colors
                    focus-within:ring-2
                    focus-within:ring-green-600
                    focus-within:ring-offset-2

                    ${
                      unitSystem === option
                        ? "border-green-600 bg-white text-green-800 shadow-sm"
                        : "border-transparent text-slate-600 hover:bg-white"
                    }
                  `}
                >

                  <input
                    type="radio"
                    name={`${formId}-unit`}
                    value={option}
                    checked={unitSystem === option}
                    onChange={() => {
                      handleUnitSystemChange(option);
                    }}
                    className="sr-only"
                  />

                  <span className="text-sm font-semibold">
                    {common(`units.${option}`)}
                  </span>

                  <span className="text-xs">
                    {option === "metric" ? "kg" : "lb"}
                  </span>

                </label>

              ),
            )}

          </div>

        </fieldset>


        {/* =================================================
            LIFTING WEIGHT
        ================================================= */}

        <div className="space-y-2">

          <label
            htmlFor={`${formId}-weight`}
            className="block text-sm font-semibold text-slate-700"
          >
            {t("fields.weight")}
          </label>

          <div className="relative">

            <input
              id={`${formId}-weight`}
              type="number"
              inputMode="decimal"
              min={minimumWeight}
              max={maximumWeight}
              step="any"
              value={weight}
              placeholder={
                unitSystem === "metric" ? "80" : "175"
              }
              autoComplete="off"
              aria-invalid={Boolean(errors.weight)}
              aria-describedby={
                errors.weight
                  ? `${formId}-weight-help ${formId}-weight-error`
                  : `${formId}-weight-help`
              }
              onChange={(event) => {
                handleWeightChange(event.target.value);
              }}
              className={`
                block
                w-full
                rounded-xl
                border
                bg-white
                py-3.5
                pl-4
                pr-16
                text-base
                text-slate-900
                outline-none
                transition-colors

                [appearance:textfield]
                [&::-webkit-inner-spin-button]:appearance-none
                [&::-webkit-outer-spin-button]:appearance-none

                ${
                  errors.weight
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
              {weightUnit}
            </span>

          </div>

          <p
            id={`${formId}-weight-help`}
            className="text-xs leading-relaxed text-slate-500"
          >
            {t("fields.weightHelp")}
          </p>

          {errors.weight && (

            <p
              id={`${formId}-weight-error`}
              className="text-sm font-medium text-red-600"
            >
              {errors.weight}
            </p>

          )}

        </div>


        {/* =================================================
            REPETITIONS
        ================================================= */}

        <div className="space-y-3">

          <label
            htmlFor={`${formId}-repetitions`}
            className="block text-sm font-semibold text-slate-700"
          >
            {t("fields.repetitions")}
          </label>

          <input
            id={`${formId}-repetitions`}
            type="number"
            inputMode="numeric"
            min={VALIDATION_LIMITS.repetitions.min}
            max={VALIDATION_LIMITS.repetitions.max}
            step={1}
            value={repetitions}
            placeholder="8"
            autoComplete="off"
            aria-invalid={Boolean(errors.repetitions)}
            aria-describedby={
              errors.repetitions
                ? `${formId}-repetitions-help ${formId}-repetitions-error`
                : `${formId}-repetitions-help`
            }
            onChange={(event) => {
              handleRepetitionsChange(
                event.target.value,
              );
            }}
            className={`
              block
              w-full
              rounded-xl
              border
              bg-white
              px-4
              py-3.5
              text-base
              text-slate-900
              outline-none
              transition-colors

              [appearance:textfield]
              [&::-webkit-inner-spin-button]:appearance-none
              [&::-webkit-outer-spin-button]:appearance-none

              ${
                errors.repetitions
                  ? "border-red-400 focus:border-red-500 focus:ring-2 focus:ring-red-100"
                  : "border-slate-200 focus:border-green-600 focus:ring-2 focus:ring-green-100"
              }
            `}
          />


          {/* QUICK REPETITION SELECTOR */}

          <div
            role="group"
            aria-label={t("fields.quickRepetitions")}
            className="grid grid-cols-5 gap-2"
          >

            {Array.from(
              {length: 10},
              (_, index) => index + 1,
            ).map((rep) => (

              <button
                key={rep}
                type="button"
                aria-pressed={
                  repetitions !== "" &&
                  Number(repetitions) === rep
                }
                onClick={() => {
                  handleRepetitionsChange(
                    String(rep),
                  );
                }}
                className={`
                  rounded-lg
                  border
                  px-2
                  py-3
                  text-sm
                  font-semibold
                  transition-colors
                  focus-visible:outline-none
                  focus-visible:ring-2
                  focus-visible:ring-green-600
                  focus-visible:ring-offset-2

                  ${
                    repetitions !== "" &&
                    Number(repetitions) === rep
                      ? "border-green-600 bg-green-50 text-green-800"
                      : "border-slate-200 bg-white text-slate-600 hover:bg-slate-50"
                  }
                `}
              >
                {rep}
              </button>

            ))}

          </div>

          <p
            id={`${formId}-repetitions-help`}
            className="text-xs leading-relaxed text-slate-500"
          >
            {t("fields.repetitionsHelp")}
          </p>

          {errors.repetitions && (

            <p
              id={`${formId}-repetitions-error`}
              className="text-sm font-medium text-red-600"
            >
              {errors.repetitions}
            </p>

          )}

        </div>


        {/* =================================================
            FORMULA SELECTOR
        ================================================= */}

        <fieldset
          aria-describedby={
            errors.formula
              ? `${formId}-formula-error`
              : undefined
          }
          className="space-y-3"
        >

          <legend className="text-sm font-semibold text-slate-700">
            {t("fields.formula")}
          </legend>

          {FORMULAS.map((option) => {

            const selected = formula === option;

            return (

              <label
                key={option}
                className={`
                  flex
                  cursor-pointer
                  items-start
                  gap-3
                  rounded-xl
                  border
                  p-4
                  transition-colors
                  focus-within:ring-2
                  focus-within:ring-green-600
                  focus-within:ring-offset-2

                  ${
                    selected
                      ? "border-green-600 bg-green-50"
                      : "border-slate-200 bg-white hover:bg-slate-50"
                  }
                `}
              >

                <input
                  type="radio"
                  name={`${formId}-formula`}
                  value={option}
                  checked={selected}
                  aria-invalid={Boolean(errors.formula)}
                  onChange={() => {
                    handleFormulaChange(option);
                  }}
                  className="sr-only"
                />

                <span
                  aria-hidden="true"
                  className={`
                    mt-0.5
                    flex
                    h-5
                    w-5
                    shrink-0
                    items-center
                    justify-center
                    rounded-full
                    border-2

                    ${
                      selected
                        ? "border-green-600"
                        : "border-slate-300"
                    }
                  `}
                >

                  {selected && (

                    <span className="h-2.5 w-2.5 rounded-full bg-green-600"/>

                  )}

                </span>

                <div className="min-w-0 flex-1">

                  <span
                    className={`
                      text-sm
                      font-semibold

                      ${
                        selected
                          ? "text-green-800"
                          : "text-slate-800"
                      }
                    `}
                  >
                    {t(`formulas.${option}.label`)}
                  </span>

                  <p className="mt-1 text-xs leading-relaxed text-slate-500">
                    {t(`formulas.${option}.description`)}
                  </p>

                </div>

              </label>

            );

          })}

          {errors.formula && (

            <p
              id={`${formId}-formula-error`}
              className="text-sm font-medium text-red-600"
            >
              {errors.formula}
            </p>

          )}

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