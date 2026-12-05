import { useCallback, useEffect, useState } from 'react';
import { Menu } from 'lucide-react';
import { voxguardApi } from './api/client';
import {
  AuditRecordResponse,
  HealthResponse,
  NavPage,
  WorkspaceSettings,
} from './types/compliance';
import { ApiConnectionStatus, Sidebar } from './components/Sidebar';
import { OverviewPage } from './pages/OverviewPage';
import { CallAuditsPage } from './pages/CallAuditsPage';
import { ViolationDetailsPage } from './pages/ViolationDetailsPage';
import { PolicyRulesPage } from './pages/PolicyRulesPage';
import { AuditReportsPage } from './pages/AuditReportsPage';
import { SettingsPage } from './pages/SettingsPage';

const DEFAULT_WORKSPACE_SETTINGS: WorkspaceSettings = {
  workspaceName: 'VoxGuard Prototype Workspace',
  environment: 'FastAPI + SQLite',
  strictInvariantMode: true,
  autoMaskPii: true,
  latencyBudgetMs: 100,
  retentionDays: 90,
  alertWebhookUrl: '',
  notifyOnCritical: true,
};

export function App() {
  const [activePage, setActivePage] = useState<NavPage>('overview');
  const [settings, setSettings] = useState<WorkspaceSettings>(DEFAULT_WORKSPACE_SETTINGS);
  const [selectedAuditId, setSelectedAuditId] = useState<string | null>(null);
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);

  const [apiStatus, setApiStatus] = useState<ApiConnectionStatus>('loading');
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [violationCount, setViolationCount] = useState(0);
  const [refreshToken, setRefreshToken] = useState(0);

  const refreshHealthAndSummary = useCallback(async () => {
    try {
      const healthRes = await voxguardApi.getHealth();
      setHealth(healthRes);
      setApiStatus(healthRes.status === 'ok' && healthRes.database_ok ? 'connected' : 'degraded');
    } catch {
      setHealth(null);
      setApiStatus('offline');
    }

    try {
      const metricsRes = await voxguardApi.getMetrics();
      setViolationCount(metricsRes.violation_detected_count);
    } catch {
      setViolationCount(0);
    }
  }, []);

  useEffect(() => {
    void refreshHealthAndSummary();
  }, [refreshHealthAndSummary, refreshToken]);

  const handleInspectAudit = (auditId: string) => {
    setSelectedAuditId(auditId);
    setActivePage('violation-details');
  };

  const handleAuditSubmitted = (record: AuditRecordResponse) => {
    setSelectedAuditId(record.audit_id);
    setRefreshToken((t) => t + 1);
  };

  const statusPill = {
    loading: { label: 'Checking...', dot: 'bg-[#8A918B]', text: 'text-[#646B65]' },
    connected: { label: 'Connected', dot: 'bg-[#5C7C68]', text: 'text-[#496654]' },
    degraded: { label: 'Degraded', dot: 'bg-[#C9A25E]', text: 'text-[#846123]' },
    offline: { label: 'API Unreachable', dot: 'bg-[#B84A39]', text: 'text-[#963C30]' },
  }[apiStatus];

  return (
    <div className="flex min-h-screen bg-[#F7F6F2] text-[#181C19]">
      <Sidebar
        activePage={activePage}
        onNavigate={setActivePage}
        violationCount={violationCount}
        apiStatus={apiStatus}
        health={health}
        onRefreshHealth={() => void refreshHealthAndSummary()}
        mobileOpen={mobileMenuOpen}
        onCloseMobile={() => setMobileMenuOpen(false)}
      />

      <div className="flex min-w-0 flex-1 flex-col">
        {/* Mobile Header */}
        <header className="flex items-center justify-between border-b border-[#E5E3DC] bg-white px-4 py-3 lg:hidden">
          <div className="flex items-center gap-2.5">
            <button
              type="button"
              onClick={() => setMobileMenuOpen(true)}
              className="rounded-md border border-[#E5E3DC] p-1.5 text-[#181C19]"
              aria-label="Open navigation"
            >
              <Menu className="h-4 w-4" />
            </button>
            <span className="text-[13px] font-semibold tracking-[0.12em] text-[#15291E]">
              VOXGUARD
            </span>
          </div>
          <span className={`flex items-center gap-1.5 text-[12px] font-medium ${statusPill.text}`}>
            <span className={`h-2 w-2 rounded-full ${statusPill.dot}`} />
            {statusPill.label}
          </span>
        </header>

        {/* Main Workspace Content */}
        <main className="mx-auto w-full max-w-[1280px] flex-1 px-5 py-7 sm:px-8 lg:px-10">
          {activePage === 'overview' && (
            <OverviewPage
              refreshToken={refreshToken}
              onInspectAudit={handleInspectAudit}
              onNavigate={setActivePage}
            />
          )}

          {activePage === 'call-audits' && (
            <CallAuditsPage
              onInspectAudit={handleInspectAudit}
              onAuditSubmitted={handleAuditSubmitted}
            />
          )}

          {activePage === 'violation-details' && (
            <ViolationDetailsPage
              selectedAuditId={selectedAuditId}
              onSelectAuditId={setSelectedAuditId}
              onNavigate={setActivePage}
            />
          )}

          {activePage === 'policy-rules' && <PolicyRulesPage />}

          {activePage === 'audit-reports' && <AuditReportsPage />}

          {activePage === 'settings' && (
            <SettingsPage settings={settings} health={health} onSave={setSettings} />
          )}
        </main>
      </div>
    </div>
  );
}

export default App;
