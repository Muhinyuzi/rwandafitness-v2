// features/contests/components/ContestHero.tsx

import Image from "next/image";

import {
  ArrowDown,
  ClipboardList,
  Sparkles,
} from "lucide-react";

import {getTranslations} from "next-intl/server";

import {Link} from "@/i18n/navigation";

import styles from "./ContestHero.module.css";

// =========================================================
// TYPES
// =========================================================

interface ContestHeroProps {
  locale: string;
}

// =========================================================
// COMPONENT
// =========================================================

export default async function ContestHero({
  locale,
}: ContestHeroProps) {
  const t = await getTranslations({
    locale,
    namespace: "Contests",
  });

  return (
    <section
      className={styles.hero}
      aria-labelledby="contest-hero-title"
    >

      {/* =================================================
          DECORATIVE BACKGROUND
      ================================================= */}

      <div
        className={styles.background}
        aria-hidden="true"
      >
        <div className={styles.glowOne} />
        <div className={styles.glowTwo} />
        <div className={styles.glowThree} />
        <div className={styles.backgroundGrid} />
      </div>

      {/* =================================================
          HERO CONTAINER
      ================================================= */}

      <div className={styles.container}>

        {/* =================================================
            TEXT CONTENT
        ================================================= */}

        <div className={styles.content}>

          {/* BADGE */}

          <div className={styles.badge}>
            <Sparkles
              size={17}
              aria-hidden="true"
            />

            <span>{t("header.slogan")}</span>
          </div>

          {/* TITLE */}

          <h1
            id="contest-hero-title"
            className={styles.title}
          >
            {t("header.title")}
          </h1>

          {/* ACCENT LINE */}

          <div
            className={styles.accentLine}
            aria-hidden="true"
          />

          {/* DESCRIPTION */}

          <p className={styles.description}>
            {t("header.description")}
          </p>

          {/* =================================================
              ACTIONS
          ================================================= */}

          <div className={styles.actions}>

            <a
              href="#explore-contests"
              className={styles.primaryButton}
            >
              <span>{t("list.title")}</span>

              <ArrowDown
                size={19}
                aria-hidden="true"
                className={styles.arrowIcon}
              />
            </a>

            <Link
              href="/my-participations"
              className={styles.secondaryButton}
            >
              <ClipboardList
                size={19}
                aria-hidden="true"
              />

              <span>
                {t("actions.myParticipations")}
              </span>
            </Link>

          </div>

        </div>

        {/* =================================================
            ANIMATED ILLUSTRATION
        ================================================= */}

        <div
          className={styles.visual}
          aria-hidden="true"
        >

          {/* BACKGROUND CIRCLE */}

          <div className={styles.visualHalo} />

          {/* DECORATIVE RINGS */}

          <div className={styles.ringOne} />
          <div className={styles.ringTwo} />

          {/* MAIN ILLUSTRATION */}

          <div className={styles.imageWrapper}>
            <Image
            src="/images/contests/contest-hero.png"
            alt=""
            fill
            loading="eager"
            fetchPriority="high"
            sizes="(max-width: 640px) 90vw, (max-width: 1024px) 70vw, 550px"
            className={styles.illustration}
            />
          </div>

          {/* =================================================
              ANIMATED SPARKLES
          ================================================= */}

          <Sparkles
            size={28}
            className={[
              styles.sparkle,
              styles.sparkleOne,
            ].join(" ")}
          />

          <Sparkles
            size={20}
            className={[
              styles.sparkle,
              styles.sparkleTwo,
            ].join(" ")}
          />

          <Sparkles
            size={24}
            className={[
              styles.sparkle,
              styles.sparkleThree,
            ].join(" ")}
          />

          {/* =================================================
              ANIMATED CONFETTI
          ================================================= */}

          <div className={styles.confettiLayer}>

            {Array.from(
              {length: 8},
              (_, index) => (
                <span
                  key={index}
                  className={styles.confetti}
                />
              ),
            )}

          </div>

        </div>

      </div>

      {/* =================================================
          RWANDAFITNESS BRAND STRIPE
      ================================================= */}

      <div
        className={styles.brandStripe}
        aria-hidden="true"
      >
        <span />
        <span />
        <span />
      </div>

    </section>
  );
}