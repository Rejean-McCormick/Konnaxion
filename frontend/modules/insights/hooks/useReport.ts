// FILE: frontend/modules/insights/hooks/useReport.ts
// modules/insights/hooks/useReport.ts
import { useQuery } from "@tanstack/react-query";
import { api } from "@/shared/api";

type SmartVoteResp = {
  labels: string[];
  votes: number[];
  avg_score: number[];
};

type UsageResp = {
  labels: string[];
  mau: number[];
  projects: number[];
  docs: number[];
};

type PerfResp = {
  labels: string[];
  p95_latency: number[];
  error_rate: number[];
};

type EndpointMap = {
  "smart-vote": SmartVoteResp;
  usage: UsageResp;
  perf: PerfResp;
};

type ReportScalar = string | number | boolean;
export type ReportParams = Record<
  string,
  ReportScalar | ReportScalar[] | null | undefined
>;

type NormalizedParams = Array<[key: string, value: string | string[]]>;

function normalizeParams(params?: ReportParams): NormalizedParams {
  if (!params) {
    return [];
  }

  return Object.entries(params)
    .sort(([a], [b]) => a.localeCompare(b))
    .flatMap(([key, value]): NormalizedParams => {
      if (value === undefined || value === null) {
        return [];
      }

      if (Array.isArray(value)) {
        const normalizedValues = value
          .filter((item): item is ReportScalar => item !== undefined && item !== null)
          .map((item) => String(item));

        return normalizedValues.length > 0 ? [[key, normalizedValues]] : [];
      }

      return [[key, String(value)]];
    });
}

function toAxiosParams(
  normalizedParams: NormalizedParams,
): Record<string, string | string[]> {
  return Object.fromEntries(normalizedParams);
}

export function useReport<E extends keyof EndpointMap>(
  endpoint: E,
  params?: ReportParams,
) {
  const normalizedParams = normalizeParams(params);

  return useQuery<EndpointMap[E], Error>({
    queryKey: ["report", endpoint, normalizedParams],
    staleTime: 300_000,
    retry: 1,
    queryFn: async () => {
      const response = await api.get<EndpointMap[E]>(`reports/${endpoint}`, {
        params: toAxiosParams(normalizedParams),
      });

      return response.data;
    },
  });
}