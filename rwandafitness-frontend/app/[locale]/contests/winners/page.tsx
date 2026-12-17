// app/[locale]/contests/winners/page.tsx

import type {Metadata} from "next";

import {getTranslations} from "next-intl/server";

import ContestNavbar from "@/features/contests/components/ContestNavbar";

import OfficialWinnersList from "@/features/contests/components/OfficialWinnersList";


// =========================================================
// TYPES
// =========================================================

interface OfficialWinnersPageProps {
  params: Promise<{
    locale: string;
  }>;
}


// =========================================================
// SEO METADATA
// =========================================================

export async function generateMetadata({
  params,
}: OfficialWinnersPageProps): Promise<Metadata> {

  const {locale} = await params;

  const t = await getTranslations({
    locale,
    namespace: "Contests.officialWinners.metadata",
  });

  return {
    title: t("title"),

    description: t("description"),

    alternates: {
      canonical: `/${locale}/contests/winners`,

      languages: {
        en: "/en/contests/winners",
        rw: "/rw/contests/winners",
        "x-default": "/en/contests/winners",
      },
    },

    openGraph: {
      title: t("title"),
      description: t("description"),
      type: "website",
      siteName: "RwandaFitness",

      locale:
        locale === "rw"
          ? "rw_RW"
          : "en_RW",

      alternateLocale:
        locale === "rw"
          ? ["en_RW"]
          : ["rw_RW"],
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

export default function OfficialWinnersPage() {

  return (
    <main className="min-h-screen bg-[#F3FAF6] text-[#17251E]">

      {/* =================================================
          CONTEST NAVIGATION
      ================================================= */}

      <ContestNavbar />

      {/* =================================================
          OFFICIAL WINNERS
      ================================================= */}

      <div
        className={[
          "mx-auto max-w-7xl",
          "px-4 py-6",
          "sm:px-6 sm:py-8",
          "lg:px-8 lg:py-10",
        ].join(" ")}
      >
        <OfficialWinnersList />
      </div>

    </main>
  );
}