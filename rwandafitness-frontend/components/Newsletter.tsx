
"use client";

import {useState} from "react";
import type {FormEvent} from "react";
import {useLocale, useTranslations} from "next-intl";

import {API_URL} from "@/lib/api";


type SubmissionStatus =
  | "idle"
  | "loading"
  | "success"
  | "error";


export default function Newsletter() {
  const t = useTranslations("Newsletter");
  const locale = useLocale();

  const [email, setEmail] = useState("");
  const [status, setStatus] =
    useState<SubmissionStatus>("idle");

  const [message, setMessage] = useState("");

  const isLoading = status === "loading";


  // =====================================================
  // SUBSCRIBE
  // =====================================================

  async function handleSubscribe(
    event: FormEvent<HTMLFormElement>
  ) {
    event.preventDefault();

    if (isLoading) {
      return;
    }

    const normalizedEmail = email.trim().toLowerCase();

    if (!normalizedEmail) {
      setStatus("error");
      setMessage(t("errors.emailRequired"));
      return;
    }

    setStatus("loading");
    setMessage("");

    try {
      const response = await fetch(
        `${API_URL}/api/newsletter/subscribe/`,
        {
          method: "POST",

          headers: {
            "Content-Type": "application/json",
            Accept: "application/json",
          },

          body: JSON.stringify({
            email: normalizedEmail,
            language: locale === "rw" ? "rw" : "en",
          }),

          cache: "no-store",
        }
      );

      if (response.status === 429) {
        setStatus("error");
        setMessage(t("errors.tooManyRequests"));
        return;
      }

      if (response.status === 400) {
        setStatus("error");
        setMessage(t("errors.invalidEmail"));
        return;
      }

      if (response.status === 503) {
        setStatus("error");
        setMessage(t("errors.serviceUnavailable"));
        return;
      }

      if (!response.ok) {
        throw new Error("Newsletter subscription failed");
      }

      const data = await response.json();

      if (data.success !== true) {
        throw new Error("Newsletter subscription failed");
      }

      setStatus("success");
      setMessage(t("success"));
      setEmail("");

    } catch {
      setStatus("error");
      setMessage(t("errors.generic"));
    }
  }


  // =====================================================
  // RENDER
  // =====================================================

  return (
    <section
      aria-labelledby="newsletter-heading"
      className="relative overflow-hidden bg-[#078DB2]"
    >
      {/* Decorative background */}

      <div
        aria-hidden="true"
        className="
          pointer-events-none
          absolute -right-32 -top-32
          h-80 w-80 rounded-full
          bg-white/5
        "
      />

      <div
        aria-hidden="true"
        className="
          pointer-events-none
          absolute -bottom-40 -left-32
          h-96 w-96 rounded-full
          bg-[#003D24]/10
        "
      />

      <div
        className="
          relative mx-auto max-w-7xl
          px-5 py-12
          sm:px-6 sm:py-16
          lg:px-8 lg:py-20
        "
      >
        <div className="mx-auto max-w-3xl text-center">

          {/* Newsletter icon */}

          <div
            className="
              mx-auto mb-5 flex h-14 w-14
              items-center justify-center
              rounded-2xl
              border border-white/30
              bg-white/10
              text-white
            "
          >
            <svg
              xmlns="http://www.w3.org/2000/svg"
              width="28"
              height="28"
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              strokeWidth="1.8"
              strokeLinecap="round"
              strokeLinejoin="round"
              aria-hidden="true"
            >
              <rect
                x="2"
                y="4"
                width="20"
                height="16"
                rx="2"
              />

              <path d="m22 7-8.97 5.7a1.94 1.94 0 0 1-2.06 0L2 7" />
            </svg>
          </div>


          {/* Section label */}

          <p
            className="
              mb-3 text-xs font-bold
              uppercase tracking-[0.25em]
              text-[#FFD21A]
              sm:text-sm
            "
          >
            {t("label")}
          </p>


          {/* Title */}

          <h2
            id="newsletter-heading"
            className="
              text-3xl font-black
              leading-tight tracking-tight
              text-white
              sm:text-4xl
              lg:text-5xl
            "
          >
            {t("title")}
          </h2>


          {/* Description */}

          <p
            className="
              mx-auto mt-4 max-w-xl
              text-base leading-relaxed
              text-white
              sm:text-lg
            "
          >
            {t("description")}
          </p>


          {/* Subscription form */}

          <form
            onSubmit={handleSubscribe}
            aria-busy={isLoading}
            className="
              mx-auto mt-8 max-w-xl
            "
          >
            <div
              className="
                flex flex-col gap-3
                sm:flex-row sm:gap-2
              "
            >
              <label
                htmlFor="newsletter-email"
                className="sr-only"
              >
                {t("emailLabel")}
              </label>

              <input
                id="newsletter-email"
                name="email"
                type="email"
                autoComplete="email"
                inputMode="email"
                maxLength={254}
                required
                disabled={isLoading}
                value={email}
                onChange={(event) => {
                  setEmail(event.target.value);

                  if (status !== "idle") {
                    setStatus("idle");
                    setMessage("");
                  }
                }}
                placeholder={t("placeholder")}
                className="
                  min-w-0 flex-1
                  rounded-xl
                  border border-white
                  bg-white
                  px-5 py-4
                  text-base
                  text-[#003D24]
                  placeholder:text-slate-500
                  outline-none
                  transition
                  focus:ring-4
                  focus:ring-[#FFD21A]/50
                  disabled:opacity-70
                "
              />

              <button
                type="submit"
                disabled={isLoading}
                className="
                  inline-flex min-h-[56px]
                  items-center justify-center gap-2
                  rounded-xl
                  bg-[#FFD21A]
                  px-7 py-4
                  text-base font-bold
                  text-[#003D24]
                  transition-colors
                  hover:bg-[#FFE05A]
                  focus-visible:outline
                  focus-visible:outline-2
                  focus-visible:outline-offset-4
                  focus-visible:outline-white
                  disabled:cursor-not-allowed
                  disabled:opacity-70
                "
              >
                {isLoading && (
                  <span
                    aria-hidden="true"
                    className="
                      h-5 w-5 animate-spin
                      rounded-full
                      border-2
                      border-[#003D24]/30
                      border-t-[#003D24]
                    "
                  />
                )}

                {isLoading
                  ? t("subscribing")
                  : t("subscribe")}
              </button>
            </div>


            {/* Response message */}

            <div aria-live="polite" aria-atomic="true">
              {message && (
                <div
                  className={`
                    mt-4 rounded-xl
                    border px-4 py-3
                    text-sm font-medium
                    ${
                      status === "success"
                        ? "border-green-200 bg-green-50 text-green-800"
                        : "border-red-200 bg-red-50 text-red-800"
                    }
                  `}
                >
                  {message}
                </div>
              )}
            </div>
          </form>


          {/* Subscription information */}

          <p
            className="
              mt-5 text-xs leading-relaxed
              text-white
              sm:text-sm
            "
          >
            {t("privacy")}
          </p>

        </div>
      </div>
    </section>
  );
}
