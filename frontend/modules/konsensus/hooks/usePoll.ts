// FILE: frontend/modules/konsensus/hooks/usePoll.ts
// modules/konsensus/hooks/usePoll.ts

import { useQuery } from "@tanstack/react-query";
import { api } from "@/shared/api";

/**
 * Shape of a single vote row returned by the Smart-Vote API.
 * Note: weighted_value may come back as a string (DecimalField).
 */
export interface VoteRecord {
  id: number;
  user: string;
  target_type: string;
  target_id: number;
  raw_value: number | string;
  weighted_value: number | string;
  voted_at: string;
}

interface PaginatedVotePayload {
  count?: number;
  next?: string | null;
  previous?: string | null;
  results: VoteRecord[];
}

type VotePayload = VoteRecord[] | PaginatedVotePayload;

/**
 * Mapping between a logical poll id used in the UI and
 * the backend Smart-Vote target (type + id).
 *
 * You can add more polls here later (e.g. "consultation-2025-01"…).
 */
const POLL_CONFIG = {
  current: {
    targetType: "konsensus.poll",
    targetId: 1,
    question: "Do you support rolling out the Konsensus pilot to all users?",
  },
} as const;

export type PollId = keyof typeof POLL_CONFIG;

export interface PollData {
  id: PollId;
  question: string;
  yes: number;
  no: number;
  total: number;
  /** 0–100, rounded integer */
  supportPercent: number;
}

export const DEFAULT_POLL_ID: PollId = "current";
/** Exported so pages/components can reuse the same mapping. */
export const pollConfig = POLL_CONFIG;

function isVoteRecord(value: unknown): value is VoteRecord {
  if (!value || typeof value !== "object") return false;

  const record = value as Record<string, unknown>;

  return (
    typeof record.id === "number" &&
    typeof record.user === "string" &&
    typeof record.target_type === "string" &&
    (typeof record.target_id === "number" ||
      typeof record.target_id === "string") &&
    ("raw_value" in record || "weighted_value" in record) &&
    typeof record.voted_at === "string"
  );
}

function isPaginatedVotePayload(value: unknown): value is PaginatedVotePayload {
  if (!value || typeof value !== "object") return false;

  const payload = value as Record<string, unknown>;
  return Array.isArray(payload.results);
}

/**
 * Aggregate raw vote rows into a simple yes/no poll.
 * Convention: raw_value > 0 => "yes", raw_value <= 0 => "no".
 */
function aggregateVotes(votes: VoteRecord[]): {
  yes: number;
  no: number;
  total: number;
  supportPercent: number;
} {
  let yes = 0;
  let no = 0;

  for (const vote of votes) {
    const value = Number(vote.raw_value ?? 0);

    if (Number.isNaN(value)) continue;
    if (value > 0) yes += 1;
    else no += 1;
  }

  const total = yes + no;
  const supportPercent = total > 0 ? Math.round((yes / total) * 100) : 0;

  return { yes, no, total, supportPercent };
}

function normalizeVotePayload(payload: unknown): VoteRecord[] {
  if (Array.isArray(payload)) {
    return payload.filter(isVoteRecord);
  }

  if (isPaginatedVotePayload(payload)) {
    const rows = payload.results.filter(isVoteRecord);

    // A paginated raw-votes endpoint would silently undercount the poll.
    // Fail loudly instead of showing incorrect totals.
    if (payload.next) {
      throw new Error(
        "Poll vote payload is paginated. Expose an aggregated poll endpoint or disable pagination for this filtered vote query.",
      );
    }

    return rows;
  }

  return [];
}

/**
 * Fetches a poll snapshot from the Smart-Vote backend.
 *
 * Notes:
 * - Hits kollective/votes/ (real DRF endpoint, via baseURL /api).
 * - Relies on backend filtering by target_type + target_id.
 * - Avoids client-side re-filtering of broad result sets.
 * - Disables extra React Query auto-refetches because live refresh is handled
 *   separately by useLivePoll().
 */
export function usePoll(id: PollId = DEFAULT_POLL_ID) {
  const cfg = POLL_CONFIG[id];

  return useQuery<PollData>({
    queryKey: ["poll", id],
    enabled: Boolean(cfg),
    staleTime: 60_000,
    gcTime: 5 * 60_000,
    retry: 1,
    refetchOnWindowFocus: false,
    refetchOnReconnect: false,
    queryFn: async ({ signal }) => {
      const { data } = await api.get<VotePayload>("kollective/votes/", {
        signal,
        params: {
          target_type: cfg.targetType,
          target_id: cfg.targetId,
        },
      });

      const rows = normalizeVotePayload(data);
      const { yes, no, total, supportPercent } = aggregateVotes(rows);

      return {
        id,
        question: cfg.question,
        yes,
        no,
        total,
        supportPercent,
      };
    },
  });
}