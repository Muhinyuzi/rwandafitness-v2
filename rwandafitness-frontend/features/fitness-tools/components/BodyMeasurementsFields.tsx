"use client";

import {useId} from "react";

import type {
  UnitSystem,
} from "../types/fitness-tools.types";


// =========================================================
// TYPES
// =========================================================

export interface BodyMeasurementsValues {
  weight: string;
  height: string;
  heightFeet: string;
  heightInches: string;
}

export interface BodyMeasurementsLabels {
  weight: string;
  height: string;
  feet: string;
  inches: string;
}

export interface BodyMeasurementsErrors {
  weight?: string;
  height?: string;
  heightFeet?: string;
  heightInches?: string;
}


// =========================================================
// PROPS
// =========================================================

interface BodyMeasurementsFieldsProps {
  unitSystem: UnitSystem;

  values: BodyMeasurementsValues;

  onChange: (
    field: keyof BodyMeasurementsValues,
    value: string,
  ) => void;

  labels: BodyMeasurementsLabels;

  errors?: BodyMeasurementsErrors;

  disabled?: boolean;
  className?: string;
}


// =========================================================
// INTERNAL NUMBER FIELD
// =========================================================

interface MeasurementFieldProps {
  id: string;
  label: string;
  value: string;
  unit: string;

  onChange: (value: string) => void;

  error?: string;
  disabled?: boolean;
  placeholder?: string;

  min?: number;
  max?: number;
  step?: number | "any";
}

function MeasurementField({
  id,
  label,
  value,
  unit,
  onChange,
  error,
  disabled = false,
  placeholder,
  min = 0,
  max,
  step = "any",
}: MeasurementFieldProps) {

  const errorId = `${id}-error`;

  return (
    <div className="min-w-0 space-y-2">

      {/* LABEL */}

      <label
        htmlFor={id}
        className="
          block
          text-sm
          font-semibold
          text-slate-700
        "
      >
        {label}
      </label>


      {/* INPUT WRAPPER */}

      <div className="relative">

        <input
          id={id}
          name={id}
          type="number"
          inputMode={
            step === 1 ? "numeric" : "decimal"
          }
          value={value}
          min={min}
          max={max}
          step={step}
          placeholder={placeholder}
          disabled={disabled}
          autoComplete="off"
          aria-invalid={Boolean(error)}
          aria-describedby={
            error ? errorId : undefined
          }
          onChange={(event) => {
            onChange(event.target.value);
          }}
          className={`
            block
            w-full
            min-w-0
            rounded-xl
            border
            bg-white
            py-3.5
            pl-4
            pr-14
            text-base
            text-slate-900
            outline-none
            transition-colors
            placeholder:text-slate-400

            [appearance:textfield]
            [&::-webkit-inner-spin-button]:appearance-none
            [&::-webkit-outer-spin-button]:appearance-none

            disabled:cursor-not-allowed
            disabled:bg-slate-100
            disabled:opacity-60

            ${
              error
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


        {/* UNIT */}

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
            font-medium
            text-slate-500
          "
        >
          {unit}
        </span>

      </div>


      {/* ERROR */}

      {error && (
        <p
          id={errorId}
          className="
            text-sm
            font-medium
            text-red-600
          "
        >
          {error}
        </p>
      )}

    </div>
  );
}


// =========================================================
// BODY MEASUREMENTS FIELDS
// =========================================================

export default function BodyMeasurementsFields({
  unitSystem,
  values,
  onChange,
  labels,
  errors = {},
  disabled = false,
  className = "",
}: BodyMeasurementsFieldsProps) {

  const groupId = useId();

  const isMetric =
    unitSystem === "metric";

  const heightErrorId =
    `${groupId}-height-error`;

  return (
    <div
      className={`
        grid
        grid-cols-1
        gap-5
        sm:grid-cols-2
        ${className}
      `}
    >

      {/* =================================================
          WEIGHT
      ================================================= */}

      <MeasurementField
        id={`${groupId}-weight`}
        label={labels.weight}
        value={values.weight}
        unit={isMetric ? "kg" : "lb"}
        placeholder={isMetric ? "75" : "165"}
        min={0}
        step="any"
        disabled={disabled}
        error={errors.weight}
        onChange={(value) => {
          onChange("weight", value);
        }}
      />


      {/* =================================================
          METRIC HEIGHT
      ================================================= */}

      {isMetric && (

        <MeasurementField
          id={`${groupId}-height`}
          label={labels.height}
          value={values.height}
          unit="cm"
          placeholder="175"
          min={0}
          step="any"
          disabled={disabled}
          error={errors.height}
          onChange={(value) => {
            onChange("height", value);
          }}
        />

      )}


      {/* =================================================
          IMPERIAL HEIGHT
      ================================================= */}

      {!isMetric && (

        <fieldset
          disabled={disabled}
          aria-invalid={Boolean(errors.height)}
          aria-describedby={
            errors.height
              ? heightErrorId
              : undefined
          }
          className="min-w-0 space-y-2"
        >

          <legend
            className="
              text-sm
              font-semibold
              text-slate-700
            "
          >
            {labels.height}
          </legend>


          <div
            className="
              grid
              grid-cols-2
              gap-2
            "
          >

            {/* FEET */}

            <MeasurementField
              id={`${groupId}-height-feet`}
              label={labels.feet}
              value={values.heightFeet}
              unit="ft"
              placeholder="5"
              min={0}
              step={1}
              disabled={disabled}
              error={errors.heightFeet}
              onChange={(value) => {
                onChange("heightFeet", value);
              }}
            />


            {/* INCHES */}

            <MeasurementField
              id={`${groupId}-height-inches`}
              label={labels.inches}
              value={values.heightInches}
              unit="in"
              placeholder="9"
              min={0}
              max={11.999999}
              step="any"
              disabled={disabled}
              error={errors.heightInches}
              onChange={(value) => {
                onChange("heightInches", value);
              }}
            />

          </div>


          {/* COMBINED HEIGHT ERROR */}

          {errors.height && (
            <p
              id={heightErrorId}
              className="
                text-sm
                font-medium
                text-red-600
              "
            >
              {errors.height}
            </p>
          )}

        </fieldset>

      )}

    </div>
  );
}