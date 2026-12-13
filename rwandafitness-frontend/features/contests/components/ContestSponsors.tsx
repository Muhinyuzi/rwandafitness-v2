// features/contests/components/ContestSponsors.tsx

"use client";

import {useState} from "react";

import {
  ArrowUpRight,
  Building2,
  Dumbbell,
  Globe,
  Handshake,
  MapPin,
  UserRound,
} from "lucide-react";

import {useTranslations} from "next-intl";

import {Link} from "@/i18n/navigation";

import type {
  ContestSponsor,
  Sponsor,
} from "../types/contest.types";

import {eventService} from "../services/event.service";

// =========================================================
// TYPES
// =========================================================

interface ContestSponsorsProps {
  contestSlug: string;
  sponsors: readonly ContestSponsor[];
}

interface SponsorCardProps {
  contestSlug: string;
  contestSponsor: ContestSponsor;
}

// =========================================================
// SAFE WEBSITE URL
// =========================================================

function getSafeWebsiteUrl(
  website: string,
): string | null {
  const value = website.trim();

  if (!value) {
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
// SPONSOR LOGO
// =========================================================

function SponsorLogo({
  sponsor,
}: {
  sponsor: Sponsor;
}) {
  const [failed, setFailed] = useState(false);

  return (
    <div
      className={[
        "flex h-28 w-full",
        "items-center justify-center",
        "overflow-hidden rounded-xl",
        "border border-[#007D36]/10",
        "bg-white p-5",
      ].join(" ")}
    >
      {sponsor.logo && !failed ? (
        // eslint-disable-next-line @next/next/no-img-element
        <img
          src={sponsor.logo}
          alt={sponsor.name}
          loading="lazy"
          decoding="async"
          onError={() => setFailed(true)}
          className="h-full w-full object-contain"
        />
      ) : (
        <div
          className={[
            "flex h-16 w-16",
            "items-center justify-center",
            "rounded-2xl bg-[#E1F5E8]",
          ].join(" ")}
        >
          <Building2
            size={34}
            strokeWidth={1.5}
            className="text-[#007D36]"
            aria-hidden="true"
          />
        </div>
      )}
    </div>
  );
}

// =========================================================
// SPONSOR CARD
// =========================================================

function SponsorCard({
  contestSlug,
  contestSponsor,
}: SponsorCardProps) {
  const t = useTranslations("Contests");

  const {sponsor} = contestSponsor;

  const websiteUrl = getSafeWebsiteUrl(
    sponsor.website,
  );

  const gymHref = sponsor.gym_slug
    ? `/gyms/${encodeURIComponent(sponsor.gym_slug)}`
    : null;

  const coachHref = sponsor.coach_id !== null
    ? `/coaches/${sponsor.coach_id}`
    : null;

  const hasLinks = Boolean(
    websiteUrl || gymHref || coachHref,
  );

  // =======================================================
  // MARKETING TRACKING
  // =======================================================

  function trackSponsorClick() {
    void eventService.trackSponsorClick(
      contestSlug,
      sponsor.id,
      {
        // Allow the request to continue independently
        // of the component lifecycle.
      },
    );
  }

  const actionClassName = [
    "flex w-full items-center gap-2",
    "rounded-xl border",
    "border-[#007D36]/15",
    "bg-white px-4 py-3",
    "text-sm font-semibold",
    "text-[#007D36]",
    "transition-colors",
    "hover:border-[#007D36]/30",
    "hover:bg-[#F3FAF6]",
    "focus-visible:outline-2",
    "focus-visible:outline-offset-2",
    "focus-visible:outline-[#007D36]",
  ].join(" ");

  // =======================================================
  // RENDER
  // =======================================================

  return (
    <article
      className={[
        "flex h-full min-w-0 flex-col",
        "rounded-2xl border",
        "border-[#007D36]/10",
        "bg-white p-5 shadow-sm",
        "transition-shadow duration-300",
        "hover:shadow-lg",
      ].join(" ")}
    >

      {/* =================================================
          SPONSOR LOGO
      ================================================= */}

      <SponsorLogo
        key={`${sponsor.id}:${sponsor.logo}`}
        sponsor={sponsor}
      />

      {/* =================================================
          SPONSOR NAME
      ================================================= */}

      <h3
        className={[
          "mt-5 break-words",
          "text-xl font-extrabold",
          "leading-snug text-[#003D24]",
        ].join(" ")}
      >
        {sponsor.name}
      </h3>

      {/* =================================================
          SPONSOR CITY
      ================================================= */}

      {sponsor.city.trim() && (
        <div
          className={[
            "mt-2 flex items-center gap-2",
            "text-sm text-[#52665B]",
          ].join(" ")}
        >
          <MapPin
            size={16}
            className="shrink-0 text-[#007D36]"
            aria-hidden="true"
          />

          <span className="break-words">
            {sponsor.city}
          </span>
        </div>
      )}

      {/* =================================================
          SPONSOR DESCRIPTION
      ================================================= */}

      {sponsor.description.trim() && (
        <p
          className={[
            "mt-4 whitespace-pre-wrap",
            "break-words text-sm",
            "leading-relaxed text-[#52665B]",
          ].join(" ")}
        >
          {sponsor.description}
        </p>
      )}

      {/* =================================================
          SPONSOR LINKS
      ================================================= */}

      {hasLinks && (
        <div className="mt-auto pt-6">

          <div
            className={[
              "space-y-2",
              "border-t border-[#007D36]/10",
              "pt-4",
            ].join(" ")}
          >

            {/* GYM PROFILE */}

            {gymHref && (
              <Link
                href={gymHref}
                onClick={trackSponsorClick}
                className={actionClassName}
              >
                <Dumbbell
                  size={18}
                  className="shrink-0"
                  aria-hidden="true"
                />

                <span className="min-w-0 flex-1">
                  {t("sponsors.viewGym")}
                </span>

                <ArrowUpRight
                  size={16}
                  className="shrink-0"
                  aria-hidden="true"
                />
              </Link>
            )}

            {/* COACH PROFILE */}

            {coachHref && (
              <Link
                href={coachHref}
                onClick={trackSponsorClick}
                className={actionClassName}
              >
                <UserRound
                  size={18}
                  className="shrink-0"
                  aria-hidden="true"
                />

                <span className="min-w-0 flex-1">
                  {t("sponsors.viewCoach")}
                </span>

                <ArrowUpRight
                  size={16}
                  className="shrink-0"
                  aria-hidden="true"
                />
              </Link>
            )}

            {/* EXTERNAL WEBSITE */}

            {websiteUrl && (
              <a
                href={websiteUrl}
                target="_blank"
                rel="noopener noreferrer"
                onClick={trackSponsorClick}
                className={actionClassName}
              >
                <Globe
                  size={18}
                  className="shrink-0"
                  aria-hidden="true"
                />

                <span className="min-w-0 flex-1">
                  {t("sponsors.visitWebsite")}
                </span>

                <ArrowUpRight
                  size={16}
                  className="shrink-0"
                  aria-hidden="true"
                />
              </a>
            )}

          </div>

        </div>
      )}

    </article>
  );
}

// =========================================================
// CONTEST SPONSORS
// =========================================================

export default function ContestSponsors({
  contestSlug,
  sponsors,
}: ContestSponsorsProps) {
  const t = useTranslations("Contests");

  // Sort without mutating the original API response.

  const orderedSponsors = [...sponsors].sort(
    (first, second) =>
      first.display_order - second.display_order ||
      first.id - second.id,
  );

  return (
    <section
      id="contest-sponsors"
      aria-labelledby="contest-sponsors-title"
      className={[
        "min-w-0 scroll-mt-28",
        "rounded-2xl border",
        "border-[#007D36]/10",
        "bg-white p-5 shadow-sm",
        "sm:p-7",
      ].join(" ")}
    >

      {/* =================================================
          SECTION HEADER
      ================================================= */}

      <div className="flex items-start gap-4">

        <div
          className={[
            "flex h-12 w-12 shrink-0",
            "items-center justify-center",
            "rounded-xl bg-[#00CFFF]/10",
            "text-[#007E9B]",
          ].join(" ")}
        >
          <Handshake
            size={26}
            strokeWidth={1.8}
            aria-hidden="true"
          />
        </div>

        <div className="min-w-0">

          <h2
            id="contest-sponsors-title"
            className={[
              "text-xl font-extrabold",
              "tracking-tight text-[#003D24]",
              "sm:text-2xl",
            ].join(" ")}
          >
            {t("sponsors.title")}
          </h2>

          <p
            className={[
              "mt-1 text-sm",
              "leading-relaxed text-[#52665B]",
            ].join(" ")}
          >
            {t("sponsors.description")}
          </p>

        </div>

      </div>

      <div
        aria-hidden="true"
        className={[
          "mt-4 h-1 w-14",
          "rounded-full bg-[#00CFFF]",
        ].join(" ")}
      />

      {/* =================================================
          SPONSORS GRID
      ================================================= */}

      {orderedSponsors.length > 0 ? (
        <div
          className={[
            "mt-6 grid min-w-0 gap-5",
            "grid-cols-1",
            "sm:grid-cols-2",
            "xl:grid-cols-3",
          ].join(" ")}
        >
          {orderedSponsors.map((contestSponsor) => (
            <SponsorCard
              key={contestSponsor.id}
              contestSlug={contestSlug}
              contestSponsor={contestSponsor}
            />
          ))}
        </div>
      ) : (

        /* ===============================================
            EMPTY STATE
        =============================================== */

        <div
          className={[
            "mt-6 flex flex-col",
            "items-center justify-center",
            "rounded-xl border border-dashed",
            "border-[#007D36]/20",
            "bg-[#F3FAF6] px-5 py-10",
            "text-center",
          ].join(" ")}
        >
          <Handshake
            size={42}
            strokeWidth={1.5}
            className="text-[#007D36]"
            aria-hidden="true"
          />

          <p className="mt-4 text-sm text-[#52665B]">
            {t("sponsors.empty")}
          </p>
        </div>
      )}

    </section>
  );
}