import {describe, expect, it} from "vitest";

import {
  calculateOneRepMax,
  validateOneRepMaxInput,
  isValidOneRepMaxFormula,
} from "../utils/one-rep-max.utils";

import {
  kilogramsToPounds,
} from "../utils/unit-conversion.utils";

import type {
  OneRepMaxInput,
} from "../types/fitness-tools.types";


// =========================================================
// DEFAULT TEST INPUT
// =========================================================

const validInput: OneRepMaxInput = {
  weight: 80,
  repetitions: 8,
  unitSystem: "metric",
  formula: "epley",
};


// =========================================================
// FORMULA VALIDATION
// =========================================================

describe("One rep max formula validation", () => {

  it.each([
    "epley",
    "brzycki",
  ])("accepts formula %s", (formula) => {
    expect(isValidOneRepMaxFormula(formula))
      .toBe(true);
  });

  it.each([
    "",
    "unknown",
    "unsupported",
    "Epley",
    null,
    undefined,
    1,
  ])("rejects unsupported formula %s", (formula) => {
    expect(isValidOneRepMaxFormula(formula))
      .toBe(false);
  });

});


// =========================================================
// EPLEY FORMULA
// =========================================================

describe("Epley formula", () => {

  it.each([
    {weight: 80, repetitions: 8, expected: 101.3333333333},
    {weight: 100, repetitions: 5, expected: 116.6666666667},
    {weight: 60, repetitions: 10, expected: 80},
    {weight: 90, repetitions: 3, expected: 99},
    {weight: 120, repetitions: 2, expected: 128},
    {weight: 100, repetitions: 1, expected: 100},
  ])(
    "calculates Epley 1RM for $weight kg and $repetitions reps",
    ({weight, repetitions, expected}) => {

      const result = calculateOneRepMax({
        ...validInput,
        weight,
        repetitions,
        formula: "epley",
      });

      expect(result.success).toBe(true);

      if (!result.success) {
        throw new Error("One rep max calculation failed");
      }

      expect(result.data.estimatedOneRepMax)
        .toBeCloseTo(expected, 8);

      expect(result.data.formula)
        .toBe("epley");

    },
  );

});


// =========================================================
// BRZYCKI FORMULA
// =========================================================

describe("Brzycki formula", () => {

  it.each([
    {weight: 80, repetitions: 8, expected: 99.3103448276},
    {weight: 100, repetitions: 5, expected: 112.5},
    {weight: 60, repetitions: 10, expected: 80},
    {weight: 90, repetitions: 3, expected: 95.2941176471},
    {weight: 120, repetitions: 2, expected: 123.4285714286},
    {weight: 100, repetitions: 1, expected: 100},
  ])(
    "calculates Brzycki 1RM for $weight kg and $repetitions reps",
    ({weight, repetitions, expected}) => {

      const result = calculateOneRepMax({
        ...validInput,
        weight,
        repetitions,
        formula: "brzycki",
      });

      expect(result.success).toBe(true);

      if (!result.success) {
        throw new Error("One rep max calculation failed");
      }

      expect(result.data.estimatedOneRepMax)
        .toBeCloseTo(expected, 8);

      expect(result.data.formula)
        .toBe("brzycki");

    },
  );

});


// =========================================================
// FORMULA BEHAVIOR
// =========================================================

