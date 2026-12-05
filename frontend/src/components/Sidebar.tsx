import React from 'react';
import {
  LayoutDashboard,
  PhoneCall,
  AlertOctagon,
  ShieldCheck,
  FileBarChart2,
  Settings,
  RefreshCw,
  X,
} from 'lucide-react';
import { HealthResponse, NavPage } from '../types/compliance';

export type ApiConnectionStatus = 'loading' | 'connected' | 'degraded' | 'offline';

interface SidebarProps {
  activePage: NavPage;
  onNavigate: (page: NavPage) => void;
  violationCount: number;
  apiStatus: ApiConnectionStatus;
  health: HealthResponse | null;
  onRefreshHealth: () => void;
  mobileOpen: boolean;
  onCloseMobile: () => void;
}

const NAV_ITEMS: {
  id: NavPage;
  label: string;
  icon: React.ComponentType<{ className?: string }>;
}[] = [
  { id: 'overview', label: 'Overview', icon: LayoutDashboard },
  { id: 'call-audits', label: 'Call Audits', icon: PhoneCall },
  { id: 'violation-details', label: 'Violation Details', icon: AlertOctagon },
  { id: 'policy-rules', label: 'Policy Rules', icon: ShieldCheck },
  { id: 'audit-reports', label: 'Audit Reports', icon: FileBarChart2 },
  { id: 'settings', label: 'Settings', icon: Settings },
];

export const Sidebar: React.FC<SidebarProps> = ({
  activePage,
  onNavigate,
  violationCount,
  apiStatus,
  health,
  onRefreshHealth,
  mobileOpen,
  onCloseMobile,
}) => {
  const handleSelect = (page: NavPage) => {
    onNavigate(page);
    onCloseMobile();
  };

  const statusMeta: Record<
    ApiConnectionStatus,
    { label: string; dotClass: string; subtitle: string }
  > = {
    loading: {
      label: 'Checking API...',
      dotClass: 'bg-[#9BB0A1]',
      subtitle: 'Connecting to /health',
    },
    connected: {
      label: 'Connected',
      dotClass: 'bg-[#6EA882]',
      subtitle: health
        ? `Prototype · ${health.policies_loaded} rules · ${health.policy_version}`
        : 'Backend API operational',
    },
    degraded: {
      label: 'Degraded',
      dotClass: 'bg-[#C9A25E]',
      subtitle: 'Database readiness check failed',
    },
    offline: {
      label: 'API Unreachable',
      dotClass: 'bg-[#C96B5E]',
      subtitle: 'Backend offline at /health',
    },
  };

  const statusInfo = statusMeta[apiStatus];

  return (
    <>
      {mobileOpen && (
        <div
          className="fixed inset-0 z-30 bg-black/30 lg:hidden"
          onClick={onCloseMobile}
          aria-hidden="true"
        />
      )}
      <aside
        className={`fixed inset-y-0 left-0 z-40 flex w-64 flex-col bg-[#15291E] text-[#E6ECE7] transition-transform duration-200 lg:static lg:translate-x-0 ${
          mobileOpen ? 'translate-x-0' : '-translate-x-full'
        }`}
      >
        {/* Brand Header */}
        <div className="flex items-start justify-between border-b border-white/10 px-5 py-5">
          <div className="flex items-center gap-3">
            <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-md border border-white/15 bg-[#1E382A]">
              <svg
                viewBox="0 0 24 24"
                fill="none"
                className="h-4 w-4 text-[#A9C2B1]"
                aria-hidden="true"
              >
                <path
                  d="M12 3L4.5 6.2V11.8C4.5 16.4 7.7 20.5 12 21.8C16.3 20.5 19.5 16.4 19.5 11.8V6.2L12 3Z"
                  stroke="currentColor"
                  strokeWidth="1.75"
                  strokeLinejoin="round"
                />
                <path
                  d="M8.5 12.2H10L11.2 9.5L12.8 14.5L14 12.2H15.5"
                  stroke="currentColor"
                  strokeWidth="1.65"
                  strokeLinecap="round"
                  strokeLinejoin="round"
                />
              </svg>
            </div>
            <div>
              <div className="text-[13px] font-semibold tracking-[0.14em] text-white">
                VOXGUARD
              </div>
              <div className="mt-0.5 text-[10px] font-medium tracking-[0.09em] text-[#9BB0A1]">
                VOICE SAFETY &amp; COMPLIANCE
              </div>
            </div>
          </div>

          <button
            type="button"
            onClick={onCloseMobile}
            className="rounded p-1 text-[#9BB0A1] hover:bg-white/10 hover:text-white lg:hidden"
            aria-label="Close navigation"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        {/* Workspace Navigation */}
        <div className="flex-1 overflow-y-auto px-3 py-5">
          <div className="mb-2 px-3 text-[10px] font-semibold tracking-[0.12em] text-[#7D9484]">
            WORKSPACE
          </div>
          <nav className="space-y-0.5" aria-label="Main Navigation">
            {NAV_ITEMS.map((item) => {
              const Icon = item.icon;
              const isActive = activePage === item.id;
              return (
                <button
                  key={item.id}
                  type="button"
                  onClick={() => handleSelect(item.id)}
                  className={`group flex w-full items-center justify-between rounded-md px-3 py-2 text-left text-[13.5px] font-medium transition-colors ${
                    isActive
                      ? 'bg-[#213D2E] text-white'
                      : 'text-[#B9C8BD] hover:bg-white/[0.06] hover:text-white'
                  }`}
                >
                  <span className="flex items-center gap-2.5">
                    <Icon
                      className={`h-4 w-4 shrink-0 ${
                        isActive ? 'text-[#9CC0A7]' : 'text-[#839B8B] group-hover:text-[#B9C8BD]'
                      }`}
                    />
                    <span>{item.label}</span>
                  </span>
                  {item.id === 'violation-details' && violationCount > 0 && (
                    <span className="tabular-nums rounded bg-white/10 px-1.5 py-0.5 text-[11px] font-medium text-[#D5E2D8]">
                      {violationCount}
                    </span>
                  )}
                </button>
              );
            })}
          </nav>
        </div>

        {/* System Status Footer */}
        <div className="border-t border-white/10 p-4">
          <div className="rounded-md border border-white/10 bg-[#102118] px-3.5 py-3">
            <div className="flex items-center justify-between">
              <div className="text-[10px] font-semibold tracking-[0.12em] text-[#7D9484]">
                API STATUS
              </div>
              <button
                type="button"
                onClick={onRefreshHealth}
                title="Refresh API status"
                aria-label="Refresh API status"
                className="rounded p-0.5 text-[#8DA595] transition-colors hover:bg-white/10 hover:text-white"
              >
                <RefreshCw className="h-3 w-3" />
              </button>
            </div>
            <div className="mt-1.5 flex items-center justify-between">
              <div className="flex items-center gap-2">
                <span className={`h-2 w-2 rounded-full ${statusInfo.dotClass}`} />
                <span className="text-[13px] font-medium text-white">{statusInfo.label}</span>
              </div>
              {health?.version && (
                <span className="font-mono text-[10.5px] text-[#8DA595]">
                  {health.version.replace('-prototype', '')}
                </span>
              )}
            </div>
            <div className="mt-1 text-[11px] text-[#8DA595]">{statusInfo.subtitle}</div>
          </div>
        </div>
      </aside>
    </>
  );
};
