import type {Metadata} from "next";

import {setRequestLocale} from "next-intl/server";

import BMICalculator from "@/features/fitness-tools/components/BMICalculator";

import {
  generateFitnessToolMetadata,
} from "@/features/fitness-tools/utils/fitness-tools-metadata.utils";


// =========================================================
// TYPES
// =========================================================

interface BMIPageProps {
  params: Promise<{
    locale: string;
  }>;
}


// =========================================================
// METADATA
// =========================================================

export async function generateMetadata({
  params,
}: BMIPageProps): Promise<Metadata> {

  const {locale} = await params;

  return generateFitnessToolMetadata(
    locale,
    "bmi",
  );
}


// =========================================================
// PAGE
// =========================================================

export default async function BMIPage({
  params,
}: BMIPageProps) {

  const {locale} = await params;

  setRequestLocale(locale);

  return <BMICalculator/>;
}