describe("One rep max formula behavior", () => {

  it.each([
    "epley",
    "brzycki",
  ] as const)(
    "returns the original weight for one repetition using %s",
    (formula) => {

      const result = calculateOneRepMax({
        ...validInput,
        weight: 87.5,
        repetitions: 1,
        formula,
      });

      if (!result.success) {
        throw new Error("One rep max calculation failed");
      }

      expect(result.data.estimatedOneRepMax)
        .toBe(87.5);

    },
  );

  it.each([
    "epley",
    "brzycki",
  ] as const)(
    "increases estimated 1RM when repetitions increase using %s",
    (formula) => {

      const lower = calculateOneRepMax({
        ...validInput,
        repetitions: 3,
        formula,
      });

      const higher = calculateOneRepMax({
        ...validInput,
        repetitions: 8,
        formula,
      });

      if (!lower.success || !higher.success) {
        throw new Error("One rep max calculation failed");
      }

      expect(higher.data.estimatedOneRepMax)
        .toBeGreaterThan(
          lower.data.estimatedOneRepMax,
        );

    },
  );

  it.each([
    "epley",
    "brzycki",
  ] as const)(
    "increases estimated 1RM when weight increases using %s",
    (formula) => {

      const lighter = calculateOneRepMax({
        ...validInput,
        weight: 60,
        formula,
      });

      const heavier = calculateOneRepMax({
        ...validInput,
        weight: 100,
        formula,
      });

      if (!lighter.success || !heavier.success) {
        throw new Error("One rep max calculation failed");
      }

      expect(heavier.data.estimatedOneRepMax)
        .toBeGreaterThan(
          lighter.data.estimatedOneRepMax,
        );

    },
  );

  it("returns equivalent estimates at ten repetitions", () => {
    const epley = calculateOneRepMax({
      ...validInput,
      repetitions: 10,
      formula: "epley",
    });

    const brzycki = calculateOneRepMax({
      ...validInput,
      repetitions: 10,
      formula: "brzycki",
    });

    if (!epley.success || !brzycki.success) {
      throw new Error("One rep max calculation failed");
    }

    expect(epley.data.estimatedOneRepMax)
      .toBeCloseTo(
        brzycki.data.estimatedOneRepMax,
        8,
      );
  });

});


// =========================================================
// TRAINING LOADS
// =========================================================

describe("Estimated training loads", () => {

  it("generates eleven training load percentages", () => {
    const result = calculateOneRepMax(validInput);

    if (!result.success) {
      throw new Error("One rep max calculation failed");
    }

    expect(result.data.trainingLoads)
      .toHaveLength(11);
  });

  it("generates the correct percentage sequence", () => {
    const result = calculateOneRepMax(validInput);

    if (!result.success) {
      throw new Error("One rep max calculation failed");
    }

    expect(
      result.data.trainingLoads.map(
        (load) => load.percentage,
      ),
    ).toEqual([
      100,
      95,
      90,
      85,
      80,
      75,
      70,
      65,
      60,
      55,
      50,
    ]);
  });

  it("returns the estimated 1RM at 100 percent", () => {
    const result = calculateOneRepMax(validInput);

    if (!result.success) {
      throw new Error("One rep max calculation failed");
    }

    const load = result.data.trainingLoads.find(
      (item) => item.percentage === 100,
    );

    expect(load).toBeDefined();

    expect(load!.weight)
      .toBeCloseTo(
        result.data.estimatedOneRepMax,
        8,
      );
  });

  it("returns half the estimated 1RM at 50 percent", () => {
    const result = calculateOneRepMax(validInput);

    if (!result.success) {
      throw new Error("One rep max calculation failed");
    }

    const load = result.data.trainingLoads.find(
      (item) => item.percentage === 50,
    );

    expect(load).toBeDefined();

    expect(load!.weight)
      .toBeCloseTo(
        result.data.estimatedOneRepMax * 0.5,
        8,
      );
  });

  it.each([
    "epley",
    "brzycki",
  ] as const)(
    "calculates every training load correctly using %s",
    (formula) => {

      const result = calculateOneRepMax({
        ...validInput,
        formula,
      });

      if (!result.success) {
        throw new Error("One rep max calculation failed");
      }

      for (const load of result.data.trainingLoads) {
        expect(load.weight)
          .toBeCloseTo(
            result.data.estimatedOneRepMax *
            load.percentage / 100,
            8,
          );
      }

    },
  );

  it("returns training loads in descending order", () => {
    const result = calculateOneRepMax(validInput);

    if (!result.success) {
      throw new Error("One rep max calculation failed");
    }

    const loads = result.data.trainingLoads;

    for (let i = 1; i < loads.length; i++) {
      expect(loads[i].weight)
        .toBeLessThan(loads[i - 1].weight);
    }
  });

  it("returns positive training loads", () => {
    const result = calculateOneRepMax(validInput);

    if (!result.success) {
      throw new Error("One rep max calculation failed");
    }

    for (const load of result.data.trainingLoads) {
      expect(load.weight).toBeGreaterThan(0);
    }
  });

});


