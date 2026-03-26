// FILE: frontend/app/ethikos/deliberate/elite/page.tsx
// app/ethikos/deliberate/elite/page.tsx
'use client';

import React from 'react';
import Link from 'next/link';
import { useRouter } from 'next/navigation';
import {
  PageContainer,
  ProCard,
  ProTable,
  StatisticCard,
  ModalForm,
  ProFormText,
  ProFormSelect,
  type ProColumns,
} from '@ant-design/pro-components';
import {
  Alert,
  Button,
  Drawer,
  Empty,
  Space,
  Tag,
  Tooltip,
  message as antdMessage,
} from 'antd';
import {
  PlusOutlined,
  ReloadOutlined,
  FireOutlined,
  ReadOutlined,
} from '@ant-design/icons';
import { useRequest } from 'ahooks';
import dayjs from 'dayjs';
import relativeTime from 'dayjs/plugin/relativeTime';

import EthikosPageShell from '../../EthikosPageShell';
import {
  fetchEliteTopics,
  createEliteTopic,
  fetchTopicPreview,
} from '@/services/deliberate';
import type { Topic } from '@/types';

dayjs.extend(relativeTime);

/* ------------------------------------------------------------------ */
/*  Types                                                             */
/* ------------------------------------------------------------------ */

interface TopicRow extends Topic {
  createdAt: string;
  lastActivity: string;
  hot: boolean;
  stanceCount: number;
}

type TopicPreview = {
  id: string;
  title: string;
  category: string;
  createdAt: string;
  latest: Array<{ id: string; author: string; body: string }>;
};

/* ------------------------------------------------------------------ */
/*  Service wrapper (type-safe)                                       */
/* ------------------------------------------------------------------ */
/**
 * The backend payload does not always guarantee `stanceCount`.
 * Normalize to the exact shape expected by the page.
 */
const useEliteService = () =>
  React.useCallback(async (): Promise<{ list: TopicRow[] }> => {
    const res = await fetchEliteTopics();

    const list = (res?.list ?? []).map((t: Partial<TopicRow>) => ({
      ...(t as TopicRow),
      stanceCount: typeof t.stanceCount === 'number' ? t.stanceCount : 0,
    })) as TopicRow[];

    return { list };
  }, []);

/* ------------------------------------------------------------------ */
/*  Main component                                                    */
/* ------------------------------------------------------------------ */

