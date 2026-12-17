import type {ReactNode} from "react";


// =========================================================
// PROPS
// =========================================================

interface CalculatorDisclaimerProps {
  title: string;
  children: ReactNode;
  variant?: "info" | "warning";
  className?: string;
}


// =========================================================
// COMPONENT
// =========================================================

export default function CalculatorDisclaimer({
  title,
  children,
  variant = "info",
  className = "",
}: CalculatorDisclaimerProps) {

  const isWarning = variant === "warning";

  return (
    <aside
      className={`
        rounded-2xl
        border
        p-4
        sm:p-5

        ${
          isWarning
            ? "border-amber-200 bg-amber-50"
            : "border-slate-200 bg-slate-50"
        }

        ${className}
      `}
    >

      <div className="flex items-start gap-3">

        {/* =================================================
            ICON
        ================================================= */}

        <div
          aria-hidden="true"
          className={`
            flex
            h-9
            w-9
            shrink-0
            items-center
            justify-center
            rounded-xl

            ${
              isWarning
                ? "bg-amber-100 text-amber-700"
                : "bg-slate-200/70 text-slate-600"
            }
          `}
        >

          {isWarning ? (

            <svg
              xmlns="http://www.w3.org/2000/svg"
              width="20"
              height="20"
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              strokeWidth="1.8"
              strokeLinecap="round"
              strokeLinejoin="round"
            >
              <path d="m21.73 18-8-14a2 2 0 0 0-3.46 0l-8 14A2 2 0 0 0 4 21h16a2 2 0 0 0 1.73-3Z"/>
              <path d="M12 9v4"/>
              <path d="M12 17h.01"/>
            </svg>

          ) : (

            <svg
              xmlns="http://www.w3.org/2000/svg"
              width="20"
              height="20"
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              strokeWidth="1.8"
              strokeLinecap="round"
              strokeLinejoin="round"
            >
              <circle cx="12" cy="12" r="10"/>
              <path d="M12 11v5"/>
              <path d="M12 8h.01"/>
            </svg>

          )}

        </div>


        {/* =================================================
            CONTENT
        ================================================= */}

        <div className="min-w-0 flex-1 space-y-2">

          <h3
            className={`
              text-sm
              font-semibold

              ${
                isWarning
                  ? "text-amber-900"
                  : "text-slate-800"
              }
            `}
          >
            {title}
          </h3>

          <div
            className={`
              space-y-2
              text-sm
              leading-relaxed

              ${
                isWarning
                  ? "text-amber-800"
                  : "text-slate-600"
              }
            `}
          >
            {children}
          </div>

        </div>

      </div>

    </aside>
  );
}