// FILE: frontend/modules/insights/pages/CustomBuilderPage.tsx
"use client";

import { useEffect, useMemo, useState } from "react";
import dayjs from "dayjs";

import MainLayout from "@/shared/layout/MainLayout";
import TimeRangePicker from "../components/TimeRangePicker";
import useReportStream from "../hooks/useReportStream";

type Range = [dayjs.Dayjs, dayjs.Dayjs];

type BuilderMetric = "smart-vote" | "usage" | "perf";
type BuilderGroupBy = "day" | "week";

interface BuilderState {
  metric: BuilderMetric;
  groupBy: BuilderGroupBy;
  includeRaw: boolean;
  range: Range;
}

interface StreamMessage {
  ts: string;
  direction: "in" | "out";
  payload: unknown;
}

export default function CustomBuilderPage() {
  const stream = useReportStream();

  const [builder, setBuilder] = useState<BuilderState>({
    metric: "smart-vote",
    groupBy: "day",
    includeRaw: false,
    range: [dayjs().subtract(7, "day"), dayjs()],
  });

  const [messages, setMessages] = useState<StreamMessage[]>([]);
  const [copyFeedback, setCopyFeedback] = useState<string | null>(null);

  useEffect(() => {
    if (stream.lastMessage === undefined) {
      return;
    }

    setMessages((prev) => [
      {
        ts: new Date().toISOString(),
        direction: "in",
        payload: stream.lastMessage,
      },
      ...prev,
    ]);
  }, [stream.lastMessage]);

  const payload = useMemo(
    () => ({
      kind: "custom-report-query",
      metric: builder.metric,
      group_by: builder.groupBy,
      include_raw_samples: builder.includeRaw,
      range: {
        from: builder.range[0].toISOString(),
        to: builder.range[1].toISOString(),
      },
    }),
    [builder],
  );

  const handleCopyPayload = async () => {
    const json = JSON.stringify(payload, null, 2);

    try {
      if (
        typeof navigator !== "undefined" &&
        navigator.clipboard &&
        typeof navigator.clipboard.writeText === "function"
      ) {
        await navigator.clipboard.writeText(json);
      }

      setMessages((prev) => [
        {
          ts: new Date().toISOString(),
          direction: "out",
          payload,
        },
        ...prev,
      ]);
      setCopyFeedback("Payload copied.");
    } catch {
      setCopyFeedback("Unable to copy payload.");
    }
  };

  const statusLabel =
    stream.status === "idle"
      ? "Idle"
      : stream.status === "connecting"
        ? "Connecting…"
        : stream.status === "open"
          ? "Connected"
          : stream.status === "closed"
            ? "Closed"
            : "Error";

  const statusDotClass =
    stream.status === "open"
      ? "bg-green-500"
      : stream.status === "error"
        ? "bg-red-500"
        : stream.status === "connecting"
          ? "bg-yellow-400"
          : "bg-gray-300";

  return (
    <MainLayout>
      <div className="mb-6 flex items-center justify-between">
        <h1 className="text-xl font-semibold">Custom report builder</h1>
        <div className="flex items-center gap-2 text-sm text-gray-500">
          <span
            className={`inline-block h-2 w-2 rounded-full ${statusDotClass}`}
          />
          <span>{statusLabel}</span>
        </div>
      </div>

      <p className="mb-6 text-sm text-gray-600">
        Define an Insights query and preview the message envelope used for the
        live reports stream.
      </p>

      {stream.error && (
        <div className="mb-4 rounded border border-red-200 bg-red-50 px-4 py-2 text-sm text-red-700">
          {stream.error}
        </div>
      )}

      {copyFeedback && (
        <div className="mb-4 rounded border border-blue-200 bg-blue-50 px-4 py-2 text-sm text-blue-700">
          {copyFeedback}
        </div>
      )}

      <div className="grid gap-8 lg:grid-cols-3">
        <div className="space-y-4 lg:col-span-2">
          <section>
            <h2 className="mb-3 text-sm font-semibold uppercase tracking-wide text-gray-600">
              Query definition
            </h2>

            <div className="mb-4">
              <label className="mb-1 block text-xs font-medium text-gray-600">
                Time range
              </label>
              <TimeRangePicker
                value={builder.range}
                onChange={(range) =>
                  setBuilder((prev) => ({
                    ...prev,
                    range,
                  }))
                }
              />
            </div>

            <div className="mb-4 grid gap-4 md:grid-cols-3">
              <div>
                <label className="mb-1 block text-xs font-medium text-gray-600">
                  Metric
                </label>
                <select
                  className="w-full rounded border border-gray-300 px-2 py-1 text-sm"
                  value={builder.metric}
                  onChange={(e) =>
                    setBuilder((prev) => ({
                      ...prev,
                      metric: e.target.value as BuilderMetric,
                    }))
                  }
                >
                  <option value="smart-vote">Smart Vote</option>
                  <option value="usage">Usage</option>
                  <option value="perf">API performance</option>
                </select>
              </div>

              <div>
                <label className="mb-1 block text-xs font-medium text-gray-600">
                  Grouping
                </label>
                <select
                  className="w-full rounded border border-gray-300 px-2 py-1 text-sm"
                  value={builder.groupBy}
                  onChange={(e) =>
                    setBuilder((prev) => ({
                      ...prev,
                      groupBy: e.target.value as BuilderGroupBy,
                    }))
                  }
                >
                  <option value="day">By day</option>
                  <option value="week">By week</option>
                </select>
              </div>

              <div className="flex items-center gap-2 pt-5">
                <input
                  id="include-raw"
                  type="checkbox"
                  className="h-4 w-4"
                  checked={builder.includeRaw}
                  onChange={(e) =>
                    setBuilder((prev) => ({
                      ...prev,
                      includeRaw: e.target.checked,
                    }))
                  }
                />
                <label
                  htmlFor="include-raw"
                  className="text-xs font-medium text-gray-600"
                >
                  Include raw samples
                </label>
              </div>
            </div>

            <button
              type="button"
              onClick={handleCopyPayload}
              className="rounded bg-blue-600 px-4 py-2 text-sm font-semibold text-white hover:bg-blue-700"
            >
              Copy payload JSON
            </button>
          </section>
        </div>

        <div className="space-y-4">
          <section>
            <h2 className="mb-2 text-sm font-semibold uppercase tracking-wide text-gray-600">
              Payload preview
            </h2>
            <pre className="max-h-64 overflow-auto rounded bg-gray-50 p-3 text-xs">
              {JSON.stringify(payload, null, 2)}
            </pre>
          </section>

          <section>
            <h2 className="mb-2 text-sm font-semibold uppercase tracking-wide text-gray-600">
              Live stream (debug)
            </h2>
            {messages.length === 0 ? (
              <p className="text-xs text-gray-500">
                No messages yet. Incoming stream events and copied payload
                snapshots will appear here.
              </p>
            ) : (
              <ul className="max-h-64 space-y-2 overflow-auto rounded border border-gray-200 bg-white p-2 text-xs">
                {messages.map((msg, idx) => (
                  <li key={`${msg.ts}-${idx}`}>
                    <div className="mb-1 flex items-center justify-between">
                      <span className="font-mono text-[11px] text-gray-500">
                        {msg.ts}
                      </span>
                      <span className="rounded bg-gray-100 px-1 py-0.5 text-[10px] uppercase text-gray-600">
                        {msg.direction === "out" ? "Queued" : "Received"}
                      </span>
                    </div>
                    <pre className="overflow-auto rounded bg-gray-50 p-2">
                      {JSON.stringify(msg.payload, null, 2)}
                    </pre>
                  </li>
                ))}
              </ul>
            )}
          </section>
        </div>
      </div>
    </MainLayout>
  );
}