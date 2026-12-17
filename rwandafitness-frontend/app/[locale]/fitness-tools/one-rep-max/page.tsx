import type {Metadata} from "next";

import {setRequestLocale} from "next-intl/server";

import OneRepMaxCalculator from "@/features/fitness-tools/components/OneRepMaxCalculator";

import {
  generateFitnessToolMetadata,
} from "@/features/fitness-tools/utils/fitness-tools-metadata.utils";


// =========================================================
// TYPES
// =========================================================

interface OneRepMaxPageProps {
  params: Promise<{
    locale: string;
  }>;
}


// =========================================================
// METADATA
// =========================================================

export async function generateMetadata({
  params,
}: OneRepMaxPageProps): Promise<Metadata> {

  const {locale} = await params;

  return generateFitnessToolMetadata(
    locale,
    "one-rep-max",
  );
}


// =========================================================
// PAGE
// =========================================================

export default async function OneRepMaxPage({
  params,
}: OneRepMaxPageProps) {

  const {locale} = await params;

  setRequestLocale(locale);

  return <OneRepMaxCalculator/>;
}