import {API_URL} from "@/lib/api";

// =========================================================
// TYPES
// =========================================================

export type AuthMode = "none" | "optional" | "required";

export type ApiRequestOptions = Omit<
  RequestInit,
  "body" | "headers"
> & {
  auth?: AuthMode;
  token?: string | null;
  headers?: HeadersInit;
  body?: unknown;
};

export type PaginatedResponse<T> = {
  count: number;
  next: string | null;
  previous: string | null;
  results: T[];
};

export type ApiListResponse<T> =
  | T[]
  | PaginatedResponse<T>;

// =========================================================
// API ERROR
// =========================================================

export class ApiError extends Error {
  readonly status: number;
  readonly code: string | null;
  readonly data: unknown;

  constructor(
    message: string,
    status: number,
    code: string | null = null,
    data: unknown = null,
  ) {
    super(message);

    this.name = "ApiError";
    this.status = status;
    this.code = code;
    this.data = data;
  }

  get isUnauthorized(): boolean {
    return this.status === 401;
  }

  get isForbidden(): boolean {
    return this.status === 403;
  }

  get isNotFound(): boolean {
    return this.status === 404;
  }

  get isConflict(): boolean {
    return this.status === 409;
  }

  get isValidationError(): boolean {
    return this.status === 400;
  }

  get isRateLimited(): boolean {
    return this.status === 429;
  }

  get isServerError(): boolean {
    return this.status >= 500 && this.status < 600;
  }

  get isNetworkError(): boolean {
    return this.status === 0;
  }
}

// =========================================================
// AUTHENTICATION
// =========================================================

export function getAuthToken(): string | null {
  if (typeof window === "undefined") {
    return null;
  }

  try {
    return localStorage.getItem("token")?.trim() || null;
  } catch {
    return null;
  }
}

export function isAuthenticated(): boolean {
  return Boolean(getAuthToken());
}

// =========================================================
// ERROR HELPERS
// =========================================================

function isRecord(
  value: unknown,
): value is Record<string, unknown> {
  return (
    typeof value === "object" &&
    value !== null &&
    !Array.isArray(value)
  );
}

function extractErrorCode(data: unknown): string | null {
  if (!isRecord(data)) {
    return null;
  }

  return typeof data.code === "string"
    ? data.code
    : null;
}

function extractMessages(value: unknown): string[] {
  if (typeof value === "string") {
    return value.trim() ? [value] : [];
  }

  if (Array.isArray(value)) {
    return value.flatMap(extractMessages);
  }

  if (isRecord(value)) {
    return Object.entries(value).flatMap(
      ([key, item]) =>
        key === "code" ? [] : extractMessages(item),
    );
  }

  return [];
}

function extractErrorMessage(
  data: unknown,
  status: number,
): string {
  if (isRecord(data)) {
    const detailMessages = extractMessages(data.detail);

    if (detailMessages.length > 0) {
      return detailMessages.join(" ");
    }

    const nonFieldErrors = extractMessages(
      data.non_field_errors,
    );

    if (nonFieldErrors.length > 0) {
      return nonFieldErrors.join(" ");
    }

    const messages = extractMessages(data);

    if (messages.length > 0) {
      return messages.join(" ");
    }
  }

  switch (status) {
    case 400:
      return "Invalid request data.";

    case 401:
      return "Authentication is required.";

    case 403:
      return "Permission denied.";

    case 404:
      return "Resource not found.";

    case 409:
      return "The request conflicts with the current state.";

    case 429:
      return "Too many requests. Please try again later.";

    default:
      return status >= 500
        ? "A server error occurred."
        : `Request failed with status ${status}.`;
  }
}

// =========================================================
// URL BUILDER
// =========================================================

function buildApiUrl(endpoint: string): string {
  const path = endpoint.trim();

  // Only allow internal API paths.
  if (
    !path.startsWith("/") ||
    path.startsWith("//") ||
    path.includes("\\") ||
    /[\u0000-\u001f\u007f]/.test(path)
  ) {
    throw new ApiError(
      "Invalid API endpoint.",
      0,
      "invalid_endpoint",
    );
  }

  const baseUrl = API_URL.replace(/\/+$/, "");

  return `${baseUrl}${path}`;
}

// =========================================================
// RESPONSE PARSER
// =========================================================

