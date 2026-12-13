// features/contests/services/participation.service.ts

import {
  apiClient,
  type ApiListResponse,
} from "@/lib/api-client";

import type {
  ContestLanguage,
} from "../types/contest.types";

import type {
  ContestSubmitPayload,
  ParticipationResult,
  MyParticipation,
  MyParticipationStatus,
} from "../types/participation.types";

// =========================================================
// CONFIGURATION
// =========================================================

const BASE_PATH = "/api/contests/";

// =========================================================
// REQUEST OPTIONS
// =========================================================

export interface ParticipationRequestOptions {
  language?: ContestLanguage;
  signal?: AbortSignal;
}

export interface ParticipationListOptions
  extends ParticipationRequestOptions {
  page?: number;
}

// =========================================================
// QUERY PARAMETERS
// =========================================================

function buildQuery(
  language: ContestLanguage,
  page?: number,
): string {
  const params = new URLSearchParams();

  params.set("lang", language);

  if (page !== undefined) {
    params.set("page", String(page));
  }

  return params.toString();
}

// =========================================================
// PARTICIPATION SERVICE
// =========================================================

export const participationService = {
  // -------------------------------------------------------
  // SUBMIT QUIZ PARTICIPATION
  // -------------------------------------------------------

  async submit(
    slug: string,
    payload: ContestSubmitPayload,
    options: ParticipationRequestOptions = {},
  ): Promise<ParticipationResult> {
    const {
      language = "en",
      signal,
    } = options;

    const encodedSlug = encodeURIComponent(slug);
    const query = buildQuery(language);

    return apiClient.post<ParticipationResult>(
      `${BASE_PATH}${encodedSlug}/submit/?${query}`,
      payload,
      {
        auth: "required",
        signal,
      },
    );
  },

  // -------------------------------------------------------
  // LIST MY PARTICIPATIONS
  // -------------------------------------------------------

  async listMyParticipations(
    options: ParticipationListOptions = {},
  ): Promise<ApiListResponse<MyParticipation>> {
    const {
      language = "en",
      page,
      signal,
    } = options;

    const query = buildQuery(language, page);

    return apiClient.get<ApiListResponse<MyParticipation>>(
      `${BASE_PATH}my-participations/?${query}`,
      {
        auth: "required",
        signal,
      },
    );
  },

  // -------------------------------------------------------
  // GET MY PARTICIPATION STATUS
  // -------------------------------------------------------

  async getMyParticipation(
    slug: string,
    options: ParticipationRequestOptions = {},
  ): Promise<MyParticipationStatus> {
    const {
      language = "en",
      signal,
    } = options;

    const encodedSlug = encodeURIComponent(slug);
    const query = buildQuery(language);

    return apiClient.get<MyParticipationStatus>(
      `${BASE_PATH}${encodedSlug}/my-participation/?${query}`,
      {
        auth: "required",
        signal,
      },
    );
  },
};