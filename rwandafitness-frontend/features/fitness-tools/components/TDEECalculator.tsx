"use client";

import {
  useId,
  useState,
  type FormEvent,
} from "react";

import {useTranslations} from "next-intl";

import FitnessToolLayout from "./FitnessToolLayout";
import UnitSystemSelector from "./UnitSystemSelector";
import BodyMeasurementsFields from "./BodyMeasurementsFields";
import CalculatorActions from "./CalculatorActions";
import CalculatorDisclaimer from "./CalculatorDisclaimer";

import type {
  BodyMeasurementsValues,
  BodyMeasurementsErrors,
} from "./BodyMeasurementsFields";

import type {
  BiologicalSex,
  ActivityLevel,
  TDEEResult,
  UnitSystem,
  CalculationError,
} from "../types/fitness-tools.types";

import {
  DEFAULT_UNIT_SYSTEM,
  DISPLAY_PRECISION,
  VALIDATION_LIMITS,
  ACTIVITY_LEVELS,
  ACTIVITY_MULTIPLIERS,
} from "../constants/fitness-tools.constants";

import {
  calculateTDEE,
  isValidActivityLevel,
} from "../utils/tdee.utils";

import {
  convertWeightBetweenSystems,
  centimetersToFeetAndInches,
  feetAndInchesToCentimeters,
  feetAndInchesToInches,
} from "../utils/unit-conversion.utils";


// =========================================================
// TYPES
// =========================================================

interface TDEEFormErrors extends BodyMeasurementsErrors {
  age?: string;
  sex?: string;
  activityLevel?: string;
  general?: string;
}


// =========================================================
// INITIAL VALUES
// =========================================================

