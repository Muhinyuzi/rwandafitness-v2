// features/contests/types/contest.types.ts

// =========================================================
// LANGUAGE
// =========================================================

export type ContestLanguage = "en" | "rw";

// =========================================================
// CONTEST STATUS
// =========================================================

export type ContestStatus =
  | "draft"
  | "published"
  | "closed"
  | "completed"
  | "canceled";

// =========================================================
// CONTEST TYPE
// =========================================================

export type ContestType = "quiz";

// =========================================================
// SPONSOR
// =========================================================

export interface Sponsor {
  id: number;
  name: string;
  slug: string;
  sponsor_type: string;
  logo: string | null;
  description: string;
  website: string;
  city: string;
  gym_slug: string | null;
  coach_id: number | null;
}

// =========================================================
// CONTEST SPONSOR
// =========================================================

export interface ContestSponsor {
  id: number;
  role: string;
  display_order: number;
  sponsor: Sponsor;
}

// =========================================================
// PRIZE
// =========================================================

export interface Prize {
  id: number;
  name: string;
  description: string;
  image: string | null;
  quantity: number;
  estimated_value: string | null;
  display_order: number;
  sponsor: Sponsor | null;
}

// =========================================================
// PUBLIC CHOICE
// =========================================================

export interface Choice {
  id: number;
  text: string;
  display_order: number;
}

// =========================================================
// PUBLIC QUESTION
// =========================================================

export interface Question {
  id: number;
  text: string;
  image: string | null;
  points: number;
  display_order: number;
  choices: Choice[];
}

// =========================================================
// RESULTS FINALIZATION
// =========================================================

export interface ContestResultsFinalization {
  results_finalized_at: string | null;
  results_are_finalized: boolean;
}

// =========================================================
// CONTEST LIST ITEM
// =========================================================

export interface Contest extends ContestResultsFinalization {
  id: number;
  title: string;
  slug: string;
  excerpt: string;
  contest_type: ContestType;
  status: ContestStatus;
  cover_image: string | null;
  starts_at: string;
  ends_at: string;
  draw_at: string | null;
  is_open: boolean;
  is_featured: boolean;
  minimum_score_percentage: string;
  questions_count: number;
  prizes_count: number;
  maximum_score: number;
  sponsors: ContestSponsor[];
  prizes: Prize[];
}

// =========================================================
// CONTEST DETAIL
// =========================================================

export interface ContestDetail extends Contest {
  description: string;
  rules: string;
  questions: Question[];
}