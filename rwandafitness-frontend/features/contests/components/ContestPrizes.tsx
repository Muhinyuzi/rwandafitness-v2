// features/contests/components/ContestPrizes.tsx

"use client";

import {useState} from "react";

import {
  Gift,
  Package,
  Trophy,
} from "lucide-react";

import {
  useLocale,
  useTranslations,
} from "next-intl";

import type {
  Prize,
  ContestLanguage,
} from "../types/contest.types";

import {
  formatContestCurrency,
} from "../utils/contest.utils";

// =========================================================
// TYPES
// =========================================================

interface ContestPrizesProps {
  prizes: readonly Prize[];
}

interface PrizeCardProps {
  prize: Prize;
  language: ContestLanguage;
}

interface PrizeImageProps {
  src: string | null;
  alt: string;
  className?: string;
}

// =========================================================
// PRIZE IMAGE
// =========================================================

function PrizeImage({
  src,
  alt,
  className = "",
}: PrizeImageProps) {
  const [failed, setFailed] = useState(false);

  if (!src || failed) {
    return (
      <div
        className={[
          "flex h-full w-full",
          "items-center justify-center",
          "bg-gradient-to-br",
          "from-[#F3FAF6] to-[#C8EFDA]",
          className,
        ].join(" ")}
      >
        <div
          className={[
            "flex h-24 w-24",
            "items-center justify-center",
            "rounded-full bg-white/80",
            "shadow-sm",
          ].join(" ")}
        >
          <Gift
            size={48}
            strokeWidth={1.5}
            className="text-[#007D36]"
            aria-hidden="true"
          />
        </div>
      </div>
    );
  }

  return (
    // eslint-disable-next-line @next/next/no-img-element
    <img
      src={src}
      alt={alt}
      loading="lazy"
      decoding="async"
      onError={() => setFailed(true)}
      className={[
        "h-full w-full object-cover",
        className,
      ].join(" ")}
    />
  );
}

// =========================================================
// SPONSOR LOGO
// =========================================================

function SponsorLogo({
  logo,
  name,
}: {
  logo: string | null;
  name: string;
}) {
  const [failed, setFailed] = useState(false);

  return (
    <div
      className={[
        "flex h-10 w-10 shrink-0",
        "items-center justify-center",
        "overflow-hidden rounded-lg",
        "border border-[#007D36]/10",
        "bg-white p-1",
      ].join(" ")}
    >
      {logo && !failed ? (
        // eslint-disable-next-line @next/next/no-img-element
        <img
          src={logo}
          alt={name}
          loading="lazy"
          decoding="async"
          onError={() => setFailed(true)}
          className="h-full w-full object-contain"
        />
      ) : (
        <span
          aria-hidden="true"
          className="text-sm font-extrabold text-[#007D36]"
        >
          {name.trim().charAt(0).toUpperCase()}
        </span>
      )}
    </div>
  );
}

// =========================================================
// PRIZE CARD
// =========================================================

