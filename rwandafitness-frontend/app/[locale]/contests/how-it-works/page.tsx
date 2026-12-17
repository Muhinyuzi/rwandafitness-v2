// app/[locale]/contests/how-it-works/page.tsx

import type {Metadata} from "next";

import {getTranslations} from "next-intl/server";

import ContestNavbar from "@/features/contests/components/ContestNavbar";

import ContestHowItWorks from "@/features/contests/components/ContestHowItWorks";


// =========================================================
// TYPES
// =========================================================

interface ContestHowItWorksPageProps {
  params: Promise<{
    locale: string;
  }>;
}


// =========================================================
// SEO METADATA
// =========================================================

export async function generateMetadata({
  params,
}: ContestHowItWorksPageProps): Promise<Metadata> {

  const {locale} = await params;

  const t = await getTranslations({
    locale,
    namespace: "Contests.howItWorks.metadata",
  });

  return {
    title: t("title"),

    description: t("description"),

    alternates: {
      canonical: `/${locale}/contests/how-it-works`,

      languages: {
        en: "/en/contests/how-it-works",
        rw: "/rw/contests/how-it-works",
        "x-default": "/en/contests/how-it-works",
      },
    },

    openGraph: {
      title: t("title"),

      description: t("description"),

      type: "website",

      siteName: "RwandaFitness",

      locale: locale === "rw" ? "rw_RW" : "en_RW",

      alternateLocale:
        locale === "rw" ? ["en_RW"] : ["rw_RW"],
    },

    robots: {
      index: true,
      follow: true,
    },
  };
}


// =========================================================
// PAGE
// =========================================================

export default function ContestHowItWorksPage() {

  return (
    <main className="min-h-screen bg-[#F3FAF6] text-[#17251E]">

      <ContestNavbar/>

      <div
        className={[
          "mx-auto max-w-7xl",
          "px-4 py-6",
          "sm:px-6 sm:py-8",
          "lg:px-8 lg:py-10",
        ].join(" ")}
      >

        <ContestHowItWorks/>

      </div>

    </main>
  );
}