// =========================================================
// UNIT SYSTEMS
// =========================================================

describe("One rep max unit systems", () => {

  it("preserves metric units in the result", () => {
    const result = calculateOneRepMax(validInput);

    if (!result.success) {
      throw new Error("One rep max calculation failed");
    }

    expect(result.data.unitSystem)
      .toBe("metric");
  });

  it("calculates Epley 1RM in pounds", () => {
    const result = calculateOneRepMax({
      weight: 200,
      repetitions: 5,
      unitSystem: "imperial",
      formula: "epley",
    });

    if (!result.success) {
      throw new Error("One rep max calculation failed");
    }

    expect(result.data.estimatedOneRepMax)
      .toBeCloseTo(233.3333333333, 8);

    expect(result.data.unitSystem)
      .toBe("imperial");
  });

  it("calculates Brzycki 1RM in pounds", () => {
    const result = calculateOneRepMax({
      weight: 200,
      repetitions: 5,
      unitSystem: "imperial",
      formula: "brzycki",
    });

    if (!result.success) {
      throw new Error("One rep max calculation failed");
    }

    expect(result.data.estimatedOneRepMax)
      .toBeCloseTo(225, 8);
  });

  it.each([
    "epley",
    "brzycki",
  ] as const)(
    "returns equivalent metric and imperial estimates using %s",
    (formula) => {

      const metric = calculateOneRepMax({
        ...validInput,
        formula,
      });

      const imperial = calculateOneRepMax({
        ...validInput,
        weight: kilogramsToPounds(validInput.weight),
        unitSystem: "imperial",
        formula,
      });

      if (!metric.success || !imperial.success) {
        throw new Error("One rep max calculation failed");
      }

      expect(imperial.data.estimatedOneRepMax)
        .toBeCloseTo(
          kilogramsToPounds(
            metric.data.estimatedOneRepMax,
          ),
          8,
        );

      metric.data.trainingLoads.forEach(
        (load, index) => {

          expect(
            imperial.data.trainingLoads[index].weight,
          ).toBeCloseTo(
            kilogramsToPounds(load.weight),
            8,
          );

        },
      );

    },
  );

  it("preserves the exact imperial weight for one repetition", () => {
    const result = calculateOneRepMax({
      ...validInput,
      weight: 225,
      repetitions: 1,
      unitSystem: "imperial",
    });

    if (!result.success) {
      throw new Error("One rep max calculation failed");
    }

    expect(result.data.estimatedOneRepMax)
      .toBe(225);
  });

});


// =========================================================
// WEIGHT VALIDATION
// =========================================================

