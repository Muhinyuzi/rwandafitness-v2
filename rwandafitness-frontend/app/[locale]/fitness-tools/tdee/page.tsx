import type {Metadata} from "next";

import {setRequestLocale} from "next-intl/server";

import TDEECalculator from "@/features/fitness-tools/components/TDEECalculator";

import {
  generateFitnessToolMetadata,
} from "@/features/fitness-tools/utils/fitness-tools-metadata.utils";


// =========================================================
// TYPES
// =========================================================

interface TDEEPageProps {
  params: Promise<{
    locale: string;
  }>;
}


// =========================================================
// METADATA
// =========================================================

export async function generateMetadata({
  params,
}: TDEEPageProps): Promise<Metadata> {

  const {locale} = await params;

  return generateFitnessToolMetadata(
    locale,
    "tdee",
  );
}


// =========================================================
// PAGE
// =========================================================

export default async function TDEEPage({
  params,
}: TDEEPageProps) {

  const {locale} = await params;

  setRequestLocale(locale);

  return <TDEECalculator/>;
}