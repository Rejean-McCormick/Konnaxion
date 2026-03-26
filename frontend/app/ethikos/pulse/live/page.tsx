// FILE: frontend/app/ethikos/pulse/live/page.tsx
'use client';

/**
 * Updated implementation based on Ant Design / ProComponents plan:
 * - Keep KPI counters with sparkline charts
 * - Add live activity feed (topics, stances, arguments)
 * - Add "Open debates" table with last activity
 * - Use one refresh owner for the page
 * - Stop background refresh while the tab is hidden or offline
 */

import React from 'react';
import dayjs from 'dayjs';
import relativeTime from 'dayjs/plugin/relativeTime';
import {
  PageContainer,
  ProCard,
  ProTable,
  StatisticCard,
  type ProColumns,
} from '@ant-design/pro-components';
import {
  Alert,
  Badge,
  Button,
  Empty,
  List,
  Space,
  Switch,
  Tag,
  Tooltip,
  Typography,
} from 'antd';
import {
  ThunderboltOutlined,
  ClockCircleOutlined,
  SyncOutlined,
  FireOutlined,
  MessageOutlined,
  ProfileOutlined,
} from '@ant-design/icons';
import { useRequest } from 'ahooks';

import EthikosPageShell from '../../EthikosPageShell';
import ChartCard from '@/components/charts/ChartCard';
import { fetchPulseLiveData, type LiveCounter } from '@/services/pulse';
import { get } from '@/services/_request';

dayjs.extend(relativeTime);

const LIVE_REFRESH_INTERVAL_MS = 20_000;

/* ------------------------------------------------------------------ */
/*  Minimal API DTOs (aligned with services/pulse.ts)                  */
/* ------------------------------------------------------------------ */

type TopicStatus = 'open' | 'closed' | 'archived';

type EthikosTopicApi = {
  id: number;
  title: string;
  status: TopicStatus;
  created_at: string;
  last_activity: string;
};

type EthikosStanceApi = {
  id: number;
  topic: number;
  value: number; // −3…+3
  timestamp: string;
};

type EthikosArgumentApi = {
  id: number;
  topic: number;
  user: string;
  content: string;
  created_at: string;
};

/* ------------------------------------------------------------------ */
/*  Local data loaders                                                 */
/* ------------------------------------------------------------------ */

async function fetchRecentActivity(): Promise<FeedItem[]> {
  const [topics, stances, args] = await Promise.all([
    get<EthikosTopicApi[]>('ethikos/topics/'),
    get<EthikosStanceApi[]>('ethikos/stances/'),
    get<EthikosArgumentApi[]>('ethikos/arguments/'),
  ]);

  const topicById = new Map<number, EthikosTopicApi>(
    topics.map((t) => [t.id, t]),
  );

  const items: FeedItem[] = [
    ...topics.map<FeedItem>((t) => ({
      id: `topic-${t.id}-${t.created_at}`,
      ts: t.created_at,
      kind: 'topic',
      topicId: t.id,
      title: t.title,
      summary:
        t.status === 'open'
          ? 'New debate created'
          : `Debate status changed to ${t.status}`,
    })),
    ...stances.map<FeedItem>((s) => ({
      id: `stance-${s.id}`,
      ts: s.timestamp,
      kind: 'stance',
      topicId: s.topic,
      title: topicById.get(s.topic)?.title ?? `Topic #${s.topic}`,
      summary: `New stance submitted: ${s.value >= 0 ? '+' : ''}${s.value}`,
      extra: { value: s.value },
    })),
    ...args.map<FeedItem>((a) => ({
      id: `arg-${a.id}`,
      ts: a.created_at,
      kind: 'argument',
      topicId: a.topic,
      title: topicById.get(a.topic)?.title ?? `Topic #${a.topic}`,
      summary: `${a.user} commented: ${truncate(a.content, 120)}`,
    })),
  ];

  return items
    .sort((a, b) => dayjs(b.ts).valueOf() - dayjs(a.ts).valueOf())
    .slice(0, 20);
}

async function fetchOpenTopics(): Promise<EthikosTopicApi[]> {
  const topics = await get<EthikosTopicApi[]>('ethikos/topics/');
  return topics
    .filter((t) => t.status === 'open')
    .sort(
      (a, b) =>
        dayjs(b.last_activity).valueOf() - dayjs(a.last_activity).valueOf(),
    );
}

/* ------------------------------------------------------------------ */
/*  Types & helpers                                                    */
/* ------------------------------------------------------------------ */

type FeedItem =
  | {
      id: string;
      ts: string;
      kind: 'topic';
      topicId: number;
      title: string;
      summary: string;
    }
  | {
      id: string;
      ts: string;
      kind: 'stance';
      topicId: number;
      title: string;
      summary: string;
      extra: { value: number };
    }
  | {
      id: string;
      ts: string;
      kind: 'argument';
      topicId: number;
      title: string;
      summary: string;
    };

