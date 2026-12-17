import {describe, expect, it} from "vitest";

import {
  poundsToKilograms,
  kilogramsToPounds,
  inchesToCentimeters,
  centimetersToInches,
  centimetersToMeters,
  metersToCentimeters,
  feetAndInchesToInches,
  feetAndInchesToCentimeters,
  inchesToFeetAndInches,
  centimetersToFeetAndInches,
  normalizeWeightToKg,
  normalizeHeightToCm,
  convertWeightFromKg,
  convertHeightFromCm,
  convertWeightBetweenSystems,
  convertHeightBetweenSystems,
} from "../utils/unit-conversion.utils";


// =========================================================
// WEIGHT CONVERSIONS
// =========================================================

describe("Weight conversions", () => {

  it("converts pounds to kilograms", () => {
    expect(poundsToKilograms(100))
      .toBeCloseTo(45.359237, 6);
  });

  it("converts kilograms to pounds", () => {
    expect(kilogramsToPounds(75))
      .toBeCloseTo(165.346697, 5);
  });

  it("converts zero pounds to zero kilograms", () => {
    expect(poundsToKilograms(0)).toBe(0);
  });

  it("converts zero kilograms to zero pounds", () => {
    expect(kilogramsToPounds(0)).toBe(0);
  });

  it("preserves weight after a round-trip conversion", () => {
    const originalWeight = 82.5;

    const pounds = kilogramsToPounds(originalWeight);

    expect(poundsToKilograms(pounds))
      .toBeCloseTo(originalWeight, 10);
  });

});


// =========================================================
// HEIGHT CONVERSIONS
// =========================================================

describe("Height conversions", () => {

  it("converts inches to centimeters", () => {
    expect(inchesToCentimeters(70))
      .toBeCloseTo(177.8, 6);
  });

  it("converts centimeters to inches", () => {
    expect(centimetersToInches(175))
      .toBeCloseTo(68.897638, 5);
  });

  it("converts centimeters to meters", () => {
    expect(centimetersToMeters(175))
      .toBeCloseTo(1.75, 10);
  });

  it("converts meters to centimeters", () => {
    expect(metersToCentimeters(1.75))
      .toBeCloseTo(175, 10);
  });

  it("preserves height after a round-trip conversion", () => {
    const originalHeight = 182.5;

    const inches = centimetersToInches(originalHeight);

    expect(inchesToCentimeters(inches))
      .toBeCloseTo(originalHeight, 10);
  });

});


// =========================================================
// FEET AND INCHES
// =========================================================

describe("Feet and inches conversions", () => {

  it("converts feet and inches to total inches", () => {
    expect(feetAndInchesToInches(5, 9))
      .toBe(69);
  });

  it("supports fractional inches", () => {
    expect(feetAndInchesToInches(5, 9.5))
      .toBe(69.5);
  });

  it("converts feet and inches to centimeters", () => {
    expect(feetAndInchesToCentimeters(5, 9))
      .toBeCloseTo(175.26, 6);
  });

  it("converts total inches to feet and inches", () => {
    const result = inchesToFeetAndInches(69);

    expect(result.feet).toBe(5);
    expect(result.inches).toBeCloseTo(9, 10);
  });

  it("converts exact feet correctly", () => {
    const result = inchesToFeetAndInches(72);

    expect(result.feet).toBe(6);
    expect(result.inches).toBe(0);
  });

  it("converts centimeters to feet and inches", () => {
    const result = centimetersToFeetAndInches(175.26);

    expect(result.feet).toBe(5);
    expect(result.inches).toBeCloseTo(9, 8);
  });

});


// =========================================================
// NORMALIZATION
// =========================================================

describe("Measurement normalization", () => {

  it("preserves metric weight", () => {
    expect(normalizeWeightToKg(75, "metric"))
      .toBe(75);
  });

  it("normalizes imperial weight to kilograms", () => {
    expect(normalizeWeightToKg(165, "imperial"))
      .toBeCloseTo(74.84274105, 6);
  });

  it("preserves metric height", () => {
    expect(normalizeHeightToCm(175, "metric"))
      .toBe(175);
  });

  it("normalizes imperial height to centimeters", () => {
    expect(normalizeHeightToCm(69, "imperial"))
      .toBeCloseTo(175.26, 6);
  });

});


// =========================================================
// DISPLAY UNIT CONVERSIONS
// =========================================================

describe("Display unit conversions", () => {

  it("preserves kilograms in metric mode", () => {
    expect(convertWeightFromKg(75, "metric"))
      .toBe(75);
  });

  it("converts kilograms to imperial weight", () => {
    expect(convertWeightFromKg(75, "imperial"))
      .toBeCloseTo(165.346697, 5);
  });

  it("preserves centimeters in metric mode", () => {
    expect(convertHeightFromCm(175, "metric"))
      .toBe(175);
  });

  it("converts centimeters to imperial height", () => {
    expect(convertHeightFromCm(175, "imperial"))
      .toBeCloseTo(68.897638, 5);
  });

});


// =========================================================
// UNIT SYSTEM SWITCHING
// =========================================================

describe("Unit system switching", () => {

  it("converts metric weight to imperial weight", () => {
    expect(
      convertWeightBetweenSystems(
        75,
        "metric",
        "imperial",
      ),
    ).toBeCloseTo(165.346697, 5);
  });

  it("converts imperial weight to metric weight", () => {
    expect(
      convertWeightBetweenSystems(
        100,
        "imperial",
        "metric",
      ),
    ).toBeCloseTo(45.359237, 6);
  });

  it("preserves weight when the unit system is unchanged", () => {
    expect(
      convertWeightBetweenSystems(
        75,
        "metric",
        "metric",
      ),
    ).toBe(75);
  });

  it("converts metric height to imperial height", () => {
    expect(
      convertHeightBetweenSystems(
        175,
        "metric",
        "imperial",
      ),
    ).toBeCloseTo(68.897638, 5);
  });

  it("converts imperial height to metric height", () => {
    expect(
      convertHeightBetweenSystems(
        69,
        "imperial",
        "metric",
      ),
    ).toBeCloseTo(175.26, 6);
  });

  it("preserves height when the unit system is unchanged", () => {
    expect(
      convertHeightBetweenSystems(
        175,
        "metric",
        "metric",
      ),
    ).toBe(175);
  });

  it("preserves weight after switching systems twice", () => {
    const originalWeight = 85.5;

    const imperialWeight =
      convertWeightBetweenSystems(
        originalWeight,
        "metric",
        "imperial",
      );

    const metricWeight =
      convertWeightBetweenSystems(
        imperialWeight,
        "imperial",
        "metric",
      );

    expect(metricWeight)
      .toBeCloseTo(originalWeight, 10);
  });

  it("preserves height after switching systems twice", () => {
    const originalHeight = 183.5;

    const imperialHeight =
      convertHeightBetweenSystems(
        originalHeight,
        "metric",
        "imperial",
      );

    const metricHeight =
      convertHeightBetweenSystems(
        imperialHeight,
        "imperial",
        "metric",
      );

    expect(metricHeight)
      .toBeCloseTo(originalHeight, 10);
  });

});