const INITIAL_MEASUREMENTS: BodyMeasurementsValues = {
  weight: "",
  height: "",
  heightFeet: "",
  heightInches: "",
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


function formatInput(value: number): string {
  if (!Number.isFinite(value)) {
    return "";
  }

  return String(Number(value.toFixed(4)));
}


function formatCalories(value: number): string {
  return value.toFixed(DISPLAY_PRECISION.calories);
}


// =========================================================
// TDEE CALCULATOR
// =========================================================

export default function TDEECalculator() {

  const t = useTranslations("FitnessTools.tdee");
  const common = useTranslations("FitnessTools.common");

  const formId = useId();


  // =======================================================
  // STATE
  // =======================================================

  const [unitSystem, setUnitSystem] =
    useState<UnitSystem>(DEFAULT_UNIT_SYSTEM);

  const [measurements, setMeasurements] =
    useState<BodyMeasurementsValues>({
      ...INITIAL_MEASUREMENTS,
    });

  const [age, setAge] = useState("");

  const [sex, setSex] =
    useState<BiologicalSex | "">("");

  const [activityLevel, setActivityLevel] =
    useState<ActivityLevel | "">("");

  const [errors, setErrors] =
    useState<TDEEFormErrors>({});

  const [result, setResult] =
    useState<TDEEResult | null>(null);


  // =======================================================
  // CLEAR FIELD ERROR
  // =======================================================

  function clearFieldError(
    field: keyof TDEEFormErrors,
  ) {

    setErrors((previous) => {

      const next = {...previous};

      delete next[field];
      delete next.general;

      if (
        field === "heightFeet" ||
        field === "heightInches"
      ) {
        delete next.height;
      }

      return next;
    });

    setResult(null);
  }


  // =======================================================
  // MEASUREMENT CHANGE
  // =======================================================

  function handleMeasurementChange(
    field: keyof BodyMeasurementsValues,
    value: string,
  ) {

    setMeasurements((previous) => ({
      ...previous,
      [field]: value,
    }));

    clearFieldError(field);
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

    setMeasurements((previous) => {

      const next: BodyMeasurementsValues = {
        ...INITIAL_MEASUREMENTS,
      };

      const weight = parseNumber(previous.weight);

      if (Number.isFinite(weight) && weight > 0) {

        next.weight = formatInput(
          convertWeightBetweenSystems(
            weight,
            unitSystem,
            nextUnitSystem,
          ),
        );

      }


      // Metric to imperial.

      if (nextUnitSystem === "imperial") {

        const height = parseNumber(previous.height);

        if (Number.isFinite(height) && height > 0) {

          const converted =
            centimetersToFeetAndInches(height);

          let feet = converted.feet;

          let inches = Number(
            converted.inches.toFixed(4),
          );

          if (inches >= 12) {
            feet += 1;
            inches = 0;
          }

          next.heightFeet = String(feet);
          next.heightInches = String(inches);

        }

      } else {

        // Imperial to metric.

        const feet = parseNumber(
          previous.heightFeet,
        );

        const inches = parseNumber(
          previous.heightInches,
        );

        if (
          Number.isInteger(feet) &&
          feet >= 0 &&
          Number.isFinite(inches) &&
          inches >= 0 &&
          inches < 12
        ) {

          next.height = formatInput(
            feetAndInchesToCentimeters(
              feet,
              inches,
            ),
          );

        }

      }

      return next;
    });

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
            min: Number(error.min.toFixed(2)),
            max: Number(error.max.toFixed(2)),
          });

        }

        return common("errors.invalidValue");

      default:
        return common("errors.invalidValue");

    }
  }


  // =======================================================
  // CALCULATE TDEE
  // =======================================================

  function handleCalculate(
    event: FormEvent<HTMLFormElement>,
  ) {

    event.preventDefault();

    const nextErrors: TDEEFormErrors = {};

    const weight = parseNumber(
      measurements.weight,
    );

    const parsedAge = parseNumber(age);

    let height = Number.NaN;


    // =====================================================
    // AGE VALIDATION
    // =====================================================

    if (age.trim() === "") {

      nextErrors.age =
        common("errors.required");

    } else if (
      !Number.isFinite(parsedAge) ||
      !Number.isInteger(parsedAge)
    ) {

      nextErrors.age =
        common("errors.invalidNumber");

    } else if (
      parsedAge < VALIDATION_LIMITS.age.min ||
      parsedAge > VALIDATION_LIMITS.age.max
    ) {

      nextErrors.age =
        common("errors.outOfRange", {
          min: VALIDATION_LIMITS.age.min,
          max: VALIDATION_LIMITS.age.max,
        });

    }


    // =====================================================
    // SEX VALIDATION
    // =====================================================

    if (sex !== "male" && sex !== "female") {

      nextErrors.sex =
        common("errors.required");

    }


    // =====================================================
    // ACTIVITY LEVEL VALIDATION
    // =====================================================

    if (!isValidActivityLevel(activityLevel)) {

      nextErrors.activityLevel =
        common("errors.required");

    }


    // =====================================================
    // WEIGHT VALIDATION
    // =====================================================

    if (measurements.weight.trim() === "") {

      nextErrors.weight =
        common("errors.required");

    } else if (!Number.isFinite(weight)) {

      nextErrors.weight =
        common("errors.invalidNumber");

    }


    // =====================================================
    // HEIGHT VALIDATION
    // =====================================================

    if (unitSystem === "metric") {

      height = parseNumber(
        measurements.height,
      );

      if (measurements.height.trim() === "") {

        nextErrors.height =
          common("errors.required");

      } else if (!Number.isFinite(height)) {

        nextErrors.height =
          common("errors.invalidNumber");

      }

    } else {

      const feet = parseNumber(
        measurements.heightFeet,
      );

      const inches = parseNumber(
        measurements.heightInches,
      );


      if (measurements.heightFeet.trim() === "") {

        nextErrors.heightFeet =
          common("errors.required");

      } else if (
        !Number.isInteger(feet) ||
        feet < 0
      ) {

        nextErrors.heightFeet =
          common("errors.invalidFeet");

      }


      if (measurements.heightInches.trim() === "") {

        nextErrors.heightInches =
          common("errors.required");

      } else if (
        !Number.isFinite(inches) ||
        inches < 0 ||
        inches >= 12
      ) {

        nextErrors.heightInches =
          common("errors.invalidInches");

      }


      if (
        !nextErrors.heightFeet &&
        !nextErrors.heightInches
      ) {

        height = feetAndInchesToInches(
          feet,
          inches,
        );

      }

    }


    // =====================================================
    // CHECK FORM ERRORS
    // =====================================================

    if (
      Object.keys(nextErrors).length > 0 ||
      (sex !== "male" && sex !== "female") ||
      !isValidActivityLevel(activityLevel)
    ) {

      setErrors(nextErrors);
      setResult(null);

      return;
    }


    // =====================================================
    // EXECUTE CALCULATION
    // =====================================================

    const calculation = calculateTDEE({
      age: parsedAge,
      sex,
      weight,
      height,
      unitSystem,
      activityLevel,
    });


    if (!calculation.success) {

      for (const error of calculation.errors) {

        switch (error.field) {

          case "weight":
            nextErrors.weight = translateError(error);
            break;

          case "height":
            nextErrors.height = translateError(error);
            break;

          case "age":
            nextErrors.age = translateError(error);
            break;

          case "sex":
            nextErrors.sex = translateError(error);
            break;

          case "activityLevel":
            nextErrors.activityLevel =
              translateError(error);
            break;

          default:
            nextErrors.general = translateError(error);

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

    setMeasurements({
      ...INITIAL_MEASUREMENTS,
    });

    setAge("");
    setSex("");
    setActivityLevel("");
    setErrors({});
    setResult(null);
  }


  // =======================================================
  // RESULT HELPERS
  // =======================================================

  const additionalEnergy = result
    ? Math.max(0, result.tdee - result.bmr)
    : 0;

  const bmrPercentage = result
    ? (result.bmr / result.tdee) * 100
    : 0;

  const additionalPercentage = result
    ? 100 - bmrPercentage
    : 0;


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
          <path d="M13 2 3 14h9l-1 8 10-12h-9l1-8Z"/>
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
                  <path d="M3 12h4l3-8 4 16 3-8h4"/>
                </svg>

              </div>

              <h3 className="text-lg font-bold text-slate-800">
                {t("results.emptyTitle")}
              </h3>

              <p
                className="
                  max-w-xs
                  text-sm
                  leading-relaxed
                  text-slate-500
                "
              >
                {t("results.emptyDescription")}
              </p>

            </div>

          ) : (

            <div className="space-y-6">

              {/* ===========================================
                  TDEE VALUE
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
                  {t("results.tdeeLabel")}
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
                  {formatCalories(result.tdee)}
                </p>

                <p className="mt-2 font-medium text-green-700">
                  {common("units.kcalPerDay")}
                </p>

                <p
                  className="
                    mx-auto
                    mt-4
                    max-w-xs
                    text-sm
                    leading-relaxed
                    text-slate-600
                  "
                >
                  {t("results.tdeeDescription")}
                </p>

              </div>


              {/* ===========================================
                  BMR AND ADDITIONAL ENERGY
              =========================================== */}

              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">

                <div
                  className="
                    rounded-xl
                    border
                    border-slate-200
                    bg-white
                    p-4
                  "
                >

                  <p className="text-sm text-slate-500">
                    {t("results.bmrLabel")}
                  </p>

                  <p
                    className="
                      mt-2
                      text-2xl
                      font-bold
                      tabular-nums
                      text-slate-900
                    "
                  >
                    {formatCalories(result.bmr)}
                  </p>

                  <p className="mt-1 text-xs text-slate-500">
                    {common("units.kcalPerDay")}
                  </p>

                </div>


                <div
                  className="
                    rounded-xl
                    border
                    border-slate-200
                    bg-white
                    p-4
                  "
                >

                  <p className="text-sm text-slate-500">
                    {t("results.additionalEnergy")}
                  </p>

                  <p
                    className="
                      mt-2
                      text-2xl
                      font-bold
                      tabular-nums
                      text-slate-900
                    "
                  >
                    {formatCalories(additionalEnergy)}
                  </p>

                  <p className="mt-1 text-xs text-slate-500">
                    {common("units.kcalPerDay")}
                  </p>

                </div>

              </div>


              {/* ===========================================
                  ENERGY BREAKDOWN
              =========================================== */}

              <div
                className="
                  space-y-4
                  rounded-xl
                  border
                  border-slate-200
                  p-5
                "
              >

                <h3 className="font-semibold text-slate-800">
                  {t("results.breakdownTitle")}
                </h3>


                {/* ENERGY BAR */}

                <div
                  aria-hidden="true"
                  className="
                    flex
                    h-5
                    overflow-hidden
                    rounded-full
                    bg-slate-100
                  "
                >

                  <div
                    className="bg-[#007D36]"
                    style={{
                      width: `${bmrPercentage}%`,
                    }}
                  />

                  <div
                    className="bg-[#078DB2]"
                    style={{
                      width: `${additionalPercentage}%`,
                    }}
                  />

                </div>


                {/* LEGEND */}

                <div className="space-y-3">

                  <div className="flex items-center gap-3">

                    <span
                      aria-hidden="true"
                      className="
                        h-3
                        w-3
                        shrink-0
                        rounded-full
                        bg-[#007D36]
                      "
                    />

                    <span className="flex-1 text-sm text-slate-600">
                      {t("results.bmrLabel")}
                    </span>

                    <span className="text-sm font-semibold text-slate-800">
                      {bmrPercentage.toFixed(1)}%
                    </span>

                  </div>


                  <div className="flex items-center gap-3">

                    <span
                      aria-hidden="true"
                      className="
                        h-3
                        w-3
                        shrink-0
                        rounded-full
                        bg-[#078DB2]
                      "
                    />

                    <span className="flex-1 text-sm text-slate-600">
                      {t("results.additionalEnergy")}
                    </span>

                    <span className="text-sm font-semibold text-slate-800">
                      {additionalPercentage.toFixed(1)}%
                    </span>

                  </div>

                </div>

                <p className="text-xs leading-relaxed text-slate-500">
                  {t("results.breakdownDescription")}
                </p>

              </div>


              {/* ===========================================
                  ACTIVITY INFORMATION
              =========================================== */}

              <div
                className="
                  divide-y
                  divide-slate-100
                  rounded-xl
                  border
                  border-slate-200
                  px-4
                "
              >

                <div className="flex items-center justify-between gap-4 py-4">

                  <span className="text-sm text-slate-500">
                    {t("results.activityLabel")}
                  </span>

                  <span className="text-right text-sm font-semibold text-slate-800">
                    {t(`activity.${result.activityLevel}.label`)}
                  </span>

                </div>


                <div className="flex items-center justify-between gap-4 py-4">

                  <span className="text-sm text-slate-500">
                    {t("results.multiplierLabel")}
                  </span>

                  <span className="font-semibold text-slate-800">
                    × {result.activityMultiplier}
                  </span>

                </div>

              </div>


              {/* ===========================================
                  MEANING
              =========================================== */}

              <div
                className="
                  space-y-2
                  rounded-xl
                  border
                  border-slate-200
                  bg-slate-50
                  p-5
                "
              >

                <h3 className="font-semibold text-slate-800">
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


          {/* FORMULA */}

          <div
            className="
              rounded-xl
              border
              border-slate-200
              bg-slate-50
              p-5
              text-center
            "
          >

            <p className="text-sm font-semibold text-slate-500">
              {t("information.formulaTitle")}
            </p>

            <p className="mt-3 text-xl font-bold text-slate-900">
              {t("information.formula")}
            </p>

            <p className="mt-3 text-sm text-slate-600">
              {t("information.formulaDescription")}
            </p>

          </div>


          {/* ACTIVITY TABLE */}

          <div className="space-y-4">

            <h3 className="text-lg font-bold text-slate-800">
              {t("information.activityTitle")}
            </h3>

            <div className="overflow-x-auto">

              <table className="w-full text-sm">

                <thead>

                  <tr className="border-b border-slate-200 text-left">

                    <th scope="col" className="px-3 py-3">
                      {t("information.activityLevel")}
                    </th>

                    <th scope="col" className="px-3 py-3">
                      {t("information.activityDescription")}
                    </th>

                    <th scope="col" className="px-3 py-3">
                      {t("information.multiplier")}
                    </th>

                  </tr>

                </thead>

                <tbody>

                  {ACTIVITY_LEVELS.map((level) => (

                    <tr
                      key={level}
                      className="
                        border-b
                        border-slate-100
                        last:border-0
                      "
                    >

                      <td className="px-3 py-4 font-semibold text-slate-800">
                        {t(`activity.${level}.label`)}
                      </td>

                      <td className="px-3 py-4 text-slate-600">
                        {t(`activity.${level}.description`)}
                      </td>

                      <td className="px-3 py-4 font-medium tabular-nums text-slate-700">
                        × {ACTIVITY_MULTIPLIERS[level]}
                      </td>

                    </tr>

                  ))}

                </tbody>

              </table>

            </div>

          </div>


          {/* BMR VS TDEE */}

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
              {t("information.bmrVsTdeeTitle")}
            </h3>

            <p className="text-sm leading-relaxed text-slate-600">
              {t("information.bmrVsTdeeDescription")}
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

        {/* UNIT SYSTEM */}

        <UnitSystemSelector
          value={unitSystem}
          onChange={handleUnitSystemChange}
          label={common("fields.unitSystem")}
          metricLabel={common("units.metric")}
          imperialLabel={common("units.imperial")}
        />


        {/* =================================================
            SEX
        ================================================= */}

        <fieldset
          aria-describedby={
            errors.sex
              ? `${formId}-sex-error`
              : undefined
          }
          className="space-y-2"
        >

          <legend className="text-sm font-semibold text-slate-700">
            {common("fields.sex")}
          </legend>

          <div className="grid grid-cols-2 gap-3">

            {(["male", "female"] as const).map(
              (option) => (

                <label
                  key={option}
                  className={`
                    flex
                    cursor-pointer
                    items-center
                    justify-center
                    rounded-xl
                    border
                    px-4
                    py-3.5
                    text-sm
                    font-semibold
                    transition-colors
                    focus-within:ring-2
                    focus-within:ring-green-600
                    focus-within:ring-offset-2

                    ${
                      sex === option
                        ? "border-green-600 bg-green-50 text-green-800"
                        : errors.sex
                          ? "border-red-400 bg-white text-slate-600"
                          : "border-slate-200 bg-white text-slate-600 hover:bg-slate-50"
                    }
                  `}
                >

                  <input
                    type="radio"
                    name={`${formId}-sex`}
                    value={option}
                    checked={sex === option}
                    aria-invalid={Boolean(errors.sex)}
                    onChange={() => {
                      setSex(option);
                      clearFieldError("sex");
                    }}
                    className="sr-only"
                  />

                  {common(`sex.${option}`)}

                </label>

              ),
            )}

          </div>

          {errors.sex && (

            <p
              id={`${formId}-sex-error`}
              className="text-sm font-medium text-red-600"
            >
              {errors.sex}
            </p>

          )}

        </fieldset>


        {/* =================================================
            AGE
        ================================================= */}

        <div className="space-y-2">

          <label
            htmlFor={`${formId}-age`}
            className="block text-sm font-semibold text-slate-700"
          >
            {common("fields.age")}
          </label>

          <div className="relative">

            <input
              id={`${formId}-age`}
              type="number"
              inputMode="numeric"
              min={VALIDATION_LIMITS.age.min}
              max={VALIDATION_LIMITS.age.max}
              step={1}
              value={age}
              placeholder="30"
              autoComplete="off"
              aria-invalid={Boolean(errors.age)}
              aria-describedby={
                errors.age
                  ? `${formId}-age-error`
                  : undefined
              }
              onChange={(event) => {
                setAge(event.target.value);
                clearFieldError("age");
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
                  errors.age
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
              {common("units.years")}
            </span>

          </div>

          {errors.age && (

            <p
              id={`${formId}-age-error`}
              className="text-sm font-medium text-red-600"
            >
              {errors.age}
            </p>

          )}

        </div>


        {/* =================================================
            BODY MEASUREMENTS
        ================================================= */}

        <BodyMeasurementsFields
          unitSystem={unitSystem}
          values={measurements}
          onChange={handleMeasurementChange}

          labels={{
            weight: common("fields.weight"),
            height: common("fields.height"),
            feet: common("fields.feet"),
            inches: common("fields.inches"),
          }}

          errors={errors}
        />


        {/* =================================================
            ACTIVITY LEVEL
        ================================================= */}

        <fieldset
          aria-describedby={
            errors.activityLevel
              ? `${formId}-activity-help ${formId}-activity-error`
              : `${formId}-activity-help`
          }
          className="space-y-3"
        >

          <legend className="text-sm font-semibold text-slate-700">
            {t("fields.activityLevel")}
          </legend>

          <p
            id={`${formId}-activity-help`}
            className="text-sm leading-relaxed text-slate-500"
          >
            {t("fields.activityHelp")}
          </p>


          <div className="space-y-2">

            {ACTIVITY_LEVELS.map((level) => {

              const selected =
                activityLevel === level;

              return (

                <label
                  key={level}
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
                        : errors.activityLevel
                          ? "border-red-300 bg-white"
                          : "border-slate-200 bg-white hover:bg-slate-50"
                    }
                  `}
                >

                  <input
                    type="radio"
                    name={`${formId}-activity`}
                    value={level}
                    checked={selected}
                    aria-invalid={
                      Boolean(errors.activityLevel)
                    }
                    onChange={() => {
                      setActivityLevel(level);
                      clearFieldError("activityLevel");
                    }}
                    className="sr-only"
                  />


                  {/* CUSTOM RADIO INDICATOR */}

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


                  {/* LABEL AND DESCRIPTION */}

                  <div className="min-w-0 flex-1">

                    <div className="flex flex-wrap items-center justify-between gap-2">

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
                        {t(`activity.${level}.label`)}
                      </span>

                      <span className="text-xs font-medium text-slate-500">
                        × {ACTIVITY_MULTIPLIERS[level]}
                      </span>

                    </div>

                    <p className="mt-1 text-xs leading-relaxed text-slate-500">
                      {t(`activity.${level}.description`)}
                    </p>

                  </div>

                </label>

              );

            })}

          </div>

          {errors.activityLevel && (

            <p
              id={`${formId}-activity-error`}
              className="text-sm font-medium text-red-600"
            >
              {errors.activityLevel}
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