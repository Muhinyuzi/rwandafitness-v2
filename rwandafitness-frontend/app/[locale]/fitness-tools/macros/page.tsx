import type {Metadata} from "next";

import {setRequestLocale} from "next-intl/server";

import MacroCalculator from "@/features/fitness-tools/components/MacroCalculator";

import {
  generateFitnessToolMetadata,
} from "@/features/fitness-tools/utils/fitness-tools-metadata.utils";


// =========================================================
// TYPES
// =========================================================

interface MacroPageProps {
  params: Promise<{
    locale: string;
  }>;
}


// =========================================================
// METADATA
// =========================================================

export async function generateMetadata({
  params,
}: MacroPageProps): Promise<Metadata> {

  const {locale} = await params;

  return generateFitnessToolMetadata(
    locale,
    "macros",
  );
}


// =========================================================
// PAGE
// =========================================================

export default async function MacroPage({
  params,
}: MacroPageProps) {

  const {locale} = await params;

  setRequestLocale(locale);

  return <MacroCalculator/>;
}