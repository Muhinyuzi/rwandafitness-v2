"use client";

import {useTranslations} from "next-intl";

import {
  Link,
  usePathname,
} from "@/i18n/navigation";

import type {ReactNode} from "react";


// =========================================================
// TYPES
// =========================================================

interface NavigationItem {
  id: string;
  href: string;
  icon: ReactNode;
}


// =========================================================
// ICONS
// =========================================================

function NavigationIcon({
  children,
}: {
  children: ReactNode;
}) {

  return (
    <svg
      aria-hidden="true"
      xmlns="http://www.w3.org/2000/svg"
      width="19"
      height="19"
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.8"
      strokeLinecap="round"
      strokeLinejoin="round"
      className="shrink-0"
    >
      {children}
    </svg>
  );
}


// =========================================================
// NAVIGATION ITEMS
// =========================================================

const NAVIGATION_ITEMS: readonly NavigationItem[] = [

  {
    id: "overview",
    href: "/fitness-tools",
    icon: (
      <NavigationIcon>
        <rect x="3" y="3" width="7" height="7" rx="1"/>
        <rect x="14" y="3" width="7" height="7" rx="1"/>
        <rect x="3" y="14" width="7" height="7" rx="1"/>
        <rect x="14" y="14" width="7" height="7" rx="1"/>
      </NavigationIcon>
    ),
  },

  {
    id: "bmi",
    href: "/fitness-tools/bmi",
    icon: (
      <NavigationIcon>
        <rect x="3" y="3" width="18" height="18" rx="3"/>
        <path d="M7 8a7 7 0 0 1 10 0"/>
        <path d="m12 12 3-4"/>
        <circle cx="12" cy="12" r="1"/>
      </NavigationIcon>
    ),
  },

  {
    id: "bmr",
    href: "/fitness-tools/bmr",
    icon: (
      <NavigationIcon>
        <path d="M12 22c4.4 0 7-3.1 7-7 0-3-1.5-5-4-7-.2 2-1.3 3-2 3-1-4-3-7-5-9 .5 4-1 6-3 9-1 1.5-2 3-2 5 0 3.5 3.5 6 9 6Z"/>
      </NavigationIcon>
    ),
  },

  {
    id: "tdee",
    href: "/fitness-tools/tdee",
    icon: (
      <NavigationIcon>
        <path d="M13 2 3 14h9l-1 8 10-12h-9l1-8Z"/>
      </NavigationIcon>
    ),
  },

  {
    id: "macros",
    href: "/fitness-tools/macros",
    icon: (
      <NavigationIcon>
        <path d="M21.2 15.89A10 10 0 1 1 8.11 2.8"/>
        <path d="M22 12A10 10 0 0 0 12 2v10Z"/>
      </NavigationIcon>
    ),
  },

  {
    id: "oneRepMax",
    href: "/fitness-tools/one-rep-max",
    icon: (
      <NavigationIcon>
        <path d="m6.5 6.5 11 11"/>
        <path d="m21 21-1-1"/>
        <path d="m3 3 1 1"/>
        <path d="m18 22 4-4"/>
        <path d="m2 6 4-4"/>
        <path d="m3 10 7-7"/>
        <path d="m14 21 7-7"/>
      </NavigationIcon>
    ),
  },

];


// =========================================================
// ACTIVE ROUTE
// =========================================================

function isActiveRoute(
  pathname: string,
  href: string,
): boolean {

  const normalizedPath =
    pathname.replace(/\/+$/, "") || "/";

  if (href === "/fitness-tools") {

    return normalizedPath === href;

  }

  return (
    normalizedPath === href ||
    normalizedPath.startsWith(`${href}/`)
  );
}


// =========================================================
// FITNESS TOOLS NAVBAR
// =========================================================

export default function FitnessToolsNavbar() {

  const t = useTranslations(
    "FitnessTools.navigation",
  );

  const pathname = usePathname();


  // =======================================================
  // RENDER
  // =======================================================

  return (
    <div
      className="
        border-b
        border-slate-200
        bg-white
      "
    >

      <div
        className="
          mx-auto
          max-w-7xl
          px-4
          sm:px-6
          lg:px-8
        "
      >

        <nav
          aria-label={t("ariaLabel")}
          className="
            flex
            items-center
            gap-2
            overflow-x-auto
            overscroll-x-contain
            py-3

            [scrollbar-width:none]
            [&::-webkit-scrollbar]:hidden
          "
        >

          {NAVIGATION_ITEMS.map((item) => {

            const active = isActiveRoute(
              pathname,
              item.href,
            );

            return (

              <Link
                key={item.id}
                href={item.href}

                aria-current={
                  active ? "page" : undefined
                }

                className={`
                  relative
                  inline-flex
                  min-h-11
                  shrink-0
                  items-center
                  justify-center
                  gap-2
                  whitespace-nowrap
                  rounded-xl
                  border
                  px-4
                  py-2.5
                  text-sm
                  font-semibold
                  transition-colors
                  duration-200

                  focus-visible:outline-none
                  focus-visible:ring-2
                  focus-visible:ring-inset
                  focus-visible:ring-green-600

                  ${
                    active
                      ? "border-green-200 bg-green-50 text-green-800"
                      : "border-transparent text-slate-600 hover:border-slate-200 hover:bg-slate-50 hover:text-slate-900"
                  }
                `}
              >

                {item.icon}

                <span>
                  {t(item.id)}
                </span>

                {active && (

                  <span
                    aria-hidden="true"
                    className="
                      absolute
                      bottom-0
                      left-1/2
                      h-[3px]
                      w-7
                      -translate-x-1/2
                      rounded-full
                      bg-yellow-400
                    "
                  />

                )}

              </Link>

            );

          })}

        </nav>

      </div>

    </div>
  );
}