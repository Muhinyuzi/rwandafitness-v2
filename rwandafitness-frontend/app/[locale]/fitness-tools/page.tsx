import type {Metadata} from "next";

import {
  getTranslations,
  setRequestLocale,
} from "next-intl/server";

import FitnessToolsHero from "@/features/fitness-tools/components/FitnessToolsHero";

import FitnessToolsList from "@/features/fitness-tools/components/FitnessToolsList";


// =========================================================
// TYPES
// =========================================================

interface FitnessToolsPageProps {
  params: Promise<{
    locale: string;
  }>;
}


// =========================================================
// SEO METADATA
// =========================================================

export async function generateMetadata({
  params,
}: FitnessToolsPageProps): Promise<Metadata> {

  const {locale} = await params;

  const t = await getTranslations({
    locale,
    namespace: "FitnessTools.metadata",
  });

  const title = t("title");

  const description = t("description");

  const canonicalPath =
    `/${locale}/fitness-tools`;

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
        en: "/en/fitness-tools",
        rw: "/rw/fitness-tools",
        "x-default": "/en/fitness-tools",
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


// =========================================================
// FITNESS TOOLS PAGE
// =========================================================

export default async function FitnessToolsPage({
  params,
}: FitnessToolsPageProps) {

  const {locale} = await params;

  setRequestLocale(locale);

  return (
    <main className="flex min-w-0 flex-1 flex-col">

      <FitnessToolsHero/>

      <FitnessToolsList/>

    </main>
  );
}