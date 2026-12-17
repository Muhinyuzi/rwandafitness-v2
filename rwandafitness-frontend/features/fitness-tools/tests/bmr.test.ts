import {describe, expect, it} from "vitest";

import {
  calculateBMR,
  validateBMRInput,
} from "../utils/bmr.utils";

import {
  kilogramsToPounds,
  centimetersToInches,
} from "../utils/unit-conversion.utils";

import type {
  BMRInput,
} from "../types/fitness-tools.types";


// =========================================================
// DEFAULT TEST INPUT
// =========================================================

const validInput: BMRInput = {
  age: 30,
  sex: "male",
  weight: 75,
  height: 175,
  unitSystem: "metric",
};


// =========================================================
// BMR CALCULATION
// =========================================================

describe("BMR calculation", () => {

  it("calculates BMR for a male using metric measurements", () => {
    const result = calculateBMR(validInput);

    expect(result.success).toBe(true);

    if (!result.success) {
      throw new Error("BMR calculation failed");
    }

    expect(result.data.caloriesPerDay)
      .toBeCloseTo(1698.75, 8);

    expect(result.data.formula)
      .toBe("mifflin_st_jeor");
  });

  it("calculates BMR for a female using metric measurements", () => {
    const result = calculateBMR({
      ...validInput,
      sex: "female",
    });

    expect(result.success).toBe(true);

    if (!result.success) {
      throw new Error("BMR calculation failed");
    }

    expect(result.data.caloriesPerDay)
      .toBeCloseTo(1532.75, 8);
  });

  it("calculates BMR using imperial measurements", () => {
    const result = calculateBMR({
      age: 30,
      sex: "male",
      weight: 165,
      height: 69,
      unitSystem: "imperial",
    });

    expect(result.success).toBe(true);

    if (!result.success) {
      throw new Error("BMR calculation failed");
    }

    expect(result.data.caloriesPerDay)
      .toBeCloseTo(1698.8024105, 6);
  });

  it.each(["male", "female"] as const)(
    "returns equivalent BMR in both unit systems for %s",
    (sex) => {

      const metricResult = calculateBMR({
        ...validInput,
        sex,
      });

      const imperialResult = calculateBMR({
        ...validInput,
        sex,
        weight: kilogramsToPounds(validInput.weight),
        height: centimetersToInches(validInput.height),
        unitSystem: "imperial",
      });

      expect(metricResult.success).toBe(true);
      expect(imperialResult.success).toBe(true);

      if (!metricResult.success || !imperialResult.success) {
        throw new Error("BMR calculation failed");
      }

      expect(imperialResult.data.caloriesPerDay)
        .toBeCloseTo(
          metricResult.data.caloriesPerDay,
          8,
        );

    },
  );

  it("applies the correct difference between sex coefficients", () => {
    const maleResult = calculateBMR({
      ...validInput,
      sex: "male",
    });

    const femaleResult = calculateBMR({
      ...validInput,
      sex: "female",
    });

    if (!maleResult.success || !femaleResult.success) {
      throw new Error("BMR calculation failed");
    }

    expect(
      maleResult.data.caloriesPerDay -
      femaleResult.data.caloriesPerDay,
    ).toBeCloseTo(166, 8);
  });

});


// =========================================================
// MIFFLIN-ST JEOR FORMULA
// =========================================================

describe("Mifflin-St Jeor formula", () => {

  it.each([
    {
      age: 25,
      sex: "male",
      weight: 80,
      height: 180,
      expected: 1805,
    },
    {
      age: 25,
      sex: "female",
      weight: 60,
      height: 165,
      expected: 1345.25,
    },
    {
      age: 40,
      sex: "male",
      weight: 90,
      height: 185,
      expected: 1861.25,
    },
    {
      age: 40,
      sex: "female",
      weight: 70,
      height: 170,
      expected: 1401.5,
    },
    {
      age: 60,
      sex: "male",
      weight: 80,
      height: 175,
      expected: 1598.75,
    },
    {
      age: 60,
      sex: "female",
      weight: 65,
      height: 160,
      expected: 1189,
    },
  ] as const)(
    "calculates BMR for $sex aged $age",
    ({expected, ...input}) => {

      const result = calculateBMR({
        ...input,
        unitSystem: "metric",
      });

      expect(result.success).toBe(true);

      if (!result.success) {
        throw new Error("BMR calculation failed");
      }

      expect(result.data.caloriesPerDay)
        .toBeCloseTo(expected, 8);

    },
  );

});


// =========================================================
// FORMULA BEHAVIOR
// =========================================================

describe("BMR formula behavior", () => {

  it("increases estimated BMR when weight increases", () => {
    const lighter = calculateBMR({
      ...validInput,
      weight: 70,
    });

    const heavier = calculateBMR({
      ...validInput,
      weight: 80,
    });

    if (!lighter.success || !heavier.success) {
      throw new Error("BMR calculation failed");
    }

    expect(
      heavier.data.caloriesPerDay -
      lighter.data.caloriesPerDay,
    ).toBeCloseTo(100, 8);
  });

  it("increases estimated BMR when height increases", () => {
    const shorter = calculateBMR({
      ...validInput,
      height: 170,
    });

    const taller = calculateBMR({
      ...validInput,
      height: 180,
    });

    if (!shorter.success || !taller.success) {
      throw new Error("BMR calculation failed");
    }

    expect(
      taller.data.caloriesPerDay -
      shorter.data.caloriesPerDay,
    ).toBeCloseTo(62.5, 8);
  });

  it("decreases estimated BMR when age increases", () => {
    const younger = calculateBMR({
      ...validInput,
      age: 25,
    });

    const older = calculateBMR({
      ...validInput,
      age: 35,
    });

    if (!younger.success || !older.success) {
      throw new Error("BMR calculation failed");
    }

    expect(
      younger.data.caloriesPerDay -
      older.data.caloriesPerDay,
    ).toBeCloseTo(50, 8);
  });

});


