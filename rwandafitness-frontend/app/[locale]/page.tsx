
import Image from "next/image";
import {getTranslations} from "next-intl/server";
import {ArrowRight} from "lucide-react";

import HomeEditorial from "@/components/HomeEditorial";
import FeaturedArticles from "@/components/FeaturedArticles";
import {Link} from "@/i18n/navigation";

export default async function HomePage() {
  const t = await getTranslations("HomePage");

  const discoveryItems = [
    {
      key: "coaches",
      href: "/coaches",
      image: "/home-coaches.png",
    },
    {
      key: "gyms",
      href: "/gyms",
      image: "/home-gyms.png",
    },
  ] as const;

  return (
    <div className="w-full bg-[#F3FAF6] pb-8 text-[#17251E]">

      {/* ==========================================
          EDITORIAL HOME
      ========================================== */}

      <HomeEditorial />

      {/* ==========================================
          FEATURED ARTICLES
      ========================================== */}

      <FeaturedArticles />

      {/* ==========================================
          DISCOVER RWANDAFITNESS
      ========================================== */}

      <section className="mt-12">
        <div className="mb-6">
          <span className="text-xs font-extrabold uppercase tracking-[0.18em] text-[#007D36]">
            RwandaFitness
          </span>

          <h2 className="mt-2 text-3xl font-extrabold tracking-tight text-[#003D24]">
            {t("discover.title")}
          </h2>

          <p className="mt-2 max-w-2xl text-sm leading-6 text-[#52665B]">
            {t("discover.description")}
          </p>
        </div>

        <div className="grid gap-6 md:grid-cols-2">
          {discoveryItems.map((item) => (
            <Link
              key={item.key}
              href={item.href}
              className="group relative isolate flex min-h-[280px] flex-col justify-end overflow-hidden rounded-2xl bg-[#003D24] text-white shadow-sm sm:min-h-[320px]"
            >
              <Image
                src={item.image}
                alt={t(`features.${item.key}.imageAlt`)}
                fill
                sizes="(max-width: 768px) 100vw, 50vw"
                className="-z-20 object-cover transition-transform duration-700 group-hover:scale-105"
              />

              <div className="absolute inset-0 -z-10 bg-gradient-to-t from-[#001B10] via-[#003D24]/60 to-transparent" />

              <div className="p-6 sm:p-8">
                <div className="mb-4 h-1 w-12 rounded-full bg-[#FFD21A]" />

                <h3 className="text-2xl font-extrabold tracking-tight sm:text-3xl">
                  {t(`features.${item.key}.title`)}
                </h3>

                <p className="mt-3 max-w-md text-sm leading-6 text-white/85">
                  {t(`features.${item.key}.description`)}
                </p>

                <span className="mt-5 inline-flex items-center gap-3 rounded-lg bg-[#FFD21A] px-5 py-3 text-sm font-extrabold text-[#003D24] transition-colors group-hover:bg-white">
                  {t(`features.${item.key}.action`)}
                  <ArrowRight className="h-4 w-4" />
                </span>
              </div>
            </Link>
          ))}
        </div>
      </section>

      {/* ==========================================
          COMMUNITY CTA
      ========================================== */}

      <section className="relative isolate mt-12 overflow-hidden rounded-2xl bg-gradient-to-br from-[#003D24] to-[#075C38] px-6 py-10 text-white sm:px-10 lg:px-12">
        <div
          aria-hidden="true"
          className="pointer-events-none absolute -right-24 -top-32 -z-10 h-96 w-96 rounded-full border-[60px] border-[#00CFFF]/10"
        />

        <div className="grid items-center gap-8 lg:grid-cols-[1fr_auto]">
          <div>
            <span className="text-xs font-extrabold uppercase tracking-[0.18em] text-[#FFD21A]">
              RwandaFitness
            </span>

            <h2 className="mt-3 text-3xl font-extrabold tracking-tight sm:text-4xl">
              {t("cta.title")}
            </h2>

            <p className="mt-4 max-w-2xl text-sm leading-7 text-white/85 sm:text-base">
              {t("cta.description")}
            </p>

            <div className="mt-5 flex flex-wrap gap-x-5 gap-y-3 text-sm font-semibold text-white/90">
              {(["coaches", "gyms", "content"] as const).map(
                (point) => (
                  <span key={point} className="flex items-center gap-2">
                    <span className="h-2 w-2 rounded-full bg-[#FFD21A]" />
                    {t(`cta.points.${point}`)}
                  </span>
                ),
              )}
            </div>
          </div>

          <div className="flex flex-wrap gap-3 lg:flex-col">
            <Link
              href="/register"
              className="inline-flex items-center justify-center gap-3 rounded-lg bg-[#FFD21A] px-6 py-3.5 text-sm font-extrabold text-[#003D24] transition-colors hover:bg-white"
            >
              {t("cta.createAccount")}
              <ArrowRight className="h-4 w-4" />
            </Link>

            <Link
              href="/coaches"
              className="inline-flex items-center justify-center rounded-lg border border-white/35 px-6 py-3.5 text-sm font-bold text-white transition-colors hover:bg-white/10"
            >
              {t("cta.exploreCoaches")}
            </Link>
          </div>
        </div>
      </section>
    </div>
  );
}
