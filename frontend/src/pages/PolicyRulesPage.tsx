import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { AlertCircle, RefreshCw } from 'lucide-react';
import { voxguardApi, VoxGuardApiError } from '../api/client';
import { PolicyDefinition } from '../types/compliance';
import { DisclaimerBanner } from '../components/DisclaimerBanner';
import { SeverityBadge } from '../components/StatusBadge';

export const PolicyRulesPage: React.FC = () => {
  const [policies, setPolicies] = useState<PolicyDefinition[]>([]);
  const [policyVersion, setPolicyVersion] = useState<string>('');
  const [disclaimer, setDisclaimer] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [categoryFilter, setCategoryFilter] = useState<string>('all');

  const fetchPolicies = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await voxguardApi.getPolicies();
      setPolicies(res.policies);
      setPolicyVersion(res.policy_version);
      setDisclaimer(res.compliance_disclaimer);
    } catch (err) {
      setPolicies([]);
      if (err instanceof VoxGuardApiError) {
        setError(`[${err.code}] ${err.message}`);
      } else {
        setError('Unable to load policy definitions from backend API.');
      }
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void fetchPolicies();
  }, [fetchPolicies]);

  const categories = useMemo(
    () => ['all', ...Array.from(new Set(policies.map((r) => r.category)))],
    [policies]
  );

  const filtered = useMemo(
    () =>
      categoryFilter === 'all'
        ? policies
        : policies.filter((r) => r.category === categoryFilter),
    [categoryFilter, policies]
  );

  const activeCount = policies.filter((r) => r.enabled).length;
  const criticalCount = policies.filter((r) => r.enabled && r.severity === 'critical').length;

  return (
    <div className="space-y-5">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <h1 className="text-[22px] font-semibold tracking-tight text-[#181C19]">Policy Rules</h1>
          <p className="mt-1 text-[13.5px] text-[#646B65]">
            Configurable demonstration rules loaded from{' '}
            <code className="font-mono">GET /api/v1/policies</code>
            {policyVersion ? ` (${policyVersion})` : ''}
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2 text-[12.5px] text-[#646B65]">
          <span className="rounded-md border border-[#E5E3DC] bg-white px-3 py-1.5 shadow-card">
            Active:{' '}
            <strong className="tabular-nums font-semibold text-[#181C19]">
              {loading ? '—' : `${activeCount}/${policies.length}`}
            </strong>
          </span>
          <span className="rounded-md border border-[#E5E3DC] bg-white px-3 py-1.5 shadow-card">
            Critical Active:{' '}
            <strong className="tabular-nums font-semibold text-[#963C30]">
              {loading ? '—' : criticalCount}
            </strong>
          </span>
          <button
            type="button"
            onClick={() => void fetchPolicies()}
            disabled={loading}
            className="inline-flex items-center gap-1.5 rounded-md border border-[#D4D1C8] bg-white px-3 py-1.5 text-[12.5px] font-medium text-[#181C19] shadow-card hover:bg-[#F2F0EA] disabled:opacity-60"
          >
            <RefreshCw className={`h-3.5 w-3.5 text-[#646B65] ${loading ? 'animate-spin' : ''}`} />
            Refresh
          </button>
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

      {/* Category Filter */}
      {!loading && policies.length > 0 && (
        <div className="flex flex-wrap items-center gap-1.5">
          {categories.map((cat) => (
            <button
              key={cat}
              type="button"
              onClick={() => setCategoryFilter(cat)}
              className={`rounded-md border px-3 py-1.5 text-[12.5px] font-medium transition-colors ${
                categoryFilter === cat
                  ? 'border-[#15291E] bg-[#15291E] text-white'
                  : 'border-[#E5E3DC] bg-white text-[#373D38] hover:bg-[#F2F0EA]'
              }`}
            >
              {cat === 'all' ? 'All Categories' : cat}
            </button>
          ))}
        </div>
      )}

      {/* Rules List */}
      {loading ? (
        <div className="rounded-lg border border-[#E5E3DC] bg-white p-10 text-center text-[13px] text-[#646B65] shadow-card">
          Loading configured demonstration policy rules...
        </div>
      ) : filtered.length === 0 ? (
        <div className="rounded-lg border border-[#E5E3DC] bg-white p-10 text-center text-[13px] text-[#646B65] shadow-card">
          No policy rules returned by the backend API.
        </div>
      ) : (
        <div className="space-y-3">
          {filtered.map((rule) => (
            <div
              key={rule.rule_id}
              className={`rounded-lg border bg-white p-5 shadow-card ${
                rule.enabled ? 'border-[#E5E3DC]' : 'border-[#E5E3DC] bg-[#FAF9F6] opacity-80'
              }`}
            >
              <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
                <div className="space-y-1.5">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="rounded bg-[#F2F0EA] px-2 py-0.5 font-mono text-[11.5px] font-semibold text-[#181C19]">
                      {rule.rule_id}
                    </span>
                    <h2 className="text-[14.5px] font-semibold text-[#181C19]">{rule.rule_name}</h2>
                    <SeverityBadge severity={rule.severity} />
                    <span className="rounded border border-[#E5E3DC] bg-[#FAF9F6] px-2 py-0.5 text-[11px] font-medium text-[#646B65]">
                      {rule.category}
                    </span>
                  </div>
                  <p className="text-[13px] leading-relaxed text-[#373D38]">{rule.description}</p>
                  <p className="text-[12px] text-[#646B65]">
                    <strong className="font-medium text-[#373D38]">Known limitations:</strong>{' '}
                    {rule.limitations}
                  </p>
                </div>

                <span
                  className={`shrink-0 rounded border px-2.5 py-1 text-[11.5px] font-medium ${
                    rule.enabled
                      ? 'border-[#C8DACD] bg-[#F1F6F2] text-[#355440]'
                      : 'border-[#D9DDD9] bg-[#F4F5F3] text-[#555C57]'
                  }`}
                >
                  {rule.enabled ? 'Enabled' : 'Disabled'}
                </span>
              </div>

              <div className="mt-3.5 overflow-x-auto rounded border border-[#EFECE5] bg-[#FAF9F6] px-3 py-2 font-mono text-[11.5px] text-[#4C534E]">
                {JSON.stringify(rule.parameters)}
              </div>
            </div>
          ))}
        </div>
      )}

      <DisclaimerBanner disclaimer={disclaimer} />
    </div>
  );
};
