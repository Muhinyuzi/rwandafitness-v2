// features/contests/types/winner.types.ts

import type {
  ContestStatus,
  ContestResultsFinalization,
  Prize,
} from "./contest.types";

// =========================================================
// WINNER STATUS
// =========================================================

export type WinnerStatus =
  | "selected"
  | "contacted"
  | "confirmed"
  | "delivered"
  | "disqualified";

// =========================================================
// PRIVATE WINNER
// =========================================================

export interface MyWinner {
  id: number;
  status: WinnerStatus;
  is_published: boolean;
  published_at: string | null;
  delivered_at: string | null;
  prize: Prize;
}

// =========================================================
// PUBLIC WINNER SPONSOR
// =========================================================

export interface PublicWinnerSponsor {
  id: number;
  name: string;
}

// =========================================================
// PUBLIC WINNER PRIZE
// =========================================================

export interface PublicWinnerPrize {
  id: number;
  name: string;
  image: string | null;
  sponsor: PublicWinnerSponsor | null;
}

// =========================================================
// PUBLIC WINNER
// =========================================================

export interface PublicWinner {
  id: number;
  winner_name: string;
  prize: PublicWinnerPrize;
  is_delivered: boolean;
  published_at: string;
}

// =========================================================
// PUBLIC CONTEST WINNERS RESPONSE
// =========================================================

export interface ContestWinners
  extends ContestResultsFinalization {
  contest_slug: string;
  contest_title: string;
  contest_status: ContestStatus;
  winners: PublicWinner[];
}

// =========================================================
// OFFICIAL WINNERS PAGINATED RESPONSE
// =========================================================

export interface OfficialWinnersResponse {
  count: number;
  next: string | null;
  previous: string | null;
  results: ContestWinners[];
}