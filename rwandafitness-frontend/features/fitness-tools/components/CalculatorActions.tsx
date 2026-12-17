"use client";


// =========================================================
// PROPS
// =========================================================

interface CalculatorActionsProps {
  calculateLabel: string;
  resetLabel: string;

  onReset: () => void;

  disabled?: boolean;
  resetDisabled?: boolean;

  className?: string;
}


// =========================================================
// COMPONENT
// =========================================================

export default function CalculatorActions({
  calculateLabel,
  resetLabel,
  onReset,
  disabled = false,
  resetDisabled = false,
  className = "",
}: CalculatorActionsProps) {

  return (
    <div
      className={`
        flex
        flex-col
        gap-3
        sm:flex-row
        ${className}
      `}
    >

      {/* =================================================
          CALCULATE BUTTON
      ================================================= */}

      <button
        type="submit"
        disabled={disabled}
        className="
          inline-flex
          min-h-12
          flex-1
          items-center
          justify-center
          gap-2.5
          rounded-xl
          bg-green-700
          px-6
          py-3.5
          text-sm
          font-semibold
          text-white
          shadow-sm
          transition-colors
          duration-200

          hover:bg-green-800

          focus-visible:outline-none
          focus-visible:ring-2
          focus-visible:ring-green-600
          focus-visible:ring-offset-2

          disabled:cursor-not-allowed
          disabled:opacity-50
        "
      >

        <svg
          aria-hidden="true"
          xmlns="http://www.w3.org/2000/svg"
          width="20"
          height="20"
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          strokeWidth="1.8"
          strokeLinecap="round"
          strokeLinejoin="round"
          className="shrink-0"
        >
          <rect
            width="16"
            height="20"
            x="4"
            y="2"
            rx="2"
          />
          <path d="M8 6h8"/>
          <path d="M8 10h2"/>
          <path d="M14 10h2"/>
          <path d="M8 14h2"/>
          <path d="M14 14h2"/>
          <path d="M8 18h2"/>
          <path d="M14 18h2"/>
        </svg>

        <span>{calculateLabel}</span>

      </button>


      {/* =================================================
          RESET BUTTON
      ================================================= */}

      <button
        type="button"
        onClick={onReset}
        disabled={resetDisabled}
        className="
          inline-flex
          min-h-12
          items-center
          justify-center
          gap-2.5
          rounded-xl
          border
          border-slate-200
          bg-white
          px-6
          py-3.5
          text-sm
          font-semibold
          text-slate-700
          transition-colors
          duration-200

          hover:border-slate-300
          hover:bg-slate-50

          focus-visible:outline-none
          focus-visible:ring-2
          focus-visible:ring-slate-400
          focus-visible:ring-offset-2

          disabled:cursor-not-allowed
          disabled:opacity-50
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
          strokeWidth="1.8"
          strokeLinecap="round"
          strokeLinejoin="round"
          className="shrink-0"
        >
          <path d="M3 12a9 9 0 1 1 9 9"/>
          <path d="M3 12V5"/>
          <path d="M3 12h7"/>
        </svg>

        <span>{resetLabel}</span>

      </button>

    </div>
  );
}