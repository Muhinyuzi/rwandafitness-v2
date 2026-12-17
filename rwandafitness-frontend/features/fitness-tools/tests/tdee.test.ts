import {describe, expect, it} from "vitest";

import {
  calculateTDEE,
  validateTDEEInput,
  getActivityMultiplier,
  isValidActivityLevel,
} from "../utils/tdee.utils";

import {
  calculateBMR,
} from "../utils/bmr.utils";

import {
  kilogramsToPounds,
  centimetersToInches,
} from "../utils/unit-conversion.utils";

import type {
  TDEEInput,
  ActivityLevel,
} from "../types/fitness-tools.types";


// =========================================================
// DEFAULT TEST INPUT
// =========================================================

const validInput: TDEEInput = {
  age: 30,
  sex: "male",
  weight: 75,
  height: 175,
  unitSystem: "metric",
  activityLevel: "moderately_active",
};

const EXPECTED_BMR = 1698.75;

const activityCases = [
  {
    level: "sedentary",
    multiplier: 1.2,
    expected: 2038.5,
  },
  {
    level: "lightly_active",
    multiplier: 1.375,
    expected: 2335.78125,
  },
  {
    level: "moderately_active",
    multiplier: 1.55,
    expected: 2633.0625,
  },
  {
    level: "very_active",
    multiplier: 1.725,
    expected: 2930.34375,
  },
  {
    level: "extra_active",
    multiplier: 1.9,
    expected: 3227.625,
  },
] as const;


// =========================================================
// ACTIVITY LEVEL VALIDATION
// =========================================================

describe("Activity level validation", () => {

  it.each(activityCases)(
    "accepts activity level $level",
    ({level}) => {
      expect(isValidActivityLevel(level))
        .toBe(true);
    },
  );

  it.each([
    "",
    "unknown",
    "unsupported",
    "moderate",
    "SEDENTARY",
    null,
    undefined,
    1,
    {},
  ])(
    "rejects unsupported activity level %s",
    (level) => {
      expect(isValidActivityLevel(level))
        .toBe(false);
    },
  );

});


// =========================================================
// ACTIVITY MULTIPLIERS
// =========================================================

describe("Activity multipliers", () => {

  it.each(activityCases)(
    "returns the correct multiplier for $level",
    ({level, multiplier}) => {

      expect(getActivityMultiplier(level))
        .toBe(multiplier);

    },
  );

  it("rejects an unsupported activity level", () => {
    const level =
      "unsupported" as ActivityLevel;

    expect(() => getActivityMultiplier(level))
      .toThrow();
  });

  it("increases multipliers with activity intensity", () => {
    const multipliers = activityCases.map(
      ({level}) => getActivityMultiplier(level),
    );

    for (let i = 1; i < multipliers.length; i++) {
      expect(multipliers[i])
        .toBeGreaterThan(multipliers[i - 1]);
    }
  });

});


// =========================================================
// TDEE CALCULATION
// =========================================================