export default function EliteAgora(): JSX.Element {
  const router = useRouter();

  /* ---------- data ---------- */
  const eliteService = useEliteService();
  const { data, loading, refresh } = useRequest<{ list: TopicRow[] }, []>(
    eliteService,
  );

  /* ---------- drawer state ---------- */
  const [previewId, setPreviewId] = React.useState<string | null>(null);

  const {
    data: preview,
    loading: previewLoading,
    run: loadPreview,
  } = useRequest<TopicPreview, [string]>(fetchTopicPreview, {
    manual: true,
  });

  /* ---------- actions ---------- */
  const openPreview = React.useCallback(
    (row: TopicRow) => {
      setPreviewId(row.id);
      loadPreview(row.id);
    },
    [loadPreview],
  );

  const closePreview = React.useCallback(() => {
    setPreviewId(null);
  }, []);

  const goToThread = React.useCallback(() => {
    if (!preview?.id) return;
    router.push(`/ethikos/deliberate/${preview.id}`);
  }, [preview?.id, router]);

  /* ---------- KPI header ---------- */
  const headerStats = React.useMemo(
    () => [
      { label: 'Open topics', value: data?.list.length ?? 0 },
      {
        label: 'Avg stances / topic',
        value: data?.list?.length
          ? Math.round(
              data.list.reduce(
                (sum: number, t: TopicRow) => sum + (t.stanceCount ?? 0),
                0,
              ) / data.list.length,
            )
          : 0,
      },
      {
        label: 'Hot topics',
        value: (data?.list ?? []).filter((t: TopicRow) => t.hot).length,
      },
    ],
    [data],
  );

  /* ---------- category filters ---------- */
  const categoryFilters = React.useMemo(
    () =>
      Array.from(
        new Set(
          (data?.list ?? [])
            .map((t: TopicRow) => t.category)
            .filter(Boolean),
        ),
      ).map((category) => ({
        text: String(category),
        value: String(category),
      })),
    [data?.list],
  );

  /* ---------- columns ---------- */
  const columns: ProColumns<TopicRow>[] = React.useMemo(
    () => [
      {
        title: 'Title',
        dataIndex: 'title',
        render: (_dom: React.ReactNode, row: TopicRow) => (
          <button
            type="button"
            onClick={() => openPreview(row)}
            style={{
              background: 'none',
              border: 0,
              padding: 0,
              color: '#1677ff',
              cursor: 'pointer',
              textAlign: 'left',
            }}
          >
            {row.title}
          </button>
        ),
      },
      {
        title: 'Category',
        dataIndex: 'category',
        filters: categoryFilters,
        onFilter: (value, record) => String(record.category) === String(value),
        render: (_dom: React.ReactNode, row: TopicRow) => (
          <Tag color="geekblue">{row.category}</Tag>
        ),
      },
      {
        title: 'Stances',
        dataIndex: 'stanceCount',
        sorter: (a, b) => (a.stanceCount ?? 0) - (b.stanceCount ?? 0),
        align: 'right',
      },
      {
        title: 'Last activity',
        dataIndex: 'lastActivity',
        render: (_dom: React.ReactNode, row: TopicRow) =>
          dayjs(row.lastActivity).fromNow(),
      },
      {
        title: '',
        dataIndex: 'hot',
        width: 60,
        render: (_dom: React.ReactNode, row: TopicRow) =>
          row.hot ? (
            <Tooltip title="Trending">
              <FireOutlined style={{ color: '#fa541c' }} />
            </Tooltip>
          ) : null,
      },
    ],
    [categoryFilters, openPreview],
  );

  /* ---------- render ---------- */
  return (
    <EthikosPageShell
      title="Deliberate · Elite Agora"
      metaTitle="Deliberate · Elite Agora"
      subtitle={
        <span>
          Expert-only structured debates in Korum that use the −3…+3 stance
          scale and Ekoh expert quorum rules before surfacing aggregated
          results.
        </span>
      }
      primaryAction={
        <Link href="/ethikos/deliberate/guidelines" prefetch={false}>
          <Button icon={<ReadOutlined />}>Participation guidelines</Button>
        </Link>
      }
    >
      <PageContainer
        ghost
        loading={loading}
        extra={
          <Space>
            <Button
              icon={<ReloadOutlined />}
              onClick={() => void refresh()}
              type="text"
              title="Refresh list"
              disabled={loading}
            />
            <NewTopicButton onCreated={() => void refresh()} />
          </Space>
        }
      >
        <ProCard ghost style={{ marginBottom: 16 }}>
          <Alert
            type="info"
            showIcon
            message="Elite agora – expert-only debates"
            description={
              <>
                <div>
                  Stances use the seven-level nuance scale from −3 (“strongly
                  against”) to +3 (“strongly for”), with 0 as neutral.
                </div>
                <div>
                  Aggregated results are only surfaced once at least 12 distinct
                  experts have contributed on a topic (Ekoh &gt; 75th percentile
                  in their domain).
                </div>
              </>
            }
          />
        </ProCard>

        <ProCard gutter={16} wrap style={{ marginBottom: 16 }}>
          {headerStats.map((kpi) => (
            <StatisticCard
              key={kpi.label}
              colSpan={{ xs: 24, sm: 8 }}
              statistic={{ title: kpi.label, value: kpi.value }}
            />
          ))}
        </ProCard>

        <ProTable<TopicRow>
          rowKey="id"
          columns={columns}
          dataSource={data?.list}
          search={{ labelWidth: 90, filterType: 'light' }}
          pagination={{ pageSize: 10 }}
          options={false}
        />

        <Drawer
          width={520}
          open={!!previewId}
          onClose={closePreview}
          title={preview?.title || 'Preview'}
          destroyOnClose
        >
          {previewLoading ? (
            <Empty description="Loading…" />
          ) : preview ? (
            <>
              <p>
                <strong>Category:</strong> {preview.category}
              </p>
              <p>
                <strong>Opened:</strong>{' '}
                {dayjs(preview.createdAt).format('YYYY-MM-DD HH:mm')}
              </p>
              <h4>Latest statements</h4>
              <ul>
                {preview.latest.map((statement) => (
                  <li key={statement.id}>
                    <em>{statement.author}</em> — {statement.body}
                  </li>
                ))}
              </ul>
              <Button type="primary" onClick={goToThread}>
                Go to thread →
              </Button>
            </>
          ) : (
            <Empty />
          )}
        </Drawer>
      </PageContainer>
    </EthikosPageShell>
  );
}

/* ------------------------------------------------------------------ */
/*  New Topic modal                                                   */
/* ------------------------------------------------------------------ */

function NewTopicButton({ onCreated }: { onCreated: () => void }) {
  const [visible, setVisible] = React.useState(false);

  const { runAsync, loading } = useRequest<
    unknown,
    [{ title: string; category: string }]
  >(createEliteTopic, {
    manual: true,
    onSuccess: () => {
      antdMessage.success('Topic created');
      setVisible(false);
      onCreated();
    },
    onError: (error) => {
      const description =
        error instanceof Error ? error.message : 'Unable to create topic.';
      antdMessage.error(description);
    },
  });

  return (
    <>
      <Button
        icon={<PlusOutlined />}
        type="primary"
        onClick={() => setVisible(true)}
      >
        New Topic
      </Button>

      <ModalForm<{ title: string; category: string }>
        title="Create new topic"
        open={visible}
        onOpenChange={setVisible}
        onFinish={async (values) => {
          await runAsync(values);
          return true;
        }}
        submitter={{ submitButtonProps: { loading } }}
      >
        <ProFormText
          name="title"
          label="Title"
          rules={[{ required: true, min: 10 }]}
        />
        <ProFormSelect
          name="category"
          label="Category"
          options={[
            { label: 'AI Policy', value: 'AI Policy' },
            { label: 'Biotech', value: 'Biotech' },
            { label: 'Ethics', value: 'Ethics' },
          ]}
          rules={[{ required: true }]}
        />
      </ModalForm>
    </>
  );
}