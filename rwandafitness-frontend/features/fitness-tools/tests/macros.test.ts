import {describe, expect, it} from "vitest";

import {
  calculateMacros,
  getMacroDistributionTotal,
  validateMacroDistribution,
  validateMacroInput,
} from "../utils/macros.utils";

import type {
  MacroInput,
  MacroDistribution,
} from "../types/fitness-tools.types";


// =========================================================
// DEFAULT TEST INPUT
// =========================================================

const validDistribution: MacroDistribution = {
  protein: 25,
  carbohydrates: 45,
  fat: 30,
};

const validInput: MacroInput = {
  dailyCalories: 2500,
  distribution: validDistribution,
};


// =========================================================
// DISTRIBUTION TOTAL
// =========================================================

describe("Macro distribution total", () => {

  it("calculates the default distribution total", () => {
    expect(
      getMacroDistributionTotal(validDistribution),
    ).toBe(100);
  });

  it("calculates a distribution below 100 percent", () => {
    expect(
      getMacroDistributionTotal({
        protein: 20,
        carbohydrates: 40,
        fat: 30,
      }),
    ).toBe(90);
  });

  it("calculates a distribution above 100 percent", () => {
    expect(
      getMacroDistributionTotal({
        protein: 40,
        carbohydrates: 40,
        fat: 30,
      }),
    ).toBe(110);
  });

  it("supports decimal percentages", () => {
    expect(
      getMacroDistributionTotal({
        protein: 25.5,
        carbohydrates: 44.5,
        fat: 30,
      }),
    ).toBeCloseTo(100, 10);
  });

  it("calculates a zero distribution", () => {
    expect(
      getMacroDistributionTotal({
        protein: 0,
        carbohydrates: 0,
        fat: 0,
      }),
    ).toBe(0);
  });

});


// =========================================================
// MACRO CALCULATION
// =========================================================

describe("Macro calculation", () => {

  it("calculates macros using the default distribution", () => {
    const result = calculateMacros(validInput);

    expect(result.success).toBe(true);

    if (!result.success) {
      throw new Error("Macro calculation failed");
    }

    expect(result.data.dailyCalories)
      .toBe(2500);

    expect(result.data.protein.percentage)
      .toBeCloseTo(25, 8);

    expect(result.data.protein.calories)
      .toBeCloseTo(625, 8);

    expect(result.data.protein.grams)
      .toBeCloseTo(156.25, 8);

    expect(result.data.carbohydrates.percentage)
      .toBeCloseTo(45, 8);

    expect(result.data.carbohydrates.calories)
      .toBeCloseTo(1125, 8);

    expect(result.data.carbohydrates.grams)
      .toBeCloseTo(281.25, 8);

    expect(result.data.fat.percentage)
      .toBeCloseTo(30, 8);

    expect(result.data.fat.calories)
      .toBeCloseTo(750, 8);

    expect(result.data.fat.grams)
      .toBeCloseTo(83.3333333333, 8);
  });

  it("calculates macros for a custom distribution", () => {
    const result = calculateMacros({
      dailyCalories: 2000,
      distribution: {
        protein: 30,
        carbohydrates: 40,
        fat: 30,
      },
    });

    expect(result.success).toBe(true);

    if (!result.success) {
      throw new Error("Macro calculation failed");
    }

    expect(result.data.protein.grams)
      .toBeCloseTo(150, 8);

    expect(result.data.carbohydrates.grams)
      .toBeCloseTo(200, 8);

    expect(result.data.fat.grams)
      .toBeCloseTo(66.6666666667, 8);
  });

  it("supports decimal calorie values", () => {
    const result = calculateMacros({
      ...validInput,
      dailyCalories: 2500.5,
    });

    if (!result.success) {
      throw new Error("Macro calculation failed");
    }

    expect(result.data.dailyCalories)
      .toBe(2500.5);

    expect(result.data.protein.calories)
      .toBeCloseTo(625.125, 8);
  });

  it("supports decimal macro percentages", () => {
    const result = calculateMacros({
      dailyCalories: 2000,
      distribution: {
        protein: 25.5,
        carbohydrates: 44.5,
        fat: 30,
      },
    });

    if (!result.success) {
      throw new Error("Macro calculation failed");
    }

    expect(result.data.protein.calories)
      .toBeCloseTo(510, 8);

    expect(result.data.carbohydrates.calories)
      .toBeCloseTo(890, 8);

    expect(result.data.fat.calories)
      .toBeCloseTo(600, 8);
  });

});


