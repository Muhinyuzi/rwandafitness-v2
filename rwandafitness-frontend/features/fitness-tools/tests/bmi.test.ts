import {describe, expect, it} from "vitest";

import {
  calculateBMI,
  getBMICategory,
  validateBMIInput,
  calculateBMIReferenceWeightRange,
} from "../utils/bmi.utils";

import {
  kilogramsToPounds,
  centimetersToInches,
} from "../utils/unit-conversion.utils";

import type {
  BMIInput,
} from "../types/fitness-tools.types";


// =========================================================
// DEFAULT TEST INPUT
// =========================================================

const validInput: BMIInput = {
  weight: 75,
  height: 175,
  unitSystem: "metric",
};


// =========================================================
// BMI CALCULATION
// =========================================================

describe("BMI calculation", () => {

  it("calculates BMI using metric measurements", () => {
    const result = calculateBMI(validInput);

    expect(result.success).toBe(true);

    if (!result.success) {
      throw new Error("BMI calculation failed");
    }

    expect(result.data.bmi)
      .toBeCloseTo(24.4897959184, 8);

    expect(result.data.category)
      .toBe("normal");

    expect(result.data.unitSystem)
      .toBe("metric");
  });

  it("calculates BMI using imperial measurements", () => {
    const result = calculateBMI({
      weight: 165,
      height: 69,
      unitSystem: "imperial",
    });

    expect(result.success).toBe(true);

    if (!result.success) {
      throw new Error("BMI calculation failed");
    }

    expect(result.data.bmi)
      .toBeCloseTo(24.37, 2);

    expect(result.data.category)
      .toBe("normal");

    expect(result.data.unitSystem)
      .toBe("imperial");
  });

  it("returns equivalent BMI in both unit systems", () => {
    const metricResult = calculateBMI(validInput);

    const imperialResult = calculateBMI({
      weight: kilogramsToPounds(validInput.weight),
      height: centimetersToInches(validInput.height),
      unitSystem: "imperial",
    });

    expect(metricResult.success).toBe(true);
    expect(imperialResult.success).toBe(true);

    if (!metricResult.success || !imperialResult.success) {
      throw new Error("BMI calculation failed");
    }

    expect(imperialResult.data.bmi)
      .toBeCloseTo(metricResult.data.bmi, 10);

    expect(imperialResult.data.category)
      .toBe(metricResult.data.category);
  });

  it("calculates BMI for a person below the reference range", () => {
    const result = calculateBMI({
      weight: 50,
      height: 175,
      unitSystem: "metric",
    });

    expect(result.success).toBe(true);

    if (!result.success) {
      throw new Error("BMI calculation failed");
    }

    expect(result.data.category)
      .toBe("underweight");
  });

  it("calculates BMI for a person above the reference range", () => {
    const result = calculateBMI({
      weight: 85,
      height: 175,
      unitSystem: "metric",
    });

    expect(result.success).toBe(true);

    if (!result.success) {
      throw new Error("BMI calculation failed");
    }

    expect(result.data.category)
      .toBe("overweight");
  });

});


// =========================================================
// BMI CATEGORIES
// =========================================================

describe("BMI categories", () => {

  it.each([
    [16, "underweight"],
    [18.49, "underweight"],

    [18.5, "normal"],
    [22, "normal"],
    [24.99, "normal"],

    [25, "overweight"],
    [27.5, "overweight"],
    [29.99, "overweight"],

    [30, "obesity_class_1"],
    [32, "obesity_class_1"],
    [34.99, "obesity_class_1"],

    [35, "obesity_class_2"],
    [37, "obesity_class_2"],
    [39.99, "obesity_class_2"],

    [40, "obesity_class_3"],
    [45, "obesity_class_3"],
    [60, "obesity_class_3"],

  ] as const)(
    "classifies BMI %s as %s",
    (bmi, expectedCategory) => {
      expect(getBMICategory(bmi))
        .toBe(expectedCategory);
    },
  );

});


// =========================================================
// INVALID BMI VALUES
// =========================================================

describe("Invalid BMI values", () => {

  it.each([
    0,
    -1,
    -25,
    NaN,
    Infinity,
    -Infinity,
  ])("rejects invalid BMI value %s", (bmi) => {

    expect(() => getBMICategory(bmi))
      .toThrow(RangeError);

  });

});


// =========================================================
// REFERENCE WEIGHT RANGE
// =========================================================

