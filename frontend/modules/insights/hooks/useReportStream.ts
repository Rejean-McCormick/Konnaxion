// FILE: frontend/modules/insights/hooks/useReportStream.ts
"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";

const DEFAULT_REPORTS_WS_PATH = "/ws/reports/custom";
const DEFAULT_MAX_RECONNECT_ATTEMPTS = 5;
const DEFAULT_RECONNECT_BASE_DELAY_MS = 1000;
const DEFAULT_RECONNECT_MAX_DELAY_MS = 30000;

export type ReportStreamMessage = unknown;

export interface ReportStreamState {
  status: "idle" | "connecting" | "open" | "error" | "closed";
  lastMessage?: ReportStreamMessage;
  error?: string;
}

export interface UseReportStreamOptions {
  enabled?: boolean;
  closeWhenHidden?: boolean;
  reconnect?: boolean;
  maxReconnectAttempts?: number;
  reconnectBaseDelayMs?: number;
  reconnectMaxDelayMs?: number;
  path?: string;
}

function parseMessageData(data: unknown): ReportStreamMessage {
  if (typeof data !== "string") {
    return data;
  }

  try {
    return JSON.parse(data);
  } catch {
    return data;
  }
}

function normalizeSocketBase(
  base: string,
  protocol: string,
  host: string,
): string {
  const trimmed = base.trim().replace(/\/+$/, "");

  if (!trimmed) {
    return `${protocol}//${host}`;
  }

  if (trimmed.startsWith("ws://") || trimmed.startsWith("wss://")) {
    return trimmed;
  }

  if (trimmed.startsWith("http://")) {
    return `ws://${trimmed.slice("http://".length)}`;
  }

  if (trimmed.startsWith("https://")) {
    return `wss://${trimmed.slice("https://".length)}`;
  }

  if (trimmed.startsWith("//")) {
    return `${protocol}${trimmed}`;
  }

  return `${protocol}//${trimmed}`;
}

function buildReportsSocketUrl(path: string): string | null {
  if (typeof window === "undefined") {
    return null;
  }

  const protocol = window.location.protocol === "https:" ? "wss:" : "ws:";
  const host = window.location.host;

  const normalizedPath = path.startsWith("/") ? path : `/${path}`;
  const envBase = process.env.NEXT_PUBLIC_REPORTS_WS_BASE?.trim();

  if (!envBase) {
    return `${protocol}//${host}${normalizedPath}`;
  }

  const normalizedBase = normalizeSocketBase(envBase, protocol, host);

  if (normalizedBase.endsWith(normalizedPath)) {
    return normalizedBase;
  }

  return `${normalizedBase}${normalizedPath}`;
}

/**
 * Live report stream for the Insights custom builder.
 *
 * Default behavior:
 * - connects only in the browser
 * - connects only while enabled
 * - closes while the tab is hidden
 * - reconnects with bounded exponential backoff
 *
 * Notes:
 * - The hook does not auto-send ping frames/messages.
 * - Keep one socket owner per screen; consumers should not open
 *   a second manual WebSocket for the same feature.
 */