// =========================================================
// CALORIES PER GRAM
// =========================================================

describe("Calories per gram", () => {

  it("uses four calories per gram of protein", () => {
    const result = calculateMacros(validInput);

    if (!result.success) {
      throw new Error("Macro calculation failed");
    }

    expect(
      result.data.protein.grams * 4,
    ).toBeCloseTo(
      result.data.protein.calories,
      8,
    );
  });

  it("uses four calories per gram of carbohydrates", () => {
    const result = calculateMacros(validInput);

    if (!result.success) {
      throw new Error("Macro calculation failed");
    }

    expect(
      result.data.carbohydrates.grams * 4,
    ).toBeCloseTo(
      result.data.carbohydrates.calories,
      8,
    );
  });

  it("uses nine calories per gram of fat", () => {
    const result = calculateMacros(validInput);

    if (!result.success) {
      throw new Error("Macro calculation failed");
    }

    expect(
      result.data.fat.grams * 9,
    ).toBeCloseTo(
      result.data.fat.calories,
      8,
    );
  });

});


// =========================================================
// CALORIE CONSERVATION
// =========================================================

describe("Calorie conservation", () => {

  it.each([
    1500,
    2000,
    2500,
    3000,
    3500,
    4000,
  ])(
    "preserves total calories for %s kcal",
    (dailyCalories) => {

      const result = calculateMacros({
        ...validInput,
        dailyCalories,
      });

      if (!result.success) {
        throw new Error("Macro calculation failed");
      }

      const totalCalories =
        result.data.protein.calories +
        result.data.carbohydrates.calories +
        result.data.fat.calories;

      expect(totalCalories)
        .toBeCloseTo(dailyCalories, 8);

    },
  );

  it("preserves a total distribution of 100 percent", () => {
    const result = calculateMacros(validInput);

    if (!result.success) {
      throw new Error("Macro calculation failed");
    }

    const totalPercentage =
      result.data.protein.percentage +
      result.data.carbohydrates.percentage +
      result.data.fat.percentage;

    expect(totalPercentage)
      .toBeCloseTo(100, 8);
  });

});


// =========================================================
// DISTRIBUTION VALIDATION
// =========================================================

describe("Macro distribution validation", () => {

  it("accepts the default distribution", () => {
    expect(
      validateMacroDistribution(validDistribution),
    ).toEqual([]);
  });

  it("accepts a custom valid distribution", () => {
    expect(
      validateMacroDistribution({
        protein: 30,
        carbohydrates: 40,
        fat: 30,
      }),
    ).toEqual([]);
  });

  it("accepts decimal percentages", () => {
    expect(
      validateMacroDistribution({
        protein: 25.5,
        carbohydrates: 44.5,
        fat: 30,
      }),
    ).toEqual([]);
  });

  it("rejects a distribution below 100 percent", () => {
    const errors = validateMacroDistribution({
      protein: 20,
      carbohydrates: 40,
      fat: 30,
    });

    expect(errors).toEqual(
      expect.arrayContaining([
        expect.objectContaining({
          field: "distribution",
          code: "invalid_distribution",
        }),
      ]),
    );
  });

  it("rejects a distribution above 100 percent", () => {
    const errors = validateMacroDistribution({
      protein: 40,
      carbohydrates: 40,
      fat: 30,
    });

    expect(errors).toEqual(
      expect.arrayContaining([
        expect.objectContaining({
          field: "distribution",
          code: "invalid_distribution",
        }),
      ]),
    );
  });

  it("rejects a distribution containing only zeros", () => {
    const errors = validateMacroDistribution({
      protein: 0,
      carbohydrates: 0,
      fat: 0,
    });

    expect(errors).toEqual(
      expect.arrayContaining([
        expect.objectContaining({
          field: "distribution",
          code: "invalid_distribution",
        }),
      ]),
    );
  });

  it.each([
    "protein",
    "carbohydrates",
    "fat",
  ] as const)(
    "rejects a negative percentage for %s",
    (field) => {

      const errors = validateMacroDistribution({
        ...validDistribution,
        [field]: -10,
      });

      expect(errors).toEqual(
        expect.arrayContaining([
          expect.objectContaining({
            field: `distribution.${field}`,
            code: "out_of_range",
          }),
        ]),
      );

    },
  );

  it.each([
    "protein",
    "carbohydrates",
    "fat",
  ] as const)(
    "rejects a percentage above 100 for %s",
    (field) => {

      const errors = validateMacroDistribution({
        ...validDistribution,
        [field]: 101,
      });

      expect(errors).toEqual(
        expect.arrayContaining([
          expect.objectContaining({
            field: `distribution.${field}`,
            code: "out_of_range",
          }),
        ]),
      );

    },
  );

  it.each([
    {field: "protein", value: NaN},
    {field: "carbohydrates", value: NaN},
    {field: "fat", value: NaN},
    {field: "protein", value: Infinity},
    {field: "carbohydrates", value: Infinity},
    {field: "fat", value: Infinity},
    {field: "protein", value: -Infinity},
    {field: "carbohydrates", value: -Infinity},
    {field: "fat", value: -Infinity},
  ])(
    "rejects non-finite $field percentage $value",
    ({field, value}) => {

      const errors = validateMacroDistribution({
        ...validDistribution,
        [field]: value,
      });

      expect(errors).toEqual(
        expect.arrayContaining([
          expect.objectContaining({
            field: `distribution.${field}`,
            code: "invalid_number",
          }),
        ]),
      );

    },
  );

});


