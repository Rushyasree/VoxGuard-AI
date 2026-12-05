import React, { useCallback, useEffect, useState } from 'react';
import {
  AlertCircle,
  CheckCircle2,
  Clock,
  HelpCircle,
  RefreshCw,
  ShieldAlert,
  XCircle,
} from 'lucide-react';
import { voxguardApi, VoxGuardApiError } from '../api/client';
import {
  AuditListItem,
  AuditRecordResponse,
  NavPage,
} from '../types/compliance';
import { DisclaimerBanner } from '../components/DisclaimerBanner';
import {
  CheckOutcomeBadge,
  OverallOutcomeBadge,
  SeverityBadge,
} from '../components/StatusBadge';

interface ViolationDetailsPageProps {
  selectedAuditId: string | null;
  onSelectAuditId: (auditId: string) => void;
  onNavigate: (page: NavPage) => void;
}

export const ViolationDetailsPage: React.FC<ViolationDetailsPageProps> = ({
  selectedAuditId,
  onSelectAuditId,
  onNavigate,
}) => {
  const [auditList, setAuditList] = useState<AuditListItem[]>([]);
  const [record, setRecord] = useState<AuditRecordResponse | null>(null);
  const [loadingList, setLoadingList] = useState(true);
  const [loadingDetail, setLoadingDetail] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const loadList = useCallback(async () => {
    setLoadingList(true);
    try {
      const res = await voxguardApi.listAudits({ limit: 50, offset: 0 });
      setAuditList(res.items);
      if (!selectedAuditId && res.items.length > 0) {
        const preferred =
          res.items.find((i) => i.overall_outcome === 'violation_detected') ??
          res.items[0];
        onSelectAuditId(preferred.audit_id);
      }
    } catch (err) {
      if (err instanceof VoxGuardApiError) {
        setError(`[${err.code}] ${err.message}`);
      } else {
        setError('Unable to load audit list.');
      }
    } finally {
      setLoadingList(false);
    }
  }, [onSelectAuditId, selectedAuditId]);

  const loadDetail = useCallback(async (auditId: string) => {
    setLoadingDetail(true);
    setError(null);
    try {
      const detail = await voxguardApi.getAuditById(auditId);
      setRecord(detail);
    } catch (err) {
      setRecord(null);
      if (err instanceof VoxGuardApiError) {
        setError(`[${err.code}] ${err.message}`);
      } else {
        setError('Failed to fetch audit detail.');
      }
    } finally {
      setLoadingDetail(false);
    }
  }, []);

  useEffect(() => {
    void loadList();
  }, [loadList]);

  useEffect(() => {
    if (selectedAuditId) {
      void loadDetail(selectedAuditId);
    } else {
      setRecord(null);
    }
  }, [selectedAuditId, loadDetail]);

  const allEvidence =
    record?.rule_results.flatMap((rule) =>
      rule.evidence.map((ev) => ({
        ...ev,
        rule_id: rule.rule_id,
        rule_name: rule.rule_name,
        severity: rule.severity,
      }))
    ) ?? [];

  return (
    <div className="space-y-5">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <h1 className="text-[22px] font-semibold tracking-tight text-[#181C19]">
            Violation Details
          </h1>
          <p className="mt-1 text-[13.5px] text-[#646B65]">
            Inspect rule evaluation outcomes and privacy-masked evidence from{' '}
            <code className="font-mono">GET /api/v1/audits/{'{audit_id}'}</code>
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <label htmlFor="audit-selector" className="text-[12.5px] font-medium text-[#646B65]">
            Audit Record:
          </label>
          <select
            id="audit-selector"
            value={selectedAuditId ?? ''}
            onChange={(e) => onSelectAuditId(e.target.value)}
            disabled={loadingList || auditList.length === 0}
            className="rounded-md border border-[#D4D1C8] bg-white px-3 py-1.5 font-mono text-[12.5px] text-[#181C19] shadow-card focus:border-[#5C7C68] focus:outline-none disabled:opacity-60"
          >
            {auditList.length === 0 ? (
              <option value="">No audit records</option>
            ) : (
              auditList.map((item) => (
                <option key={item.audit_id} value={item.audit_id}>
                  {item.audit_id} · {item.conversation_id} ({item.overall_outcome})
                </option>
              ))
            )}
          </select>
          {selectedAuditId && (
            <button
              type="button"
              onClick={() => void loadDetail(selectedAuditId)}
              disabled={loadingDetail}
              aria-label="Reload audit detail"
              className="rounded-md border border-[#D4D1C8] bg-white p-1.5 text-[#646B65] hover:bg-[#FAF9F6]"
            >
              <RefreshCw className={`h-4 w-4 ${loadingDetail ? 'animate-spin' : ''}`} />
            </button>
          )}
        </div>
      </div>

      {error && (
        <div
          role="alert"
          className="flex items-start gap-2.5 rounded-lg border border-[#E7C6C0] bg-[#FDF3F1] px-4 py-3 text-[13px] text-[#963C30]"
        >
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
          <span>{error}</span>
        </div>
      )}

      {loadingDetail || (loadingList && !record) ? (
        <div className="rounded-lg border border-[#E5E3DC] bg-white p-10 text-center text-[13px] text-[#646B65] shadow-card">
          Loading audit record details...
        </div>
      ) : !record ? (
        <div className="rounded-lg border border-[#E5E3DC] bg-white p-10 text-center shadow-card">
          <p className="text-[13.5px] text-[#646B65]">
            No persisted audit record selected or available yet.
          </p>
          <button
            type="button"
            onClick={() => onNavigate('call-audits')}
            className="mt-3 rounded-md bg-[#15291E] px-4 py-2 text-[12.5px] font-medium text-white hover:bg-[#1E382A]"
          >
            Submit a Conversation on Call Audits
          </button>
        </div>
      ) : (
        <>
          {/* Summary Header Card */}
          <div className="rounded-lg border border-[#E5E3DC] bg-white p-5 shadow-card">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div className="space-y-1.5">
                <div className="flex flex-wrap items-center gap-2.5">
                  <span className="font-mono text-[15px] font-semibold text-[#181C19]">
                    {record.audit_id}
                  </span>
                  <OverallOutcomeBadge outcome={record.overall_outcome} />
                  {record.summary.highest_severity_detected && (
                    <SeverityBadge severity={record.summary.highest_severity_detected} />
                  )}
                </div>
                <p className="text-[13.5px] text-[#373D38]">{record.assessment_note}</p>
                <div className="flex flex-wrap items-center gap-x-4 gap-y-1 text-[12px] text-[#646B65]">
                  <span>
                    Conversation:{' '}
                    <strong className="font-mono font-medium text-[#181C19]">
                      {record.conversation_id}
                    </strong>
                  </span>
                  <span>
                    Queue:{' '}
                    <strong className="font-medium text-[#181C19]">
                      {record.metadata.queue}
                    </strong>
                  </span>
                  <span>
                    Agent:{' '}
                    <strong className="font-mono font-medium text-[#181C19]">
                      {record.metadata.agent_id}
                    </strong>
                  </span>
                  <span className="tabular-nums flex items-center gap-1">
                    <Clock className="h-3.5 w-3.5" />
                    {record.latency_ms.toFixed(2)} ms · {record.policy_version}
                  </span>
                </div>
              </div>

              <div className="flex items-center gap-3 text-[12px]">
                <div className="rounded border border-[#E5E3DC] bg-[#FAF9F6] px-3 py-2 text-center">
                  <div className="tabular-nums text-[16px] font-semibold text-[#963C30]">
                    {record.summary.detected_count}
                  </div>
                  <div className="text-[#646B65]">Detected</div>
                </div>
                <div className="rounded border border-[#E5E3DC] bg-[#FAF9F6] px-3 py-2 text-center">
                  <div className="tabular-nums text-[16px] font-semibold text-[#846123]">
                    {record.summary.indeterminate_count}
                  </div>
                  <div className="text-[#646B65]">Indeterminate</div>
                </div>
                <div className="rounded border border-[#E5E3DC] bg-[#FAF9F6] px-3 py-2 text-center">
                  <div className="tabular-nums text-[16px] font-semibold text-[#355440]">
                    {record.summary.not_detected_count}
                  </div>
                  <div className="text-[#646B65]">Not Detected</div>
                </div>
              </div>
            </div>
          </div>

          {/* Evidence Excerpts + Rule Results Split */}
          <div className="grid grid-cols-1 gap-5 lg:grid-cols-12">
            <div className="rounded-lg border border-[#E5E3DC] bg-white shadow-card lg:col-span-6">
              <div className="border-b border-[#E5E3DC] px-5 py-3.5">
                <h2 className="text-[14px] font-semibold text-[#181C19]">
                  Masked Evidence Excerpts ({allEvidence.length})
                </h2>
                <p className="mt-0.5 text-[12px] text-[#646B65]">
                  Sensitive tokens are masked prior to storage; full raw transcripts are not retained
                </p>
              </div>
              {allEvidence.length === 0 ? (
                <div className="px-5 py-10 text-center text-[13px] text-[#646B65]">
                  No violation evidence excerpts were recorded for this audit.
                </div>
              ) : (
                <div className="divide-y divide-[#EFECE5] px-5 py-2">
                  {allEvidence.map((ev, idx) => (
                    <div key={`${ev.rule_id}-${ev.turn_id}-${idx}`} className="py-4">
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <div className="flex items-center gap-2">
                          <span className="rounded bg-[#F2F0EA] px-2 py-0.5 font-mono text-[11px] font-semibold text-[#181C19]">
                            {ev.rule_id}
                          </span>
                          <span className="rounded bg-[#E1EAE3] px-2 py-0.5 text-[11px] font-semibold uppercase text-[#15291E]">
                            {ev.speaker}
                          </span>
                          <span className="font-mono text-[11.5px] text-[#646B65]">
                            {ev.turn_id}
                            {ev.timestamp_sec !== null ? ` · ${ev.timestamp_sec}s` : ''}
                          </span>
                        </div>
                        <SeverityBadge severity={ev.severity} />
                      </div>
                      <p className="mt-2 rounded border border-[#E7C6C0] bg-[#FDF8F7] px-3 py-2 font-mono text-[12.5px] text-[#7C2B20]">
                        {ev.masked_excerpt}
                      </p>
                      <div className="mt-1.5 flex items-center gap-1.5 text-[11.5px] text-[#646B65]">
                        <ShieldAlert className="h-3.5 w-3.5 text-[#963C30]" />
                        <span>Criterion: {ev.matched_criterion}</span>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>

            <div className="rounded-lg border border-[#E5E3DC] bg-white shadow-card lg:col-span-6">
              <div className="border-b border-[#E5E3DC] px-5 py-3.5">
                <h2 className="text-[14px] font-semibold text-[#181C19]">
                  Rule Evaluation Breakdown
                </h2>
                <p className="mt-0.5 text-[12px] text-[#646B65]">
                  Per-rule deterministic outcomes ({record.summary.total_rules_evaluated} evaluated)
                </p>
              </div>
              <div className="divide-y divide-[#EFECE5] px-5 py-1">
                {record.rule_results.map((rule) => (
                  <div key={rule.rule_id} className="flex items-start gap-3 py-3.5">
                    {rule.outcome === 'not_detected' ? (
                      <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-[#4E7A5D]" />
                    ) : rule.outcome === 'detected' ? (
                      <XCircle className="mt-0.5 h-4 w-4 shrink-0 text-[#B84A39]" />
                    ) : (
                      <HelpCircle className="mt-0.5 h-4 w-4 shrink-0 text-[#B0843B]" />
                    )}
                    <div className="min-w-0 flex-1">
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <div className="flex items-center gap-2">
                          <span className="font-mono text-[11.5px] font-semibold text-[#646B65]">
                            {rule.rule_id}
                          </span>
                          <span className="text-[13px] font-medium text-[#181C19]">
                            {rule.rule_name}
                          </span>
                        </div>
                        <CheckOutcomeBadge outcome={rule.outcome} />
                      </div>
                      <p className="mt-1 text-[12.5px] leading-snug text-[#373D38]">
                        {rule.explanation}
                      </p>
                      {rule.indeterminate_reason && (
                        <p className="mt-1 text-[12px] text-[#846123]">
                          Indeterminate reason: {rule.indeterminate_reason}
                        </p>
                      )}
                    </div>
                  </div>
                ))}
              </div>
            </div>
          </div>

          <DisclaimerBanner disclaimer={record.compliance_disclaimer} />
        </>
      )}
    </div>
  );
};
