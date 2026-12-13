"use client";

import { toast } from "sonner";

const API_URL = (process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000").replace(
  /\/$/,
  "",
);

let accessToken: string | null = null;

export function setAccessToken(token: string | null) {
  accessToken = token;
}

export function getAccessToken() {
  return accessToken;
}

export class ApiError extends Error {
  status: number;

  constructor(status: number, message: string) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

function detailMessage(payload: unknown): string {
  if (typeof payload === "string") return payload;
  if (payload && typeof payload === "object" && "detail" in payload) {
    const detail = (payload as { detail: unknown }).detail;
    if (typeof detail === "string") return detail;
    if (Array.isArray(detail)) {
      return detail
        .map((item) =>
          item && typeof item === "object" && "msg" in item
            ? String((item as { msg: unknown }).msg)
            : String(item),
        )
        .join(", ");
    }
    if (detail !== undefined) return JSON.stringify(detail);
  }
  return "The request could not be completed.";
}

export async function api<T>(
  path: string,
  init: RequestInit & { silent?: boolean } = {},
): Promise<T> {
  const { silent = false, headers: inputHeaders, ...requestInit } = init;
  const headers = new Headers(inputHeaders);
  if (accessToken) headers.set("Authorization", `Bearer ${accessToken}`);
  if (requestInit.body && !headers.has("Content-Type")) {
    if (requestInit.body instanceof URLSearchParams) {
      headers.set("Content-Type", "application/x-www-form-urlencoded;charset=UTF-8");
    } else if (!(requestInit.body instanceof FormData)) {
      headers.set("Content-Type", "application/json");
    }
  }

  let response: Response;
  try {
    response = await fetch(`${API_URL}${path}`, {
      ...requestInit,
      headers,
      cache: "no-store",
    });
  } catch {
    const message = "Could not reach the API. Check that the backend is running.";
    if (!silent) toast.error(message);
    throw new ApiError(0, message);
  }

  if (!response.ok) {
    let payload: unknown;
    try {
      const text = await response.text();
      try {
        payload = JSON.parse(text);
      } catch {
        payload = text;
      }
    } catch {
      payload = "Request failed.";
    }
    const message =
      response.status === 429
        ? "Rate limit hit, slow down."
        : detailMessage(payload);
    if (response.status === 401) {
      accessToken = null;
      if (typeof window !== "undefined") {
        window.dispatchEvent(new Event("auth:expired"));
      }
    }
    if (!silent) toast.error(message);
    throw new ApiError(response.status, message);
  }

  if (response.status === 204) return null as T;
  const contentType = response.headers.get("content-type") || "";
  if (contentType.includes("application/pdf")) return (await response.blob()) as T;
  return (await response.json()) as T;
}

export function apiBaseUrl() {
  return API_URL;
}