async function parseResponse(
  response: Response,
): Promise<unknown> {
  if (
    response.status === 204 ||
    response.status === 205
  ) {
    return null;
  }

  const contentType =
    response.headers.get("content-type") ?? "";

  if (
    contentType.includes("application/json") ||
    contentType.includes("+json")
  ) {
    try {
      return await response.json();
    } catch (error) {
      if (
        error instanceof Error &&
        error.name === "AbortError"
      ) {
        throw error;
      }

      if (response.ok) {
        throw new ApiError(
          "Invalid JSON response.",
          response.status,
          "invalid_response",
        );
      }

      return null;
    }
  }

  if (response.ok) {
    throw new ApiError(
      "Unexpected response format.",
      response.status,
      "invalid_response",
    );
  }

  // Do not expose HTML error pages to the user.
  return null;
}

// =========================================================
// HTTP CLIENT
// =========================================================

export async function apiRequest<T>(
  endpoint: string,
  options: ApiRequestOptions = {},
): Promise<T> {
  const {
    auth = "none",
    token,
    headers: customHeaders,
    body,
    ...requestOptions
  } = options;

  const url = buildApiUrl(endpoint);

  const headers = new Headers(customHeaders);

  headers.set("Accept", "application/json");

  // Authentication is controlled exclusively by auth mode.
  headers.delete("Authorization");

  const authToken =
    auth === "none"
      ? null
      : token === undefined
        ? getAuthToken()
        : token?.trim() || null;

  if (auth === "required" && !authToken) {
    throw new ApiError(
      "Authentication is required.",
      401,
      "authentication_required",
    );
  }

  if (authToken) {
    headers.set(
      "Authorization",
      `Token ${authToken}`,
    );
  }

  let requestBody: BodyInit | undefined;

  if (body !== undefined) {
    if (
      typeof FormData !== "undefined" &&
      body instanceof FormData
    ) {
      requestBody = body;

      // The browser generates the multipart boundary.
      headers.delete("Content-Type");
    } else {
      headers.set(
        "Content-Type",
        "application/json",
      );

      requestBody = JSON.stringify(body);
    }
  }

  let response: Response;

  try {
    response = await fetch(url, {
      ...requestOptions,
      headers,
      body: requestBody,
      cache: "no-store",
      credentials: "omit",
      redirect: "error",
    });
  } catch (error) {
    if (
      error instanceof Error &&
      error.name === "AbortError"
    ) {
      throw error;
    }

    throw new ApiError(
      "Unable to connect to the server.",
      0,
      "network_error",
    );
  }

  const data = await parseResponse(response);

  if (!response.ok) {
    throw new ApiError(
      extractErrorMessage(data, response.status),
      response.status,
      extractErrorCode(data),
      data,
    );
  }

  return data as T;
}

// =========================================================
// HTTP METHODS
// =========================================================

export const apiClient = {
  get<T>(
    endpoint: string,
    options: ApiRequestOptions = {},
  ): Promise<T> {
    return apiRequest<T>(endpoint, {
      ...options,
      method: "GET",
      body: undefined,
    });
  },

  post<T>(
    endpoint: string,
    body?: unknown,
    options: ApiRequestOptions = {},
  ): Promise<T> {
    return apiRequest<T>(endpoint, {
      ...options,
      method: "POST",
      body,
    });
  },

  put<T>(
    endpoint: string,
    body?: unknown,
    options: ApiRequestOptions = {},
  ): Promise<T> {
    return apiRequest<T>(endpoint, {
      ...options,
      method: "PUT",
      body,
    });
  },

  patch<T>(
    endpoint: string,
    body?: unknown,
    options: ApiRequestOptions = {},
  ): Promise<T> {
    return apiRequest<T>(endpoint, {
      ...options,
      method: "PATCH",
      body,
    });
  },

  delete<T = void>(
    endpoint: string,
    options: ApiRequestOptions = {},
  ): Promise<T> {
    return apiRequest<T>(endpoint, {
      ...options,
      method: "DELETE",
    });
  },
};

// =========================================================
// PAGINATION HELPERS
// =========================================================

export function isPaginatedResponse<T>(
  response: ApiListResponse<T>,
): response is PaginatedResponse<T> {
  return !Array.isArray(response);
}

export function getListResults<T>(
  response: ApiListResponse<T>,
): T[] {
  return Array.isArray(response)
    ? response
    : response.results;
}