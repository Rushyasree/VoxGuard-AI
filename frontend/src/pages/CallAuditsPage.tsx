import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { AlertCircle, Plus, RefreshCw, Search } from 'lucide-react';
import { voxguardApi, VoxGuardApiError } from '../api/client';
import {
  AuditListItem,
  AuditRecordResponse,
  OverallAuditOutcome,
} from '../types/compliance';
import { AuditSubmissionPanel } from '../components/AuditSubmissionPanel';
import { DisclaimerBanner } from '../components/DisclaimerBanner';
import { OverallOutcomeBadge, SeverityBadge } from '../components/StatusBadge';

interface CallAuditsPageProps {
  onInspectAudit: (auditId: string) => void;
  onAuditSubmitted: (record: AuditRecordResponse) => void;
}

export const CallAuditsPage: React.FC<CallAuditsPageProps> = ({
  onInspectAudit,
  onAuditSubmitted,
}) => {
  const [audits, setAudits] = useState<AuditListItem[]>([]);
  const [total, setTotal] = useState(0);
  const [disclaimer, setDisclaimer] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [showSubmitForm, setShowSubmitForm] = useState(true);
  const [query, setQuery] = useState('');
  const [outcomeFilter, setOutcomeFilter] = useState<'all' | OverallAuditOutcome>('all');

  const fetchAudits = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await voxguardApi.listAudits({
        limit: 50,
        offset: 0,
        outcome: outcomeFilter === 'all' ? undefined : outcomeFilter,
      });
      setAudits(res.items);
      setTotal(res.total);
      setDisclaimer(res.compliance_disclaimer);
    } catch (err) {
      setAudits([]);
      setTotal(0);
      if (err instanceof VoxGuardApiError) {
        setError(`[${err.code}] ${err.message}`);
      } else {
        setError('Unable to load audit records from backend API.');
      }
    } finally {
      setLoading(false);
    }
  }, [outcomeFilter]);

  useEffect(() => {
    void fetchAudits();
  }, [fetchAudits]);

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    if (!q) return audits;
    return audits.filter(
      (item) =>
        item.audit_id.toLowerCase().includes(q) ||
        item.conversation_id.toLowerCase().includes(q) ||
        item.agent_id.toLowerCase().includes(q) ||
        item.queue.toLowerCase().includes(q)
    );
  }, [audits, query]);

  const handleCreated = (record: AuditRecordResponse) => {
    onAuditSubmitted(record);
    void fetchAudits();
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <h1 className="text-[22px] font-semibold tracking-tight text-[#181C19]">Call Audits</h1>
          <p className="mt-1 text-[13.5px] text-[#646B65]">
            Submit synthetic conversations for verification and inspect persisted backend audit records
          </p>
        </div>

        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={() => void fetchAudits()}
            disabled={loading}
            className="inline-flex items-center gap-1.5 rounded-md border border-[#D4D1C8] bg-white px-3 py-1.5 text-[12.5px] font-medium text-[#181C19] shadow-card hover:bg-[#F2F0EA] disabled:opacity-60"
          >
            <RefreshCw className={`h-3.5 w-3.5 text-[#646B65] ${loading ? 'animate-spin' : ''}`} />
            Refresh
          </button>
          <button
            type="button"
            onClick={() => setShowSubmitForm((prev) => !prev)}
            className="inline-flex items-center gap-1.5 rounded-md bg-[#15291E] px-3 py-1.5 text-[12.5px] font-medium text-white shadow-card hover:bg-[#1E382A]"
          >
            <Plus className="h-3.5 w-3.5" />
            {showSubmitForm ? 'Hide Submission Form' : 'Submit Conversation'}
          </button>
        </div>
      </div>

      {showSubmitForm && (
        <AuditSubmissionPanel
          onAuditCreated={handleCreated}
          onInspectAudit={onInspectAudit}
        />
      )}

      {/* Filters Toolbar */}
      <div className="flex flex-col gap-3 rounded-lg border border-[#E5E3DC] bg-white p-4 shadow-card md:flex-row md:items-center md:justify-between">
        <div className="relative flex-1 md:max-w-sm">
          <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-[#8A918B]" />
          <input
            type="text"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Filter by Audit ID, Conversation ID, agent, queue..."
            className="w-full rounded-md border border-[#D4D1C8] bg-[#FAF9F6] py-1.5 pl-9 pr-3 text-[13px] text-[#181C19] placeholder:text-[#8A918B] focus:border-[#5C7C68] focus:bg-white focus:outline-none"
          />
        </div>

        <div className="flex flex-wrap items-center gap-1 rounded-md border border-[#E5E3DC] bg-[#FAF9F6] p-0.5">
          {(
            [
              { id: 'all', label: 'All' },
              { id: 'violation_detected', label: 'Violation Detected' },
              { id: 'no_violation_detected', label: 'No Violation' },
              { id: 'indeterminate', label: 'Indeterminate' },
            ] as const
          ).map((status) => (
            <button
              key={status.id}
              type="button"
              onClick={() => setOutcomeFilter(status.id)}
              className={`rounded px-2.5 py-1 text-[12px] font-medium transition-colors ${
                outcomeFilter === status.id
                  ? 'bg-[#15291E] text-white'
                  : 'text-[#646B65] hover:text-[#181C19]'
              }`}
            >
              {status.label}
            </button>
          ))}
        </div>
      </div>

      {error && (
        <div
          role="alert"
          className="flex items-start justify-between gap-3 rounded-lg border border-[#E7C6C0] bg-[#FDF3F1] px-4 py-3 text-[13px] text-[#963C30]"
        >
          <div className="flex items-start gap-2">
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
            <span>{error}</span>
          </div>
          <button
            type="button"
            onClick={() => void fetchAudits()}
            className="shrink-0 rounded border border-[#E7C6C0] bg-white px-2.5 py-1 text-[12px] font-medium text-[#963C30]"
          >
            Retry
          </button>
        </div>
      )}

      {/* Results Table */}
      <div className="rounded-lg border border-[#E5E3DC] bg-white shadow-card">
        <div className="flex items-center justify-between border-b border-[#E5E3DC] px-5 py-3">
          <span className="text-[12.5px] font-medium text-[#646B65]">
            Showing <span className="tabular-nums text-[#181C19]">{filtered.length}</span> of{' '}
            <span className="tabular-nums text-[#181C19]">{total}</span> stored audit records
          </span>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full border-collapse text-left">
            <thead>
              <tr className="border-b border-[#E5E3DC] bg-[#FAF9F6] text-[11.5px] font-medium uppercase tracking-wider text-[#646B65]">
                <th className="px-5 py-3">Audit ID</th>
                <th className="px-4 py-3">Conversation ID</th>
                <th className="px-4 py-3">Queue / Agent</th>
                <th className="px-4 py-3">Created (UTC)</th>
                <th className="px-4 py-3">Detections</th>
                <th className="px-4 py-3">Severity</th>
                <th className="px-4 py-3">Latency</th>
                <th className="px-4 py-3">Outcome</th>
                <th className="px-5 py-3 text-right">Details</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#EFECE5] text-[13px]">
              {loading ? (
                <tr>
                  <td colSpan={9} className="px-5 py-10 text-center text-[13px] text-[#646B65]">
                    Loading audit records...
                  </td>
                </tr>
              ) : filtered.length === 0 ? (
                <tr>
                  <td colSpan={9} className="px-5 py-10 text-center text-[13px] text-[#646B65]">
                    No audit records found. Submit a synthetic conversation above to persist an audit.
                  </td>
                </tr>
              ) : (
                filtered.map((item) => (
                  <tr key={item.audit_id} className="transition-colors hover:bg-[#FAF9F6]">
                    <td className="whitespace-nowrap px-5 py-3.5 font-mono text-[12.5px] font-medium text-[#181C19]">
                      {item.audit_id}
                    </td>
                    <td className="whitespace-nowrap px-4 py-3.5 font-mono text-[12.5px] text-[#373D38]">
                      {item.conversation_id}
                    </td>
                    <td className="px-4 py-3.5">
                      <div className="whitespace-nowrap font-medium text-[#181C19]">{item.queue}</div>
                      <div className="whitespace-nowrap font-mono text-[11.5px] text-[#8A918B]">
                        {item.agent_id}
                      </div>
                    </td>
                    <td className="tabular-nums whitespace-nowrap px-4 py-3.5 font-mono text-[12px] text-[#646B65]">
                      {new Date(item.created_at).toLocaleString()}
                    </td>
                    <td className="tabular-nums whitespace-nowrap px-4 py-3.5 text-[#373D38]">
                      {item.detected_count} det · {item.indeterminate_count} ind
                    </td>
                    <td className="px-4 py-3.5">
                      {item.highest_severity_detected ? (
                        <SeverityBadge severity={item.highest_severity_detected} />
                      ) : (
                        <span className="text-[12px] text-[#8A918B]">—</span>
                      )}
                    </td>
                    <td className="tabular-nums whitespace-nowrap px-4 py-3.5 text-[#646B65]">
                      {item.latency_ms.toFixed(2)} ms
                    </td>
                    <td className="px-4 py-3.5">
                      <OverallOutcomeBadge outcome={item.overall_outcome} />
                    </td>
                    <td className="px-5 py-3.5 text-right">
                      <button
                        type="button"
                        onClick={() => onInspectAudit(item.audit_id)}
                        className="rounded border border-[#D4D1C8] bg-white px-2.5 py-1 text-[12px] font-medium text-[#181C19] transition-colors hover:border-[#5C7C68] hover:bg-[#F2F6F3]"
                      >
                        Inspect
                      </button>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>

      <DisclaimerBanner disclaimer={disclaimer} />
    </div>
  );
};
