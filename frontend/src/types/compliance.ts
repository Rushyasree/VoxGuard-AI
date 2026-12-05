export type NavPage =
  | 'overview'
  | 'call-audits'
  | 'violation-details'
  | 'policy-rules'
  | 'audit-reports'
  | 'settings';

export type SpeakerRole = 'agent' | 'customer' | 'system';
export type RuleSeverity = 'critical' | 'high' | 'medium';
export type CheckOutcome = 'detected' | 'not_detected' | 'indeterminate';
export type OverallAuditOutcome =
  | 'violation_detected'
  | 'no_violation_detected'
  | 'indeterminate';

export interface TranscriptTurnInput {
  turn_id: string;
  speaker: SpeakerRole;
  text: string;
  timestamp_sec?: number | null;
  timestamp?: string | null;
}

export interface ConversationMetadata {
  agent_id: string;
  agent_name?: string | null;
  queue: string;
  channel: 'inbound_voice' | 'outbound_voice';
  product_type?: string | null;
  pre_authenticated_ivr?: boolean | null;
  verified_factors?: string[];
  authorized_commitments?: string[];
  duration_sec?: number | null;
  extra?: Record<string, unknown>;
}

export interface PolicyOverride {
  rule_id: string;
  enabled?: boolean | null;
  severity?: RuleSeverity | null;
  parameters?: Record<string, unknown> | null;
}

export interface AuditSubmitRequest {
  conversation_id: string;
  metadata: ConversationMetadata;
  turns: TranscriptTurnInput[];
  policy_overrides?: PolicyOverride[];
}

export interface EvidenceItem {
  turn_id: string;
  speaker: string;
  timestamp_sec: number | null;
  masked_excerpt: string;
  matched_criterion: string;
}

export interface RuleAuditResult {
  rule_id: string;
  rule_name: string;
  category: string;
  severity: RuleSeverity;
  enabled: boolean;
  outcome: CheckOutcome;
  explanation: string;
  indeterminate_reason: string | null;
  evidence: EvidenceItem[];
}

export interface AuditSummary {
  total_rules_evaluated: number;
  detected_count: number;
  not_detected_count: number;
  indeterminate_count: number;
  highest_severity_detected: RuleSeverity | null;
}

export interface AuditRecordResponse {
  audit_id: string;
  conversation_id: string;
  created_at: string;
  idempotent_replay: boolean;
  overall_outcome: OverallAuditOutcome;
  summary: AuditSummary;
  rule_results: RuleAuditResult[];
  latency_ms: number;
  metadata: ConversationMetadata;
  policy_version: string;
  assessment_note: string;
  compliance_disclaimer: string;
}

export interface AuditListItem {
  audit_id: string;
  conversation_id: string;
  created_at: string;
  overall_outcome: OverallAuditOutcome;
  detected_count: number;
  indeterminate_count: number;
  highest_severity_detected: RuleSeverity | null;
  queue: string;
  agent_id: string;
  latency_ms: number;
}

export interface AuditListResponse {
  items: AuditListItem[];
  total: number;
  limit: number;
  offset: number;
  compliance_disclaimer: string;
}

export interface PolicyDefinition {
  rule_id: string;
  rule_name: string;
  category: string;
  severity: RuleSeverity;
  enabled: boolean;
  description: string;
  limitations: string;
  parameters: Record<string, unknown>;
}

export interface PolicyListResponse {
  policy_version: string;
  policies: PolicyDefinition[];
  compliance_disclaimer: string;
}

export interface HealthResponse {
  status: 'ok' | 'degraded';
  service: string;
  version: string;
  database_ok: boolean;
  policies_loaded: number;
  policy_version: string;
  compliance_disclaimer: string;
}

export interface DailyVolumeMetric {
  date: string;
  no_violation_detected: number;
  violation_detected: number;
  indeterminate: number;
}

export interface RuleDetectionMetric {
  rule_id: string;
  rule_name: string;
  category: string;
  detected_count: number;
  indeterminate_count: number;
}

export interface AuditMetricsResponse {
  total_audits: number;
  no_violation_detected_count: number;
  violation_detected_count: number;
  indeterminate_count: number;
  critical_audits_count: number;
  avg_latency_ms: number | null;
  p95_latency_ms: number | null;
  daily_volume: DailyVolumeMetric[];
  rule_breakdown: RuleDetectionMetric[];
  compliance_disclaimer: string;
}

export interface ApiErrorBody {
  error: {
    code: string;
    message: string;
    details?: unknown;
  };
}

export interface WorkspaceSettings {
  workspaceName: string;
  environment: string;
  strictInvariantMode: boolean;
  autoMaskPii: boolean;
  latencyBudgetMs: number;
  retentionDays: number;
  alertWebhookUrl: string;
  notifyOnCritical: boolean;
}
