import type {Metadata} from "next";

import {getTranslations} from "next-intl/server";

import type {
  FitnessToolId,
} from "../types/fitness-tools.types";


// =========================================================
// TRANSLATION NAMESPACES
// =========================================================

const TOOL_TRANSLATION_KEYS = {

  bmi: "bmi",
  bmr: "bmr",
  tdee: "tdee",
  macros: "macros",
  "one-rep-max": "oneRepMax",

} as const;


// =========================================================
// GENERATE FITNESS TOOL METADATA
// =========================================================

export async function generateFitnessToolMetadata(
  locale: string,
  toolId: FitnessToolId,
): Promise<Metadata> {

  const translationKey =
    TOOL_TRANSLATION_KEYS[toolId];

  const t = await getTranslations({
    locale,
    namespace: `FitnessTools.${translationKey}.metadata`,
  });

  const title = t("title");

  const description = t("description");

  const canonicalPath =
    `/${locale}/fitness-tools/${toolId}`;

  return {

    title,

    description,

    keywords: t("keywords")
      .split(",")
      .map((keyword) => keyword.trim())
      .filter(Boolean),

    alternates: {

      canonical: canonicalPath,

      languages: {

        en: `/en/fitness-tools/${toolId}`,

        rw: `/rw/fitness-tools/${toolId}`,

        "x-default": `/en/fitness-tools/${toolId}`,

      },

    },

    openGraph: {

      title,

      description,

      url: canonicalPath,

      siteName: "RwandaFitness",

      type: "website",

      locale: locale === "rw"
        ? "rw_RW"
        : "en_RW",

      alternateLocale: [
        locale === "rw"
          ? "en_RW"
          : "rw_RW",
      ],

    },

    twitter: {

      card: "summary",

      title,

      description,

    },

    robots: {

      index: true,

      follow: true,

    },

  };
}