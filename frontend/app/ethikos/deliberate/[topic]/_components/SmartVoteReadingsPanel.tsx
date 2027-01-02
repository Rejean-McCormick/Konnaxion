'use client'

import type { TranslateFunction } from '@/i18n/runtime';
import { useLanguage } from '@/context/LanguageContext';
import {
  BarChartOutlined,
  SafetyCertificateOutlined,
} from '@ant-design/icons'
import { ProCard } from '@ant-design/pro-components'
import { useRequest } from 'ahooks'
import {
  Alert,
  Button,
  Card,
  Col,
  Empty,
  List,
  Progress,
  Row,
  Space,
  Statistic,
  Tag,
  Typography,
} from 'antd'
import { useMemo, useState } from 'react'

import {
  acknowledgeReportNotice,
  fetchReportNotices,
  fetchEthikosTopicReading,
  primaryAdvisoryReading,
} from '@/services/readings'
import type { EthikosTopicReading, SmartVoteReadingParticipant } from '@/services/readings'

import type { ParticipantContextTarget } from './ArgumentThreadCard'

const { Paragraph, Text } = Typography

function pct(value: number): number {
  return Math.max(0, Math.min(100, Math.round(value * 100)))
}

function stanceLabel(i18nT: TranslateFunction, score: number): string {
  if (score >= 2.25) return i18nT("ui.ethikos.deliberate.topic.smartvotereadingspanel.strongSupport")
  if (score >= 0.75) return i18nT("ui.ethikos.deliberate.topic.smartvotereadingspanel.support")
  if (score > 0.15) return i18nT("ui.ethikos.deliberate.topic.smartvotereadingspanel.leanSupport")
  if (score <= -2.25) return i18nT("ui.ethikos.deliberate.topic.smartvotereadingspanel.strongOppose")
  if (score <= -0.75) return i18nT("ui.ethikos.deliberate.topic.smartvotereadingspanel.oppose")
  if (score < -0.15) return i18nT("ui.ethikos.deliberate.topic.smartvotereadingspanel.leanOppose")
  return i18nT("ui.ethikos.deliberate.topic.smartvotereadingspanel.nearNeutral")
}

function ReadingDistribution({
  support,
  neutral,
  oppose,
}: {
  support?: number
  neutral?: number
  oppose?: number
}): JSX.Element {
  const { t: i18nT } = useLanguage();
  const entries = [
    [i18nT("ui.ethikos.deliberate.topic.smartvotereadingspanel.support"), support],
    [i18nT("ui.ethikos.deliberate.topic.smartvotereadingspanel.neutral"), neutral],
    [i18nT("ui.ethikos.deliberate.topic.smartvotereadingspanel.oppose"), oppose],
  ] as const
  return (
    <Space direction="vertical" size={6} style={{ width: '100%' }}>
      {entries.map(([label, share]) => typeof share === 'number' && Number.isFinite(share) ? (
        <div key={label}>
          <Space style={{ width: '100%', justifyContent: 'space-between' }}>
            <Text>{label}</Text><Text>{pct(share)}%</Text>
          </Space>
          <Progress percent={pct(share)} showInfo={false} />
        </div>
      ) : null)}
    </Space>
  )
}

function ReportNotices({ topicId }: { topicId: string }): JSX.Element | null {
  const { t: i18nT, formatDate } = useLanguage()
  const { data, error, refresh } = useRequest(() => fetchReportNotices(topicId))
  const [pending, setPending] = useState<string | null>(null)
  const [failed, setFailed] = useState(false)

  async function acknowledge(id: string) {
    if (pending) return
    setPending(id)
    setFailed(false)
    try {
      await acknowledgeReportNotice(topicId, id)
      refresh()
    } catch {
      setFailed(true)
    } finally {
      setPending(null)
    }
  }

  if (error || failed) {
    return <Alert type="error"
      message={i18nT("ui.ethikos.deliberate.topic.smartvotereadingspanel.noticeError")}
      action={<Button onClick={() => { setFailed(false); refresh() }}>
        {i18nT("ui.ethikos.deliberate.topic.smartvotereadingspanel.retry")}
      </Button>} />
  }
  if (!data?.length) return null
  return (
    <Space direction="vertical" size="small">
      {data.map((notice) => (
        <Space key={notice.id} wrap>
          <Text>{i18nT("ui.ethikos.deliberate.topic.smartvotereadingspanel.noticeDate")} {formatDate(notice.issued_at)}</Text>
          {notice.acknowledged_at ? (
            <Tag color="green">{i18nT("ui.ethikos.deliberate.topic.smartvotereadingspanel.acknowledged")} {formatDate(notice.acknowledged_at)}</Tag>
          ) : (
            <Button disabled={pending !== null} loading={pending === notice.id}
              onClick={() => void acknowledge(notice.id)}>
              {i18nT("ui.ethikos.deliberate.topic.smartvotereadingspanel.acknowledge")}
            </Button>
          )}
        </Space>
      ))}
    </Space>
  )
}