function truncate(s: string, n = 100) {
  return s.length > n ? `${s.slice(0, n - 1)}…` : s;
}

function usePageActivity() {
  const [isVisible, setIsVisible] = React.useState<boolean>(() => {
    if (typeof document === 'undefined') return true;
    return document.visibilityState === 'visible';
  });

  const [isOnline, setIsOnline] = React.useState<boolean>(() => {
    if (typeof navigator === 'undefined') return true;
    return navigator.onLine;
  });

  React.useEffect(() => {
    if (typeof document === 'undefined' || typeof window === 'undefined') {
      return;
    }

    const onVisibilityChange = () => {
      setIsVisible(document.visibilityState === 'visible');
    };

    const onOnline = () => setIsOnline(true);
    const onOffline = () => setIsOnline(false);

    document.addEventListener('visibilitychange', onVisibilityChange);
    window.addEventListener('online', onOnline);
    window.addEventListener('offline', onOffline);

    return () => {
      document.removeEventListener('visibilitychange', onVisibilityChange);
      window.removeEventListener('online', onOnline);
      window.removeEventListener('offline', onOffline);
    };
  }, []);

  return { isVisible, isOnline };
}

/* ------------------------------------------------------------------ */
/*  Main component                                                     */
/* ------------------------------------------------------------------ */