describe("One rep max weight validation", () => {

  it.each([
    0.1,
    20,
    80,
    100,
    500,
    1000,
  ])("accepts supported weight %s", (weight) => {

    expect(
      validateOneRepMaxInput({
        ...validInput,
        weight,
      }),
    ).toEqual([]);

  });

  it.each([
    -100,
    -1,
    0,
    0.09,
    1000.01,
    1500,
  ])("rejects out-of-range weight %s", (weight) => {

    const errors = validateOneRepMaxInput({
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
    NaN,
    Infinity,
    -Infinity,
  ])("rejects non-finite weight %s", (weight) => {

    const errors = validateOneRepMaxInput({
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

  it("accepts valid imperial weight", () => {
    expect(
      validateOneRepMaxInput({
        ...validInput,
        weight: 225,
        unitSystem: "imperial",
      }),
    ).toEqual([]);
  });

  it("rejects imperial weight above the supported limit", () => {
    const errors = validateOneRepMaxInput({
      ...validInput,
      weight: kilogramsToPounds(1001),
      unitSystem: "imperial",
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

});


// =========================================================
// REPETITION VALIDATION
// =========================================================

describe("One rep max repetition validation", () => {

  it.each([
    1, 2, 3, 4, 5,
    6, 7, 8, 9, 10,
  ])("accepts %s repetitions", (repetitions) => {

    expect(
      validateOneRepMaxInput({
        ...validInput,
        repetitions,
      }),
    ).toEqual([]);

  });

  it.each([
    -10,
    -1,
    0,
    11,
    20,
    1.5,
    5.5,
    NaN,
    Infinity,
    -Infinity,
  ])("rejects invalid repetitions %s", (repetitions) => {

    const errors = validateOneRepMaxInput({
      ...validInput,
      repetitions,
    });

    expect(errors).toEqual(
      expect.arrayContaining([
        expect.objectContaining({
          field: "repetitions",
        }),
      ]),
    );

  });

});


// =========================================================
// INPUT VALIDATION
// =========================================================

describe("One rep max input validation", () => {

  it("accepts valid input", () => {
    expect(validateOneRepMaxInput(validInput))
      .toEqual([]);
  });

  it("rejects an unsupported formula", () => {
    const input = {
      ...validInput,
      formula: "unsupported",
    } as unknown as OneRepMaxInput;

    expect(validateOneRepMaxInput(input))
      .toEqual(
        expect.arrayContaining([
          expect.objectContaining({
            field: "formula",
            code: "unsupported_value",
          }),
        ]),
      );
  });

  it("rejects an unsupported unit system", () => {
    const input = {
      ...validInput,
      unitSystem: "unsupported",
    } as unknown as OneRepMaxInput;

    expect(validateOneRepMaxInput(input))
      .toEqual(
        expect.arrayContaining([
          expect.objectContaining({
            field: "unitSystem",
            code: "unsupported_value",
          }),
        ]),
      );
  });

  it("reports multiple invalid fields", () => {
    const input = {
      ...validInput,
      weight: -80,
      repetitions: 15,
      formula: "unsupported",
    } as unknown as OneRepMaxInput;

    expect(validateOneRepMaxInput(input))
      .toEqual(
        expect.arrayContaining([
          expect.objectContaining({
            field: "weight",
          }),
          expect.objectContaining({
            field: "repetitions",
          }),
          expect.objectContaining({
            field: "formula",
          }),
        ]),
      );
  });

});


// =========================================================
// CALCULATION ERROR HANDLING
// =========================================================

describe("One rep max calculation error handling", () => {

  it("returns failure for invalid weight", () => {
    expect(
      calculateOneRepMax({
        ...validInput,
        weight: 0,
      }).success,
    ).toBe(false);
  });

  it("returns failure for invalid repetitions", () => {
    expect(
      calculateOneRepMax({
        ...validInput,
        repetitions: 15,
      }).success,
    ).toBe(false);
  });

  it("returns failure for an unsupported formula", () => {
    const input = {
      ...validInput,
      formula: "unsupported",
    } as unknown as OneRepMaxInput;

    expect(calculateOneRepMax(input).success)
      .toBe(false);
  });

  it("returns failure for an unsupported unit system", () => {
    const input = {
      ...validInput,
      unitSystem: "unsupported",
    } as unknown as OneRepMaxInput;

    expect(calculateOneRepMax(input).success)
      .toBe(false);
  });

  it("does not mutate the original input", () => {
    const input = Object.freeze({
      ...validInput,
    });

    const result = calculateOneRepMax(input);

    expect(result.success).toBe(true);
    expect(input).toEqual(validInput);
  });

});