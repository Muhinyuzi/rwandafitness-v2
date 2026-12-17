// features/contests/utils/participation.utils.ts

import type {
  MyParticipation,
} from "../types/participation.types";

import type {
  MyWinner,
} from "../types/winner.types";


// =========================================================
// TYPES
// =========================================================

export type ParticipationDisplayStatus =
  | "confirmed"
  | "contest_canceled"
  | "awaiting_results"
  | "not_eligible"
  | "awaiting_draw"
  | "awaiting_final_results"
  | "winner"
  | "not_selected"
  | "prize_delivered";

export type ParticipationEligibilityStatus =
  | "pending"
  | "eligible"
  | "not_eligible"
  | "unavailable";

export type ParticipationStatusTone =
  | "neutral"
  | "info"
  | "success"
  | "warning"
  | "danger";

export interface ParticipationScore {
  score: number;
  maximumScore: number;
  percentage: number | null;
}


// =========================================================
// CONTEST STATUS
// =========================================================

export function isParticipationContestCanceled(
  participation: MyParticipation,
): boolean {
  return participation.contest_status === "canceled";
}

export function canViewParticipationContest(
  participation: MyParticipation,
): boolean {
  return (
    participation.contest_status === "published" ||
    participation.contest_status === "closed" ||
    participation.contest_status === "completed"
  );
}


// =========================================================
// RESULTS AVAILABILITY
// =========================================================

export function hasAvailableParticipationResults(
  participation: MyParticipation,
): boolean {
  return (
    participation.results_available === true &&
    (
      participation.contest_status === "closed" ||
      participation.contest_status === "completed"
    )
  );
}

export function hasFinalizedParticipationResults(
  participation: MyParticipation,
): boolean {
  return (
    hasAvailableParticipationResults(participation) &&
    participation.contest_status === "completed" &&
    participation.results_are_finalized === true
  );
}


// =========================================================
// ELIGIBILITY
// =========================================================

export function getParticipationEligibility(
  participation: MyParticipation,
): ParticipationEligibilityStatus {

  if (
    participation.contest_status === "canceled" ||
    participation.contest_status === "draft"
  ) {
    return "unavailable";
  }

  if (!hasAvailableParticipationResults(participation)) {
    return "pending";
  }

  if (participation.is_eligible === true) {
    return "eligible";
  }

  if (participation.is_eligible === false) {
    return "not_eligible";
  }

  return "pending";
}


// =========================================================
// SCORE
// =========================================================

export function getParticipationScore(
  participation: MyParticipation,
): ParticipationScore | null {

  if (!hasAvailableParticipationResults(participation)) {
    return null;
  }

  const {
    score,
    maximum_score,
    score_percentage,
  } = participation;

  if (
    typeof score !== "number" ||
    !Number.isSafeInteger(score) ||
    score < 0 ||

    typeof maximum_score !== "number" ||
    !Number.isSafeInteger(maximum_score) ||
    maximum_score < 0 ||

    score > maximum_score
  ) {
    return null;
  }

  let percentage: number | null = null;

  if (
    typeof score_percentage === "string" &&
    score_percentage.trim().length > 0
  ) {
    const parsedPercentage = Number(score_percentage);

    if (
      Number.isFinite(parsedPercentage) &&
      parsedPercentage >= 0 &&
      parsedPercentage <= 100
    ) {
      percentage = parsedPercentage;
    }
  }

  return {
    score,
    maximumScore: maximum_score,
    percentage,
  };
}


// =========================================================
// OFFICIAL WINNER
// =========================================================

export function getParticipationWinner(
  participation: MyParticipation,
): MyWinner | null {

  if (
    !hasAvailableParticipationResults(participation) ||
    participation.contest_status !== "completed" ||
    participation.draw_completed !== true ||
    participation.is_eligible !== true ||
    participation.accepted_rules !== true ||
    participation.has_won !== true
  ) {
    return null;
  }

  const winner = participation.winner;

  if (
    !winner ||
    winner.is_published !== true ||
    !winner.published_at ||
    (
      winner.status !== "confirmed" &&
      winner.status !== "delivered"
    )
  ) {
    return null;
  }

  if (
    winner.status === "delivered" &&
    !winner.delivered_at
  ) {
    return null;
  }

  return winner;
}

export function hasParticipationPrizeDelivered(
  participation: MyParticipation,
): boolean {

  const winner = getParticipationWinner(participation);

  return (
    winner !== null &&
    winner.status === "delivered" &&
    Boolean(winner.delivered_at)
  );
}


// =========================================================
// DISPLAY STATUS
// =========================================================

export function getParticipationDisplayStatus(
  participation: MyParticipation,
): ParticipationDisplayStatus {

  // -------------------------------------------------------
  // CANCELED CONTEST
  // -------------------------------------------------------

  if (isParticipationContestCanceled(participation)) {
    return "contest_canceled";
  }

  // -------------------------------------------------------
  // RESULTS NOT AVAILABLE
  // -------------------------------------------------------

  if (!hasAvailableParticipationResults(participation)) {

    if (participation.contest_status === "published") {

      const endsAt = Date.parse(participation.ends_at);

      if (
        Number.isFinite(endsAt) &&
        Date.now() < endsAt
      ) {
        return "confirmed";
      }
    }

    return "awaiting_results";
  }

  // -------------------------------------------------------
  // NOT ELIGIBLE
  // -------------------------------------------------------

  if (
    participation.is_eligible === false ||
    participation.accepted_rules === false
  ) {
    return "not_eligible";
  }

  // -------------------------------------------------------
  // OFFICIAL WINNER
  // -------------------------------------------------------

  const winner = getParticipationWinner(participation);

  if (winner !== null) {

    if (winner.status === "delivered") {
      return "prize_delivered";
    }

    return "winner";
  }

  // -------------------------------------------------------
  // ELIGIBILITY NOT CONFIRMED
  // -------------------------------------------------------

  if (participation.is_eligible !== true) {
    return "awaiting_results";
  }

  // -------------------------------------------------------
  // DRAW NOT COMPLETED
  // -------------------------------------------------------

  if (participation.draw_completed !== true) {
    return "awaiting_draw";
  }

  // -------------------------------------------------------
  // FINAL NON-WINNER RESULT
  // -------------------------------------------------------

  if (
    hasFinalizedParticipationResults(participation) &&
    participation.has_won === false
  ) {
    return "not_selected";
  }

  // -------------------------------------------------------
  // PERSONAL RESULT STILL PENDING
  // -------------------------------------------------------

  return "awaiting_final_results";
}


// =========================================================
// DISPLAY STATUS TONE
// =========================================================

export function getParticipationStatusTone(
  status: ParticipationDisplayStatus,
): ParticipationStatusTone {

  switch (status) {

    case "confirmed":
    case "winner":
    case "prize_delivered":
      return "success";

    case "awaiting_results":
    case "awaiting_draw":
    case "awaiting_final_results":
      return "info";

    case "not_eligible":
      return "warning";

    case "contest_canceled":
      return "danger";

    case "not_selected":
    default:
      return "neutral";
  }
}


// =========================================================
// PERSONAL RESULTS NAVIGATION
// =========================================================

export function canViewParticipationResults(
  participation: MyParticipation,
): boolean {
  return (
    canViewParticipationContest(participation) &&
    hasAvailableParticipationResults(participation)
  );
}