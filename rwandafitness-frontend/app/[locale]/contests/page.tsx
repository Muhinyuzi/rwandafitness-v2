// app/[locale]/contests/page.tsx

import type {Metadata} from "next";

import {getTranslations} from "next-intl/server";

import ContestNavbar from "@/features/contests/components/ContestNavbar";
import ContestHero from "@/features/contests/components/ContestHero";
import ContestList from "@/features/contests/components/ContestList";

// =========================================================
// TYPES
// =========================================================

interface ContestsPageProps {
  params: Promise<{
    locale: string;
  }>;
}

// =========================================================
// SEO METADATA
// =========================================================

export async function generateMetadata({
  params,
}: ContestsPageProps): Promise<Metadata> {
  const {locale} = await params;

  const t = await getTranslations({
    locale,
    namespace: "Contests.metadata",
  });

  return {
    title: t("title"),
    description: t("description"),

    alternates: {
      canonical: `/${locale}/contests`,

      languages: {
        en: "/en/contests",
        rw: "/rw/contests",
        "x-default": "/en/contests",
      },
    },

    openGraph: {
      title: t("title"),
      description: t("description"),
      type: "website",
      siteName: "RwandaFitness",
      locale: locale === "rw"
        ? "rw_RW"
        : "en_RW",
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

export default async function ContestsPage({
  params,
}: ContestsPageProps) {
  const {locale} = await params;

  return (
    <main className="min-h-screen bg-[#F3FAF6] text-[#17251E]">

      {/* =================================================
          CONTEST NAVIGATION
      ================================================= */}

      <ContestNavbar />

      {/* =================================================
          ANIMATED CONTEST HERO
      ================================================= */}

      <div
        className={[
          "mx-auto max-w-7xl",
          "px-4 pt-3",
          "sm:px-6 sm:pt-4",
          "lg:px-8",
        ].join(" ")}
      >
        <ContestHero locale={locale} />
      </div>

      {/* =================================================
          CONTEST LIST
      ================================================= */}

      <section
        id="explore-contests"
        className={[
          "mx-auto max-w-7xl",
          "scroll-mt-28",
          "px-4 py-10",
          "sm:px-6 sm:py-12",
          "lg:px-8",
        ].join(" ")}
      >
        <ContestList />
      </section>

    </main>
  );
}