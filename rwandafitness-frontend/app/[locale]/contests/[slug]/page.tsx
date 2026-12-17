// app/[locale]/contests/[slug]/page.tsx

import type {Metadata} from "next";

import {notFound} from "next/navigation";

import {getTranslations} from "next-intl/server";

import ContestNavbar from "@/features/contests/components/ContestNavbar";
import ContestDetail from "@/features/contests/components/ContestDetail";

import {
  getServerContest,
} from "@/features/contests/services/contest.server";

import type {
  ContestLanguage,
} from "@/features/contests/types/contest.types";

// =========================================================
// TYPES
// =========================================================

interface ContestDetailPageProps {
  params: Promise<{
    locale: string;
    slug: string;
  }>;
}

// =========================================================
// LANGUAGE VALIDATION
// =========================================================

function getContestLanguage(
  locale: string,
): ContestLanguage {
  if (locale === "en" || locale === "rw") {
    return locale;
  }

  notFound();
}

// =========================================================
// SEO HELPERS
// =========================================================

function normalizeDescription(
  value: string,
): string {
  return value
    .replace(/\s+/g, " ")
    .trim();
}

function getSafeImageUrl(
  value: string | null,
): string | null {
  if (!value?.trim()) {
    return null;
  }

  try {
    const url = new URL(value);

    if (
      url.protocol !== "https:" &&
      url.protocol !== "http:"
    ) {
      return null;
    }

    if (url.username || url.password) {
      return null;
    }

    return url.href;

  } catch {
    return null;
  }
}

// =========================================================
// DYNAMIC METADATA
// =========================================================

export async function generateMetadata({
  params,
}: ContestDetailPageProps): Promise<Metadata> {
  const {locale, slug} = await params;

  const language = getContestLanguage(locale);

  const contest = await getServerContest(
    slug,
    language,
  );

  // Only an actual API 404 is treated as not found.

  if (!contest) {
    notFound();
  }

  const t = await getTranslations({
    locale: language,
    namespace: "Contests.metadata",
  });

  // =======================================================
  // TITLE AND DESCRIPTION
  // =======================================================

  const title =
    contest.title.trim() || t("title");

  const description =
    normalizeDescription(contest.excerpt) ||
    normalizeDescription(contest.description) ||
    t("description");

  // =======================================================
  // CANONICAL URL
  // =======================================================

  const encodedSlug =
    encodeURIComponent(contest.slug);

  const canonical =
    `/${language}/contests/${encodedSlug}`;

  // =======================================================
  // SOCIAL IMAGE
  // =======================================================

  const coverImage = getSafeImageUrl(
    contest.cover_image,
  );

  // =======================================================
  // INDEXING
  // =======================================================

  const isIndexable =
    contest.status === "published" ||
    contest.status === "closed" ||
    contest.status === "completed";

  // =======================================================
  // METADATA RESULT
  // =======================================================

  return {
    title,

    description,

    alternates: {
      canonical,

      languages: {
        en: `/en/contests/${encodedSlug}`,

        rw: `/rw/contests/${encodedSlug}`,

        "x-default":
          `/en/contests/${encodedSlug}`,
      },
    },

    // -----------------------------------------------------
    // FACEBOOK, WHATSAPP, LINKEDIN
    // -----------------------------------------------------

    openGraph: {
      title,

      description,

      type: "website",

      siteName: "RwandaFitness",

      locale:
        language === "rw"
          ? "rw_RW"
          : "en_RW",

      alternateLocale: [
        language === "rw"
          ? "en_RW"
          : "rw_RW",
      ],

      url: canonical,

      ...(coverImage
        ? {
            images: [
              {
                url: coverImage,
                alt: title,
              },
            ],
          }
        : {}),
    },

    // -----------------------------------------------------
    // X / TWITTER
    // -----------------------------------------------------

    twitter: {
      card: coverImage
        ? "summary_large_image"
        : "summary",

      title,

      description,

      ...(coverImage
        ? {
            images: [coverImage],
          }
        : {}),
    },

    // -----------------------------------------------------
    // SEARCH ENGINE INDEXING
    // -----------------------------------------------------

    robots: {
      index: isIndexable,

      follow: true,

      googleBot: {
        index: isIndexable,
        follow: true,

        "max-image-preview": "large",
        "max-snippet": -1,
        "max-video-preview": -1,
      },
    },
  };
}

// =========================================================
// PAGE
// =========================================================

export default async function ContestDetailPage({
  params,
}: ContestDetailPageProps) {
  const {locale, slug} = await params;

  const language = getContestLanguage(locale);

  // =======================================================
  // SERVER DATA
  // =======================================================

  const contest = await getServerContest(
    slug,
    language,
  );

  if (!contest) {
    notFound();
  }

  const initialNow = Date.now();

  // =======================================================
  // PAGE CONTENT
  // =======================================================

  return (
    <main
      className={[
        "min-h-screen",
        "bg-[#F3FAF6]",
        "text-[#17251E]",
      ].join(" ")}
    >

      {/* CONTEST NAVIGATION */}

      <ContestNavbar />

      {/* CONTEST DETAIL */}

      <div
        className={[
          "mx-auto w-full max-w-7xl",
          "px-4 py-6",
          "sm:px-6 sm:py-8",
          "lg:px-8",
        ].join(" ")}
      >
        <ContestDetail
          key={`${language}:${contest.slug}`}
          slug={contest.slug}
          initialContest={contest}
          initialNow={initialNow}
        />
      </div>

    </main>
  );
}