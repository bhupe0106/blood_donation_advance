import { useAuthStore } from "@/lib/store";
import type { User } from "@/lib/types";

export const API_URL =
  process.env.NEXT_PUBLIC_API_URL?.replace(/\/$/, "") ?? "http://localhost:8000/api/v1";

export class ApiError extends Error {
  status: number;
  code: string;
  fields: Record<string, unknown> | null;

  constructor(status: number, code: string, message: string, fields?: Record<string, unknown> | null) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.code = code;
    this.fields = fields ?? null;
  }
}

let accessToken: string | null = null;
let refreshPromise: Promise<boolean> | null = null;

export function setAccessToken(token: string | null) {
  accessToken = token;
}

export function getAccessToken() {
  return accessToken;
}

interface RequestOptions extends Omit<RequestInit, "body"> {
  body?: unknown;
  skipAuthRefresh?: boolean;
  raw?: boolean;
}

function headersFor(options: RequestOptions): HeadersInit {
  const headers: Record<string, string> = { Accept: "application/json" };
  if (!(options.body instanceof FormData) && options.body !== undefined) {
    headers["Content-Type"] = "application/json";
  }
  if (accessToken) headers.Authorization = `Bearer ${accessToken}`;
  return { ...headers, ...(options.headers as Record<string, string> | undefined) };
}

async function parseResponse(response: Response) {
  if (response.status === 204) return undefined;
  const contentType = response.headers.get("content-type") ?? "";
  if (!contentType.includes("application/json")) {
    return await response.text();
  }
  return await response.json();
}

async function performRefresh(): Promise<boolean> {
  if (refreshPromise) return refreshPromise;

  refreshPromise = (async () => {
    try {
      const response = await fetch(`${API_URL}/auth/refresh/`, {
        method: "POST",
        credentials: "include",
        headers: { Accept: "application/json", "Content-Type": "application/json" },
        body: JSON.stringify({}),
      });
      if (!response.ok) {
        accessToken = null;
        useAuthStore.getState().clear();
        return false;
      }
      const data = (await response.json()) as { access: string; user: User };
      accessToken = data.access;
      useAuthStore.getState().setAuth(data.user, data.access);
      return true;
    } catch {
      accessToken = null;
      useAuthStore.getState().clear();
      return false;
    } finally {
      refreshPromise = null;
    }
  })();

  return refreshPromise;
}

export async function refreshSession(): Promise<User | null> {
  const ok = await performRefresh();
  return ok ? useAuthStore.getState().user : null;
}

export async function apiFetch<T = unknown>(path: string, options: RequestOptions = {}): Promise<T> {
  const url = path.startsWith("http") ? path : `${API_URL}${path.startsWith("/") ? path : `/${path}`}`;
  const body =
    options.body === undefined || options.body instanceof FormData
      ? (options.body as BodyInit | undefined)
      : JSON.stringify(options.body);

  let response: Response;
  try {
    response = await fetch(url, {
      ...options,
      body,
      headers: headersFor(options),
      credentials: "include",
    });
  } catch {
    throw new ApiError(0, "network_error", "Cannot reach the LifeLink API. Is the backend running?");
  }

  if (response.status === 401 && !options.skipAuthRefresh) {
    const refreshed = await performRefresh();
    if (refreshed) {
      return apiFetch<T>(path, { ...options, skipAuthRefresh: true });
    }
  }

  const data = await parseResponse(response);

  if (!response.ok) {
    const envelope = data as { error?: { code?: string; message?: string; fields?: Record<string, unknown> } } | undefined;
    const error = envelope?.error;
    throw new ApiError(
      response.status,
      error?.code ?? "request_failed",
      error?.message ?? `Request failed with status ${response.status}.`,
      error?.fields ?? null,
    );
  }

  return data as T;
}

export const api = {
  get: <T = unknown>(path: string, options?: RequestOptions) => apiFetch<T>(path, { ...options, method: "GET" }),
  post: <T = unknown>(path: string, body?: unknown, options?: RequestOptions) =>
    apiFetch<T>(path, { ...options, method: "POST", body }),
  patch: <T = unknown>(path: string, body?: unknown, options?: RequestOptions) =>
    apiFetch<T>(path, { ...options, method: "PATCH", body }),
  put: <T = unknown>(path: string, body?: unknown, options?: RequestOptions) =>
    apiFetch<T>(path, { ...options, method: "PUT", body }),
  delete: <T = unknown>(path: string, options?: RequestOptions) =>
    apiFetch<T>(path, { ...options, method: "DELETE" }),
};

export function errorMessage(error: unknown): string {
  if (error instanceof ApiError) return error.message;
  if (error instanceof Error) return error.message;
  return "Something went wrong. Please try again.";
}

export function fieldErrors(error: unknown): Record<string, string> {
  if (!(error instanceof ApiError) || !error.fields) return {};
  const result: Record<string, string> = {};
  for (const [key, value] of Object.entries(error.fields)) {
    if (Array.isArray(value) && value.length) result[key] = String(value[0]);
    else if (typeof value === "string") result[key] = value;
  }
  return result;
}