export default function PulseLive(): JSX.Element {
  const [autoRefresh, setAutoRefresh] = React.useState(true);
  const [lastUpdated, setLastUpdated] = React.useState<string | null>(null);
  const { isVisible, isOnline } = usePageActivity();

  const liveReq = useRequest<{ counters: LiveCounter[] }, []>(
    fetchPulseLiveData,
    {
      manual: true,
    },
  );

  const feedReq = useRequest<FeedItem[], []>(fetchRecentActivity, {
    manual: true,
  });

  const openReq = useRequest<EthikosTopicApi[], []>(fetchOpenTopics, {
    manual: true,
  });

  const refreshAll = React.useCallback(async () => {
    await Promise.allSettled([
      liveReq.runAsync(),
      feedReq.runAsync(),
      openReq.runAsync(),
    ]);
    setLastUpdated(dayjs().format('HH:mm:ss'));
  }, [feedReq, liveReq, openReq]);

  React.useEffect(() => {
    void refreshAll();
  }, [refreshAll]);

  React.useEffect(() => {
    if (!autoRefresh || !isVisible || !isOnline) {
      return;
    }

    const timer = window.setInterval(() => {
      void refreshAll();
    }, LIVE_REFRESH_INTERVAL_MS);

    return () => {
      window.clearInterval(timer);
    };
  }, [autoRefresh, isOnline, isVisible, refreshAll]);

  React.useEffect(() => {
    if (autoRefresh && isVisible && isOnline) {
      void refreshAll();
    }
  }, [autoRefresh, isVisible, isOnline, refreshAll]);

  const counters = liveReq.data?.counters ?? [];
  const pageLoading =
    (liveReq.loading || feedReq.loading || openReq.loading) &&
    !counters.length &&
    !feedReq.data &&
    !openReq.data;

  const openColumns = React.useMemo<ProColumns<EthikosTopicApi>[]>(() => {
    return [
      {
        title: 'Debate',
        dataIndex: 'title',
        ellipsis: true,
        render: (dom, row) => (
          <Space size="small">
            <FireOutlined />
            <a href={`/ethikos/deliberate/${row.id}`}>{dom}</a>
          </Space>
        ),
      },
      {
        title: 'Status',
        dataIndex: 'status',
        width: 120,
        render: (_, row) =>
          row.status === 'open' ? (
            <Tag color="green">Open</Tag>
          ) : (
            <Tag>{row.status}</Tag>
          ),
      },
      {
        title: 'Last activity',
        dataIndex: 'last_activity',
        width: 180,
        render: (_, row) => (
          <Tooltip title={dayjs(row.last_activity).format('YYYY-MM-DD HH:mm')}>
            {dayjs(row.last_activity).fromNow()}
          </Tooltip>
        ),
      },
      {
        title: 'Created',
        dataIndex: 'created_at',
        width: 160,
        render: (_, row) => (
          <Tooltip title={dayjs(row.created_at).format('YYYY-MM-DD HH:mm')}>
            {dayjs(row.created_at).fromNow()}
          </Tooltip>
        ),
      },
    ];
  }, []);

  const secondaryActions = (
    <Space>
      {lastUpdated && (
        <Badge
          count={
            <Tooltip title={`Last refreshed at ${lastUpdated}`}>
              <ClockCircleOutlined style={{ color: '#52c41a' }} />
            </Tooltip>
          }
        />
      )}
      <Space size="small" align="center">
        <ThunderboltOutlined />
        <span>Auto-refresh</span>
        <Switch checked={autoRefresh} onChange={setAutoRefresh} size="small" />
      </Space>
      <Button
        icon={<SyncOutlined />}
        onClick={() => void refreshAll()}
        size="small"
        loading={liveReq.loading || feedReq.loading || openReq.loading}
      >
        Refresh
      </Button>
    </Space>
  );

  const primaryAction = (
    <Button href="/ethikos/pulse/trends" type="primary">
      View opinion trends
    </Button>
  );

  const liveDescription = autoRefresh
    ? isOnline
      ? isVisible
        ? `This page auto-refreshes every ${LIVE_REFRESH_INTERVAL_MS / 1000} seconds while the tab is visible.`
        : 'Auto-refresh is paused while this tab is hidden.'
      : 'Auto-refresh is paused while the browser is offline.'
    : 'Auto-refresh is disabled. Use manual Refresh if needed.';

  return (
    <EthikosPageShell
      title="Pulse · Live participation"
      sectionLabel="Pulse"
      subtitle="Real-time counters, latest activity, and currently open debates."
      primaryAction={primaryAction}
      secondaryActions={secondaryActions}
    >
      <PageContainer ghost loading={pageLoading}>
        <Alert
          type="info"
          showIcon
          style={{ marginBottom: 16 }}
          message="Live view"
          description={liveDescription}
        />

        <ProCard gutter={16} wrap>
          {counters.map((c) => {
            const trend = c.trend ?? 0;
            return (
              <StatisticCard
                key={c.label}
                colSpan={{ xs: 24, sm: 12, md: 12, lg: 6 }}
                statistic={{
                  title: (
                    <Space>
                      {c.label}
                      <Badge
                        status={
                          trend > 0 ? 'success' : trend < 0 ? 'error' : 'default'
                        }
                      />
                    </Space>
                  ),
                  value: c.value,
                  precision: 0,
                }}
                chart={
                  <ChartCard
                    type="line"
                    height={50}
                    data={c.history.map(({ ts, value }) => ({
                      x: ts,
                      y: value,
                    }))}
                  />
                }
              />
            );
          })}
        </ProCard>

        <ProCard gutter={[16, 16]} wrap style={{ marginTop: 16 }}>
          <ProCard
            colSpan={{ xs: 24, xl: 16 }}
            title={
              <Space>
                <MessageOutlined />
                <span>Live activity</span>
              </Space>
            }
            extra={
              <Typography.Text type="secondary">
                Latest 20 items across debates, stances, and comments
              </Typography.Text>
            }
            loading={feedReq.loading && !feedReq.data}
          >
            {feedReq.data && feedReq.data.length === 0 ? (
              <Empty description="No recent activity yet" />
            ) : (
              <List
                itemLayout="horizontal"
                dataSource={feedReq.data ?? []}
                renderItem={(item) => (
                  <List.Item key={item.id}>
                    <List.Item.Meta
                      avatar={
                        item.kind === 'topic' ? (
                          <ProfileOutlined />
                        ) : item.kind === 'stance' ? (
                          <Tag color={item.extra.value >= 0 ? 'green' : 'red'}>
                            {item.extra.value >= 0 ? '+' : ''}
                            {item.extra.value}
                          </Tag>
                        ) : (
                          <MessageOutlined />
                        )
                      }
                      title={
                        <Space size="small" wrap>
                          <a href={`/ethikos/deliberate/${item.topicId}`}>
                            {item.title}
                          </a>
                          <Tag
                            color={
                              item.kind === 'topic'
                                ? 'blue'
                                : item.kind === 'stance'
                                  ? 'purple'
                                  : 'cyan'
                            }
                          >
                            {item.kind}
                          </Tag>
                        </Space>
                      }
                      description={
                        <Space size="small" wrap>
                          <span>{item.summary}</span>
                          <Typography.Text type="secondary">
                            · {dayjs(item.ts).fromNow()}
                          </Typography.Text>
                        </Space>
                      }
                    />
                  </List.Item>
                )}
              />
            )}
          </ProCard>

          <ProCard
            colSpan={{ xs: 24, xl: 8 }}
            title={
              <Space>
                <FireOutlined />
                <span>Open debates</span>
              </Space>
            }
            loading={openReq.loading && !openReq.data}
          >
            {openReq.data && openReq.data.length === 0 ? (
              <Empty description="No open debates at the moment" />
            ) : (
              <ProTable<EthikosTopicApi>
                rowKey="id"
                columns={openColumns}
                dataSource={openReq.data ?? []}
                pagination={{ pageSize: 6 }}
                search={false}
                size="small"
                toolBarRender={false}
              />
            )}
          </ProCard>
        </ProCard>
      </PageContainer>
    </EthikosPageShell>
  );
}