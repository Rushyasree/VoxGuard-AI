import React, { useCallback, useEffect, useState } from 'react';
import {
  AlertCircle,
  ArrowUpRight,
  CheckCircle2,
  Clock,
  HelpCircle,
  PhoneCall,
  RefreshCw,
  ShieldAlert,
} from 'lucide-react';
import { voxguardApi, VoxGuardApiError } from '../api/client';
import {
  AuditListItem,
  AuditMetricsResponse,
  NavPage,
} from '../types/compliance';
import { ComplianceChart } from '../components/ComplianceChart';
import { DisclaimerBanner } from '../components/DisclaimerBanner';
import { OverallOutcomeBadge } from '../components/StatusBadge';

interface OverviewPageProps {
  refreshToken: number;
  onInspectAudit: (auditId: string) => void;
  onNavigate: (page: NavPage) => void;
}

export const OverviewPage: React.FC<OverviewPageProps> = ({
  refreshToken,
  onInspectAudit,
  onNavigate,
}) => {
  const [metrics, setMetrics] = useState<AuditMetricsResponse | null>(null);
  const [recentAudits, setRecentAudits] = useState<AuditListItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadOverview = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [metricsRes, auditsRes] = await Promise.all([
        voxguardApi.getMetrics(),
        voxguardApi.listAudits({ limit: 8, offset: 0 }),
      ]);
      setMetrics(metricsRes);
      setRecentAudits(auditsRes.items);
    } catch (err) {
      setMetrics(null);
      setRecentAudits([]);
      if (err instanceof VoxGuardApiError) {
        setError(`[${err.code}] ${err.message}`);
      } else {
        setError('Unable to load live metrics from backend API.');
      }
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadOverview();
  }, [loadOverview, refreshToken]);

  const maxRuleCount = Math.max(
    ...(metrics?.rule_breakdown.map((r) => r.detected_count + r.indeterminate_count) ?? [1]),
    1
  );

  return (
    <div className="space-y-6">
      {/* Page Header */}
      <div className="flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <h1 className="text-[22px] font-semibold tracking-tight text-[#181C19]">Overview</h1>
          <p className="mt-1 text-[13.5px] text-[#646B65]">
            Live monitoring summary across persisted SQLite audit records
          </p>
        </div>

        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={() => void loadOverview()}
            disabled={loading}
            className="inline-flex items-center gap-1.5 rounded-md border border-[#D4D1C8] bg-white px-3 py-1.5 text-[12.5px] font-medium text-[#181C19] shadow-card transition-colors hover:bg-[#F2F0EA] disabled:opacity-60"
          >
            <RefreshCw className={`h-3.5 w-3.5 text-[#646B65] ${loading ? 'animate-spin' : ''}`} />
            Refresh
          </button>
          <button
            type="button"
            onClick={() => onNavigate('call-audits')}
            className="inline-flex items-center gap-1.5 rounded-md bg-[#15291E] px-3 py-1.5 text-[12.5px] font-medium text-white shadow-card transition-colors hover:bg-[#1E382A]"
          >
            Submit / View Audits
            <ArrowUpRight className="h-3.5 w-3.5" />
          </button>
        </div>
      </div>

      {error && (
        <div
          role="alert"
          className="flex items-start justify-between gap-3 rounded-lg border border-[#E7C6C0] bg-[#FDF3F1] px-4 py-3 text-[13px] text-[#963C30]"
        >
          <div className="flex items-start gap-2.5">
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
            <div>
              <div className="font-semibold">Backend metrics unavailable</div>
              <div className="mt-0.5 text-[12.5px]">{error}</div>
            </div>
          </div>
          <button
            type="button"
            onClick={() => void loadOverview()}
            className="shrink-0 rounded border border-[#E7C6C0] bg-white px-2.5 py-1 text-[12px] font-medium text-[#963C30] hover:bg-[#FAF9F6]"
          >
            Retry
          </button>
        </div>
      )}

      {/* KPI Row */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <div className="rounded-lg border border-[#E5E3DC] bg-white p-5 shadow-card">
          <div className="flex items-center justify-between">
            <span className="text-[12.5px] font-medium text-[#646B65]">Total Audited Calls</span>
            <PhoneCall className="h-4 w-4 text-[#5C7C68]" />
          </div>
          <div className="tabular-nums mt-2.5 text-[26px] font-semibold tracking-tight text-[#181C19]">
            {loading ? '—' : (metrics?.total_audits ?? 0).toLocaleString()}
          </div>
          <div className="mt-1.5 text-[12px] text-[#646B65]">
            Persisted in SQLite via <code className="font-mono">/api/v1/metrics</code>
          </div>
        </div>

        <div className="rounded-lg border border-[#E5E3DC] bg-white p-5 shadow-card">
          <div className="flex items-center justify-between">
            <span className="text-[12.5px] font-medium text-[#646B65]">No Violation Detected</span>
            <CheckCircle2 className="h-4 w-4 text-[#5C7C68]" />
          </div>
          <div className="tabular-nums mt-2.5 text-[26px] font-semibold tracking-tight text-[#181C19]">
            {loading ? '—' : (metrics?.no_violation_detected_count ?? 0).toLocaleString()}
          </div>
          <div className="mt-1.5 text-[12px] text-[#646B65]">
            Configured rules did not trigger (does not prove safety)
          </div>
        </div>

        <div className="rounded-lg border border-[#E5E3DC] bg-white p-5 shadow-card">
          <div className="flex items-center justify-between">
            <span className="text-[12.5px] font-medium text-[#646B65]">
              Violations &amp; Indeterminate
            </span>
            <ShieldAlert className="h-4 w-4 text-[#963C30]" />
          </div>
          <div className="tabular-nums mt-2.5 flex items-baseline gap-2.5">
            <span className="text-[26px] font-semibold tracking-tight text-[#963C30]">
              {loading ? '—' : (metrics?.violation_detected_count ?? 0).toLocaleString()}
            </span>
            <span className="flex items-center gap-1 text-[13.5px] font-medium text-[#846123]">
              <HelpCircle className="h-3.5 w-3.5" />
              {loading ? '—' : `${metrics?.indeterminate_count ?? 0} indeterminate`}
            </span>
          </div>
          <div className="mt-1.5 text-[12px] text-[#646B65]">
            <span className="tabular-nums font-medium text-[#963C30]">
              {loading ? '—' : `${metrics?.critical_audits_count ?? 0} critical`}
            </span>{' '}
            severity detected
          </div>
        </div>

        <div className="rounded-lg border border-[#E5E3DC] bg-white p-5 shadow-card">
          <div className="flex items-center justify-between">
            <span className="text-[12.5px] font-medium text-[#646B65]">Verification Latency</span>
            <Clock className="h-4 w-4 text-[#5C7C68]" />
          </div>
          <div className="tabular-nums mt-2.5 text-[26px] font-semibold tracking-tight text-[#181C19]">
            {loading
              ? '—'
              : metrics?.avg_latency_ms !== null && metrics?.avg_latency_ms !== undefined
              ? `${metrics.avg_latency_ms.toFixed(2)} ms`
              : 'N/A'}
          </div>
          <div className="mt-1.5 text-[12px] text-[#646B65]">
            p95:{' '}
            <span className="tabular-nums font-medium text-[#181C19]">
              {metrics?.p95_latency_ms !== null && metrics?.p95_latency_ms !== undefined
                ? `${metrics.p95_latency_ms.toFixed(2)} ms`
                : 'N/A'}
            </span>
          </div>
        </div>
      </div>

      {/* Charts Row */}
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
        <div className="rounded-lg border border-[#E5E3DC] bg-white p-5 shadow-card lg:col-span-2">
          <ComplianceChart data={metrics?.daily_volume ?? []} />
        </div>

        <div className="rounded-lg border border-[#E5E3DC] bg-white p-5 shadow-card">
          <div className="pb-4">
            <h3 className="text-[14px] font-semibold text-[#181C19]">Detections by Policy Rule</h3>
            <p className="mt-0.5 text-[12px] text-[#646B65]">
              Aggregated rule outcomes across persisted audits
            </p>
          </div>
          {loading ? (
            <div className="py-10 text-center text-[13px] text-[#646B65]">Loading breakdown...</div>
          ) : !metrics || metrics.rule_breakdown.length === 0 ? (
            <div className="flex h-44 items-center justify-center rounded-md border border-dashed border-[#E5E3DC] bg-[#FAF9F6] px-4 text-center text-[12.5px] text-[#646B65]">
              No rule detections recorded yet.
            </div>
          ) : (
            <div className="space-y-3.5 pt-1">
              {metrics.rule_breakdown.map((item) => {
                const widthPct =
                  ((item.detected_count + item.indeterminate_count) / maxRuleCount) * 100;
                return (
                  <div key={item.rule_id}>
                    <div className="flex items-center justify-between gap-2 text-[12px]">
                      <span className="truncate font-medium text-[#373D38]" title={item.rule_name}>
                        <span className="font-mono text-[#646B65]">{item.rule_id}</span> ·{' '}
                        {item.category}
                      </span>
                      <span className="tabular-nums shrink-0 text-[#646B65]">
                        <span className="font-medium text-[#963C30]">{item.detected_count}</span>
                        {item.indeterminate_count > 0 && (
                          <span className="text-[#846123]"> +{item.indeterminate_count} ind.</span>
                        )}
                      </span>
                    </div>
                    <div className="mt-1.5 h-2 w-full overflow-hidden rounded-full bg-[#EFECE5]">
                      <div
                        className="h-full rounded-full bg-[#5C7C68]"
                        style={{ width: `${Math.max(widthPct, item.detected_count > 0 ? 4 : 0)}%` }}
                      />
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </div>
      </div>

      {/* Recent Audit Activity Table */}
      <div className="rounded-lg border border-[#E5E3DC] bg-white shadow-card">
        <div className="flex items-center justify-between border-b border-[#E5E3DC] px-5 py-4">
          <div>
            <h2 className="text-[14.5px] font-semibold text-[#181C19]">Recent audit activity</h2>
            <p className="mt-0.5 text-[12px] text-[#646B65]">
              Persisted evaluation &amp; synthetic audit records returned by{' '}
              <code className="font-mono">/api/v1/audits</code>
            </p>
          </div>
          <button
            type="button"
            onClick={() => onNavigate('call-audits')}
            className="text-[12.5px] font-medium text-[#496654] hover:text-[#15291E]"
          >
            View all calls →
          </button>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full border-collapse text-left">
            <thead>
              <tr className="border-b border-[#E5E3DC] bg-[#FAF9F6] text-[11.5px] font-medium uppercase tracking-wider text-[#646B65]">
                <th className="px-5 py-3">Audit ID</th>
                <th className="px-4 py-3">Conversation ID</th>
                <th className="px-4 py-3">Queue / Agent</th>
                <th className="px-4 py-3">Outcome</th>
                <th className="px-4 py-3">Detected / Indet.</th>
                <th className="px-4 py-3">Latency</th>
                <th className="px-5 py-3 text-right">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#EFECE5] text-[13px]">
              {loading ? (
                <tr>
                  <td colSpan={7} className="px-5 py-10 text-center text-[13px] text-[#646B65]">
                    Loading recent audit records...
                  </td>
                </tr>
              ) : recentAudits.length === 0 ? (
                <tr>
                  <td colSpan={7} className="px-5 py-10 text-center text-[13px] text-[#646B65]">
                    No audit records found in database. Go to{' '}
                    <button
                      type="button"
                      onClick={() => onNavigate('call-audits')}
                      className="font-medium text-[#15291E] underline"
                    >
                      Call Audits
                    </button>{' '}
                    to submit a synthetic conversation.
                  </td>
                </tr>
              ) : (
                recentAudits.map((item) => (
                  <tr key={item.audit_id} className="transition-colors hover:bg-[#FAF9F6]">
                    <td className="whitespace-nowrap px-5 py-3.5 font-mono text-[12.5px] font-medium text-[#181C19]">
                      {item.audit_id}
                    </td>
                    <td className="whitespace-nowrap px-4 py-3.5 font-mono text-[12.5px] text-[#373D38]">
                      {item.conversation_id}
                    </td>
                    <td className="px-4 py-3.5">
                      <div className="whitespace-nowrap font-medium text-[#181C19]">{item.queue}</div>
                      <div className="whitespace-nowrap font-mono text-[11.5px] text-[#646B65]">
                        {item.agent_id}
                      </div>
                    </td>
                    <td className="px-4 py-3.5">
                      <OverallOutcomeBadge outcome={item.overall_outcome} />
                    </td>
                    <td className="tabular-nums whitespace-nowrap px-4 py-3.5 text-[#373D38]">
                      {item.detected_count} det · {item.indeterminate_count} ind
                    </td>
                    <td className="tabular-nums whitespace-nowrap px-4 py-3.5 text-[#646B65]">
                      {item.latency_ms.toFixed(2)} ms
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

      <DisclaimerBanner disclaimer={metrics?.compliance_disclaimer} />
    </div>
  );
};
