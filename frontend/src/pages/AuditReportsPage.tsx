import React, { useCallback, useEffect, useState } from 'react';
import { AlertCircle, Download, FileText, RefreshCw } from 'lucide-react';
import { voxguardApi, VoxGuardApiError } from '../api/client';
import { AuditListItem, AuditMetricsResponse } from '../types/compliance';
import { DisclaimerBanner } from '../components/DisclaimerBanner';

export const AuditReportsPage: React.FC = () => {
  const [metrics, setMetrics] = useState<AuditMetricsResponse | null>(null);
  const [audits, setAudits] = useState<AuditListItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadData = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [metricsRes, auditsRes] = await Promise.all([
        voxguardApi.getMetrics(),
        voxguardApi.listAudits({ limit: 100, offset: 0 }),
      ]);
      setMetrics(metricsRes);
      setAudits(auditsRes.items);
    } catch (err) {
      setMetrics(null);
      setAudits([]);
      if (err instanceof VoxGuardApiError) {
        setError(`[${err.code}] ${err.message}`);
      } else {
        setError('Unable to load live report data from backend API.');
      }
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadData();
  }, [loadData]);

  const triggerDownload = (filename: string, content: string, mimeType: string) => {
    const blob = new Blob([content], { type: mimeType });
    const url = URL.createObjectURL(blob);
    const link = document.createElement('a');
    link.href = url;
    link.download = filename;
    document.body.appendChild(link);
    link.click();
    link.remove();
    URL.revokeObjectURL(url);
  };

  const handleExportCsv = () => {
    const headers = [
      'audit_id',
      'conversation_id',
      'created_at',
      'overall_outcome',
      'detected_count',
      'indeterminate_count',
      'highest_severity_detected',
      'queue',
      'agent_id',
      'latency_ms',
    ];
    const rows = audits.map((a) =>
      [
        a.audit_id,
        a.conversation_id,
        a.created_at,
        a.overall_outcome,
        a.detected_count,
        a.indeterminate_count,
        a.highest_severity_detected ?? '',
        `"${a.queue.replace(/"/g, '""')}"`,
        a.agent_id,
        a.latency_ms,
      ].join(',')
    );
    triggerDownload(
      `voxguard-audit-export-${new Date().toISOString().slice(0, 10)}.csv`,
      `${headers.join(',')}\n${rows.join('\n')}\n`,
      'text/csv'
    );
  };

  const handleExportJson = () => {
    triggerDownload(
      `voxguard-audit-export-${new Date().toISOString().slice(0, 10)}.json`,
      JSON.stringify({ metrics, records: audits }, null, 2),
      'application/json'
    );
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <h1 className="text-[22px] font-semibold tracking-tight text-[#181C19]">Audit Reports</h1>
          <p className="mt-1 text-[13.5px] text-[#646B65]">
            On-demand compliance exports generated from persisted SQLite audit records
          </p>
        </div>

        <button
          type="button"
          onClick={() => void loadData()}
          disabled={loading}
          className="inline-flex items-center gap-1.5 rounded-md border border-[#D4D1C8] bg-white px-3 py-1.5 text-[12.5px] font-medium text-[#181C19] shadow-card hover:bg-[#F2F0EA] disabled:opacity-60"
        >
          <RefreshCw className={`h-3.5 w-3.5 text-[#646B65] ${loading ? 'animate-spin' : ''}`} />
          Refresh
        </button>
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

      {/* Live Aggregate Summary */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
        <div className="rounded-lg border border-[#E5E3DC] bg-white p-5 shadow-card">
          <div className="text-[12.5px] font-medium text-[#646B65]">Persisted Audits</div>
          <div className="tabular-nums mt-2 text-[24px] font-semibold text-[#181C19]">
            {loading ? '—' : (metrics?.total_audits ?? 0).toLocaleString()}
          </div>
          <div className="mt-1 text-[12px] text-[#646B65]">
            {loading
              ? 'Loading...'
              : `${metrics?.no_violation_detected_count ?? 0} no violation detected`}
          </div>
        </div>
        <div className="rounded-lg border border-[#E5E3DC] bg-white p-5 shadow-card">
          <div className="text-[12.5px] font-medium text-[#646B65]">Violations Detected</div>
          <div className="tabular-nums mt-2 text-[24px] font-semibold text-[#963C30]">
            {loading ? '—' : (metrics?.violation_detected_count ?? 0).toLocaleString()}
          </div>
          <div className="mt-1 text-[12px] text-[#646B65]">
            {loading ? 'Loading...' : `${metrics?.critical_audits_count ?? 0} critical severity`}
          </div>
        </div>
        <div className="rounded-lg border border-[#E5E3DC] bg-white p-5 shadow-card">
          <div className="text-[12.5px] font-medium text-[#646B65]">Indeterminate Outcomes</div>
          <div className="tabular-nums mt-2 text-[24px] font-semibold text-[#846123]">
            {loading ? '—' : (metrics?.indeterminate_count ?? 0).toLocaleString()}
          </div>
          <div className="mt-1 text-[12px] text-[#646B65]">
            Missing timestamps, auth context, or degraded turns
          </div>
        </div>
      </div>

      {/* Live Export Card */}
      <div className="rounded-lg border border-[#E5E3DC] bg-white shadow-card">
        <div className="border-b border-[#E5E3DC] px-5 py-4">
          <h2 className="text-[14.5px] font-semibold text-[#181C19]">Live Database Export</h2>
        </div>

        <div className="flex flex-col gap-4 px-5 py-5 md:flex-row md:items-center md:justify-between">
          <div className="flex items-start gap-3">
            <div className="mt-0.5 flex h-9 w-9 shrink-0 items-center justify-center rounded-md border border-[#E5E3DC] bg-[#FAF9F6]">
              <FileText className="h-4 w-4 text-[#5C7C68]" />
            </div>
            <div>
              <div className="text-[14px] font-semibold text-[#181C19]">
                Persisted Audit Snapshot (up to 100 latest records + aggregate metrics)
              </div>
              <p className="mt-0.5 text-[12.5px] text-[#646B65]">
                Exports only stored audit summaries and masked findings. Scheduled periodic report
                archiving is not implemented in this prototype backend.
              </p>
            </div>
          </div>

          <div className="flex shrink-0 items-center gap-2">
            <button
              type="button"
              onClick={handleExportCsv}
              disabled={loading || audits.length === 0}
              className="inline-flex items-center gap-1.5 rounded-md border border-[#D4D1C8] bg-white px-3 py-1.5 text-[12px] font-medium text-[#181C19] transition-colors hover:bg-[#F2F0EA] disabled:opacity-50"
            >
              <Download className="h-3.5 w-3.5 text-[#646B65]" />
              CSV
            </button>
            <button
              type="button"
              onClick={handleExportJson}
              disabled={loading || audits.length === 0}
              className="inline-flex items-center gap-1.5 rounded-md border border-[#D4D1C8] bg-white px-3 py-1.5 text-[12px] font-medium text-[#181C19] transition-colors hover:bg-[#F2F0EA] disabled:opacity-50"
            >
              <Download className="h-3.5 w-3.5 text-[#646B65]" />
              JSON
            </button>
          </div>
        </div>
      </div>

      <DisclaimerBanner disclaimer={metrics?.compliance_disclaimer} />
    </div>
  );
};
