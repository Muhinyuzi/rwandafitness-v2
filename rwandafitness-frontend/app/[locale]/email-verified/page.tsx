
"use client";

import {Suspense} from "react";
import {useSearchParams} from "next/navigation";
import {useTranslations} from "next-intl";

import {Link} from "@/i18n/navigation";

import {
  buildAuthHref,
  validateAuthContext,
} from "@/lib/auth-redirect";

// =========================================================
// EMAIL VERIFIED CONTENT
// =========================================================

function EmailVerifiedContent() {
  const t = useTranslations("EmailVerified");
  const searchParams = useSearchParams();

  // =======================================================
  // AUTH REDIRECT
  // =======================================================

  const {next, draft} = validateAuthContext(
    searchParams.get("next"),
    searchParams.get("draft"),
  );

  const loginHref = buildAuthHref(
    "/login",
    next,
    draft ? {draft} : undefined,
  );

  // =======================================================
  // RENDER
  // =======================================================

  return (
    <main className="relative isolate flex min-h-[85vh] items-center justify-center overflow-hidden bg-[#F3FAF6] px-4 py-16 sm:px-6 sm:py-24">

      {/* ===============================================
          BACKGROUND
      =============================================== */}

      <div
        aria-hidden="true"
        className="pointer-events-none absolute inset-0 overflow-hidden"
      >

        <div className="absolute -left-28 -top-36 h-96 w-96 rounded-full bg-[#00CFFF]/15 blur-3xl" />

        <div className="absolute -bottom-40 -right-24 h-[28rem] w-[28rem] rounded-full bg-[#007D36]/15 blur-3xl" />

        <div className="absolute inset-x-0 top-0 h-2 bg-gradient-to-r from-[#003D24] via-[#00CFFF] to-[#FFD21A]" />

      </div>

      {/* ===============================================
          CONFIRMATION CARD
      =============================================== */}

      <section className="relative w-full max-w-2xl overflow-hidden rounded-[2rem] border border-[#075C38]/10 bg-white shadow-[0_24px_90px_rgba(0,61,36,0.12)]">

        {/* HEADER */}

        <div className="relative overflow-hidden bg-[#003D24] px-7 pb-16 pt-12 text-center sm:px-12 sm:pt-14">

          <div
            aria-hidden="true"
            className="absolute -right-20 -top-20 h-64 w-64 rounded-full border border-white/10"
          />

          <div
            aria-hidden="true"
            className="absolute -bottom-32 -left-20 h-72 w-72 rounded-full bg-[#00CFFF]/10 blur-2xl"
          />

          <span className="relative inline-flex items-center gap-2 rounded-full border border-white/20 bg-white/10 px-4 py-2 text-xs font-extrabold uppercase tracking-[0.2em] text-white backdrop-blur">

            <span className="h-2 w-2 rounded-full bg-[#FFD21A]" />

            RwandaFitness

          </span>

          <h1 className="relative mt-7 text-3xl font-black tracking-tight text-white sm:text-5xl">
            {t("title")}
          </h1>

        </div>

        {/* ===============================================
            CONFIRMATION CONTENT
        =============================================== */}

        <div className="relative -mt-10 px-6 pb-10 text-center sm:px-12 sm:pb-12">

          {/* SUCCESS ICON */}

          <div
            className="mx-auto flex h-20 w-20 items-center justify-center rounded-[1.6rem] border-[6px] border-white bg-[#FFD21A] text-[#003D24] shadow-lg shadow-[#003D24]/10 sm:h-24 sm:w-24"
            aria-hidden="true"
          >

            <svg
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              strokeWidth="2.8"
              strokeLinecap="round"
              strokeLinejoin="round"
              className="h-10 w-10 sm:h-12 sm:w-12"
            >

              <path d="m5 12 4.5 4.5L19 7" />

            </svg>

          </div>

          {/* DESCRIPTION */}

          <p className="mx-auto mt-7 max-w-lg text-lg font-semibold leading-8 text-[#17251E] sm:text-xl">
            {t("description")}
          </p>

          <p className="mx-auto mt-3 max-w-lg text-sm leading-7 text-[#567064] sm:text-base">
            {t("details")}
          </p>

          {/* =============================================
              ACTIONS
          ============================================= */}

          <div className="mt-9 flex flex-col gap-3 sm:flex-row sm:justify-center">

            {/* LOGIN WITH SAFE AUTH CONTEXT */}

            <Link
              href={loginHref}
              className="inline-flex min-h-12 items-center justify-center gap-2 rounded-2xl bg-[#FFD21A] px-8 py-3 text-sm font-extrabold text-[#003D24] shadow-[0_6px_20px_rgba(255,210,26,0.2)] transition hover:-translate-y-0.5 hover:bg-[#ffe052] focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#075C38]"
            >

              {t("login")}

              <span aria-hidden="true">→</span>

            </Link>

            {/* HOME */}

            <Link
              href="/"
              className="inline-flex min-h-12 items-center justify-center rounded-2xl border border-[#075C38]/20 bg-white px-8 py-3 text-sm font-bold text-[#075C38] transition hover:-translate-y-0.5 hover:bg-[#F3FAF6] focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#075C38]"
            >

              {t("home")}

            </Link>

          </div>

          {/* FOOTER */}

          <div className="mt-10 border-t border-[#075C38]/10 pt-6 text-sm leading-6 text-[#668073]">
            {t("footer")}
          </div>

        </div>

      </section>

    </main>
  );
}

// =========================================================
// LOADING FALLBACK
// =========================================================

function EmailVerifiedLoading() {
  return (
    <main
      aria-busy="true"
      className="flex min-h-[85vh] flex-1 items-center justify-center bg-[#F3FAF6]"
    >

      <div
        aria-hidden="true"
        className="h-10 w-10 animate-spin rounded-full border-4 border-[#007D36]/20 border-t-[#007D36]"
      />

    </main>
  );
}

// =========================================================
// EMAIL VERIFIED PAGE
// =========================================================

export default function EmailVerifiedPage() {
  return (
    <Suspense fallback={<EmailVerifiedLoading />}>
      <EmailVerifiedContent />
    </Suspense>
  );
}
