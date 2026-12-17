import type {Metadata} from "next";
import {hasLocale} from "next-intl";
import {setRequestLocale} from "next-intl/server";
import {notFound} from "next/navigation";

import {API_URL} from "@/lib/api";
import {generateSeoMetadata} from "@/lib/seo";
import {routing} from "@/i18n/routing";

import CoachDetailClient from "./CoachDetailClient";


// =========================================================
// TYPES
// =========================================================

type PageProps = {
  params: Promise<{
    locale: string;
    id: string;
  }>;
};

type CoachMetadata = {
  id: number;
  full_name: string;
  bio: string;
  specialty: string;
  city: string;
  photo_url: string | null;
};


// =========================================================
// FETCH COACH
// =========================================================

async function getCoach(
  id: string,
  locale: string,
): Promise<CoachMetadata | null> {
  try {
    const response = await fetch(
      `${API_URL}/api/coaches/${encodeURIComponent(id)}/?lang=${encodeURIComponent(locale)}`,
      {
        next: {
          revalidate: 300,
        },
        signal: AbortSignal.timeout(5000),
      },
    );

    if (!response.ok) {
      return null;
    }

    const data: CoachMetadata =
      await response.json();

    if (!data?.full_name?.trim()) {
      return null;
    }

    return data;
  } catch {
    return null;
  }
}


// =========================================================
// METADATA
// =========================================================

export async function generateMetadata({
  params,
}: PageProps): Promise<Metadata> {
  const {locale, id} = await params;

  if (!hasLocale(routing.locales, locale)) {
    notFound();
  }

  const coach = await getCoach(id, locale);

  const path = `/coaches/${encodeURIComponent(id)}`;

  if (!coach) {
    return generateSeoMetadata({
      locale,

      title:
        locale === "rw"
          ? "Umutoza wa Fitness"
          : "Fitness Coach",

      description:
        locale === "rw"
          ? "Menya abatoza ba fitness kuri RwandaFitness."
          : "Discover fitness coaches on RwandaFitness.",

      path,
    });
  }

  const title = [
    coach.full_name,
    coach.specialty,
    coach.city,
  ]
    .filter((value) => value?.trim())
    .join(" – ");

  const fallbackDescription =
    locale === "rw"
      ? `Menya ${coach.full_name} kuri RwandaFitness. Reba umwirondoro we n'amakuru ajyanye n'imyitozo.`
      : `Discover ${coach.full_name} on RwandaFitness. Explore their profile, fitness expertise and coaching services.`;

  return generateSeoMetadata({
    locale,

    title,

    description:
      coach.bio?.trim() ||
      fallbackDescription,

    path,

    image: coach.photo_url,

    imageAlt: coach.full_name,

    type: "profile",
  });
}


// =========================================================
// PAGE
// =========================================================

export default async function CoachDetailPage({
  params,
}: PageProps) {
  const {locale} = await params;

  if (!hasLocale(routing.locales, locale)) {
    notFound();
  }

  setRequestLocale(locale);

  return <CoachDetailClient />;
}