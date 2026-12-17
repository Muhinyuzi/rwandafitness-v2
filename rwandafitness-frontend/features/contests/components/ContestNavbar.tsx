// features/contests/components/ContestNavbar.tsx

"use client";

import {
  Trophy,
  LayoutGrid,
  ClipboardList,
  Medal,
  CircleHelp,
} from "lucide-react";

import {useTranslations} from "next-intl";

import {
  Link,
  usePathname,
} from "@/i18n/navigation";


// =========================================================
// COMPONENT
// =========================================================

export default function ContestNavbar() {

  const t = useTranslations("Contests");

  const pathname = usePathname();


  // =======================================================
  // NAVIGATION ITEMS
  // =======================================================

  const navigation = [
    {
      href: "/contests",
      label: t("list.title"),
      icon: LayoutGrid,
      active: pathname === "/contests",
      available: true,
    },
    {
      href: "/my-participations",
      label: t("actions.myParticipations"),
      icon: ClipboardList,
      active:
        pathname === "/my-participations" ||
        pathname.startsWith("/my-participations/"),
      available: true,
    },
    {
      href: "/contests/winners",
      label: t("officialWinners.title"),
      icon: Medal,
      active:
        pathname === "/contests/winners" ||
        pathname.startsWith("/contests/winners/"),
      available: true,
    },
    {
      href: "/contests/how-it-works",
      label: t("detail.howItWorks"),
      icon: CircleHelp,
      active:
        pathname === "/contests/how-it-works" ||
        pathname.startsWith("/contests/how-it-works/"),
      available: true,
    },
  ];


  // =======================================================
  // RENDER
  // =======================================================

  return (

    // =====================================================
    // OUTER CONTAINER — SAME ALIGNMENT AS HERO
    // =====================================================

    <div
      className={[
        "mx-auto w-full max-w-7xl",
        "px-4 sm:px-6 lg:px-8",
      ].join(" ")}
    >

      {/* =================================================
          NAVIGATION SURFACE
      ================================================= */}

      <div
        className={[
          "w-full overflow-hidden",
          "rounded-2xl border",
          "border-[#007D36]/10",
          "bg-white",
          "shadow-sm",
        ].join(" ")}
      >

        <div
          className={[
            "flex min-w-0 flex-col",
            "gap-1",
            "px-4 sm:px-5",
            "xl:flex-row xl:items-center",
            "xl:justify-between xl:gap-4",
          ].join(" ")}
        >

          {/* ===============================================
              BRAND
          =============================================== */}

          <Link
            href="/contests"
            className={[
              "flex shrink-0 items-center gap-3",
              "py-2.5",
              "rounded-lg",
              "focus-visible:outline-2",
              "focus-visible:outline-[#007D36]",
            ].join(" ")}
          >
            <div
              className={[
                "flex h-9 w-9 shrink-0",
                "items-center justify-center",
                "rounded-xl",
                "bg-[#FFD21A]/15",
                "text-[#B58B00]",
              ].join(" ")}
            >
              <Trophy
                size={21}
                strokeWidth={2}
                aria-hidden="true"
              />
            </div>

            <span
              className={[
                "text-base font-extrabold",
                "tracking-tight",
                "text-[#003D24]",
              ].join(" ")}
            >
              {t("header.badge")}
            </span>
          </Link>


          {/* ===============================================
              NAVIGATION
          =============================================== */}

          <nav
            aria-label={t("header.badge")}
            className={[
              "flex min-w-0 items-stretch",
              "gap-1 overflow-x-auto",
              "overscroll-x-contain",
              "xl:gap-2",
            ].join(" ")}
          >

            {navigation.map((item) => {

              const Icon = item.icon;

              const className = [
                "relative inline-flex shrink-0",
                "items-center justify-center",
                "gap-2 whitespace-nowrap",
                "border-b-[3px]",
                "px-3 py-3.5",
                "text-sm font-semibold",
                "transition-colors duration-200",
                "focus-visible:outline-2",
                "focus-visible:outline-offset-[-3px]",
                "focus-visible:outline-[#007D36]",

                item.active
                  ? "border-[#007D36] text-[#007D36]"
                  : "border-transparent text-[#52665B]",

                item.available
                  ? "hover:bg-[#F3FAF6] hover:text-[#007D36]"
                  : "cursor-not-allowed opacity-50",
              ].join(" ");


              // ===========================================
              // UNAVAILABLE NAVIGATION ITEM
              // ===========================================

              if (!item.available) {
                return (
                  <span
                    key={item.href}
                    aria-disabled="true"
                    className={className}
                  >
                    <Icon
                      size={17}
                      className="shrink-0"
                      aria-hidden="true"
                    />

                    {item.label}
                  </span>
                );
              }


              // ===========================================
              // AVAILABLE NAVIGATION LINK
              // ===========================================

              return (
                <Link
                  key={item.href}
                  href={item.href}
                  aria-current={
                    item.active ? "page" : undefined
                  }
                  className={className}
                >
                  <Icon
                    size={17}
                    className="shrink-0"
                    aria-hidden="true"
                  />

                  {item.label}
                </Link>
              );
            })}

          </nav>

        </div>
      </div>
    </div>
  );
}