// features/contests/services/contest.server.ts

import "server-only";

import {cache} from "react";

import {ApiError} from "@/lib/api-client";

import type {
  ContestDetail,
  ContestLanguage,
} from "../types/contest.types";

import {
  contestService,
} from "./contest.service";

// =========================================================
// PUBLIC CONTEST — SERVER FETCH
// =========================================================

export const getServerContest = cache(
  async (
    slug: string,
    language: ContestLanguage,
  ): Promise<ContestDetail | null> => {
    const normalizedSlug = slug.trim();

    if (!normalizedSlug) {
      return null;
    }

    try {
      const contest =
        await contestService.getBySlug(
          normalizedSlug,
          {
            language,
          },
        );

      return contest;

    } catch (error: unknown) {

      // Only an actual HTTP 404 means
      // that the public contest was not found.

      if (
        error instanceof ApiError &&
        error.isNotFound
      ) {
        return null;
      }

      // Network errors, permission errors and server
      // failures must not be treated as missing contests.

      throw error;
    }
  },
);