describe("BMI reference weight range", () => {

  it("calculates the reference range in kilograms", () => {
    const result = calculateBMIReferenceWeightRange(
      175,
      "metric",
    );

    expect(result.min)
      .toBeCloseTo(56.65625, 5);

    expect(result.max)
      .toBeCloseTo(76.25625, 5);
  });

  it("calculates the reference range in pounds", () => {
    const metricRange =
      calculateBMIReferenceWeightRange(
        175,
        "metric",
      );

    const imperialRange =
      calculateBMIReferenceWeightRange(
        175,
        "imperial",
      );

    expect(imperialRange.min)
      .toBeCloseTo(
        kilogramsToPounds(metricRange.min),
        8,
      );

    expect(imperialRange.max)
      .toBeCloseTo(
        kilogramsToPounds(metricRange.max),
        8,
      );
  });

  it("uses metric units by default", () => {
    const defaultRange =
      calculateBMIReferenceWeightRange(175);

    const metricRange =
      calculateBMIReferenceWeightRange(
        175,
        "metric",
      );

    expect(defaultRange)
      .toEqual(metricRange);
  });

  it("returns a minimum below the maximum", () => {
    const result =
      calculateBMIReferenceWeightRange(180);

    expect(result.min)
      .toBeLessThan(result.max);
  });

  it("increases the reference range for taller people", () => {
    const shorter =
      calculateBMIReferenceWeightRange(160);

    const taller =
      calculateBMIReferenceWeightRange(190);

    expect(taller.min)
      .toBeGreaterThan(shorter.min);

    expect(taller.max)
      .toBeGreaterThan(shorter.max);
  });

  it.each([
    0,
    -175,
    NaN,
    Infinity,
  ])(
    "rejects invalid reference height %s",
    (height) => {

      expect(() =>
        calculateBMIReferenceWeightRange(height),
      ).toThrow();

    },
  );

  it("includes the reference range in the BMI result", () => {
    const result = calculateBMI(validInput);

    expect(result.success).toBe(true);

    if (!result.success) {
      throw new Error("BMI calculation failed");
    }

    expect(result.data.healthyWeightMin)
      .toBeCloseTo(56.65625, 5);

    expect(result.data.healthyWeightMax)
      .toBeCloseTo(76.25625, 5);
  });

});


// =========================================================
// INPUT VALIDATION
// =========================================================

describe("BMI input validation", () => {

  it("accepts valid metric measurements", () => {
    expect(validateBMIInput(validInput))
      .toEqual([]);
  });

  it("accepts valid imperial measurements", () => {
    expect(
      validateBMIInput({
        weight: 165,
        height: 69,
        unitSystem: "imperial",
      }),
    ).toEqual([]);
  });

  it.each([
    0,
    -75,
    19.99,
    500.01,
  ])("rejects out-of-range weight %s", (weight) => {

    const errors = validateBMIInput({
      ...validInput,
      weight,
    });

    expect(errors).toEqual(
      expect.arrayContaining([
        expect.objectContaining({
          field: "weight",
          code: "out_of_range",
        }),
      ]),
    );

  });

  it.each([
    0,
    -175,
    99.99,
    250.01,
  ])("rejects out-of-range height %s", (height) => {

    const errors = validateBMIInput({
      ...validInput,
      height,
    });

    expect(errors).toEqual(
      expect.arrayContaining([
        expect.objectContaining({
          field: "height",
          code: "out_of_range",
        }),
      ]),
    );

  });

  it.each([
    NaN,
    Infinity,
    -Infinity,
  ])("rejects non-finite weight %s", (weight) => {

    const errors = validateBMIInput({
      ...validInput,
      weight,
    });

    expect(errors).toEqual(
      expect.arrayContaining([
        expect.objectContaining({
          field: "weight",
          code: "invalid_number",
        }),
      ]),
    );

  });

  it.each([
    NaN,
    Infinity,
    -Infinity,
  ])("rejects non-finite height %s", (height) => {

    const errors = validateBMIInput({
      ...validInput,
      height,
    });

    expect(errors).toEqual(
      expect.arrayContaining([
        expect.objectContaining({
          field: "height",
          code: "invalid_number",
        }),
      ]),
    );

  });

  it("accepts the minimum supported metric measurements", () => {
    expect(
      validateBMIInput({
        weight: 20,
        height: 100,
        unitSystem: "metric",
      }),
    ).toEqual([]);
  });

  it("accepts the maximum supported metric measurements", () => {
    expect(
      validateBMIInput({
        weight: 500,
        height: 250,
        unitSystem: "metric",
      }),
    ).toEqual([]);
  });

  it("rejects an unsupported unit system", () => {
    const input = {
      ...validInput,
      unitSystem: "unsupported",
    } as unknown as BMIInput;

    const errors = validateBMIInput(input);

    expect(errors).toEqual(
      expect.arrayContaining([
        expect.objectContaining({
          field: "unitSystem",
          code: "unsupported_value",
        }),
      ]),
    );
  });

  it("reports multiple invalid measurements", () => {
    const errors = validateBMIInput({
      weight: -10,
      height: -20,
      unitSystem: "metric",
    });

    expect(errors).toEqual(
      expect.arrayContaining([
        expect.objectContaining({
          field: "weight",
        }),
        expect.objectContaining({
          field: "height",
        }),
      ]),
    );
  });

});


// =========================================================
// CALCULATION ERROR HANDLING
// =========================================================

describe("BMI calculation error handling", () => {

  it("returns failure for invalid weight", () => {
    const result = calculateBMI({
      ...validInput,
      weight: -75,
    });

    expect(result.success).toBe(false);

    if (result.success) {
      throw new Error("Expected calculation failure");
    }

    expect(result.errors).toEqual(
      expect.arrayContaining([
        expect.objectContaining({
          field: "weight",
        }),
      ]),
    );
  });

  it("returns failure for invalid height", () => {
    const result = calculateBMI({
      ...validInput,
      height: 0,
    });

    expect(result.success).toBe(false);

    if (result.success) {
      throw new Error("Expected calculation failure");
    }

    expect(result.errors).toEqual(
      expect.arrayContaining([
        expect.objectContaining({
          field: "height",
        }),
      ]),
    );
  });

  it("returns failure for an unsupported unit system", () => {
    const input = {
      ...validInput,
      unitSystem: "unsupported",
    } as unknown as BMIInput;

    const result = calculateBMI(input);

    expect(result.success).toBe(false);
  });

});