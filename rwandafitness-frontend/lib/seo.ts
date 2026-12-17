import type {Metadata} from "next";

import {API_URL} from "@/lib/api";


// =========================================================
// CONSTANTS
// =========================================================

export const SITE_NAME = "RwandaFitness";

export const SITE_URL = (
  process.env.NEXT_PUBLIC_SITE_URL ??
  "http://localhost:3000"
).replace(/\/+$/, "");

export const DEFAULT_OG_IMAGE =
  "/logo-rwandafitness-v8.png";


// =========================================================
// TYPES
// =========================================================

export type SeoLocale = "en" | "rw";

export type SeoOptions = {
  locale: string;
  title: string;
  description: string;
  path: string;
  image?: string | null;
  imageAlt?: string;
  type?: "website" | "article" | "profile" | "video.other";
  localizedPaths?: Partial<Record<SeoLocale, string>>;
  noIndex?: boolean;
};


// =========================================================
// URL HELPERS
// =========================================================

export function getAbsoluteUrl(
  path: string,
  baseUrl: string = SITE_URL,
): string {
  const url = new URL(
    path,
    `${baseUrl.replace(/\/+$/, "")}/`,
  );

  if (
    !["http:", "https:"].includes(url.protocol) ||
    url.username ||
    url.password
  ) {
    throw new Error("Invalid public URL");
  }

  return url.toString();
}


export function getLocalizedUrl(
  locale: string,
  path: string,
): string {
  const normalizedLocale =
    locale === "rw" ? "rw" : "en";

  const normalizedPath =
    path.replace(/^\/+|\/+$/g, "");

  return getAbsoluteUrl(
    `/${normalizedLocale}${
      normalizedPath ? `/${normalizedPath}` : ""
    }`,
  );
}


// =========================================================
// IMAGE HELPERS
// =========================================================

export function getOgImageUrl(
  image?: string | null,
): string {
  const fallback = getAbsoluteUrl(
    DEFAULT_OG_IMAGE,
  );

  if (!image?.trim()) {
    return fallback;
  }

  try {
    const value = image.trim();

    if (/^https?:\/\//i.test(value)) {
      return getAbsoluteUrl(value);
    }

    if (value.startsWith("//")) {
      return fallback;
    }

    if (/^[a-z][a-z0-9+.-]*:/i.test(value)) {
      return fallback;
    }

    if (/^\/?media\//i.test(value)) {
      if (!API_URL) {
        return fallback;
      }

      return getAbsoluteUrl(
        `/${value.replace(/^\/+/, "")}`,
        API_URL,
      );
    }

    return getAbsoluteUrl(value);
  } catch {
    return fallback;
  }
}


// =========================================================
// TEXT HELPERS
// =========================================================

export function cleanSeoText(
  value: string,
): string {
  return value
    .replace(/<[^>]*>/g, " ")
    .replace(/\s+/g, " ")
    .trim();
}


export function truncateSeoText(
  value: string,
  maxLength = 160,
): string {
  const text = cleanSeoText(value);

  if (text.length <= maxLength) {
    return text;
  }

  const shortened = text.slice(
    0,
    maxLength - 1,
  );

  const lastSpace = shortened.lastIndexOf(" ");

  return `${
    lastSpace > maxLength * 0.6
      ? shortened.slice(0, lastSpace)
      : shortened
  }…`;
}


// =========================================================
// METADATA GENERATOR
// =========================================================

export function generateSeoMetadata({
  locale,
  title,
  description,
  path,
  image,
  imageAlt,
  type = "website",
  localizedPaths,
  noIndex = false,
}: SeoOptions): Metadata {
  const normalizedLocale: SeoLocale =
    locale === "rw" ? "rw" : "en";

  const cleanTitle = cleanSeoText(title);

  const fullTitle = cleanTitle
    .toLowerCase()
    .includes(SITE_NAME.toLowerCase())
    ? cleanTitle
    : `${cleanTitle} | ${SITE_NAME}`;

  const cleanDescription =
    truncateSeoText(description);

  const canonicalUrl = getLocalizedUrl(
    normalizedLocale,
    localizedPaths?.[normalizedLocale] ?? path,
  );

  const englishUrl = getLocalizedUrl(
    "en",
    localizedPaths?.en ?? path,
  );

  const kinyarwandaUrl = getLocalizedUrl(
    "rw",
    localizedPaths?.rw ?? path,
  );

  const imageUrl = getOgImageUrl(image);

  return {
    metadataBase: new URL(SITE_URL),

    title: {
      absolute: fullTitle,
    },

    description: cleanDescription,

    alternates: {
      canonical: canonicalUrl,

      languages: {
        en: englishUrl,
        rw: kinyarwandaUrl,
        "x-default": englishUrl,
      },
    },

    openGraph: {
      type,
      siteName: SITE_NAME,
      title: fullTitle,
      description: cleanDescription,
      url: canonicalUrl,

      locale:
        normalizedLocale === "rw"
          ? "rw_RW"
          : "en_RW",

      alternateLocale: [
        normalizedLocale === "rw"
          ? "en_RW"
          : "rw_RW",
      ],

      images: [
        {
          url: imageUrl,
          alt: imageAlt ?? cleanTitle,
        },
      ],
    },

    twitter: {
      card: "summary_large_image",
      title: fullTitle,
      description: cleanDescription,
      images: [imageUrl],
    },

    robots: {
      index: !noIndex,
      follow: !noIndex,
    },
  };
}