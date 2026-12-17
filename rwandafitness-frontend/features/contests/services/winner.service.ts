// features/contests/services/winner.service.ts

import {apiClient} from "@/lib/api-client";

import type {
  ContestLanguage,
} from "../types/contest.types";

import type {
  ContestWinners,
  OfficialWinnersResponse,
} from "../types/winner.types";

// =========================================================
// CONFIGURATION
// =========================================================

const BASE_PATH = "/api/contests/";

// =========================================================
// REQUEST OPTIONS
// =========================================================

export interface WinnerRequestOptions {
  language?: ContestLanguage;
  signal?: AbortSignal;
}

export interface OfficialWinnersRequestOptions
  extends WinnerRequestOptions {
  page?: number;
}

// =========================================================
// WINNER SERVICE
// =========================================================

export const winnerService = {
  // -------------------------------------------------------
  // GET OFFICIALLY PUBLISHED WINNERS BY CONTEST
  // -------------------------------------------------------

  async getByContest(
    slug: string,
    options: WinnerRequestOptions = {},
  ): Promise<ContestWinners> {
    const {
      language = "en",
      signal,
    } = options;

    const encodedSlug = encodeURIComponent(slug);

    const params = new URLSearchParams();

    params.set("lang", language);

    return apiClient.get<ContestWinners>(
      `${BASE_PATH}${encodedSlug}/winners/?${params.toString()}`,
      {
        auth: "none",
        signal,
      },
    );
  },

  // -------------------------------------------------------
  // GET ALL OFFICIAL WINNERS (PAGINATED)
  // -------------------------------------------------------

  async getOfficialWinners(
    options: OfficialWinnersRequestOptions = {},
  ): Promise<OfficialWinnersResponse> {
    const {
      language = "en",
      page = 1,
      signal,
    } = options;

    const params = new URLSearchParams();

    params.set("lang", language);
    params.set("page", String(page));

    return apiClient.get<OfficialWinnersResponse>(
      `${BASE_PATH}winners/?${params.toString()}`,
      {
        auth: "none",
        signal,
      },
    );
  },
};