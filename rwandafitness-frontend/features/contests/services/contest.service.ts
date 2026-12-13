// features/contests/services/contest.service.ts

import {
  apiClient,
  type ApiListResponse,
} from "@/lib/api-client";

import type {
  Contest,
  ContestDetail,
  ContestLanguage,
} from "../types/contest.types";

// =========================================================
// CONFIGURATION
// =========================================================

const BASE_PATH = "/api/contests/";

// =========================================================
// REQUEST OPTIONS
// =========================================================

export interface ContestListOptions {
  language?: ContestLanguage;
  page?: number;
  signal?: AbortSignal;
}

export interface ContestDetailOptions {
  language?: ContestLanguage;
  signal?: AbortSignal;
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
// CONTEST SERVICE
// =========================================================

export const contestService = {
  // -------------------------------------------------------
  // LIST ALL PUBLIC CONTESTS
  // -------------------------------------------------------

  async list(
    options: ContestListOptions = {},
  ): Promise<ApiListResponse<Contest>> {
    const {
      language = "en",
      page,
      signal,
    } = options;

    const query = buildQuery(language, page);

    return apiClient.get<ApiListResponse<Contest>>(
      `${BASE_PATH}?${query}`,
      {
        auth: "none",
        signal,
      },
    );
  },

  // -------------------------------------------------------
  // LIST CURRENTLY OPEN CONTESTS
  // -------------------------------------------------------

  async current(
    options: ContestListOptions = {},
  ): Promise<ApiListResponse<Contest>> {
    const {
      language = "en",
      page,
      signal,
    } = options;

    const query = buildQuery(language, page);

    return apiClient.get<ApiListResponse<Contest>>(
      `${BASE_PATH}current/?${query}`,
      {
        auth: "none",
        signal,
      },
    );
  },

  // -------------------------------------------------------
  // GET CONTEST DETAIL
  // -------------------------------------------------------

  async getBySlug(
    slug: string,
    options: ContestDetailOptions = {},
  ): Promise<ContestDetail> {
    const {
      language = "en",
      signal,
    } = options;

    const query = buildQuery(language);

    const encodedSlug = encodeURIComponent(slug);

    return apiClient.get<ContestDetail>(
      `${BASE_PATH}${encodedSlug}/?${query}`,
      {
        auth: "none",
        signal,
      },
    );
  },
};