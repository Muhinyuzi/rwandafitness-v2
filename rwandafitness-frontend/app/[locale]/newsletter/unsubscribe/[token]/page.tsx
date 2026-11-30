
"use client";

import {useState} from "react";
import {useParams} from "next/navigation";
import {useTranslations} from "next-intl";

import {Link} from "@/i18n/navigation";
import {API_URL} from "@/lib/api";


type UnsubscribeStatus =
  | "idle"
  | "loading"
  | "success"
  | "error";


export default function NewsletterUnsubscribePage() {
  const t = useTranslations("NewsletterUnsubscribe");

  const params = useParams<{token: string}>();
  const token = params.token;

  const [status, setStatus] =
    useState<UnsubscribeStatus>("idle");

  const [message, setMessage] = useState("");

  const isLoading = status === "loading";
  const isSuccess = status === "success";


  // =====================================================
  // UNSUBSCRIBE
  // =====================================================

  async function handleUnsubscribe() {
    if (isLoading || isSuccess) {
      return;
    }

    if (!token) {
      setStatus("error");
      setMessage(t("errors.invalidToken"));
      return;
    }

    setStatus("loading");
    setMessage("");

    try {
      const response = await fetch(
        `${API_URL}/api/newsletter/unsubscribe/`,
        {
          method: "POST",

          headers: {
            "Content-Type": "application/json",
            Accept: "application/json",
          },

          body: JSON.stringify({
            token,
          }),

          cache: "no-store",
        }
      );

      if (response.status === 400) {
        setStatus("error");
        setMessage(t("errors.invalidToken"));
        return;
      }

      if (response.status === 429) {
        setStatus("error");
        setMessage(t("errors.tooManyRequests"));
        return;
      }

      if (!response.ok) {
        throw new Error("Unsubscribe failed");
      }

      const data = await response.json();

      if (data.success !== true) {
        throw new Error("Unsubscribe failed");
      }

      setStatus("success");
      setMessage(t("successDescription"));

    } catch {
      setStatus("error");
      setMessage(t("errors.generic"));
    }
  }


  // =====================================================
  // RENDER
  // =====================================================

  return (
    <main
      className="
        flex min-h-[65vh]
        items-center justify-center
        bg-[#F0F8FB]
        px-4 py-12
        sm:px-6 sm:py-20
      "
    >
      <section
        aria-labelledby="unsubscribe-heading"
        className="
          w-full max-w-xl
          overflow-hidden rounded-3xl
          border border-[#DCECF2]
          bg-white
          shadow-[0_15px_50px_rgba(7,141,178,0.08)]
        "
      >
        {/* Brand accent */}

        <div className="h-2 bg-[#078DB2]" />

        <div className="p-6 text-center sm:p-10">

          {/* Status icon */}

          <div
            className={`
              mx-auto mb-6 flex h-20 w-20
              items-center justify-center
              rounded-full
              ${
                isSuccess
                  ? "bg-[#E7F5EC] text-[#007D36]"
                  : "bg-[#E5F5FA] text-[#078DB2]"
              }
            `}
          >
            <svg
              xmlns="http://www.w3.org/2000/svg"
              width="36"
              height="36"
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              strokeWidth="1.8"
              strokeLinecap="round"
              strokeLinejoin="round"
              aria-hidden="true"
            >
              {isSuccess ? (
                <path d="m5 12 4 4L19 6" />
              ) : (
                <>
                  <rect
                    x="2"
                    y="4"
                    width="20"
                    height="16"
                    rx="2"
                  />

                  <path d="m22 7-8.97 5.7a1.94 1.94 0 0 1-2.06 0L2 7" />
                </>
              )}
            </svg>
          </div>


          {/* Label */}

          <p
            className="
              mb-3 text-xs font-bold
              uppercase tracking-[0.2em]
              text-[#067795]
            "
          >
            {t("label")}
          </p>


          {/* Title */}

          <h1
            id="unsubscribe-heading"
            className="
              text-2xl font-black
              leading-tight tracking-tight
              text-[#003D24]
              sm:text-3xl
            "
          >
            {isSuccess
              ? t("successTitle")
              : t("title")}
          </h1>


          {/* Description */}

          {!isSuccess && (
            <p
              className="
                mt-4 text-base
                leading-relaxed text-slate-600
              "
            >
              {t("description")}
            </p>
          )}


          {/* Status message */}

          <div aria-live="polite" aria-atomic="true">
            {message && (
              <div
                className={`
                  mt-6 rounded-xl border
                  px-4 py-4 text-sm
                  leading-relaxed
                  ${
                    isSuccess
                      ? "border-green-200 bg-green-50 text-green-800"
                      : "border-red-200 bg-red-50 text-red-800"
                  }
                `}
              >
                {message}
              </div>
            )}
          </div>


          {/* Unsubscribe button */}

          {!isSuccess && (
            <button
              type="button"
              onClick={handleUnsubscribe}
              disabled={isLoading}
              aria-busy={isLoading}
              className="
                mt-8 inline-flex w-full
                min-h-[54px]
                items-center justify-center gap-3
                rounded-xl
                bg-[#067795]
                px-6 py-4
                font-bold text-white
                transition-colors
                hover:bg-[#055F78]
                focus-visible:outline
                focus-visible:outline-2
                focus-visible:outline-offset-4
                focus-visible:outline-[#078DB2]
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
                    border-2 border-white/30
                    border-t-white
                  "
                />
              )}

              {isLoading
                ? t("unsubscribing")
                : t("unsubscribe")}
            </button>
          )}


          {/* Resubscription information */}

          {isSuccess && (
            <p
              className="
                mt-5 text-sm
                leading-relaxed text-slate-600
              "
            >
              {t("resubscribeInfo")}
            </p>
          )}


          {/* Navigation */}

          <div className="mt-6">
            <Link
              href="/"
              className={`
                inline-flex items-center
                justify-center font-bold
                transition-colors
                ${
                  isSuccess
                    ? "w-full rounded-xl bg-[#FFD21A] px-6 py-4 text-[#003D24] hover:bg-[#FFE05A]"
                    : "text-sm text-[#067795] hover:underline"
                }
              `}
            >
              {t("backHome")}
            </Link>
          </div>

        </div>
      </section>
    </main>
  );
}
