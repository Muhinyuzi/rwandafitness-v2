"use client";

import {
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
  BMIResult,
  UnitSystem,
  CalculationError,
} from "../types/fitness-tools.types";

import {
  DEFAULT_UNIT_SYSTEM,
  BMI_CATEGORY_COLORS,
  BMI_CATEGORIES,
  DISPLAY_PRECISION,
} from "../constants/fitness-tools.constants";

import {
  calculateBMI,
} from "../utils/bmi.utils";

import {
  convertWeightBetweenSystems,
  centimetersToFeetAndInches,
  feetAndInchesToCentimeters,
  feetAndInchesToInches,
} from "../utils/unit-conversion.utils";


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


function formatNumber(
  value: number,
  precision: number = 1,
): string {

  return value.toFixed(precision);
}


// =========================================================
// BMI SCALE
// =========================================================

interface BMIScaleProps {
  bmi: number;
  label: string;
}

function BMIScale({
  bmi,
  label,
}: BMIScaleProps) {

  const scaleMin = 10;
  const scaleMax = 50;

  const segments = [
    {min: 10, max: 18.5, category: "underweight"},
    {min: 18.5, max: 25, category: "normal"},
    {min: 25, max: 30, category: "overweight"},
    {min: 30, max: 35, category: "obesity_class_1"},
    {min: 35, max: 40, category: "obesity_class_2"},
    {min: 40, max: 50, category: "obesity_class_3"},
  ] as const;

  const markers = [
    10,
    18.5,
    25,
    30,
    35,
    40,
    50,
  ];

  const position = Math.min(
    100,
    Math.max(
      0,
      ((bmi - scaleMin) /
        (scaleMax - scaleMin)) * 100,
    ),
  );

  return (
    <div
      role="img"
      aria-label={`${label}: ${bmi.toFixed(1)}`}
      className="space-y-3"
    >

      <div
        aria-hidden="true"
        className="relative pt-5"
      >

        {/* BMI INDICATOR */}

        <div
          className="
            absolute
            top-0
            z-10
            -translate-x-1/2
          "
          style={{
            left: `${position}%`,
          }}
        >

          <div
            className="
              h-0
              w-0
              border-l-[6px]
              border-r-[6px]
              border-t-[9px]
              border-l-transparent
              border-r-transparent
              border-t-slate-800
            "
          />

        </div>


        {/* COLOR SCALE */}

        <div
          className="
            flex
            h-4
            overflow-hidden
            rounded-full
          "
        >

          {segments.map((segment) => (

            <div
              key={segment.category}
              style={{
                width: `${
                  ((segment.max - segment.min) /
                    (scaleMax - scaleMin)) * 100
                }%`,

                backgroundColor:
                  BMI_CATEGORY_COLORS[segment.category],
              }}
            />

          ))}

        </div>


        {/* SCALE MARKERS */}

        <div className="relative mt-2 h-5">

          {markers.map((marker) => (

            <span
              key={marker}
              className={`
                absolute
                text-[10px]
                font-medium
                text-slate-500
                sm:text-xs

                ${
                  marker === scaleMin
                    ? ""
                    : marker === scaleMax
                      ? "-translate-x-full"
                      : "-translate-x-1/2"
                }
              `}
              style={{
                left: `${
                  ((marker - scaleMin) /
                    (scaleMax - scaleMin)) * 100
                }%`,
              }}
            >
              {marker === scaleMax
                ? `${marker}+`
                : marker}
            </span>

          ))}

        </div>

      </div>

    </div>
  );
}


// =========================================================
// BMI CALCULATOR
// =========================================================