// =========================================================
// AGE VALIDATION
// =========================================================

describe("BMR age validation", () => {

  it.each([
    18,
    30,
    65,
    120,
  ])("accepts supported age %s", (age) => {

    expect(
      validateBMRInput({
        ...validInput,
        age,
      }),
    ).toEqual([]);

  });

  it.each([
    -1,
    0,
    17,
    121,
    150,
    30.5,
    NaN,
    Infinity,
    -Infinity,
  ])("rejects invalid age %s", (age) => {

    const errors = validateBMRInput({
      ...validInput,
      age,
    });

    expect(errors).toEqual(
      expect.arrayContaining([
        expect.objectContaining({
          field: "age",
        }),
      ]),
    );

  });

});


// =========================================================
// SEX VALIDATION
// =========================================================

describe("BMR sex validation", () => {

  it.each(["male", "female"] as const)(
    "accepts supported sex value %s",
    (sex) => {

      expect(
        validateBMRInput({
          ...validInput,
          sex,
        }),
      ).toEqual([]);

    },
  );

  it.each([
    "",
    "unknown",
    "unsupported",
    null,
    undefined,
  ])("rejects unsupported sex value %s", (sex) => {

    const input = {
      ...validInput,
      sex,
    } as unknown as BMRInput;

    const errors = validateBMRInput(input);

    expect(errors).toEqual(
      expect.arrayContaining([
        expect.objectContaining({
          field: "sex",
          code: "unsupported_value",
        }),
      ]),
    );

  });

});


// =========================================================
// WEIGHT AND HEIGHT VALIDATION
// =========================================================

describe("BMR measurement validation", () => {

  it.each([
    0,
    -75,
    19.99,
    500.01,
    NaN,
    Infinity,
  ])("rejects invalid weight %s", (weight) => {

    const errors = validateBMRInput({
      ...validInput,
      weight,
    });

    expect(errors).toEqual(
      expect.arrayContaining([
        expect.objectContaining({
          field: "weight",
        }),
      ]),
    );

  });

  it.each([
    0,
    -175,
    99.99,
    250.01,
    NaN,
    Infinity,
  ])("rejects invalid height %s", (height) => {

    const errors = validateBMRInput({
      ...validInput,
      height,
    });

    expect(errors).toEqual(
      expect.arrayContaining([
        expect.objectContaining({
          field: "height",
        }),
      ]),
    );

  });

  it("accepts valid imperial measurements", () => {
    expect(
      validateBMRInput({
        age: 30,
        sex: "male",
        weight: 165,
        height: 69,
        unitSystem: "imperial",
      }),
    ).toEqual([]);
  });

  it("rejects an unsupported unit system", () => {
    const input = {
      ...validInput,
      unitSystem: "unsupported",
    } as unknown as BMRInput;

    expect(validateBMRInput(input)).toEqual(
      expect.arrayContaining([
        expect.objectContaining({
          field: "unitSystem",
          code: "unsupported_value",
        }),
      ]),
    );
  });

});


// =========================================================
// CALCULATION ERROR HANDLING
// =========================================================

describe("BMR calculation error handling", () => {

  it("returns failure for invalid age", () => {
    const result = calculateBMR({
      ...validInput,
      age: 15,
    });

    expect(result.success).toBe(false);
  });

  it("returns failure for invalid weight", () => {
    const result = calculateBMR({
      ...validInput,
      weight: -75,
    });

    expect(result.success).toBe(false);
  });

  it("returns failure for invalid height", () => {
    const result = calculateBMR({
      ...validInput,
      height: 0,
    });

    expect(result.success).toBe(false);
  });

  it("returns failure for unsupported sex", () => {
    const input = {
      ...validInput,
      sex: "unsupported",
    } as unknown as BMRInput;

    expect(calculateBMR(input).success)
      .toBe(false);
  });

  it("returns failure for an unsupported unit system", () => {
    const input = {
      ...validInput,
      unitSystem: "unsupported",
    } as unknown as BMRInput;

    expect(calculateBMR(input).success)
      .toBe(false);
  });

  it("reports multiple invalid fields", () => {
    const result = calculateBMR({
      age: 15,
      sex: "male",
      weight: -75,
      height: 0,
      unitSystem: "metric",
    });

    expect(result.success).toBe(false);

    if (result.success) {
      throw new Error("Expected calculation failure");
    }

    expect(result.errors).toEqual(
      expect.arrayContaining([
        expect.objectContaining({
          field: "age",
        }),
        expect.objectContaining({
          field: "weight",
        }),
        expect.objectContaining({
          field: "height",
        }),
      ]),
    );
  });

    it("calculates BMR at the minimum supported boundary", () => {
    const result = calculateBMR({
        age: 120,
        sex: "female",
        weight: 20,
        height: 100,
        unitSystem: "metric",
    });

    expect(result.success).toBe(true);

    if (!result.success) {
        throw new Error("BMR calculation failed");
    }

    expect(result.data.caloriesPerDay)
        .toBeCloseTo(64, 8);

    expect(result.data.caloriesPerDay)
        .toBeGreaterThan(0);

    expect(result.data.formula)
        .toBe("mifflin_st_jeor");
    });

});