function PublishedReadings({ data, viewerId }: {
  data: EthikosTopicReading
  viewerId?: string
}): JSX.Element {
  const { t: i18nT, formatDate } = useLanguage()
  const { report } = data
  const revision = report?.revision
  const fields = {
    conclusions: i18nT("ui.ethikos.deliberate.topic.smartvotereadingspanel.conclusions"),
    recommendations: i18nT("ui.ethikos.deliberate.topic.smartvotereadingspanel.recommendations"),
  }
  const lenses = data.baseline ? [data.baseline, ...data.readings] : data.readings
  const reportDate = (date: string) => formatDate(date, { dateStyle: 'medium', timeStyle: 'short' })

  return (
    <Space direction="vertical" size="large" style={{ width: '100%' }} data-testid="published-readings">
      {report && (
        <Card title={i18nT("ui.ethikos.deliberate.topic.smartvotereadingspanel.publishedReport")}>
          <Space direction="vertical" size="middle" style={{ width: '100%' }}>
            <Space wrap>
              <Tag color="blue">{i18nT(report.authority === 'advisory'
                ? "ui.ethikos.deliberate.topic.smartvotereadingspanel.advisoryReport"
                : "ui.ethikos.deliberate.topic.smartvotereadingspanel.informationReport")}</Tag>
              <Text type="secondary">{reportDate(report.issued_at)}</Text>
            </Space>
            {report.authority === 'advisory' && (
              <Text>{i18nT("ui.ethikos.deliberate.topic.smartvotereadingspanel.governmentDecides")}</Text>
            )}
            {(['conclusions', 'recommendations'] as const).map((field) => report[field].length > 0 && (
              <div key={field}>
                <Text strong>{fields[field]}</Text>
                <ul>{report[field].map((entry, index) => <li key={index}>{entry}</li>)}</ul>
              </div>
            ))}
            {revision && (
              <details>
                <summary>{i18nT("ui.ethikos.deliberate.topic.smartvotereadingspanel.correction")}</summary>
                <Text type="secondary">{i18nT("ui.ethikos.deliberate.topic.smartvotereadingspanel.supersedes")} {revision.supersedes}</Text>
                {revision.changed_fields.map((field) => (
                  <div key={field}>
                    <Text strong>{fields[field]}</Text>
                    <Row gutter={16}>
                      {(['before', 'after'] as const).map((version) => (
                        <Col key={version} xs={24} sm={12}>
                          <Text type="secondary">{i18nT(version === 'before'
                            ? "ui.ethikos.deliberate.topic.smartvotereadingspanel.before"
                            : "ui.ethikos.deliberate.topic.smartvotereadingspanel.after")}</Text>
                          <ul>{revision[version][field]?.map((entry, index) => <li key={index}>{entry}</li>)}</ul>
                        </Col>
                      ))}
                    </Row>
                  </div>
                ))}
              </details>
            )}
            {viewerId && revision && (
              <ReportNotices key={viewerId + ':' + data.target_id + ':' + report.id} topicId={data.target_id} />
            )}
            {report.history && report.history.length > 1 && (
              <details>
                <summary>{i18nT("ui.ethikos.deliberate.topic.smartvotereadingspanel.history")}</summary>
                <ol>{report.history.map((entry) => <li key={entry.id}>{reportDate(entry.issued_at)} · {entry.id}</li>)}</ol>
              </details>
            )}
          </Space>
        </Card>
      )}
      <Row gutter={[16, 16]}>
        {lenses.map((lens) => {
          const { reading_key: key, results_payload: result } = lens
          const title = key === 'baseline'
            ? i18nT("ui.ethikos.deliberate.topic.smartvotereadingspanel.publicBaseline")
            : key === 'ekoh_weighted_v1'
              ? i18nT("ui.ethikos.deliberate.topic.smartvotereadingspanel.relevantExpertiseReading")
              : key
          return (
            <Col xs={24} lg={12} key={key}>
              <Card title={title} data-testid="aggregate-reading-card">
                <Space direction="vertical" size="middle" style={{ width: '100%' }}>
                  <Space wrap>
                    <Tag>{result.participant_count} {i18nT("ui.ethikos.deliberate.topic.smartvotereadingspanel.participants")}</Tag>
                    {'weighted' in result && typeof result.weighted === 'boolean' && (
                      <Text type="secondary">{i18nT(result.weighted
                        ? "ui.ethikos.deliberate.topic.smartvotereadingspanel.weighted"
                        : "ui.ethikos.deliberate.topic.smartvotereadingspanel.equalWeight")}</Text>
                    )}
                  </Space>
                  <ReadingDistribution support={result.support_share} neutral={result.neutral_share} oppose={result.oppose_share} />
                </Space>
              </Card>
            </Col>
          )
        })}
      </Row>
    </Space>
  )
}

