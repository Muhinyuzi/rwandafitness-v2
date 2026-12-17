import type {Metadata} from "next";

import {setRequestLocale} from "next-intl/server";

import BMRCalculator from "@/features/fitness-tools/components/BMRCalculator";

import {
  generateFitnessToolMetadata,
} from "@/features/fitness-tools/utils/fitness-tools-metadata.utils";


// =========================================================
// TYPES
// =========================================================

interface BMRPageProps {
  params: Promise<{
    locale: string;
  }>;
}


// =========================================================
// METADATA
// =========================================================

export async function generateMetadata({
  params,
}: BMRPageProps): Promise<Metadata> {

  const {locale} = await params;

  return generateFitnessToolMetadata(
    locale,
    "bmr",
  );
}


// =========================================================
// PAGE
// =========================================================

export default async function BMRPage({
  params,
}: BMRPageProps) {

  const {locale} = await params;

  setRequestLocale(locale);

  return <BMRCalculator/>;
}