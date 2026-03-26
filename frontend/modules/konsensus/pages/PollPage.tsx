// FILE: frontend/modules/konsensus/pages/PollPage.tsx
// modules/konsensus/pages/PollPage.tsx
"use client";

import React, { useCallback, useEffect, useMemo, useState } from "react";
import {
  Alert,
  Button,
  Card,
  Space,
  Spin,
  Switch,
  Tag,
  Typography,
  message,
} from "antd";
import { ReloadOutlined } from "@ant-design/icons";
import { useQueryClient } from "@tanstack/react-query";
import { api } from "@/shared/api";
import { usePoll, DEFAULT_POLL_ID, pollConfig } from "../hooks/usePoll";
import useLivePoll from "../hooks/useLivePoll";
import VoteButtons from "../components/VoteButtons";
import PollBarChart from "../components/PollBarChart";

const LIVE_REFRESH_INTERVAL_MS = 30_000;

export default function PollPage() {
  const pollId = DEFAULT_POLL_ID;
  const cfg = pollConfig[pollId];
  const queryClient = useQueryClient();
  const [messageApi, contextHolder] = message.useMessage();

  const [autoRefreshEnabled, setAutoRefreshEnabled] = useState(false);
  const [isPageVisible, setIsPageVisible] = useState(true);
  const [isWindowFocused, setIsWindowFocused] = useState(true);

  const {
    data: poll,
    isLoading,
    isFetching,
    isError,
    error,
  } = usePoll(pollId);

  const refreshPoll = useCallback(async () => {
    await queryClient.invalidateQueries({ queryKey: ["poll", pollId] });
  }, [pollId, queryClient]);

  useEffect(() => {
    if (typeof document === "undefined" || typeof window === "undefined") {
      return;
    }

    const handleVisibilityChange = () => {
      setIsPageVisible(document.visibilityState === "visible");
    };

    const handleFocus = () => {
      setIsWindowFocused(true);
    };

    const handleBlur = () => {
      setIsWindowFocused(false);
    };

    handleVisibilityChange();
    setIsWindowFocused(
      typeof document.hasFocus === "function" ? document.hasFocus() : true,
    );

    document.addEventListener("visibilitychange", handleVisibilityChange);
    window.addEventListener("focus", handleFocus);
    window.addEventListener("blur", handleBlur);

    return () => {
      document.removeEventListener("visibilitychange", handleVisibilityChange);
      window.removeEventListener("focus", handleFocus);
      window.removeEventListener("blur", handleBlur);
    };
  }, []);

  const liveRefreshAllowed =
    autoRefreshEnabled && isPageVisible && isWindowFocused;

  useLivePoll(pollId, LIVE_REFRESH_INTERVAL_MS, {
    enabled: liveRefreshAllowed,
    pauseWhenHidden: true,
    pauseWhenOffline: true,
  });

  useEffect(() => {
    if (!isPageVisible || !isWindowFocused) return;
    void refreshPoll();
  }, [isPageVisible, isWindowFocused, refreshPoll]);

  const handleManualRefresh = async () => {
    try {
      await refreshPoll();
    } catch (e) {
      // eslint-disable-next-line no-console
      console.error("Manual poll refresh failed", e);
      messageApi.error("Unable to refresh the poll right now.");
    }
  };

  const handleVote = async (option: string) => {
    if (!cfg) {
      messageApi.error("Poll configuration is missing.");
      return;
    }

    const normalized = option.trim().toLowerCase();
    if (normalized !== "yes" && normalized !== "no") {
      messageApi.error("Unsupported vote option.");
      return;
    }

    const rawValue = normalized === "yes" ? 1 : -1;

    try {
      await api.post("kollective/votes/", {
        target_type: cfg.targetType,
        target_id: cfg.targetId,
        raw_value: rawValue,
        weighted_value: rawValue,
      });

      await refreshPoll();
      messageApi.success("Your vote has been recorded.");
    } catch (e) {
      // eslint-disable-next-line no-console
      console.error("Vote submission failed", e);
      messageApi.error("Unable to record your vote. Please try again.");
    }
  };

  const liveStatusLabel = useMemo(() => {
    if (liveRefreshAllowed) {
      return `Auto-refresh on (${LIVE_REFRESH_INTERVAL_MS / 1000}s)`;
    }
    if (autoRefreshEnabled && !isPageVisible) {
      return "Paused while tab is hidden";
    }
    if (autoRefreshEnabled && !isWindowFocused) {
      return "Paused while window is unfocused";
    }
    return "Auto-refresh off";
  }, [
    autoRefreshEnabled,
    isPageVisible,
    isWindowFocused,
    liveRefreshAllowed,
  ]);

  if (!cfg) {
    return (
      <>
        {contextHolder}
        <Alert
          message="Poll configuration is missing."
          type="error"
          showIcon
        />
      </>
    );
  }

  if (isLoading) {
    return (
      <>
        {contextHolder}
        <div className="flex min-h-[200px] items-center justify-center">
          <Spin />
        </div>
      </>
    );
  }

  if (isError) {
    return (
      <>
        {contextHolder}
        <Alert
          message={
            (error as Error)?.message || "Failed to load the current poll."
          }
          type="error"
          showIcon
        />
      </>
    );
  }

  if (!poll) {
    return (
      <>
        {contextHolder}
        <Alert message="No poll data is available." type="info" showIcon />
      </>
    );
  }

  return (
    <>
      {contextHolder}

      <div className="container mx-auto py-8">
        <Card
          title="Current Konsensus Poll"
          extra={
            <Space size="middle" wrap>
              <Tag>{liveStatusLabel}</Tag>
              <Space size="small">
                <Typography.Text>Live refresh</Typography.Text>
                <Switch
                  checked={autoRefreshEnabled}
                  onChange={setAutoRefreshEnabled}
                />
              </Space>
              <Button
                icon={<ReloadOutlined />}
                onClick={handleManualRefresh}
                loading={isFetching}
              >
                Refresh
              </Button>
            </Space>
          }
        >
          <h1 className="mb-4 text-xl font-semibold">{poll.question}</h1>

          <div className="mb-4 flex flex-wrap items-baseline gap-4">
            <span>Yes: {poll.yes}</span>
            <span>No: {poll.no}</span>
            <span>Total: {poll.total}</span>
            <span>Support: {poll.supportPercent}%</span>
          </div>

          <div className="mb-6 max-w-md">
            <PollBarChart labels={["Yes", "No"]} votes={[poll.yes, poll.no]} />
          </div>

          <VoteButtons
            pollId={pollId}
            options={["yes", "no"]}
            onVote={handleVote}
          />
        </Card>
      </div>
    </>
  );
}