export default function useReportStream(
  options: UseReportStreamOptions = {},
): ReportStreamState {
  const {
    enabled = true,
    closeWhenHidden = true,
    reconnect = true,
    maxReconnectAttempts = DEFAULT_MAX_RECONNECT_ATTEMPTS,
    reconnectBaseDelayMs = DEFAULT_RECONNECT_BASE_DELAY_MS,
    reconnectMaxDelayMs = DEFAULT_RECONNECT_MAX_DELAY_MS,
    path = DEFAULT_REPORTS_WS_PATH,
  } = options;

  const [state, setState] = useState<ReportStreamState>({ status: "idle" });
  const [isVisible, setIsVisible] = useState<boolean>(() => {
    if (typeof document === "undefined") {
      return true;
    }
    return document.visibilityState === "visible";
  });
  const [isOnline, setIsOnline] = useState<boolean>(() => {
    if (typeof navigator === "undefined") {
      return true;
    }
    return navigator.onLine;
  });

  const wsRef = useRef<WebSocket | null>(null);
  const reconnectTimerRef = useRef<number | null>(null);
  const reconnectAttemptsRef = useRef(0);
  const shouldConnectRef = useRef(false);
  const closedIntentionallyRef = useRef(false);

  const socketUrl = useMemo(() => buildReportsSocketUrl(path), [path]);

  const shouldConnect =
    typeof window !== "undefined" &&
    enabled &&
    isOnline &&
    (!closeWhenHidden || isVisible) &&
    Boolean(socketUrl);

  shouldConnectRef.current = shouldConnect;

  const clearReconnectTimer = useCallback(() => {
    if (reconnectTimerRef.current !== null) {
      window.clearTimeout(reconnectTimerRef.current);
      reconnectTimerRef.current = null;
    }
  }, []);

  const closeSocket = useCallback(
    (nextStatus: ReportStreamState["status"] = "idle") => {
      clearReconnectTimer();
      closedIntentionallyRef.current = true;

      const socket = wsRef.current;
      wsRef.current = null;

      if (socket) {
        socket.onopen = null;
        socket.onmessage = null;
        socket.onerror = null;
        socket.onclose = null;

        if (
          socket.readyState === WebSocket.OPEN ||
          socket.readyState === WebSocket.CONNECTING
        ) {
          try {
            socket.close(1000, "Client closed connection");
          } catch {
            // ignore close errors
          }
        }
      }

      reconnectAttemptsRef.current = 0;
      setState((prev) => ({
        ...prev,
        status: nextStatus,
        error: nextStatus === "error" ? prev.error : undefined,
      }));
    },
    [clearReconnectTimer],
  );

  const openSocket = useCallback(() => {
    if (!socketUrl || !shouldConnectRef.current) {
      return;
    }

    const existing = wsRef.current;
    if (
      existing &&
      (existing.readyState === WebSocket.OPEN ||
        existing.readyState === WebSocket.CONNECTING)
    ) {
      return;
    }

    clearReconnectTimer();
    closedIntentionallyRef.current = false;

    setState((prev) => ({
      ...prev,
      status: "connecting",
      error: undefined,
    }));

    const socket = new WebSocket(socketUrl);
    wsRef.current = socket;

    socket.onopen = () => {
      reconnectAttemptsRef.current = 0;

      setState((prev) => ({
        ...prev,
        status: "open",
        error: undefined,
      }));
    };

    socket.onmessage = (event: MessageEvent) => {
      setState((prev) => ({
        ...prev,
        lastMessage: parseMessageData(event.data),
      }));
    };

    socket.onerror = () => {
      setState((prev) => ({
        ...prev,
        status: "error",
        error: "WebSocket error",
      }));
    };

    socket.onclose = (event: CloseEvent) => {
      wsRef.current = null;

      const intentional = closedIntentionallyRef.current;
      const canReconnect =
        !intentional &&
        reconnect &&
        shouldConnectRef.current &&
        reconnectAttemptsRef.current < maxReconnectAttempts;

      if (canReconnect) {
        const attempt = reconnectAttemptsRef.current + 1;
        reconnectAttemptsRef.current = attempt;

        const delay = Math.min(
          reconnectBaseDelayMs * 2 ** (attempt - 1),
          reconnectMaxDelayMs,
        );

        setState((prev) => ({
          ...prev,
          status: "closed",
          error:
            prev.error ??
            `WebSocket closed (code ${event.code}${event.reason ? `: ${event.reason}` : ""})`,
        }));

        reconnectTimerRef.current = window.setTimeout(() => {
          reconnectTimerRef.current = null;
          if (shouldConnectRef.current) {
            openSocket();
          }
        }, delay);

        return;
      }

      setState((prev) => ({
        ...prev,
        status: shouldConnectRef.current ? "closed" : "idle",
        error:
          prev.error ??
          (intentional
            ? undefined
            : `WebSocket closed (code ${event.code}${event.reason ? `: ${event.reason}` : ""})`),
      }));
    };
  }, [
    clearReconnectTimer,
    maxReconnectAttempts,
    reconnect,
    reconnectBaseDelayMs,
    reconnectMaxDelayMs,
    socketUrl,
  ]);

  useEffect(() => {
    if (typeof window === "undefined") {
      return;
    }

    if (!("WebSocket" in window)) {
      setState({
        status: "error",
        error: "WebSocket not supported in this browser",
      });
      return;
    }

    const handleVisibilityChange = () => {
      setIsVisible(document.visibilityState === "visible");
    };

    const handleOnline = () => {
      setIsOnline(true);
    };

    const handleOffline = () => {
      setIsOnline(false);
    };

    document.addEventListener("visibilitychange", handleVisibilityChange);
    window.addEventListener("online", handleOnline);
    window.addEventListener("offline", handleOffline);

    return () => {
      document.removeEventListener("visibilitychange", handleVisibilityChange);
      window.removeEventListener("online", handleOnline);
      window.removeEventListener("offline", handleOffline);
    };
  }, []);

  useEffect(() => {
    if (!shouldConnect) {
      closeSocket("idle");
      return;
    }

    openSocket();

    return () => {
      if (!shouldConnectRef.current) {
        closeSocket("idle");
      }
    };
  }, [closeSocket, openSocket, shouldConnect]);

  useEffect(() => {
    return () => {
      closeSocket("idle");
    };
  }, [closeSocket]);

  return state;
}