import type {Metadata} from "next";
import {hasLocale} from "next-intl";
import {setRequestLocale} from "next-intl/server";
import {notFound} from "next/navigation";

import {API_URL} from "@/lib/api";
import {generateSeoMetadata} from "@/lib/seo";
import {routing} from "@/i18n/routing";

import GymDetailClient from "./GymDetailClient";


// =========================================================
// TYPES
// =========================================================

type PageProps = {
  params: Promise<{
    locale: string;
    slug: string;
  }>;
};

type GymMetadata = {
  id: number;
  name: string;
  description: string;
  city: string;
  slug: string;
  cover_image_url: string | null;
};


// =========================================================
// FETCH GYM
// =========================================================

async function getGym(
  slug: string,
  locale: string,
): Promise<GymMetadata | null> {
  try {
    const response = await fetch(
      `${API_URL}/api/gyms/${encodeURIComponent(slug)}/?lang=${encodeURIComponent(locale)}`,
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

    const data: GymMetadata =
      await response.json();

    if (!data?.name?.trim()) {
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
  const {locale, slug} = await params;

  if (!hasLocale(routing.locales, locale)) {
    notFound();
  }

  const gym = await getGym(slug, locale);

  const path = `/gyms/${encodeURIComponent(slug)}`;

  if (!gym) {
    return generateSeoMetadata({
      locale,

      title:
        locale === "rw"
          ? "Aho bakorera imyitozo"
          : "Fitness Gym",

      description:
        locale === "rw"
          ? "Menya aho bakorera imyitozo mu Rwanda kuri RwandaFitness."
          : "Discover fitness gyms in Rwanda on RwandaFitness.",

      path,
    });
  }

  const title = [
    gym.name,
    gym.city,
  ]
    .filter((value) => value?.trim())
    .join(" – ");

  const fallbackDescription =
    locale === "rw"
      ? `Menya ${gym.name} kuri RwandaFitness. Reba amafoto, abatoza, amasaha yo gufungura n'andi makuru.`
      : `Discover ${gym.name} on RwandaFitness. Explore gym facilities, fitness coaches, opening hours, photos and contact information.`;

  return generateSeoMetadata({
    locale,

    title,

    description:
      gym.description?.trim() ||
      fallbackDescription,

    path,

    image: gym.cover_image_url,

    imageAlt: gym.name,

    type: "website",
  });
}


// =========================================================
// PAGE
// =========================================================

export default async function GymDetailPage({
  params,
}: PageProps) {
  const {locale} = await params;

  if (!hasLocale(routing.locales, locale)) {
    notFound();
  }

  setRequestLocale(locale);

  return <GymDetailClient />;
}