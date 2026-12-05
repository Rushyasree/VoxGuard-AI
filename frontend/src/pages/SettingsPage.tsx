import React, { useState } from 'react';
import { Check } from 'lucide-react';
import { HealthResponse, WorkspaceSettings } from '../types/compliance';
import { DisclaimerBanner } from '../components/DisclaimerBanner';

interface SettingsPageProps {
  settings: WorkspaceSettings;
  health: HealthResponse | null;
  onSave: (updated: WorkspaceSettings) => void;
}

export const SettingsPage: React.FC<SettingsPageProps> = ({
  settings,
  health,
  onSave,
}) => {
  const [draft, setDraft] = useState<WorkspaceSettings>(settings);
  const [savedToast, setSavedToast] = useState(false);

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    onSave(draft);
    setSavedToast(true);
    setTimeout(() => setSavedToast(false), 2400);
  };

  return (
    <div className="max-w-3xl space-y-5">
      <div>
        <h1 className="text-[22px] font-semibold tracking-tight text-[#181C19]">Settings</h1>
        <p className="mt-1 text-[13.5px] text-[#646B65]">
          Local UI preferences and connected backend runtime details
        </p>
      </div>

      <form onSubmit={handleSubmit} className="space-y-5">
        <div className="rounded-lg border border-[#E5E3DC] bg-white p-5 shadow-card">
          <h2 className="text-[14.5px] font-semibold text-[#181C19]">Backend Connection</h2>
          <p className="mt-0.5 text-[12px] text-[#646B65]">
            Read-only runtime status reported by <code className="font-mono">GET /health</code>
          </p>

          <div className="mt-4 grid grid-cols-1 gap-4 sm:grid-cols-2">
            <div>
              <label
                htmlFor="workspace-name"
                className="block text-[12.5px] font-medium text-[#373D38]"
              >
                Workspace Label (Local UI)
              </label>
              <input
                id="workspace-name"
                type="text"
                value={draft.workspaceName}
                onChange={(e) => setDraft({ ...draft, workspaceName: e.target.value })}
                className="mt-1.5 w-full rounded-md border border-[#D4D1C8] bg-[#FAF9F6] px-3 py-2 text-[13px] text-[#181C19] focus:border-[#5C7C68] focus:bg-white focus:outline-none"
              />
            </div>

            <div>
              <label
                htmlFor="environment-mode"
                className="block text-[12.5px] font-medium text-[#373D38]"
              >
                Connected Service
              </label>
              <input
                id="environment-mode"
                type="text"
                value={
                  health
                    ? `${health.service} (${health.version})`
                    : 'Backend API unreachable'
                }
                disabled
                className="mt-1.5 w-full rounded-md border border-[#E5E3DC] bg-[#F2F0EA] px-3 py-2 text-[13px] text-[#646B65]"
              />
            </div>
          </div>
        </div>

        <div className="rounded-lg border border-[#E5E3DC] bg-white p-5 shadow-card">
          <h2 className="text-[14.5px] font-semibold text-[#181C19]">
            UI Preferences (Browser Memory Only)
          </h2>
          <p className="mt-0.5 text-[12px] text-[#646B65]">
            Server-side engine rules are configured in{' '}
            <code className="font-mono">backend/app/policies/default_policies.json</code>.
          </p>

          <div className="mt-4 grid grid-cols-1 gap-4 sm:grid-cols-2">
            <div>
              <label
                htmlFor="latency-budget"
                className="block text-[12.5px] font-medium text-[#373D38]"
              >
                Target Verification Latency SLA (ms)
              </label>
              <input
                id="latency-budget"
                type="number"
                min={20}
                max={2000}
                value={draft.latencyBudgetMs}
                onChange={(e) =>
                  setDraft({ ...draft, latencyBudgetMs: Number(e.target.value) || 100 })
                }
                className="tabular-nums mt-1.5 w-full rounded-md border border-[#D4D1C8] bg-[#FAF9F6] px-3 py-2 text-[13px] text-[#181C19] focus:border-[#5C7C68] focus:bg-white focus:outline-none"
              />
            </div>

            <div>
              <label
                htmlFor="retention-days"
                className="block text-[12.5px] font-medium text-[#373D38]"
              >
                Reference Retention Policy (days)
              </label>
              <input
                id="retention-days"
                type="number"
                min={7}
                max={3650}
                value={draft.retentionDays}
                onChange={(e) =>
                  setDraft({ ...draft, retentionDays: Number(e.target.value) || 90 })
                }
                className="tabular-nums mt-1.5 w-full rounded-md border border-[#D4D1C8] bg-[#FAF9F6] px-3 py-2 text-[13px] text-[#181C19] focus:border-[#5C7C68] focus:bg-white focus:outline-none"
              />
            </div>
          </div>
        </div>

        <div className="flex items-center justify-between">
          <div className="text-[12.5px] text-[#496654]">
            {savedToast && (
              <span className="inline-flex items-center gap-1.5 font-medium">
                <Check className="h-4 w-4" />
                Local preferences updated
              </span>
            )}
          </div>
          <button
            type="submit"
            className="rounded-md bg-[#15291E] px-4 py-2 text-[13px] font-medium text-white shadow-card transition-colors hover:bg-[#1E382A]"
          >
            Save Preferences
          </button>
        </div>
      </form>

      <DisclaimerBanner disclaimer={health?.compliance_disclaimer} />
    </div>
  );
};
