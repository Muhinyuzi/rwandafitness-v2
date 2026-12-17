import type {ReactNode} from "react";

import {Link} from "@/i18n/navigation";


// =========================================================
// PROPS
// =========================================================

interface FitnessToolLayoutProps {
  title: string;
  description: string;
  backLabel: string;

  eyebrow?: string;
  icon?: ReactNode;

  calculatorTitle: string;
  calculatorDescription?: string;

  children: ReactNode;

  results?: ReactNode;
  resultTitle?: string;

  additionalContent?: ReactNode;
  disclaimer?: ReactNode;
}


// =========================================================
// COMPONENT
// =========================================================

export default function FitnessToolLayout({
  title,
  description,
  backLabel,

  eyebrow,
  icon,

  calculatorTitle,
  calculatorDescription,

  children,

  results,
  resultTitle,

  additionalContent,
  disclaimer,
}: FitnessToolLayoutProps) {

  return (
    <main className="flex-1 bg-slate-50">

      {/* =================================================
          HERO
      ================================================= */}

      <section
        className="
          relative
          overflow-hidden
          border-b
          border-green-100
          bg-gradient-to-br
          from-white
          via-[#FFFDF4]
          to-[#E8F8EF]
        "
      >

        {/* DECORATIVE ELEMENTS */}

        <div
          aria-hidden="true"
          className="
            pointer-events-none
            absolute
            -right-24
            -top-24
            h-80
            w-80
            rounded-full
            bg-green-100/50
            blur-3xl
          "
        />

        <div
          aria-hidden="true"
          className="
            pointer-events-none
            absolute
            -bottom-20
            left-1/3
            h-48
            w-48
            rounded-full
            bg-yellow-100/40
            blur-3xl
          "
        />


        {/* HERO CONTENT */}

        <div
          className="
            relative
            mx-auto
            max-w-7xl
            px-4
            py-10
            sm:px-6
            sm:py-14
            lg:px-8
            lg:py-16
          "
        >

          {/* BACK LINK */}

          <Link
            href="/fitness-tools"
            className="
              mb-8
              inline-flex
              items-center
              gap-2
              text-sm
              font-semibold
              text-green-700
              transition-colors
              hover:text-green-900
              focus-visible:outline-none
              focus-visible:ring-2
              focus-visible:ring-green-600
              focus-visible:ring-offset-2
            "
          >

            <svg
              aria-hidden="true"
              xmlns="http://www.w3.org/2000/svg"
              width="18"
              height="18"
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              strokeWidth="2"
              strokeLinecap="round"
              strokeLinejoin="round"
            >
              <path d="m12 19-7-7 7-7"/>
              <path d="M19 12H5"/>
            </svg>

            {backLabel}

          </Link>


          {/* TITLE AREA */}

          <div className="max-w-3xl">

            {icon && (
              <div
                aria-hidden="true"
                className="
                  mb-5
                  flex
                  h-14
                  w-14
                  items-center
                  justify-center
                  rounded-2xl
                  border
                  border-green-200
                  bg-white
                  text-green-700
                  shadow-sm
                  sm:h-16
                  sm:w-16
                "
              >
                {icon}
              </div>
            )}


            {eyebrow && (
              <p
                className="
                  mb-3
                  text-xs
                  font-bold
                  uppercase
                  tracking-widest
                  text-green-700
                "
              >
                {eyebrow}
              </p>
            )}


            <h1
              className="
                text-3xl
                font-extrabold
                tracking-tight
                text-[#064E3B]
                sm:text-4xl
                lg:text-5xl
              "
            >
              {title}
            </h1>


            {/* YELLOW ACCENT */}

            <div
              aria-hidden="true"
              className="
                mt-4
                h-1.5
                w-20
                rounded-full
                bg-[#FACC15]
              "
            />


            <p
              className="
                mt-5
                max-w-2xl
                text-base
                leading-relaxed
                text-slate-600
                sm:text-lg
              "
            >
              {description}
            </p>

          </div>

        </div>


        {/* TRICOLOR ACCENT */}

        <div
          aria-hidden="true"
          className="flex h-1 w-full"
        >
          <div className="w-1/3 bg-[#007D36]"/>
          <div className="w-1/3 bg-[#FACC15]"/>
          <div className="w-1/3 bg-[#078DB2]"/>
        </div>

      </section>


      {/* =================================================
          MAIN CONTENT
      ================================================= */}

      <div
        className="
          mx-auto
          max-w-7xl
          space-y-8
          px-4
          py-8
          sm:px-6
          sm:py-12
          lg:px-8
        "
      >

        {/* =================================================
            CALCULATOR AND RESULTS
        ================================================= */}

        <div
          className="
            grid
            grid-cols-1
            items-start
            gap-6
            lg:grid-cols-2
            lg:gap-8
          "
        >

          {/* CALCULATOR CARD */}

          <section
            className="
              min-w-0
              overflow-hidden
              rounded-2xl
              border
              border-slate-200
              bg-white
              shadow-sm
            "
          >

            {/* CARD HEADER */}

            <div
              className="
                border-b
                border-slate-100
                px-5
                py-5
                sm:px-7
                sm:py-6
              "
            >

              <h2
                className="
                  text-xl
                  font-bold
                  text-slate-900
                  sm:text-2xl
                "
              >
                {calculatorTitle}
              </h2>

              {calculatorDescription && (
                <p
                  className="
                    mt-2
                    text-sm
                    leading-relaxed
                    text-slate-500
                  "
                >
                  {calculatorDescription}
                </p>
              )}

            </div>


            {/* CALCULATOR CONTENT */}

            <div className="p-5 sm:p-7">
              {children}
            </div>

          </section>


          {/* RESULTS CARD */}

          <section
            className="
              min-w-0
              overflow-hidden
              rounded-2xl
              border
              border-slate-200
              bg-white
              shadow-sm
            "
          >

            {resultTitle && (

              <div
                className="
                  border-b
                  border-slate-100
                  px-5
                  py-5
                  sm:px-7
                  sm:py-6
                "
              >

                <h2
                  className="
                    text-xl
                    font-bold
                    text-slate-900
                    sm:text-2xl
                  "
                >
                  {resultTitle}
                </h2>

              </div>

            )}


            <div className="p-5 sm:p-7">
              {results}
            </div>

          </section>

        </div>


        {/* =================================================
            DISCLAIMER
        ================================================= */}

        {disclaimer && (
          <div>
            {disclaimer}
          </div>
        )}


        {/* =================================================
            ADDITIONAL CONTENT
        ================================================= */}

        {additionalContent && (

          <div className="space-y-6">
            {additionalContent}
          </div>

        )}

      </div>

    </main>
  );
}