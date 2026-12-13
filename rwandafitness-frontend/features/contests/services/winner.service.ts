// features/contests/services/winner.service.ts

import {apiClient} from "@/lib/api-client";

import type {
  ContestLanguage,
} from "../types/contest.types";

import type {
  ContestWinners,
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

// =========================================================
// WINNER SERVICE
// =========================================================

export const winnerService = {
  // -------------------------------------------------------
  // GET OFFICIALLY PUBLISHED WINNERS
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
};