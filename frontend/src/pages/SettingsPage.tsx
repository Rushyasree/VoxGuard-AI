import React, { useCallback, useEffect, useState } from 'react';
import { AlertCircle, RefreshCw } from 'lucide-react';
import { voxguardApi, VoxGuardApiError } from '../api/client';
import { HealthResponse, PolicyListResponse } from '../types/compliance';
import { DisclaimerBanner } from '../components/DisclaimerBanner';

interface SettingsPageProps {
  health: HealthResponse | null;
  onRefreshHealth: () => void;
}

export const SettingsPage: React.FC<SettingsPageProps> = ({
  health,
  onRefreshHealth,
}) => {
  const [policyInfo, setPolicyInfo] = useState<PolicyListResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadRuntimeInfo = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await voxguardApi.getPolicies();
      setPolicyInfo(res);
    } catch (err) {
      setPolicyInfo(null);
      if (err instanceof VoxGuardApiError) {
        setError(`[${err.code}] ${err.message}`);
      } else {
        setError('Unable to read policy runtime metadata from backend API.');
      }
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadRuntimeInfo();
  }, [loadRuntimeInfo]);

  const handleRefresh = () => {
    onRefreshHealth();
    void loadRuntimeInfo();
  };

  return (
    <div className="max-w-3xl space-y-5">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <h1 className="text-[22px] font-semibold tracking-tight text-[#181C19]">Settings</h1>
          <p className="mt-1 text-[13.5px] text-[#646B65]">
            Read-only runtime status and backend configuration reported by the FastAPI service
          </p>
        </div>

        <button
          type="button"
          onClick={handleRefresh}
          disabled={loading}
          className="inline-flex items-center gap-1.5 rounded-md border border-[#D4D1C8] bg-white px-3 py-1.5 text-[12.5px] font-medium text-[#181C19] shadow-card hover:bg-[#F2F0EA] disabled:opacity-60"
        >
          <RefreshCw className={`h-3.5 w-3.5 text-[#646B65] ${loading ? 'animate-spin' : ''}`} />
          Refresh Status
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

      <div className="rounded-lg border border-[#E5E3DC] bg-white p-5 shadow-card">
        <h2 className="text-[14.5px] font-semibold text-[#181C19]">Backend Runtime Status</h2>
        <p className="mt-0.5 text-[12px] text-[#646B65]">
          Values reported directly by <code className="font-mono">GET /health</code>
        </p>

        <dl className="mt-4 grid grid-cols-1 gap-4 text-[13px] sm:grid-cols-2">
          <div className="rounded-md border border-[#EFECE5] bg-[#FAF9F6] px-3.5 py-2.5">
            <dt className="text-[11.5px] font-medium text-[#646B65]">Service</dt>
            <dd className="mt-1 font-medium text-[#181C19]">
              {health ? health.service : 'Backend API unreachable'}
            </dd>
          </div>
          <div className="rounded-md border border-[#EFECE5] bg-[#FAF9F6] px-3.5 py-2.5">
            <dt className="text-[11.5px] font-medium text-[#646B65]">API Version &amp; Status</dt>
            <dd className="mt-1 font-mono text-[#181C19]">
              {health ? `${health.version} (${health.status})` : 'unavailable'}
            </dd>
          </div>
          <div className="rounded-md border border-[#EFECE5] bg-[#FAF9F6] px-3.5 py-2.5">
            <dt className="text-[11.5px] font-medium text-[#646B65]">SQLite Readiness</dt>
            <dd className="mt-1 font-medium text-[#181C19]">
              {health ? (health.database_ok ? 'Connected (SELECT 1 ok)' : 'Database error') : 'Unknown'}
            </dd>
          </div>
          <div className="rounded-md border border-[#EFECE5] bg-[#FAF9F6] px-3.5 py-2.5">
            <dt className="text-[11.5px] font-medium text-[#646B65]">Loaded Policy Bundle</dt>
            <dd className="mt-1 font-mono text-[#181C19]">
              {policyInfo
                ? `${policyInfo.policy_version} (${policyInfo.policies.length} rules)`
                : health
                ? `${health.policy_version} (${health.policies_loaded} rules)`
                : 'Unavailable'}
            </dd>
          </div>
        </dl>
      </div>

      <div className="rounded-lg border border-[#E5E3DC] bg-white p-5 shadow-card">
        <h2 className="text-[14.5px] font-semibold text-[#181C19]">Server Configuration Scope</h2>
        <p className="mt-1 text-[13px] leading-relaxed text-[#373D38]">
          Runtime settings and safety rules are configured server-side rather than through browser
          settings persistence:
        </p>
        <ul className="mt-3 list-disc space-y-1.5 pl-5 text-[12.5px] text-[#373D38]">
          <li>
            Policy definitions: <code className="font-mono">backend/app/policies/default_policies.json</code>{' '}
            (overrideable per audit via <code className="font-mono">policy_overrides</code>).
          </li>
          <li>
            Environment variables: <code className="font-mono">VOXGUARD_DATABASE_PATH</code>,{' '}
            <code className="font-mono">VOXGUARD_POLICIES_PATH</code>, and{' '}
            <code className="font-mono">VOXGUARD_CORS_ORIGINS</code>.
          </li>
          <li>
            Privacy rule: raw transcripts and unmasked PII are not retained in application logs or
            stored audit evidence.
          </li>
        </ul>
      </div>

      <DisclaimerBanner disclaimer={health?.compliance_disclaimer ?? policyInfo?.compliance_disclaimer} />
    </div>
  );
};
