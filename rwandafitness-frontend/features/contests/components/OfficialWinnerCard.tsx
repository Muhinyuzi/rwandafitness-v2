// features/contests/components/OfficialWinnerCard.tsx

"use client";

import {useState} from "react";

import {
  CalendarDays,
  CheckCircle2,
  Clock3,
  Gift,
  Handshake,
  Trophy,
} from "lucide-react";

import {
  useLocale,
  useTranslations,
} from "next-intl";

import type {
  PublicWinner,
} from "../types/winner.types";

// =========================================================
// TYPES
// =========================================================

interface OfficialWinnerCardProps {
  winner: PublicWinner;
}

interface WinnerPrizeImageProps {
  src: string | null;
  alt: string;
}

// =========================================================
// PRIZE IMAGE
// =========================================================

function WinnerPrizeImage({
  src,
  alt,
}: WinnerPrizeImageProps) {
  const [failed, setFailed] = useState(false);

  if (!src || failed) {
    return (
      <div
        className={[
          "flex h-full w-full",
          "items-center justify-center",
          "bg-gradient-to-br",
          "from-[#F3FAF6] to-[#C8EFDA]",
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
            size={46}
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
        "transition-transform duration-500",
        "motion-safe:group-hover:scale-105",
      ].join(" ")}
    />
  );
}

// =========================================================
// DELIVERY STATUS
// =========================================================

function WinnerDeliveryStatus({
  delivered,
}: {
  delivered: boolean;
}) {
  const t = useTranslations("Contests.officialWinners");

  if (delivered) {
    return (
      <span
        className={[
          "inline-flex max-w-full",
          "items-center gap-1.5",
          "rounded-full",
          "border border-[#007D36]/15",
          "bg-[#E1F5E8]",
          "px-3 py-1.5",
          "text-xs font-bold",
          "text-[#007D36]",
        ].join(" ")}
      >
        <CheckCircle2
          size={15}
          className="shrink-0"
          aria-hidden="true"
        />

        {t("delivered")}
      </span>
    );
  }

  return (
    <span
      className={[
        "inline-flex max-w-full",
        "items-center gap-1.5",
        "rounded-full",
        "border border-[#FFD21A]/40",
        "bg-[#FFD21A]/15",
        "px-3 py-1.5",
        "text-xs font-bold",
        "text-[#806000]",
      ].join(" ")}
    >
      <Clock3
        size={15}
        className="shrink-0"
        aria-hidden="true"
      />

      {t("pendingDelivery")}
    </span>
  );
}

// =========================================================
// OFFICIAL WINNER CARD
// =========================================================

export default function OfficialWinnerCard({
  winner,
}: OfficialWinnerCardProps) {
  const t = useTranslations("Contests.officialWinners");

  const locale = useLocale();

  const language =
    locale === "rw" ? "rw-RW" : "en-RW";

  const publishedDate = new Intl.DateTimeFormat(
    language,
    {
      year: "numeric",
      month: "long",
      day: "numeric",
      timeZone: "Africa/Kigali",
    },
  ).format(new Date(winner.published_at));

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
        <WinnerPrizeImage
          key={winner.prize.image ?? "no-image"}
          src={winner.prize.image}
          alt={winner.prize.name}
        />

        {/* OFFICIAL WINNER BADGE */}

        <div
          className={[
            "absolute left-3 top-3",
            "inline-flex items-center gap-1.5",
            "rounded-full bg-[#FFD21A]",
            "px-3 py-1.5 shadow-sm",
            "text-xs font-extrabold",
            "text-[#003D24]",
          ].join(" ")}
        >
          <Trophy
            size={15}
            className="shrink-0"
            aria-hidden="true"
          />

          {t("winnerBadge")}
        </div>
      </div>

      {/* =================================================
          CARD CONTENT
      ================================================= */}

      <div className="flex flex-1 flex-col p-5">

        {/* ===============================================
            WINNER IDENTITY
        =============================================== */}

        <div className="flex items-center gap-3">

          <div
            className={[
              "flex h-12 w-12 shrink-0",
              "items-center justify-center",
              "rounded-full",
              "bg-[#FFD21A]/20",
              "text-[#947000]",
            ].join(" ")}
          >
            <Trophy
              size={24}
              strokeWidth={1.8}
              aria-hidden="true"
            />
          </div>

          <div className="min-w-0">

            <p
              className={[
                "text-xs font-semibold",
                "text-[#52665B]",
              ].join(" ")}
            >
              {t("winnerLabel")}
            </p>

            <h3
              className={[
                "mt-0.5 break-words",
                "text-xl font-extrabold",
                "leading-snug text-[#003D24]",
              ].join(" ")}
            >
              {winner.winner_name}
            </h3>

          </div>

        </div>

        {/* ===============================================
            PRIZE
        =============================================== */}

        <div
          className={[
            "mt-5 rounded-xl",
            "border border-[#007D36]/10",
            "bg-gradient-to-br",
            "from-[#F3FAF6] to-[#E1F5E8]",
            "p-4",
          ].join(" ")}
        >
          <div className="flex items-start gap-3">

            <Gift
              size={22}
              className={[
                "mt-0.5 shrink-0",
                "text-[#007D36]",
              ].join(" ")}
              aria-hidden="true"
            />

            <div className="min-w-0">

              <p
                className={[
                  "text-xs font-semibold",
                  "text-[#52665B]",
                ].join(" ")}
              >
                {t("prizeWon")}
              </p>

              <p
                className={[
                  "mt-1 break-words",
                  "text-base font-extrabold",
                  "leading-snug text-[#003D24]",
                ].join(" ")}
              >
                {winner.prize.name}
              </p>

            </div>

          </div>
        </div>

        {/* ===============================================
            SPONSOR
        =============================================== */}

        {winner.prize.sponsor && (
          <div
            className={[
              "mt-4 flex items-start gap-2",
              "text-sm text-[#52665B]",
            ].join(" ")}
          >
            <Handshake
              size={18}
              className={[
                "mt-0.5 shrink-0",
                "text-[#007D36]",
              ].join(" ")}
              aria-hidden="true"
            />

            <p className="min-w-0 break-words">
              {t("sponsoredBy", {
                name: winner.prize.sponsor.name,
              })}
            </p>
          </div>
        )}

        {/* ===============================================
            DELIVERY STATUS
        =============================================== */}

        <div className="mt-4">
          <WinnerDeliveryStatus
            delivered={winner.is_delivered}
          />
        </div>

        {/* ===============================================
            PUBLICATION DATE
        =============================================== */}

        <div className="mt-auto pt-5">

          <div
            className={[
              "flex items-start gap-2",
              "border-t border-[#007D36]/10",
              "pt-4 text-xs",
              "font-medium text-[#52665B]",
            ].join(" ")}
          >
            <CalendarDays
              size={16}
              className={[
                "mt-0.5 shrink-0",
                "text-[#007D36]",
              ].join(" ")}
              aria-hidden="true"
            />

            <time
              dateTime={winner.published_at}
              className="min-w-0 break-words"
            >
              {t("publishedOn", {
                date: publishedDate,
              })}
            </time>

          </div>

        </div>

      </div>

    </article>
  );
}