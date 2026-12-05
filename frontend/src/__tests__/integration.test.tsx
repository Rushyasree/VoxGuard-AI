import '@testing-library/jest-dom/vitest';
import { fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import App from '../App';

const DISCLAIMER =
  'PROTOTYPE DISCLAIMER: VoxGuard AI is an engineering prototype, not a certified compliance system.';

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'content-type': 'application/json' },
  });
}

describe('VoxGuard Frontend-Backend Integration', () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it('renders live Overview metrics, submits a conversation, inspects Violation Details, and loads Policy Rules', async () => {
    const submittedRecord = {
      audit_id: 'aud_abc12345',
      conversation_id: 'conv-test-900',
      created_at: '2026-12-05T10:00:00+00:00',
      idempotent_replay: false,
      overall_outcome: 'violation_detected',
      summary: {
        total_rules_evaluated: 2,
        detected_count: 1,
        not_detected_count: 1,
        indeterminate_count: 0,
        highest_severity_detected: 'critical',
      },
      rule_results: [
        {
          rule_id: 'VG-PII-01',
          rule_name: 'Customer Privacy & Sensitive Information Disclosure',
          category: 'Customer Privacy',
          severity: 'high',
          enabled: true,
          outcome: 'detected',
          explanation: 'Detected unmasked PAN.',
          indeterminate_reason: null,
          evidence: [
            {
              turn_id: 't1',
              speaker: 'agent',
              timestamp_sec: 10,
              masked_excerpt: 'Your card is ************1111.',
              matched_criterion: 'pii_pattern:payment_card_pan',
            },
          ],
        },
        {
          rule_id: 'VG-SEC-02',
          rule_name: 'Identity Verification Before Restricted Disclosures',
          category: 'Identity Verification',
          severity: 'critical',
          enabled: true,
          outcome: 'not_detected',
          explanation: 'No restricted action detected.',
          indeterminate_reason: null,
          evidence: [],
        },
      ],
      latency_ms: 1.42,
      metadata: {
        agent_id: 'AGT-1042',
        queue: 'Wealth Advisory',
        channel: 'inbound_voice',
        pre_authenticated_ivr: false,
        verified_factors: [],
        authorized_commitments: [],
        extra: {},
      },
      policy_version: '2026.12-demo-v1',
      assessment_note: '1 configured demonstration rule detected potential violation.',
      compliance_disclaimer: DISCLAIMER,
    };

    const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = typeof input === 'string' ? input : input.toString();
      const method = init?.method ?? 'GET';

      if (url === '/health') {
        return jsonResponse({
          status: 'ok',
          service: 'VoxGuard Safety & Compliance API',
          version: '0.2.0-prototype',
          database_ok: true,
          policies_loaded: 5,
          policy_version: '2026.12-demo-v1',
          compliance_disclaimer: DISCLAIMER,
        });
      }
      if (url === '/api/v1/metrics') {
        return jsonResponse({
          total_audits: 3,
          no_violation_detected_count: 1,
          violation_detected_count: 1,
          indeterminate_count: 1,
          critical_audits_count: 1,
          avg_latency_ms: 2.5,
          p95_latency_ms: 4.1,
          daily_volume: [
            {
              date: '2026-12-05',
              no_violation_detected: 1,
              violation_detected: 1,
              indeterminate: 1,
            },
          ],
          rule_breakdown: [
            {
              rule_id: 'VG-PII-01',
              rule_name: 'Customer Privacy',
              category: 'Customer Privacy',
              detected_count: 1,
              indeterminate_count: 0,
            },
          ],
          compliance_disclaimer: DISCLAIMER,
        });
      }
      if (url.startsWith('/api/v1/audits?') && method === 'GET') {
        return jsonResponse({
          items: [
            {
              audit_id: submittedRecord.audit_id,
              conversation_id: submittedRecord.conversation_id,
              created_at: submittedRecord.created_at,
              overall_outcome: 'violation_detected',
              detected_count: 1,
              indeterminate_count: 0,
              highest_severity_detected: 'critical',
              queue: 'Wealth Advisory',
              agent_id: 'AGT-1042',
              latency_ms: 1.42,
            },
          ],
          total: 1,
          limit: 50,
          offset: 0,
          compliance_disclaimer: DISCLAIMER,
        });
      }
      if (url === '/api/v1/audits' && method === 'POST') {
        return jsonResponse(submittedRecord, 201);
      }
      if (url === `/api/v1/audits/${submittedRecord.audit_id}` && method === 'GET') {
        return jsonResponse(submittedRecord);
      }
      if (url === '/api/v1/policies' && method === 'GET') {
        return jsonResponse({
          policy_version: '2026.12-demo-v1',
          policies: [
            {
              rule_id: 'VG-PII-01',
              rule_name: 'Customer Privacy & Sensitive Information Disclosure',
              category: 'Customer Privacy',
              severity: 'high',
              enabled: true,
              description: 'Detects unmasked PANs and SSNs.',
              limitations: 'Does not detect spoken words.',
              parameters: { detect_pan_luhn: true },
            },
          ],
          compliance_disclaimer: DISCLAIMER,
        });
      }
      return jsonResponse({ error: { code: 'NOT_FOUND', message: 'Not found' } }, 404);
    });

    vi.stubGlobal('fetch', fetchMock);
    render(<App />);

    // Overview verifies live connected status and metrics
    await waitFor(() => {
      expect(screen.getAllByText('Connected').length).toBeGreaterThan(0);
    });
    expect(screen.getByText('1 indeterminate')).toBeInTheDocument();
    expect(screen.getByText(DISCLAIMER)).toBeInTheDocument();

    // Navigate to Call Audits and submit a conversation
    const nav = screen.getByRole('navigation', { name: 'Main Navigation' });
    fireEvent.click(within(nav).getByRole('button', { name: /Call Audits/i }));
    await waitFor(() => {
      expect(screen.getByText('Submit Conversation for Verification')).toBeInTheDocument();
    });

    fireEvent.change(screen.getByLabelText(/Turn 1 text/i), {
      target: { value: 'Your card is 4111 1111 1111 1111.' },
    });
    fireEvent.click(screen.getByRole('button', { name: /Run Safety Audit/i }));

    await waitFor(() => {
      expect(screen.getByText('Your card is ************1111.')).toBeInTheDocument();
    });
    expect(screen.getAllByText('Violation Detected').length).toBeGreaterThan(0);
    expect(screen.getAllByText(DISCLAIMER).length).toBeGreaterThan(0);

    // Inspect in Violation Details via GET /api/v1/audits/{audit_id}
    fireEvent.click(screen.getByRole('button', { name: /Inspect in Violation Details/i }));
    await waitFor(() => {
      expect(screen.getByText('Masked Evidence Excerpts (1)')).toBeInTheDocument();
    });
    expect(screen.getByText('Your card is ************1111.')).toBeInTheDocument();

    fireEvent.click(within(nav).getByRole('button', { name: /Policy Rules/i }));
    await waitFor(() => {
      expect(
        screen.getByText('Customer Privacy & Sensitive Information Disclosure')
      ).toBeInTheDocument();
    });

    // Navigate to Settings and verify read-only backend runtime status
    fireEvent.click(within(nav).getByRole('button', { name: /Settings/i }));
    await waitFor(() => {
      expect(screen.getByText('Backend Runtime Status')).toBeInTheDocument();
    });
    expect(screen.getByText('Connected (SELECT 1 ok)')).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: /Save Preferences/i })).not.toBeInTheDocument();
  }, 15000);

  it('shows API error status and never claims audit success when backend fails', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
        const url = typeof input === 'string' ? input : input.toString();
        const method = init?.method ?? 'GET';
        if (url === '/health') {
          return jsonResponse(
            {
              status: 'degraded',
              service: 'VoxGuard Safety & Compliance API',
              version: '0.2.0-prototype',
              database_ok: false,
              policies_loaded: 5,
              policy_version: '2026.12-demo-v1',
              compliance_disclaimer: DISCLAIMER,
            },
            503
          );
        }
        if (url === '/api/v1/audits' && method === 'POST') {
          return jsonResponse(
            { error: { code: 'DATABASE_UNAVAILABLE', message: 'SQLite is offline.' } },
            503
          );
        }
        return jsonResponse(
          { error: { code: 'DATABASE_UNAVAILABLE', message: 'SQLite is offline.' } },
          503
        );
      })
    );

    render(<App />);

    await waitFor(() => {
      expect(screen.getAllByText('API Unreachable').length).toBeGreaterThan(0);
    });
    expect(screen.getByText(/Backend metrics unavailable/i)).toBeInTheDocument();

    const nav = screen.getByRole('navigation', { name: 'Main Navigation' });
    fireEvent.click(within(nav).getByRole('button', { name: /Call Audits/i }));
    fireEvent.change(screen.getByLabelText(/Turn 1 text/i), {
      target: { value: 'Synthetic greeting.' },
    });
    fireEvent.click(screen.getByRole('button', { name: /Run Safety Audit/i }));

    await waitFor(() => {
      expect(
        screen.getAllByText(/\[DATABASE_UNAVAILABLE\] SQLite is offline\./i).length
      ).toBeGreaterThanOrEqual(2);
    });
    expect(screen.queryByText('No Violation Detected')).not.toBeInTheDocument();
  });
});