describe("TDEE calculation", () => {

  it.each(activityCases)(
    "calculates TDEE for $level",
    ({level, multiplier, expected}) => {

      const result = calculateTDEE({
        ...validInput,
        activityLevel: level,
      });

      expect(result.success).toBe(true);

      if (!result.success) {
        throw new Error("TDEE calculation failed");
      }

      expect(result.data.bmr)
        .toBeCloseTo(EXPECTED_BMR, 8);

      expect(result.data.tdee)
        .toBeCloseTo(expected, 8);

      expect(result.data.activityLevel)
        .toBe(level);

      expect(result.data.activityMultiplier)
        .toBe(multiplier);

    },
  );

  it("calculates TDEE for a female", () => {
    const result = calculateTDEE({
      ...validInput,
      sex: "female",
    });

    expect(result.success).toBe(true);

    if (!result.success) {
      throw new Error("TDEE calculation failed");
    }

    expect(result.data.bmr)
      .toBeCloseTo(1532.75, 8);

    expect(result.data.tdee)
      .toBeCloseTo(2375.7625, 8);
  });

  it("uses the BMR calculated by the BMR engine", () => {
    const bmrResult = calculateBMR(validInput);

    const tdeeResult = calculateTDEE(validInput);

    if (!bmrResult.success || !tdeeResult.success) {
      throw new Error("Calculation failed");
    }

    expect(tdeeResult.data.bmr)
      .toBeCloseTo(
        bmrResult.data.caloriesPerDay,
        10,
      );
  });

  it("calculates TDEE as BMR multiplied by activity", () => {
    const result = calculateTDEE(validInput);

    if (!result.success) {
      throw new Error("TDEE calculation failed");
    }

    expect(result.data.tdee)
      .toBeCloseTo(
        result.data.bmr *
        result.data.activityMultiplier,
        10,
      );
  });

  it("returns TDEE greater than BMR", () => {
    const result = calculateTDEE(validInput);

    if (!result.success) {
      throw new Error("TDEE calculation failed");
    }

    expect(result.data.tdee)
      .toBeGreaterThan(result.data.bmr);
  });

  it("increases TDEE with activity intensity", () => {
    const sedentary = calculateTDEE({
      ...validInput,
      activityLevel: "sedentary",
    });

    const extraActive = calculateTDEE({
      ...validInput,
      activityLevel: "extra_active",
    });

    if (!sedentary.success || !extraActive.success) {
      throw new Error("TDEE calculation failed");
    }

    expect(extraActive.data.tdee)
      .toBeGreaterThan(sedentary.data.tdee);
  });

  it("preserves BMR when activity level changes", () => {
    const sedentary = calculateTDEE({
      ...validInput,
      activityLevel: "sedentary",
    });

    const veryActive = calculateTDEE({
      ...validInput,
      activityLevel: "very_active",
    });

    if (!sedentary.success || !veryActive.success) {
      throw new Error("TDEE calculation failed");
    }

    expect(sedentary.data.bmr)
      .toBe(veryActive.data.bmr);
  });

});


// =========================================================
// UNIT SYSTEM CONVERSIONS
// =========================================================

describe("TDEE unit systems", () => {

  it("calculates TDEE using imperial measurements", () => {
    const result = calculateTDEE({
      age: 30,
      sex: "male",
      weight: 165,
      height: 69,
      unitSystem: "imperial",
      activityLevel: "moderately_active",
    });

    expect(result.success).toBe(true);

    if (!result.success) {
      throw new Error("TDEE calculation failed");
    }

    expect(result.data.bmr)
      .toBeCloseTo(1698.8024105, 6);

    expect(result.data.tdee)
      .toBeCloseTo(2633.143736275, 6);
  });

  it.each(activityCases)(
    "returns equivalent metric and imperial TDEE for $level",
    ({level}) => {

      const metricResult = calculateTDEE({
        ...validInput,
        activityLevel: level,
      });

      const imperialResult = calculateTDEE({
        ...validInput,
        weight: kilogramsToPounds(validInput.weight),
        height: centimetersToInches(validInput.height),
        unitSystem: "imperial",
        activityLevel: level,
      });

      if (!metricResult.success || !imperialResult.success) {
        throw new Error("TDEE calculation failed");
      }

      expect(imperialResult.data.bmr)
        .toBeCloseTo(metricResult.data.bmr, 8);

      expect(imperialResult.data.tdee)
        .toBeCloseTo(metricResult.data.tdee, 8);

    },
  );

});


// =========================================================
// INPUT VALIDATION
// =========================================================