function participantTarget(row: SmartVoteReadingParticipant): ParticipantContextTarget {
  return {
    userId: String(row.user_id),
    displayName: row.display_name,
  }
}

export default function SmartVoteReadingsPanel({
  topicId,
  onOpenParticipant,
  viewerId,
}: {
  topicId: string | number
  viewerId?: string
  onOpenParticipant: (target: ParticipantContextTarget) => void
}): JSX.Element {
  const { t: i18nT } = useLanguage();
  const [expanded, setExpanded] = useState(false)

  const { data: response, loading, refresh } = useRequest(
    () => fetchEthikosTopicReading(topicId),
    {
      ready: expanded && Boolean(topicId),
      refreshDeps: [expanded, topicId],
    },
  )

  const data = response?.target_id === String(topicId) ? response : null
  const advisory = primaryAdvisoryReading(data)
  const baseline = data?.baseline?.results_payload
  const reading = advisory?.results_payload

  const participants = useMemo(
    () =>
      [...(reading?.participants ?? [])].sort((left, right) => {
        if (left.included_in_advisory !== right.included_in_advisory) {
          return left.included_in_advisory ? -1 : 1
        }
        return right.expertise_alignment - left.expertise_alignment
      }),
    [reading?.participants],
  )

  const divergence =
    typeof baseline?.score === 'number' && typeof reading?.score === 'number'
      ? Math.abs(reading.score - baseline.score)
      : undefined

  return (
    <ProCard
      title={
        <Space>
          <BarChartOutlined />
          <span>{i18nT("ui.ethikos.deliberate.topic.smartvotereadingspanel.decisionSupportReadings")}</span>
        </Space>
      }
      subTitle={i18nT("ui.ethikos.deliberate.topic.smartvotereadingspanel.singleSourceMultipleReadings")}
      data-testid="smart-vote-readings-panel"
      extra={
        <Space wrap>
          {data?.baseline && data.publication !== 'aggregate_only' &&
            <Tag>{i18nT("ui.ethikos.deliberate.topic.smartvotereadingspanel.baselineAlwaysPreserved")}</Tag>}
          <Button
            type={expanded ? 'default' : 'primary'}
            data-testid="view-readings-button"
            onClick={() => setExpanded((value) => !value)}
          >
            {expanded ? i18nT("ui.ethikos.deliberate.topic.smartvotereadingspanel.hideReadings") : i18nT("ui.ethikos.deliberate.topic.smartvotereadingspanel.viewReadings")}
          </Button>
        </Space>
      }
    >
      {!expanded ? (
        <Alert
          type="info"
          showIcon
          message={i18nT("ui.ethikos.deliberate.topic.smartvotereadingspanel.compareThePublicBaselineWithADeclared")}
          description={i18nT("ui.ethikos.deliberate.topic.smartvotereadingspanel.openingThePanelDoesNotChangeAny")}
        />
      ) : loading ? (
        <Card loading />
      ) : data?.publication === 'aggregate_only' ? (
        <PublishedReadings data={data} viewerId={viewerId} />
      ) : !data || !baseline || !reading ? (
        <Empty description={i18nT("ui.ethikos.deliberate.topic.smartvotereadingspanel.noSmartVoteReadingIsBoundTo")}>
          <Button onClick={() => refresh()}>{i18nT("ui.ethikos.deliberate.topic.smartvotereadingspanel.retry")}</Button>
        </Empty>
      ) : (
        <Space direction="vertical" size="large" style={{ width: '100%' }}>
          <Alert
            type="warning"
            showIcon
            message={i18nT("ui.ethikos.deliberate.topic.smartvotereadingspanel.advisoryReadingNotATransferOfSovereignty")}
            description={i18nT("ui.ethikos.deliberate.topic.smartvotereadingspanel.expertiseInformsJudgmentItDoesNotSilently")}
          />

          <Row gutter={[16, 16]}>
            <Col xs={24} lg={12}>
              <Card title={i18nT("ui.ethikos.deliberate.topic.smartvotereadingspanel.publicBaseline")} data-testid="baseline-reading-card">
                <Space direction="vertical" size="middle" style={{ width: '100%' }}>
                  {typeof baseline.score === 'number' && baseline.participant_count > 0 && (
                    <Statistic
                      title={stanceLabel(i18nT, baseline.score)}
                      value={baseline.score}
                      precision={2}
                      suffix="/ 3"
                    />
                  )}
                  <Text type="secondary">{baseline.participant_count} {i18nT("ui.ethikos.deliberate.topic.smartvotereadingspanel.sourceStancesNoWeighting")}</Text>
                  {baseline.participant_count > 0 && (
                    <ReadingDistribution
                      support={baseline.support_share}
                      neutral={baseline.neutral_share}
                      oppose={baseline.oppose_share}
                    />
                  )}
                </Space>
              </Card>
            </Col>

            <Col xs={24} lg={12}>
              <Card title={i18nT("ui.ethikos.deliberate.topic.smartvotereadingspanel.relevantExpertiseReading")} data-testid="expertise-reading-card">
                <Space direction="vertical" size="middle" style={{ width: '100%' }}>
                  {typeof reading.score === 'number' && reading.participant_count > 0 && (
                    <Statistic
                      title={stanceLabel(i18nT, reading.score)}
                      value={reading.score}
                      precision={2}
                      suffix="/ 3"
                    />
                  )}
                  <Space wrap>
                    <Tag>{reading.advisory_participant_count ?? reading.participant_count} {i18nT("ui.ethikos.deliberate.topic.smartvotereadingspanel.advisoryParticipants")}</Tag>
                    {(reading.excluded_participant_count ?? 0) > 0 && (
                      <Tag color="orange">{reading.excluded_participant_count} {i18nT("ui.ethikos.deliberate.topic.smartvotereadingspanel.declaredRecusal")}</Tag>
                    )}
                  </Space>
                  {(reading.total_advisory_weight ?? 1) > 0 && (
                    <ReadingDistribution
                      support={reading.support_share}
                      neutral={reading.neutral_share}
                      oppose={reading.oppose_share}
                    />
                  )}
                </Space>
              </Card>
            </Col>
          </Row>

          <Row gutter={[16, 16]}>
            {typeof divergence === 'number' && (
              <Col xs={24} md={8}>
                <Card size="small">
                  <Statistic title={i18nT("ui.ethikos.deliberate.topic.smartvotereadingspanel.divergence")} value={divergence} precision={2} suffix=" stance pts" />
                </Card>
              </Col>
            )}
            {typeof reading.expertise_coverage === 'number' && (
              <Col xs={24} md={8}>
                <Card size="small">
                  <Statistic title={i18nT("ui.ethikos.deliberate.topic.smartvotereadingspanel.expertiseCoverage")} value={pct(reading.expertise_coverage)} suffix="%" />
                </Card>
              </Col>
            )}
            {typeof reading.average_expertise_alignment === 'number' && (
              <Col xs={24} md={8}>
                <Card size="small">
                  <Statistic title={i18nT("ui.ethikos.deliberate.topic.smartvotereadingspanel.averageContextualAlignment")} value={pct(reading.average_expertise_alignment)} suffix="%" />
                </Card>
              </Col>
            )}
          </Row>

          <ProCard title={i18nT("ui.ethikos.deliberate.topic.smartvotereadingspanel.relevantDomains")} bordered>
            <Space wrap>
              {(reading.domains ?? []).map((domain) => (
                <Tag key={domain.domain_code}>
                  {domain.domain_name} · {pct(domain.weight)}%
                </Tag>
              ))}
            </Space>
          </ProCard>

          <ProCard
            title={i18nT("ui.ethikos.deliberate.topic.smartvotereadingspanel.participantRelevanceInThisLens")}
            subTitle={i18nT("ui.ethikos.deliberate.topic.smartvotereadingspanel.expertiseFollowsQuestion")}
            bordered
          >
            {(reading.participant_detail_visible_count ?? participants.length) < reading.participant_count ? (
              <Alert
                type="info"
                showIcon
                style={{ marginBottom: 16 }}
                message={i18nT("ui.ethikos.deliberate.topic.smartvotereadingspanel.someParticipantLevelEkohDetailsAreRestricted")}
                description={i18nT("ui.ethikos.deliberate.topic.smartvotereadingspanel.ofParticipantDetailRecordsAreVisibleIn", { length: reading.participant_detail_visible_count ?? participants.length, participant_count: reading.participant_count })}
              />
            ) : null}
            <List<SmartVoteReadingParticipant>
              dataSource={participants}
              renderItem={(participant) => (
                <List.Item
                  key={participant.user_id}
                  actions={[
                    <Button
                      key="ekoh"
                      type="link"
                      icon={<SafetyCertificateOutlined />}
                      onClick={() => onOpenParticipant(participantTarget(participant))}
                    >
                      {i18nT("ui.ethikos.deliberate.topic.smartvotereadingspanel.ekohContext")}
                    </Button>,
                  ]}
                >
                  <List.Item.Meta
                    title={
                      <Space wrap>
                        <Text strong>{participant.display_name}</Text>
                        <Tag>{i18nT("ui.ethikos.deliberate.topic.smartvotereadingspanel.stance")} {participant.stance_value > 0 ? '+' : ''}{participant.stance_value}</Tag>
                        {participant.included_in_advisory ? (
                          <Tag color="green">{i18nT("ui.ethikos.deliberate.topic.smartvotereadingspanel.included")}</Tag>
                        ) : (
                          <Tag color="orange">{i18nT("ui.ethikos.deliberate.topic.smartvotereadingspanel.recused")}</Tag>
                        )}
                      </Space>
                    }
                    description={
                      <Space direction="vertical" size={2}>
                        <Text type="secondary">
                          {i18nT("ui.ethikos.deliberate.topic.smartvotereadingspanel.contextualAlignment")} {pct(participant.expertise_alignment)}{i18nT("ui.ethikos.deliberate.topic.smartvotereadingspanel.advisoryWeight")} {participant.advisory_weight.toFixed(2)}×
                        </Text>
                        {participant.exclusion_reason && (
                          <Text type="secondary">{participant.exclusion_reason}</Text>
                        )}
                      </Space>
                    }
                  />
                </List.Item>
              )}
            />
          </ProCard>

          <Paragraph type="secondary" style={{ marginBottom: 0 }}>
            {i18nT("ui.ethikos.deliberate.topic.smartvotereadingspanel.lensHash")} {advisory?.lens_hash ?? i18nT("ui.ethikos.deliberate.topic.smartvotereadingspanel.nA")} {i18nT("ui.ethikos.deliberate.topic.smartvotereadingspanel.snapshot")} {advisory?.snapshot_ref ?? i18nT("ui.ethikos.deliberate.topic.smartvotereadingspanel.nA")}
          </Paragraph>
        </Space>
      )}
    </ProCard>
  )
}