// =========================================================
// DISTRIBUTION TOLERANCE
// =========================================================

describe("Macro distribution tolerance", () => {

  it("accepts a small rounding difference below 100", () => {
    expect(
      validateMacroDistribution({
        protein: 25,
        carbohydrates: 45,
        fat: 29.995,
      }),
    ).toEqual([]);
  });

  it("accepts a small rounding difference above 100", () => {
    expect(
      validateMacroDistribution({
        protein: 25,
        carbohydrates: 45,
        fat: 30.005,
      }),
    ).toEqual([]);
  });

  it("rejects a difference outside the tolerance", () => {
    const errors = validateMacroDistribution({
      protein: 25,
      carbohydrates: 45,
      fat: 29.98,
    });

    expect(errors).toEqual(
      expect.arrayContaining([
        expect.objectContaining({
          field: "distribution",
          code: "invalid_distribution",
        }),
      ]),
    );
  });

  it.each([
    29.995,
    30.005,
  ])(
    "normalizes percentages when fat is %s",
    (fat) => {

      const result = calculateMacros({
        dailyCalories: 2500,
        distribution: {
          protein: 25,
          carbohydrates: 45,
          fat,
        },
      });

      if (!result.success) {
        throw new Error("Macro calculation failed");
      }

      const totalPercentage =
        result.data.protein.percentage +
        result.data.carbohydrates.percentage +
        result.data.fat.percentage;

      const totalCalories =
        result.data.protein.calories +
        result.data.carbohydrates.calories +
        result.data.fat.calories;

      expect(totalPercentage)
        .toBeCloseTo(100, 8);

      expect(totalCalories)
        .toBeCloseTo(2500, 8);

    },
  );

});


// =========================================================
// DAILY CALORIES VALIDATION
// =========================================================

describe("Daily calories validation", () => {

  it.each([
    1,
    1500,
    2500,
    15000,
  ])(
    "accepts supported calorie value %s",
    (dailyCalories) => {

      expect(
        validateMacroInput({
          ...validInput,
          dailyCalories,
        }),
      ).toEqual([]);

    },
  );

  it.each([
    -2500,
    -1,
    0,
    0.5,
    15000.01,
    20000,
  ])(
    "rejects out-of-range calorie value %s",
    (dailyCalories) => {

      const errors = validateMacroInput({
        ...validInput,
        dailyCalories,
      });

      expect(errors).toEqual(
        expect.arrayContaining([
          expect.objectContaining({
            field: "dailyCalories",
            code: "out_of_range",
          }),
        ]),
      );

    },
  );

  it.each([
    NaN,
    Infinity,
    -Infinity,
  ])(
    "rejects non-finite calorie value %s",
    (dailyCalories) => {

      const errors = validateMacroInput({
        ...validInput,
        dailyCalories,
      });

      expect(errors).toEqual(
        expect.arrayContaining([
          expect.objectContaining({
            field: "dailyCalories",
            code: "invalid_number",
          }),
        ]),
      );

    },
  );

});


