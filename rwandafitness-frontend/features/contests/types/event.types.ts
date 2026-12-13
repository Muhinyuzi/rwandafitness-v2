// features/contests/types/event.types.ts

// =========================================================
// PUBLIC EVENT TYPES
// =========================================================

export type ContestEventType =
  | "view"
  | "start"
  | "share"
  | "sponsor_click";

// =========================================================
// EVENT IDENTITY
// =========================================================

export interface ContestEventIdentity {
  visitor_id?: string;
}

// =========================================================
// STANDARD EVENT PAYLOAD
// =========================================================

export interface ContestStandardEventPayload
  extends ContestEventIdentity {
  event_type: "view" | "start" | "share";
  sponsor_id?: never;
}

// =========================================================
// SPONSOR CLICK EVENT PAYLOAD
// =========================================================

export interface ContestSponsorClickPayload
  extends ContestEventIdentity {
  event_type: "sponsor_click";
  sponsor_id: number;
}

// =========================================================
// EVENT PAYLOAD
// =========================================================

export type ContestEventPayload =
  | ContestStandardEventPayload
  | ContestSponsorClickPayload;

// =========================================================
// EVENT RESULT
// =========================================================

export interface ContestEventResult {
  event_type: ContestEventType;
  created_at: string;
}