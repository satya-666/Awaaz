export type Lang = "en" | "hi";

export type TicketStatus = "open" | "in_progress" | "resolved" | "closed";

export type TicketAction =
  | "created"
  | "merged"
  | "created_possible_duplicate"
  | "needs_clarification";

export interface Ticket {
  id: number;
  transcript: string;
  language: string | null;
  category: string;
  priority: string;
  category_confidence: number;
  priority_confidence: number;
  building: string | null;
  floor: string | null;
  room: string | null;
  status: TicketStatus;
  reporter_count: number;
  possible_duplicate_of: number | null;
  duplicate_score: number | null;
  created_at: string;
  updated_at: string;
}

export interface TranscribeResponse {
  transcript: string;
  language: string;
  duration: number;
}

export interface TicketSubmitResponse {
  action: TicketAction;
  ticket: Ticket | null;
  similarity: number | null;
  message: string | null;
  transcript: string | null;
  predicted_category: string | null;
  category_confidence: number | null;
  question: string | null;
}

export interface HotspotBucket {
  building: string | null;
  category: string | null;
  ticket_count: number;
  reporter_count: number;
}

export interface HotspotStats {
  total_tickets: number;
  open_tickets: number;
  total_reports: number;
  by_building: HotspotBucket[];
  by_category: HotspotBucket[];
  by_building_category: HotspotBucket[];
}

export const CATEGORIES = [
  "water_plumbing",
  "electricity",
  "internet_wifi",
  "mess_food",
  "cleanliness",
  "hostel_room",
  "academics_admin",
  "safety_security",
  "other",
] as const;

export const PRIORITIES = ["low", "medium", "high", "urgent"] as const;

export const STATUSES: TicketStatus[] = ["open", "in_progress", "resolved", "closed"];