describe("TDEE input validation", () => {

  it("accepts valid metric input", () => {
    expect(validateTDEEInput(validInput))
      .toEqual([]);
  });

  it("accepts valid imperial input", () => {
    expect(
      validateTDEEInput({
        ...validInput,
        weight: 165,
        height: 69,
        unitSystem: "imperial",
      }),
    ).toEqual([]);
  });

  it.each(activityCases)(
    "accepts input with activity level $level",
    ({level}) => {

      expect(
        validateTDEEInput({
          ...validInput,
          activityLevel: level,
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
  ])(
    "rejects invalid activity level %s",
    (activityLevel) => {

      const input = {
        ...validInput,
        activityLevel,
      } as unknown as TDEEInput;

      expect(validateTDEEInput(input))
        .toEqual(
          expect.arrayContaining([
            expect.objectContaining({
              field: "activityLevel",
              code: "unsupported_value",
            }),
          ]),
        );

    },
  );

  it.each([
    {field: "age", value: 15},
    {field: "age", value: 121},
    {field: "age", value: 30.5},
    {field: "weight", value: 0},
    {field: "weight", value: -75},
    {field: "weight", value: NaN},
    {field: "height", value: 0},
    {field: "height", value: 251},
    {field: "height", value: Infinity},
    {field: "sex", value: "unsupported"},
    {field: "unitSystem", value: "unsupported"},
  ])(
    "rejects invalid $field value $value",
    ({field, value}) => {

      const input = {
        ...validInput,
        [field]: value,
      } as unknown as TDEEInput;

      expect(validateTDEEInput(input))
        .toEqual(
          expect.arrayContaining([
            expect.objectContaining({
              field,
            }),
          ]),
        );

    },
  );

  it("reports multiple invalid fields", () => {
    const input = {
      ...validInput,
      age: 15,
      weight: -75,
      height: 0,
      activityLevel: "unsupported",
    } as unknown as TDEEInput;

    const errors = validateTDEEInput(input);

    expect(errors).toEqual(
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
        expect.objectContaining({
          field: "activityLevel",
        }),
      ]),
    );
  });

});


// =========================================================
// CALCULATION ERROR HANDLING
// =========================================================

describe("TDEE calculation error handling", () => {

  it("returns failure for invalid activity level", () => {
    const input = {
      ...validInput,
      activityLevel: "unsupported",
    } as unknown as TDEEInput;

    const result = calculateTDEE(input);

    expect(result.success).toBe(false);

    if (result.success) {
      throw new Error("Expected calculation failure");
    }

    expect(result.errors).toEqual(
      expect.arrayContaining([
        expect.objectContaining({
          field: "activityLevel",
          code: "unsupported_value",
        }),
      ]),
    );
  });

  it("returns failure for invalid age", () => {
    expect(
      calculateTDEE({
        ...validInput,
        age: 15,
      }).success,
    ).toBe(false);
  });

  it("returns failure for invalid weight", () => {
    expect(
      calculateTDEE({
        ...validInput,
        weight: -75,
      }).success,
    ).toBe(false);
  });

  it("returns failure for invalid height", () => {
    expect(
      calculateTDEE({
        ...validInput,
        height: 0,
      }).success,
    ).toBe(false);
  });

  it("returns failure for unsupported sex", () => {
    const input = {
      ...validInput,
      sex: "unsupported",
    } as unknown as TDEEInput;

    expect(calculateTDEE(input).success)
      .toBe(false);
  });

  it("returns failure for unsupported unit system", () => {
    const input = {
      ...validInput,
      unitSystem: "unsupported",
    } as unknown as TDEEInput;

    expect(calculateTDEE(input).success)
      .toBe(false);
  });

    it("calculates TDEE at the minimum supported BMR boundary", () => {
    const result = calculateTDEE({
        age: 120,
        sex: "female",
        weight: 20,
        height: 100,
        unitSystem: "metric",
        activityLevel: "sedentary",
    });

    expect(result.success).toBe(true);

    if (!result.success) {
        throw new Error("TDEE calculation failed");
    }

    expect(result.data.bmr)
        .toBeCloseTo(64, 8);

    expect(result.data.tdee)
        .toBeCloseTo(76.8, 8);

    expect(result.data.activityMultiplier)
        .toBe(1.2);

    expect(result.data.tdee)
        .toBeGreaterThan(result.data.bmr);
    });

});