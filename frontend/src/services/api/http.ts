import type { ApiErrorResponse } from "@/types";

export const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL?.replace(/\/+$/, "") || "/api/v1";

export class ApiClientError extends Error {
  public readonly statusCode: number;
  public readonly code: string;
  public readonly details?: unknown;

  constructor(message: string, statusCode: number, code = "API_ERROR", details?: unknown) {
    super(message);
    this.name = "ApiClientError";
    this.statusCode = statusCode;
    this.code = code;
    this.details = details;
  }
}

export function toQueryString(params: Record<string, string | number | boolean | undefined | null>): string {
  const qs = new URLSearchParams();
  Object.entries(params).forEach(([key, value]) => {
    if (value !== undefined && value !== null && value !== "") {
      qs.set(key, String(value));
    }
  });
  const encoded = qs.toString();
  return encoded ? `?${encoded}` : "";
}

export function parseJsonSafely(text: string): Record<string, unknown> | null {
  if (!text) return null;
  try {
    return JSON.parse(text) as Record<string, unknown>;
  } catch {
    return null;
  }
}

let refreshInFlight: Promise<boolean> | null = null;

function csrfCookie(): string | null {
  if (typeof document === "undefined") return null;
  const entry = document.cookie
    .split(";")
    .map((value) => value.trim())
    .find((value) => value.startsWith("tnpsc_csrf_token="));
  if (!entry) return null;
  return decodeURIComponent(entry.slice("tnpsc_csrf_token=".length));
}

async function refreshSession(): Promise<boolean> {
  if (!refreshInFlight) {
    refreshInFlight = (async () => {
      try {
        const headers = new Headers();
        const csrf = csrfCookie();
        if (csrf) headers.set("X-CSRF-Token", csrf);
        const response = await fetch(`${API_BASE_URL}/auth/refresh`, {
          method: "POST",
          credentials: "include",
          headers,
        });
        return response.ok;
      } catch {
        return false;
      } finally {
        refreshInFlight = null;
      }
    })();
  }
  return refreshInFlight;
}

export async function request<T>(
  path: string,
  init: RequestInit = {},
  retrySession = true
): Promise<T> {
  const headers = new Headers(init.headers);
  const isFormData = typeof FormData !== "undefined" && init.body instanceof FormData;

  if (!isFormData && !headers.has("Content-Type") && init.body) {
    headers.set("Content-Type", "application/json");
  }
  const csrf = csrfCookie();
  if (csrf && !headers.has("X-CSRF-Token")) headers.set("X-CSRF-Token", csrf);
  let response: Response;
  try {
    response = await fetch(`${API_BASE_URL}${path}`, {
      ...init,
      credentials: "include",
      headers,
    });
  } catch {
    throw new ApiClientError(
      "Unable to reach the TNPSC AI Academy server. Verify backend connectivity.",
      0,
      "NETWORK_ERROR"
    );
  }

  const isSessionEndpoint = path.startsWith("/auth/");
  if (response.status === 401 && retrySession && !isSessionEndpoint && await refreshSession()) {
    try {
      response = await fetch(`${API_BASE_URL}${path}`, {
        ...init,
        credentials: "include",
        headers,
      });
    } catch {
      throw new ApiClientError(
        "Unable to reach the TNPSC AI Academy server. Verify backend connectivity.",
        0,
        "NETWORK_ERROR"
      );
    }
  }

  const text = await response.text();
  const parsed = parseJsonSafely(text);

  if (!response.ok) {
    const errBody = parsed as ApiErrorResponse | null;
    throw new ApiClientError(
      errBody?.error?.message || `Request failed with status ${response.status}`,
      response.status,
      errBody?.error?.code || "HTTP_ERROR",
      errBody?.error?.details
    );
  }

  return parsed as T;
}
