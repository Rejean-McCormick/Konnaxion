// FILE: frontend/modules/konsensus/hooks/useLivePoll.ts
// modules/konsensus/hooks/useLivePoll.ts
"use client";

import { useEffect } from "react";
import { useQueryClient } from "@tanstack/react-query";
import type { PollId } from "./usePoll";

const DEFAULT_POLL_INTERVAL_MS = 30_000;
const MIN_POLL_INTERVAL_MS = 15_000;

/**
 * Lightweight "live" layer for Konsensus polls.
 *
 * This hook keeps the existing "invalidate React Query to refetch" design,
 * but avoids unnecessary background traffic by:
 * - polling only while the tab is visible and focused
 * - pausing while the browser is offline
 * - preventing overlapping refetches
 * - clamping very aggressive polling intervals to a safer minimum
 * - triggering a one-off refresh when the user returns to the tab
 */
export default function useLivePoll(
  id: PollId,
  intervalMs = DEFAULT_POLL_INTERVAL_MS,
): void {
  const queryClient = useQueryClient();

  useEffect(() => {
    if (!id) return;

    const queryKey = ["poll", id] as const;
    const effectiveIntervalMs = Math.max(
      MIN_POLL_INTERVAL_MS,
      Number.isFinite(intervalMs) ? intervalMs : DEFAULT_POLL_INTERVAL_MS,
    );

    let timeoutId: number | null = null;
    let stopped = false;

    const clearScheduledPoll = () => {
      if (timeoutId !== null) {
        window.clearTimeout(timeoutId);
        timeoutId = null;
      }
    };

    const isDocumentVisible = () =>
      typeof document === "undefined" || document.visibilityState === "visible";

    const isWindowFocused = () =>
      typeof document === "undefined" || document.hasFocus();

    const isOnline = () =>
      typeof navigator === "undefined" || navigator.onLine !== false;

    const shouldPoll = () =>
      Boolean(id) && isDocumentVisible() && isWindowFocused() && isOnline();

    const refreshPoll = async () => {
      if (stopped || !shouldPoll()) return;

      const alreadyFetching = queryClient.isFetching({ queryKey }) > 0;
      if (alreadyFetching) return;

      await queryClient.invalidateQueries({
        queryKey,
        refetchType: "active",
      });
    };

    const scheduleNextPoll = (delayMs = effectiveIntervalMs) => {
      clearScheduledPoll();

      if (stopped || !shouldPoll()) return;

      timeoutId = window.setTimeout(async () => {
        await refreshPoll();
        scheduleNextPoll(effectiveIntervalMs);
      }, delayMs);
    };

    const pausePolling = () => {
      clearScheduledPoll();
    };

    const resumePolling = () => {
      if (!shouldPoll()) {
        pausePolling();
        return;
      }

      void refreshPoll();
      scheduleNextPoll(effectiveIntervalMs);
    };

    const handleVisibilityChange = () => {
      if (shouldPoll()) {
        resumePolling();
      } else {
        pausePolling();
      }
    };

    const handleFocus = () => {
      resumePolling();
    };

    const handleBlur = () => {
      pausePolling();
    };

    const handleOnline = () => {
      resumePolling();
    };

    const handleOffline = () => {
      pausePolling();
    };

    scheduleNextPoll(effectiveIntervalMs);

    document.addEventListener("visibilitychange", handleVisibilityChange);
    window.addEventListener("focus", handleFocus);
    window.addEventListener("blur", handleBlur);
    window.addEventListener("online", handleOnline);
    window.addEventListener("offline", handleOffline);

    return () => {
      stopped = true;
      clearScheduledPoll();

      document.removeEventListener("visibilitychange", handleVisibilityChange);
      window.removeEventListener("focus", handleFocus);
      window.removeEventListener("blur", handleBlur);
      window.removeEventListener("online", handleOnline);
      window.removeEventListener("offline", handleOffline);
    };
  }, [id, intervalMs, queryClient]);
}