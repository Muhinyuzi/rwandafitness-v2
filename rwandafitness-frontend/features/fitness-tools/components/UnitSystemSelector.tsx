"use client";

import {useId} from "react";

import type {
  UnitSystem,
} from "../types/fitness-tools.types";


// =========================================================
// PROPS
// =========================================================

interface UnitSystemSelectorProps {
  value: UnitSystem;
  onChange: (value: UnitSystem) => void;

  label: string;
  metricLabel: string;
  imperialLabel: string;

  disabled?: boolean;
  className?: string;
}


// =========================================================
// COMPONENT
// =========================================================

export default function UnitSystemSelector({
  value,
  onChange,
  label,
  metricLabel,
  imperialLabel,
  disabled = false,
  className = "",
}: UnitSystemSelectorProps) {

  const groupId = useId();

  const options: {
    value: UnitSystem;
    label: string;
    description: string;
  }[] = [
    {
      value: "metric",
      label: metricLabel,
      description: "kg / cm",
    },
    {
      value: "imperial",
      label: imperialLabel,
      description: "lb / ft / in",
    },
  ];

  return (
    <fieldset
      disabled={disabled}
      className={`min-w-0 ${className}`}
    >

      {/* LABEL */}

      <legend
        className="
          mb-2
          text-sm
          font-semibold
          text-slate-700
        "
      >
        {label}
      </legend>


      {/* UNIT OPTIONS */}

      <div
        className="
          grid
          grid-cols-2
          gap-2
          rounded-xl
          border
          border-slate-200
          bg-slate-50
          p-1.5
        "
      >

        {options.map((option) => {

          const isSelected =
            value === option.value;

          const optionId =
            `${groupId}-${option.value}`;

          return (
            <label
              key={option.value}
              htmlFor={optionId}
              className={`
                relative
                flex
                min-w-0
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
                duration-200
                focus-within:ring-2
                focus-within:ring-green-600
                focus-within:ring-offset-2

                ${
                  disabled
                    ? "cursor-not-allowed opacity-60"
                    : "cursor-pointer"
                }

                ${
                  isSelected
                    ? `
                      border-green-600
                      bg-white
                      text-green-800
                      shadow-sm
                    `
                    : `
                      border-transparent
                      text-slate-600
                      hover:bg-white/70
                    `
                }
              `}
            >

              <input
                id={optionId}
                type="radio"
                name={groupId}
                value={option.value}
                checked={isSelected}
                disabled={disabled}
                onChange={() => {
                  if (!disabled) {
                    onChange(option.value);
                  }
                }}
                className="sr-only"
              />


              {/* OPTION LABEL */}

              <span
                className="
                  text-sm
                  font-semibold
                "
              >
                {option.label}
              </span>


              {/* UNIT DESCRIPTION */}

              <span
                className={`
                  text-xs
                  ${
                    isSelected
                      ? "text-green-700"
                      : "text-slate-500"
                  }
                `}
              >
                {option.description}
              </span>

            </label>
          );

        })}

      </div>

    </fieldset>
  );
}