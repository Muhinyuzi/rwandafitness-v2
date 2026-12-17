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
  BMRResult,
  UnitSystem,
  CalculationError,
} from "../types/fitness-tools.types";

import {
  DEFAULT_UNIT_SYSTEM,
  DISPLAY_PRECISION,
  VALIDATION_LIMITS,
} from "../constants/fitness-tools.constants";

import {calculateBMR} from "../utils/bmr.utils";

import {
  convertWeightBetweenSystems,
  centimetersToFeetAndInches,
  feetAndInchesToCentimeters,
  feetAndInchesToInches,
} from "../utils/unit-conversion.utils";


// =========================================================
// TYPES
// =========================================================

interface BMRFormErrors extends BodyMeasurementsErrors {
  age?: string;
  sex?: string;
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


// =========================================================
// BMR CALCULATOR
// =========================================================

export default function BMRCalculator() {

  const t = useTranslations("FitnessTools.bmr");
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

  const [age, setAge] =
    useState("");

  const [sex, setSex] =
    useState<BiologicalSex | "">("");

  const [errors, setErrors] =
    useState<BMRFormErrors>({});

  const [result, setResult] =
    useState<BMRResult | null>(null);


  // =======================================================
  // CLEAR FIELD ERROR
  // =======================================================

  function clearFieldError(
    field: keyof BMRFormErrors,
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
  // AGE CHANGE
  // =======================================================

  function handleAgeChange(value: string) {

    setAge(value);

    clearFieldError("age");
  }


  // =======================================================
  // SEX CHANGE
  // =======================================================

  function handleSexChange(value: BiologicalSex) {

    setSex(value);

    clearFieldError("sex");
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


      // Convert weight.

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


      // Convert metric height to feet and inches.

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

        // Convert imperial height to centimeters.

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
  // CALCULATE BMR
  // =======================================================

  function handleCalculate(
    event: FormEvent<HTMLFormElement>,
  ) {

    event.preventDefault();

    const nextErrors: BMRFormErrors = {};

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
    // METRIC HEIGHT VALIDATION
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

      // ===================================================
      // IMPERIAL HEIGHT VALIDATION
      // ===================================================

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
      (sex !== "male" && sex !== "female")
    ) {

      setErrors(nextErrors);
      setResult(null);

      return;
    }


    // =====================================================
    // EXECUTE BMR CALCULATION
    // =====================================================

    const calculation = calculateBMR({
      age: parsedAge,
      sex,
      weight,
      height,
      unitSystem,
    });


    if (!calculation.success) {

      for (const error of calculation.errors) {

        switch (error.field) {

          case "weight":

            nextErrors.weight =
              translateError(error);

            break;

          case "height":

            nextErrors.height =
              translateError(error);

            break;

          case "age":

            nextErrors.age =
              translateError(error);

            break;

          case "sex":

            nextErrors.sex =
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

    setMeasurements({
      ...INITIAL_MEASUREMENTS,
    });

    setAge("");
    setSex("");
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
          <path d="M12 22c4.4 0 8-3.6 8-8 0-3-2-5.5-4-7-1 2-2 3-3 3 1-4-2-7-4-8 0 3-1 5-3 7-1.5 1.5-2 3-2 5 0 4.4 3.6 8 8 8Z"/>
          <path d="M12 22c-2 0-3.5-1.5-3.5-3.5 0-1.5 1.5-3 3.5-5 2 2 3.5 3.5 3.5 5C15.5 20.5 14 22 12 22Z"/>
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

                <svg
                  aria-hidden="true"
                  xmlns="http://www.w3.org/2000/svg"
                  width="30"
                  height="30"
                  viewBox="0 0 24 24"
                  fill="none"
                  stroke="currentColor"
                  strokeWidth="1.7"
                  strokeLinecap="round"
                  strokeLinejoin="round"
                >
                  <path d="M3 3v18h18"/>
                  <path d="M7 14v3"/>
                  <path d="M12 9v8"/>
                  <path d="M17 5v12"/>
                </svg>

              </div>

              <h3
                className="
                  text-lg
                  font-bold
                  text-slate-800
                "
              >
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

              {/* BMR VALUE */}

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

                <p
                  className="
                    text-sm
                    font-semibold
                    text-green-800
                  "
                >
                  {t("results.bmrLabel")}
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
                  {result.caloriesPerDay.toFixed(
                    DISPLAY_PRECISION.calories,
                  )}
                </p>

                <p
                  className="
                    mt-2
                    text-base
                    font-medium
                    text-green-700
                  "
                >
                  {common("units.kcalPerDay")}
                </p>

              </div>


              {/* FORMULA USED */}

              <div
                className="
                  flex
                  items-center
                  justify-between
                  gap-4
                  rounded-xl
                  border
                  border-slate-200
                  bg-white
                  p-4
                "
              >

                <span
                  className="
                    text-sm
                    text-slate-500
                  "
                >
                  {t("results.formulaLabel")}
                </span>

                <span
                  className="
                    text-right
                    text-sm
                    font-semibold
                    text-slate-800
                  "
                >
                  Mifflin-St Jeor
                </span>

              </div>


              {/* RESULT EXPLANATION */}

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

                <h3
                  className="
                    font-semibold
                    text-slate-800
                  "
                >
                  {t("results.meaningTitle")}
                </h3>

                <p
                  className="
                    text-sm
                    leading-relaxed
                    text-slate-600
                  "
                >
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

          <h2
            className="
              text-2xl
              font-bold
              text-[#064E3B]
            "
          >
            {t("information.title")}
          </h2>

          <p
            className="
              leading-relaxed
              text-slate-600
            "
          >
            {t("information.description")}
          </p>


          {/* FORMULAS */}

          <div
            className="
              grid
              grid-cols-1
              gap-4
              md:grid-cols-2
            "
          >

            {/* MALE FORMULA */}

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

              <h3
                className="
                  font-semibold
                  text-slate-800
                "
              >
                {t("information.maleFormula")}
              </h3>

              <p
                className="
                  break-words
                  font-mono
                  text-sm
                  leading-relaxed
                  text-slate-700
                "
              >
                BMR = 10W + 6.25H − 5A + 5
              </p>

            </div>


            {/* FEMALE FORMULA */}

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

              <h3
                className="
                  font-semibold
                  text-slate-800
                "
              >
                {t("information.femaleFormula")}
              </h3>

              <p
                className="
                  break-words
                  font-mono
                  text-sm
                  leading-relaxed
                  text-slate-700
                "
              >
                BMR = 10W + 6.25H − 5A − 161
              </p>

            </div>

          </div>


          {/* FORMULA VARIABLES */}

          <div
            className="
              space-y-2
              text-sm
              text-slate-600
            "
          >

            <p>
              <strong>W:</strong>{" "}
              {t("information.weightVariable")}
            </p>

            <p>
              <strong>H:</strong>{" "}
              {t("information.heightVariable")}
            </p>

            <p>
              <strong>A:</strong>{" "}
              {t("information.ageVariable")}
            </p>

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

            <h3
              className="
                text-lg
                font-bold
                text-[#064E3B]
              "
            >
              {t("information.bmrVsTdeeTitle")}
            </h3>

            <p
              className="
                text-sm
                leading-relaxed
                text-slate-600
              "
            >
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
            BIOLOGICAL SEX
        ================================================= */}

        <fieldset
          aria-describedby={
            errors.sex
              ? `${formId}-sex-error`
              : undefined
          }
          className="space-y-2"
        >

          <legend
            className="
              text-sm
              font-semibold
              text-slate-700
            "
          >
            {common("fields.sex")}
          </legend>

          <div className="grid grid-cols-2 gap-3">

            {(["male", "female"] as const).map(
              (option) => {

                const selected = sex === option;

                return (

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
                        selected
                          ? `
                            border-green-600
                            bg-green-50
                            text-green-800
                          `
                          : errors.sex
                            ? `
                              border-red-400
                              bg-white
                              text-slate-600
                            `
                            : `
                              border-slate-200
                              bg-white
                              text-slate-600
                              hover:bg-slate-50
                            `
                      }
                    `}
                  >

                    <input
                      type="radio"
                      name={`${formId}-sex`}
                      value={option}
                      checked={selected}
                      aria-invalid={Boolean(errors.sex)}
                      onChange={() => {
                        handleSexChange(option);
                      }}
                      className="sr-only"
                    />

                    {common(`sex.${option}`)}

                  </label>

                );

              },
            )}

          </div>

          {errors.sex && (

            <p
              id={`${formId}-sex-error`}
              className="
                text-sm
                font-medium
                text-red-600
              "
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
            className="
              block
              text-sm
              font-semibold
              text-slate-700
            "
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
                handleAgeChange(event.target.value);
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
                    ? `
                      border-red-400
                      focus:border-red-500
                      focus:ring-2
                      focus:ring-red-100
                    `
                    : `
                      border-slate-200
                      focus:border-green-600
                      focus:ring-2
                      focus:ring-green-100
                    `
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
              className="
                text-sm
                font-medium
                text-red-600
              "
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
          calculateLabel={
            common("actions.calculate")
          }
          resetLabel={
            common("actions.reset")
          }
          onReset={handleReset}
        />

      </form>

    </FitnessToolLayout>
  );
}