import type {
  HotspotStats,
  Ticket,
  TicketStatus,
  TicketSubmitResponse,
  TranscribeResponse,
} from "./types";

const API_BASE = (import.meta.env.VITE_API_BASE_URL || "http://localhost:8000").replace(
  /\/$/,
  ""
);

// Wake the free-tier backend as soon as the app loads, so it is warm by
// the time the user finishes recording (Render free spins down when idle;
// cold start measured up to ~4 minutes on 2026-12-26).
fetch(`${API_BASE}/health`).catch(() => {});

const SLOW_THRESHOLD_MS = 3500;
const REQUEST_TIMEOUT_MS = 180000; // Render free cold start + first Whisper load can take ~90s

export class ApiError extends Error {
  status: number;
  constructor(message: string, status = 0) {
    super(message);
    this.status = status;
  }
}

async function requestJson<T>(
  path: string,
  options: RequestInit,
  onSlow?: (slow: boolean) => void,
  attempt = 0
): Promise<T> {
  const controller = new AbortController();
  const slowTimer = window.setTimeout(() => onSlow?.(true), SLOW_THRESHOLD_MS);
  const timeoutTimer = window.setTimeout(() => controller.abort(), REQUEST_TIMEOUT_MS);

  try {
    const response = await fetch(`${API_BASE}${path}`, {
      ...options,
      signal: controller.signal,
    });
    const text = await response.text();
    let payload: unknown = null;
    if (text) {
      try {
        payload = JSON.parse(text);
      } catch {
        payload = { detail: text };
      }
    }
    if (!response.ok) {
      const detail =
        payload && typeof payload === "object" && "detail" in payload
          ? String((payload as { detail: unknown }).detail)
          : `Request failed (${response.status})`;
      throw new ApiError(detail, response.status);
    }
    return payload as T;
  } catch (err) {
    // One automatic retry on timeout/network failure: the first attempt
    // usually just woke the sleeping free-tier backend, so the retry
    // lands on a warm instance. Ticket resubmission is safe because
    // duplicate detection merges identical complaints.
    if (attempt < 1 && !(err instanceof ApiError && err.status > 0)) {
      return requestJson<T>(path, options, onSlow, attempt + 1);
    }
    if (err instanceof ApiError) throw err;    
    if (err instanceof DOMException && err.name === "AbortError") {
      throw new ApiError("Request timed out while waiting for the backend.", 0);
    }
    throw new ApiError(
      err instanceof Error ? err.message : "Network error contacting backend.",
      0
    );
  } finally {
    window.clearTimeout(slowTimer);
    window.clearTimeout(timeoutTimer);
    onSlow?.(false);
  }
}

export function transcribeAudio(
  file: Blob,
  filename: string,
  onSlow?: (slow: boolean) => void
): Promise<TranscribeResponse> {
  const form = new FormData();
  form.append("file", file, filename);
  return requestJson<TranscribeResponse>(
    "/transcribe",
    { method: "POST", body: form },
    onSlow
  );
}

export function submitTextTicket(
  text: string,
  language: string,
  onSlow?: (slow: boolean) => void
): Promise<TicketSubmitResponse> {
  return requestJson<TicketSubmitResponse>(
    "/tickets",
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ text, language }),
    },
    onSlow
  );
}

export interface TicketFilters {
  category?: string;
  priority?: string;
  status?: string;
  building?: string;
  possible_duplicate?: boolean;
}

export function fetchTickets(
  filters: TicketFilters = {},
  onSlow?: (slow: boolean) => void
): Promise<Ticket[]> {
  const params = new URLSearchParams();
  if (filters.category) params.set("category", filters.category);
  if (filters.priority) params.set("priority", filters.priority);
  if (filters.status) params.set("status", filters.status);
  if (filters.building) params.set("building", filters.building);
  if (filters.possible_duplicate === true) params.set("possible_duplicate", "true");
  const qs = params.toString();
  return requestJson<Ticket[]>(`/tickets${qs ? `?${qs}` : ""}`, {}, onSlow);
}

export function fetchTicketById(
  id: number,
  onSlow?: (slow: boolean) => void
): Promise<Ticket> {
  return requestJson<Ticket>(`/tickets/${id}`, {}, onSlow);
}

export function updateTicketStatus(
  id: number,
  status: TicketStatus,
  onSlow?: (slow: boolean) => void
): Promise<Ticket> {
  return requestJson<Ticket>(
    `/tickets/${id}/status`,
    {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ status }),
    },
    onSlow
  );
}

export function fetchHotspots(onSlow?: (slow: boolean) => void): Promise<HotspotStats> {
  return requestJson<HotspotStats>("/stats/hotspots", {}, onSlow);
}

export { API_BASE };