function PrizeCard({
  prize,
  language,
}: PrizeCardProps) {
  const t = useTranslations("Contests");

  const estimatedValue = formatContestCurrency(
    prize.estimated_value,
    language,
  );

  return (
    <article
      className={[
        "group flex h-full min-w-0 flex-col",
        "overflow-hidden rounded-2xl",
        "border border-[#007D36]/10",
        "bg-white shadow-sm",
        "transition-shadow duration-300",
        "hover:shadow-lg",
      ].join(" ")}
    >

      {/* =================================================
          PRIZE IMAGE
      ================================================= */}

      <div
        className={[
          "relative aspect-[16/10]",
          "overflow-hidden bg-[#F3FAF6]",
        ].join(" ")}
      >
        <PrizeImage
          key={prize.image ?? "no-image"}
          src={prize.image}
          alt={prize.name}
          className={[
            "transition-transform duration-500",
            "motion-safe:group-hover:scale-105",
          ].join(" ")}
        />

        <div
          className={[
            "absolute right-3 top-3",
            "flex items-center gap-1.5",
            "rounded-full bg-[#FFD21A]",
            "px-3 py-1.5 shadow-sm",
            "text-xs font-extrabold",
            "text-[#003D24]",
          ].join(" ")}
        >
          <Gift
            size={15}
            aria-hidden="true"
          />

          ×{new Intl.NumberFormat(language).format(
            prize.quantity,
          )}
        </div>
      </div>

      {/* =================================================
          PRIZE CONTENT
      ================================================= */}

      <div className="flex flex-1 flex-col p-5">

        {/* PRIZE NAME */}

        <h3
          className={[
            "break-words text-xl",
            "font-extrabold leading-snug",
            "text-[#003D24]",
          ].join(" ")}
        >
          {prize.name}
        </h3>

        {/* DESCRIPTION */}

        {prize.description.trim() && (
          <p
            className={[
              "mt-3 whitespace-pre-wrap",
              "break-words text-sm",
              "leading-relaxed text-[#52665B]",
            ].join(" ")}
          >
            {prize.description}
          </p>
        )}

        {/* ===============================================
            ESTIMATED VALUE
        =============================================== */}

        {estimatedValue !== null && (
          <div
            className={[
              "mt-5 rounded-xl border",
              "border-[#007D36]/10",
              "bg-gradient-to-br",
              "from-[#F3FAF6] to-[#E1F5E8]",
              "p-4",
            ].join(" ")}
          >
            <p className="text-xs font-medium text-[#52665B]">
              {t("prizes.estimatedValue")}
            </p>

            <p
              className={[
                "mt-1 break-words",
                "text-2xl font-extrabold",
                "tracking-tight tabular-nums",
                "text-[#007D36]",
              ].join(" ")}
            >
              {estimatedValue}
            </p>
          </div>
        )}

        {/* ===============================================
            QUANTITY
        =============================================== */}

        <div
          className={[
            "mt-4 flex items-center gap-2",
            "text-sm font-medium",
            "text-[#52665B]",
          ].join(" ")}
        >
          <Package
            size={18}
            className="shrink-0 text-[#007D36]"
            aria-hidden="true"
          />

          {t("prizes.quantity", {
            count: prize.quantity,
          })}
        </div>

        {/* ===============================================
            SPONSOR
        =============================================== */}

        {prize.sponsor && (
          <div className="mt-auto pt-5">

            <div
              className={[
                "flex items-center gap-3",
                "border-t border-[#007D36]/10",
                "pt-4",
              ].join(" ")}
            >
              <SponsorLogo
                key={`${prize.sponsor.id}:${prize.sponsor.logo}`}
                logo={prize.sponsor.logo}
                name={prize.sponsor.name}
              />

              <p
                className={[
                  "min-w-0 break-words",
                  "text-xs font-semibold",
                  "leading-relaxed text-[#52665B]",
                ].join(" ")}
              >
                {t("prizes.providedBy", {
                  name: prize.sponsor.name,
                })}
              </p>
            </div>

          </div>
        )}

      </div>

    </article>
  );
}

// =========================================================
// CONTEST PRIZES
// =========================================================

export default function ContestPrizes({
  prizes,
}: ContestPrizesProps) {
  const t = useTranslations("Contests");

  const locale = useLocale();

  const language: ContestLanguage =
    locale === "rw" ? "rw" : "en";

  // Sort without modifying the original API response.

  const orderedPrizes = [...prizes].sort(
    (first, second) =>
      first.display_order - second.display_order ||
      first.id - second.id,
  );

  return (
    <section
      id="contest-prizes"
      aria-labelledby="contest-prizes-title"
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
            "rounded-xl bg-[#FFD21A]/20",
            "text-[#947000]",
          ].join(" ")}
        >
          <Gift
            size={26}
            strokeWidth={1.8}
            aria-hidden="true"
          />
        </div>

        <div className="min-w-0">

          <h2
            id="contest-prizes-title"
            className={[
              "text-xl font-extrabold",
              "tracking-tight text-[#003D24]",
              "sm:text-2xl",
            ].join(" ")}
          >
            {t("prizes.title")}
          </h2>

          <p
            className={[
              "mt-1 text-sm",
              "leading-relaxed text-[#52665B]",
            ].join(" ")}
          >
            {t("prizes.description")}
          </p>

        </div>

      </div>

      <div
        aria-hidden="true"
        className={[
          "mt-4 h-1 w-14",
          "rounded-full bg-[#FFD21A]",
        ].join(" ")}
      />

      {/* =================================================
          PRIZES GRID
      ================================================= */}

      {orderedPrizes.length > 0 ? (
        <div
          className={[
            "mt-6 grid min-w-0 gap-5",
            "grid-cols-1",
            "sm:grid-cols-2",
            "xl:grid-cols-3",
          ].join(" ")}
        >
          {orderedPrizes.map((prize) => (
            <PrizeCard
              key={prize.id}
              prize={prize}
              language={language}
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
          <Trophy
            size={40}
            strokeWidth={1.5}
            className="text-[#007D36]"
            aria-hidden="true"
          />

          <p className="mt-4 text-sm text-[#52665B]">
            {t("prizes.empty")}
          </p>
        </div>
      )}

    </section>
  );
}