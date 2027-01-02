// FILE: frontend/services/readings.ts
import { get, post } from './_request'

export interface SmartVoteReadingDomain {
  domain_code: string
  domain_name: string
  weight: number
  criteria?: Record<string, unknown> | null
}

export interface SmartVoteReadingParticipant {
  user_id: number
  display_name: string
  stance_value: number
  expertise_alignment: number
  advisory_weight: number
  included_in_advisory: boolean
  exclusion_reason?: string | null
  rating_access?: {
    allowed: boolean
    level: 'ratings' | 'history' | null
    reason: string
    scope?: { key?: string | null; name?: string | null } | null
  }
}

export interface SmartVoteBaselinePayload {
  score?: number | null
  participant_count: number
  support_count?: number
  neutral_count?: number
  oppose_count?: number
  support_share?: number
  neutral_share?: number
  oppose_share?: number
}

export interface SmartVoteAdvisoryPayload {
  score?: number | null
  weighted?: boolean
  participant_count: number
  advisory_participant_count?: number
  excluded_participant_count?: number
  participant_detail_visible_count?: number
  total_advisory_weight?: number
  average_expertise_alignment?: number
  expertise_coverage?: number
  support_share?: number
  neutral_share?: number
  oppose_share?: number
  domains?: SmartVoteReadingDomain[]
  participants?: SmartVoteReadingParticipant[]
}

export interface SmartVoteReadingEnvelope<TPayload> {
  reading_key: string
  method?: string
  lens_hash?: string | null
  snapshot_ref?: string | null
  computed_at?: string
  results_payload: TPayload
}

type ReportField = 'conclusions' | 'recommendations'

export interface PublishedReport {
  id: string
  issued_at: string
  authority: 'advisory' | 'informational'
  conclusions: string[]
  recommendations: string[]
  history?: { id: string; issued_at: string }[]
  revision?: {
    supersedes: string
    changed_fields: ReportField[]
    before: Partial<Record<ReportField, string[]>>
    after: Partial<Record<ReportField, string[]>>
  }
}

export interface EthikosTopicReading {
  publication?: 'aggregate_only'
  report?: PublishedReport
  target_type: 'ethikos_topic' | string
  target_id: string
  smart_vote_consultation_id: string
  baseline: SmartVoteReadingEnvelope<SmartVoteBaselinePayload> | null
  readings: SmartVoteReadingEnvelope<SmartVoteAdvisoryPayload>[]
}

export async function fetchEthikosTopicReading(
  topicId: string | number,
): Promise<EthikosTopicReading | null> {
  const id = String(topicId).trim()
  if (!id) return null

  try {
    return await get<EthikosTopicReading>(
      `v1/smart-vote/readings/ethikos-topic/${encodeURIComponent(id)}/`,
    )
  } catch {
    return null
  }
}

export interface ReportNotice {
  id: string
  issued_at: string
  supersedes: string
  acknowledged_at: string | null
}

function noticePath(topicId: string): string {
  return `v1/smart-vote/readings/ethikos-topic/${encodeURIComponent(topicId)}/notices/`
}

export async function fetchReportNotices(topicId: string): Promise<ReportNotice[]> {
  const response = await get<{ notices: ReportNotice[] }>(noticePath(topicId))
  return response.notices
}

export async function acknowledgeReportNotice(topicId: string, reportId: string) {
  return post<{ id: string; acknowledged_at: string }>(
    `${noticePath(topicId)}${encodeURIComponent(reportId)}/acknowledge/`,
    {},
  )
}

export function primaryAdvisoryReading(
  payload: EthikosTopicReading | null | undefined,
): SmartVoteReadingEnvelope<SmartVoteAdvisoryPayload> | null {
  return payload?.readings?.find(
    (reading) => reading.reading_key === 'ekoh_weighted_v1',
  ) ?? null
}
