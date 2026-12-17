// features/contests/types/participation.types.ts

import type {
  ContestStatus,
  ContestType,
  ContestResultsFinalization,
} from "./contest.types";

import type {MyWinner} from "./winner.types";

// =========================================================
// CONTEST ANSWER INPUT
// =========================================================

export interface ContestAnswer {
  question_id: number;
  choice_id: number;
}

// =========================================================
// CONTEST SUBMISSION PAYLOAD
// =========================================================

export interface ContestSubmitPayload {
  accepted_rules: true;
  answers: ContestAnswer[];
}

// =========================================================
// PARTICIPATION SUBMISSION RESULT
// =========================================================

export interface ParticipationResult {
  id: number;
  contest_slug: string;
  accepted_rules: boolean;
  submitted_at: string;
  message: string;
}

// =========================================================
// PRIVATE PARTICIPATION
// =========================================================

export interface MyParticipation
  extends ContestResultsFinalization {
  id: number;

  // Contest information
  contest_id: number;
  contest_slug: string;
  contest_title: string;
  contest_cover_image: string | null;
  contest_status: ContestStatus;
  contest_type: ContestType;

  // Contest dates
  starts_at: string;
  ends_at: string;
  draw_at: string | null;

  // Participation information
  accepted_rules: boolean;
  submitted_at: string;

  // Protected results
  results_available: boolean;
  score: number | null;
  maximum_score: number;
  score_percentage: string | null;
  is_eligible: boolean | null;

  // Draw and winner information
  draw_completed: boolean;
  has_won: boolean | null;
  winner: MyWinner | null;
}

// =========================================================
// MY PARTICIPATION STATUS
// =========================================================

export type MyParticipationStatus =
  | {
      has_participated: true;
      participation: MyParticipation;
    }
  | {
      has_participated: false;
      participation: null;
    };