export default function BMICalculator() {

  const t = useTranslations("FitnessTools.bmi");
  const common = useTranslations("FitnessTools.common");


  // =======================================================
  // STATE
  // =======================================================

  const [unitSystem, setUnitSystem] =
    useState<UnitSystem>(DEFAULT_UNIT_SYSTEM);

  const [measurements, setMeasurements] =
    useState<BodyMeasurementsValues>({
      ...INITIAL_MEASUREMENTS,
    });

  const [errors, setErrors] =
    useState<BodyMeasurementsErrors>({});

  const [result, setResult] =
    useState<BMIResult | null>(null);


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

    setErrors((previous) => {

      const next = {...previous};

      delete next[field];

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


      // Convert height from centimeters
      // to feet and inches.

      if (nextUnitSystem === "imperial") {

        const height = parseNumber(previous.height);

        if (Number.isFinite(height) && height > 0) {

          const converted =
            centimetersToFeetAndInches(height);

          let feet = converted.feet;

          let inches = Number(
            converted.inches.toFixed(4),
          );

          // Prevent rounding from producing 12 inches.

          if (inches >= 12) {
            feet += 1;
            inches = 0;
          }

          next.heightFeet = String(feet);
          next.heightInches = String(inches);

        }

      } else {

        // Convert feet and inches to centimeters.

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
  // TRANSLATE CALCULATION ERRORS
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
            min: formatNumber(error.min, 2),
            max: formatNumber(error.max, 2),
          });

        }

        return common("errors.invalidValue");

      default:
        return common("errors.invalidValue");

    }
  }


  // =======================================================
  // CALCULATE
  // =======================================================

  function handleCalculate(
    event: FormEvent<HTMLFormElement>,
  ) {

    event.preventDefault();

    const nextErrors: BodyMeasurementsErrors = {};

    const weight = parseNumber(
      measurements.weight,
    );

    let height = Number.NaN;


    // =====================================================
    // WEIGHT
    // =====================================================

    if (measurements.weight.trim() === "") {

      nextErrors.weight =
        common("errors.required");

    } else if (!Number.isFinite(weight)) {

      nextErrors.weight =
        common("errors.invalidNumber");

    }


    // =====================================================
    // METRIC HEIGHT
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
      // IMPERIAL HEIGHT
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

    if (Object.keys(nextErrors).length > 0) {

      setErrors(nextErrors);
      setResult(null);

      return;
    }


    // =====================================================
    // EXECUTE BMI CALCULATION
    // =====================================================

    const calculation = calculateBMI({
      weight,
      height,
      unitSystem,
    });


    if (!calculation.success) {

      for (const error of calculation.errors) {

        if (error.field === "weight") {

          nextErrors.weight =
            translateError(error);

        }

        if (error.field === "height") {

          nextErrors.height =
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

    setErrors({});
    setResult(null);

  }


  // =======================================================
  // RESULT HELPERS
  // =======================================================

  const weightUnit =
    unitSystem === "metric" ? "kg" : "lb";

  const categoryColor = result
    ? BMI_CATEGORY_COLORS[result.category]
    : undefined;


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


      // ===================================================
      // HERO ICON
      // ===================================================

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
          <rect
            x="3"
            y="3"
            width="18"
            height="18"
            rx="3"
          />
          <path d="M7 8a5 5 0 0 1 10 0"/>
          <path d="m12 8 3-3"/>
        </svg>

      }


      // ===================================================
      // RESULTS
      // ===================================================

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

            <div className="space-y-7">

              {/* BMI VALUE */}

              <div
                className="
                  rounded-2xl
                  border
                  border-slate-100
                  bg-slate-50
                  px-5
                  py-7
                  text-center
                "
              >

                <p
                  className="
                    text-sm
                    font-medium
                    text-slate-500
                  "
                >
                  {t("results.bmiLabel")}
                </p>

                <p
                  className="
                    mt-2
                    text-5xl
                    font-extrabold
                    tabular-nums
                    text-slate-900
                    sm:text-6xl
                  "
                >
                  {formatNumber(
                    result.bmi,
                    DISPLAY_PRECISION.bmi,
                  )}
                </p>

                <div
                  className="
                    mt-4
                    inline-flex
                    items-center
                    gap-2
                    rounded-full
                    border
                    border-slate-200
                    bg-white
                    px-4
                    py-2
                  "
                >

                  <span
                    aria-hidden="true"
                    className="
                      h-3
                      w-3
                      shrink-0
                      rounded-full
                    "
                    style={{
                      backgroundColor: categoryColor,
                    }}
                  />

                  <span
                    className="
                      text-sm
                      font-semibold
                      text-slate-800
                    "
                  >
                    {t(
                      `categories.${result.category}`,
                    )}
                  </span>

                </div>

              </div>


              {/* BMI SCALE */}

              <BMIScale
                bmi={result.bmi}
                label={t("results.bmiLabel")}
              />


              {/* CATEGORY LEGEND */}

              <div
                className="
                  grid
                  grid-cols-1
                  gap-2
                  sm:grid-cols-2
                "
              >

                {BMI_CATEGORIES.map((category) => (

                  <div
                    key={category}
                    className="
                      flex
                      items-center
                      gap-2
                      text-xs
                      text-slate-600
                    "
                  >

                    <span
                      aria-hidden="true"
                      className="
                        h-2.5
                        w-2.5
                        shrink-0
                        rounded-full
                      "
                      style={{
                        backgroundColor:
                          BMI_CATEGORY_COLORS[category],
                      }}
                    />

                    {t(`categories.${category}`)}

                  </div>

                ))}

              </div>


              {/* REFERENCE WEIGHT RANGE */}

              <div
                className="
                  space-y-2
                  rounded-xl
                  border
                  border-green-100
                  bg-green-50/60
                  p-5
                "
              >

                <p
                  className="
                    text-sm
                    font-semibold
                    text-green-800
                  "
                >
                  {t("results.referenceWeight")}
                </p>

                <p
                  className="
                    text-2xl
                    font-bold
                    tabular-nums
                    text-green-900
                  "
                >

                  {formatNumber(
                    result.healthyWeightMin,
                    DISPLAY_PRECISION.bodyWeight,
                  )}

                  {" – "}

                  {formatNumber(
                    result.healthyWeightMax,
                    DISPLAY_PRECISION.bodyWeight,
                  )}

                  {" "}

                  {weightUnit}

                </p>

                <p
                  className="
                    text-sm
                    leading-relaxed
                    text-slate-600
                  "
                >
                  {t("results.referenceDescription")}
                </p>

              </div>

            </div>

          )}

        </div>

      }


      // ===================================================
      // DISCLAIMER
      // ===================================================

      disclaimer={

        <CalculatorDisclaimer
          title={t("disclaimer.title")}
        >

          <p>{t("disclaimer.description")}</p>

          <p>{t("disclaimer.limitations")}</p>

        </CalculatorDisclaimer>

      }


      // ===================================================
      // EDUCATIONAL CONTENT
      // ===================================================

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

            <p
              className="
                text-sm
                font-semibold
                text-slate-500
              "
            >
              {t("information.formulaTitle")}
            </p>

            <p
              className="
                mt-3
                text-xl
                font-bold
                text-slate-900
              "
            >
              BMI = kg / m²
            </p>

          </div>


          {/* BMI CLASSIFICATION TABLE */}

          <div className="overflow-x-auto">

            <table className="w-full text-sm">

              <thead>

                <tr
                  className="
                    border-b
                    border-slate-200
                    text-left
                  "
                >

                  <th
                    scope="col"
                    className="px-3 py-3"
                  >
                    {t("information.category")}
                  </th>

                  <th
                    scope="col"
                    className="px-3 py-3"
                  >
                    {t("information.range")}
                  </th>

                </tr>

              </thead>

              <tbody>

                {[
                  {
                    category: "underweight",
                    range: "< 18.5",
                  },
                  {
                    category: "normal",
                    range: "18.5 – < 25",
                  },
                  {
                    category: "overweight",
                    range: "25 – < 30",
                  },
                  {
                    category: "obesity_class_1",
                    range: "30 – < 35",
                  },
                  {
                    category: "obesity_class_2",
                    range: "35 – < 40",
                  },
                  {
                    category: "obesity_class_3",
                    range: "≥ 40",
                  },
                ].map((item) => (

                  <tr
                    key={item.category}
                    className="
                      border-b
                      border-slate-100
                      last:border-0
                    "
                  >

                    <td
                      className="
                        px-3
                        py-3
                        text-slate-700
                      "
                    >
                      {t(
                        `categories.${item.category}`,
                      )}
                    </td>

                    <td
                      className="
                        whitespace-nowrap
                        px-3
                        py-3
                        font-medium
                        tabular-nums
                        text-slate-700
                      "
                    >
                      {item.range}
                    </td>

                  </tr>

                ))}

              </tbody>

            </table>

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

        <UnitSystemSelector
          value={unitSystem}
          onChange={handleUnitSystemChange}
          label={common("fields.unitSystem")}
          metricLabel={common("units.metric")}
          imperialLabel={common("units.imperial")}
        />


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