// =========================================================
// EDGE CASES
// =========================================================

describe("Macro calculation edge cases", () => {

  it("supports zero protein mathematically", () => {
    const result = calculateMacros({
      dailyCalories: 2000,
      distribution: {
        protein: 0,
        carbohydrates: 60,
        fat: 40,
      },
    });

    if (!result.success) {
      throw new Error("Macro calculation failed");
    }

    expect(result.data.protein.grams).toBe(0);
    expect(result.data.protein.calories).toBe(0);
  });

  it("supports zero carbohydrates mathematically", () => {
    const result = calculateMacros({
      dailyCalories: 2000,
      distribution: {
        protein: 40,
        carbohydrates: 0,
        fat: 60,
      },
    });

    if (!result.success) {
      throw new Error("Macro calculation failed");
    }

    expect(result.data.carbohydrates.grams).toBe(0);
    expect(result.data.carbohydrates.calories).toBe(0);
  });

  it("supports zero fat mathematically", () => {
    const result = calculateMacros({
      dailyCalories: 2000,
      distribution: {
        protein: 40,
        carbohydrates: 60,
        fat: 0,
      },
    });

    if (!result.success) {
      throw new Error("Macro calculation failed");
    }

    expect(result.data.fat.grams).toBe(0);
    expect(result.data.fat.calories).toBe(0);
  });

  it("supports a single nutrient distribution mathematically", () => {
    const result = calculateMacros({
      dailyCalories: 2000,
      distribution: {
        protein: 100,
        carbohydrates: 0,
        fat: 0,
      },
    });

    if (!result.success) {
      throw new Error("Macro calculation failed");
    }

    expect(result.data.protein.grams)
      .toBeCloseTo(500, 8);

    expect(result.data.carbohydrates.grams)
      .toBe(0);

    expect(result.data.fat.grams)
      .toBe(0);
  });

  it("does not mutate the original input", () => {
    const distribution = Object.freeze({
      protein: 25,
      carbohydrates: 45,
      fat: 30,
    });

    const input = Object.freeze({
      dailyCalories: 2500,
      distribution,
    });

    const result = calculateMacros(input);

    expect(result.success).toBe(true);

    expect(input).toEqual({
      dailyCalories: 2500,
      distribution: {
        protein: 25,
        carbohydrates: 45,
        fat: 30,
      },
    });
  });

});


// =========================================================
// CALCULATION ERROR HANDLING
// =========================================================

describe("Macro calculation error handling", () => {

  it("returns failure for invalid calories", () => {
    const result = calculateMacros({
      ...validInput,
      dailyCalories: 0,
    });

    expect(result.success).toBe(false);
  });

  it("returns failure for invalid distribution", () => {
    const result = calculateMacros({
      dailyCalories: 2500,
      distribution: {
        protein: 30,
        carbohydrates: 30,
        fat: 30,
      },
    });

    expect(result.success).toBe(false);

    if (result.success) {
      throw new Error("Expected calculation failure");
    }

    expect(result.errors).toEqual(
      expect.arrayContaining([
        expect.objectContaining({
          field: "distribution",
          code: "invalid_distribution",
        }),
      ]),
    );
  });

  it("returns failure for non-finite percentages", () => {
    const result = calculateMacros({
      dailyCalories: 2500,
      distribution: {
        protein: NaN,
        carbohydrates: 45,
        fat: 30,
      },
    });

    expect(result.success).toBe(false);
  });

  it("reports multiple invalid fields", () => {
    const result = calculateMacros({
      dailyCalories: -100,
      distribution: {
        protein: -10,
        carbohydrates: 110,
        fat: 20,
      },
    });

    expect(result.success).toBe(false);

    if (result.success) {
      throw new Error("Expected calculation failure");
    }

    expect(result.errors).toEqual(
      expect.arrayContaining([
        expect.objectContaining({
          field: "dailyCalories",
        }),
        expect.objectContaining({
          field: "distribution.protein",
        }),
        expect.objectContaining({
          field: "distribution.carbohydrates",
        }),
      ]),
    );
  });

});