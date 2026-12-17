// features/contests/components/ContestStatusBadge.tsx

"use client";

import {useTranslations} from "next-intl";

import {
  CalendarClock,
  CircleCheck,
  CircleX,
  Clock,
  FileText,
  LockKeyhole,
  type LucideIcon,
} from "lucide-react";

import type {
  ContestDisplayStatus,
} from "../constants/contest.constants";

// =========================================================
// TYPES
// =========================================================

interface ContestStatusBadgeProps {
  status: ContestDisplayStatus;
  className?: string;
}

interface StatusConfiguration {
  icon: LucideIcon;
  className: string;
}

// =========================================================
// STATUS CONFIGURATION
// =========================================================

const STATUS_CONFIG: Record<
  ContestDisplayStatus,
  StatusConfiguration
> = {
  draft: {
    icon: FileText,
    className:
      "border-slate-200 bg-slate-100 text-slate-600",
  },

  upcoming: {
    icon: CalendarClock,
    className:
      "border-[#00CFFF]/40 bg-[#00CFFF]/10 text-[#07566B]",
  },

  open: {
    icon: CircleCheck,
    className:
      "border-[#007D36]/20 bg-[#007D36]/10 text-[#007D36]",
  },

  closed: {
    icon: Clock,
    className:
      "border-[#FFD21A]/60 bg-[#FFD21A]/20 text-[#785800]",
  },

  completed: {
    icon: LockKeyhole,
    className:
      "border-slate-200 bg-slate-100 text-slate-700",
  },

  canceled: {
    icon: CircleX,
    className:
      "border-red-200 bg-red-50 text-red-700",
  },
};

// =========================================================
// COMPONENT
// =========================================================

export default function ContestStatusBadge({
  status,
  className = "",
}: ContestStatusBadgeProps) {
  const t = useTranslations("Contests.statuses");

  const config = STATUS_CONFIG[status];

  const Icon = config.icon;

  return (
    <span
      className={[
        "inline-flex w-fit items-center gap-1.5",
        "whitespace-nowrap rounded-full border",
        "px-3 py-1 text-xs font-semibold",
        config.className,
        className,
      ]
        .filter(Boolean)
        .join(" ")}
    >
      <Icon
        size={14}
        strokeWidth={2}
        aria-hidden="true"
        className="shrink-0"
      />

      <span>{t(status)}</span>
    </span>
  );
}