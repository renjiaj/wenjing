export interface ApiResponse<T = unknown> {
  code: number
  message: string
  data: T
}

export interface UserInfo {
  id: string
  username: string
  role: 'student' | 'teacher' | 'admin'
  display_name?: string | null
  email?: string | null
  is_active: boolean
  must_change_password: boolean
}

export interface TokenResponse {
  access_token: string
  refresh_token: string
  token_type: string
  expires_in: number
  user: UserInfo
}

export interface Course {
  id: string
  name: string
  code?: string | null
  teacher_id: string
  description?: string | null
}

export interface Assignment {
  id: string
  course_id: string
  title: string
  description?: string | null
  is_active: boolean
}

export interface FeatureAttribution {
  key: string
  raw: number
  score: number
  weight: number
  contribution: number
  explanation: string
}

export interface ParagraphEvidence {
  index: number
  char_count: number
  sentence_count: number
  char_range: [number, number]
}

export interface Detection {
  id: string
  submission_id: string
  stat_score: number
  llm_score: number
  final_score: number
  risk_level: string
  confidence: number
  route_tier: string
  abstain: boolean
  degraded: boolean
  engine_versions?: Record<string, string> | null
  threshold_snapshot?: Record<string, unknown> | null
  latency_ms: number
}

export interface Submission {
  id: string
  assignment_id: string
  student_id: string
  version: number
  prev_id?: string | null
  original_filename?: string | null
  word_count: number
  status: string
  ai_score?: number | null
  created_at?: string | null
  content?: string
}

export interface EvidencePack {
  id: string
  submission_id: string
  detection_id: string
  route_tier: string
  confidence: number
  abstain: boolean
  abstain_reason?: string | null
  feature_attribution: FeatureAttribution[]
  paragraph_evidence: ParagraphEvidence[]
  suspicious_sentences: Array<{ hash: string; length: number }>
  suspicious_sentences_text?: string[]
  similar_sources: Array<Record<string, unknown>>
  metadata_anomalies: Array<Record<string, unknown>>
  limitations: string[]
  engine_versions?: Record<string, string>
  threshold_snapshot?: Record<string, unknown>
  created_at?: string | null
}

export interface Question {
  id: string
  question_type: 'SINGLE_CHOICE' | 'SHORT_ANSWER'
  stem: string
  options?: string[] | null
  order_index: number
}

export interface ReviewQueueItem {
  submission_id: string
  detection_id: string
  route_tier: string
  final_score: number
  confidence: number
  status: string
}

export interface PolicyItem {
  id: string
  scope: 'GLOBAL' | 'COURSE' | 'ASSIGNMENT'
  scope_id?: string | null
  high_threshold: number
  manual_low: number
  manual_high: number
  abstain_rules?: Record<string, unknown> | null
  require_process_trace: boolean
  ai_log_required: boolean
  max_resubmit: number
  max_answer_attempts: number
  updated_by?: string | null
}

export interface AuditLogItem {
  id: number
  actor: string
  action: string
  target: string
  payload_sha256: string
  curr_hash: string
  timestamp: string
}

export interface ProcessTimelineItem {
  event_type: string
  occurred_at: string | null
  payload_sha256: string
  client_meta?: Record<string, unknown> | null
}

export interface RiskTrendItem {
  course_id: string
  course_name: string
  risk_level: string
  count: number
}