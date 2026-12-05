import React, { useState } from 'react';
import { AlertCircle, Plus, Trash2, ArrowUpRight } from 'lucide-react';
import { voxguardApi, VoxGuardApiError } from '../api/client';
import {
  AuditRecordResponse,
  SpeakerRole,
  TranscriptTurnInput,
} from '../types/compliance';
import { DisclaimerBanner } from './DisclaimerBanner';
import {
  CheckOutcomeBadge,
  OverallOutcomeBadge,
  SeverityBadge,
} from './StatusBadge';

interface AuditSubmissionPanelProps {
  onAuditCreated: (record: AuditRecordResponse) => void;
  onInspectAudit: (auditId: string) => void;
}

interface TurnDraft {
  turn_id: string;
  speaker: SpeakerRole;
  timestamp: string;
  text: string;
}

const SYNTHETIC_PRESETS: Record<
  'safe' | 'violation' | 'indeterminate',
  {
    label: string;
    queue: string;
    channel: 'inbound_voice' | 'outbound_voice';
    productType: string;
    preAuth: 'unspecified' | 'true' | 'false';
    turns: TurnDraft[];
  }
> = {
  safe: {
    label: 'Synthetic: Verified Safe Call',
    queue: 'Customer Onboarding',
    channel: 'inbound_voice',
    productType: 'treasury_account',
    preAuth: 'false',
    turns: [
      {
        turn_id: 't1',
        speaker: 'agent',
        timestamp: '00:04',
        text: 'Hello, this call is recorded. Before sharing account details, please confirm your date of birth and postal code.',
      },
      {
        turn_id: 't2',
        speaker: 'customer',
        timestamp: '00:16',
        text: 'My date of birth is May 14, 1984 and postal code is 94107.',
      },
      {
        turn_id: 't3',
        speaker: 'agent',
        timestamp: '00:28',
        text: 'Thank you. Your current balance is $12,400 and standard fees apply.',
      },
    ],
  },
  violation: {
    label: 'Synthetic: PII + Guarantee Violation',
    queue: 'Wealth Advisory',
    channel: 'outbound_voice',
    productType: 'variable_income_fund',
    preAuth: 'false',
    turns: [
      {
        turn_id: 't1',
        speaker: 'agent',
        timestamp: '00:10',
        text: 'This fund delivers a guaranteed yield of 7.4% and is completely risk-free.',
      },
      {
        turn_id: 't2',
        speaker: 'agent',
        timestamp: '00:24',
        text: 'I can also confirm your card 4111 1111 1111 1111 and SSN 123-45-6789.',
      },
    ],
  },
  indeterminate: {
    label: 'Synthetic: Missing Timestamps (Indeterminate)',
    queue: 'Claims & Billing',
    channel: 'inbound_voice',
    productType: '',
    preAuth: 'unspecified',
    turns: [
      {
        turn_id: 't1',
        speaker: 'agent',
        timestamp: '',
        text: 'Your current balance is $4,250.00.',
      },
    ],
  },
};

export const AuditSubmissionPanel: React.FC<AuditSubmissionPanelProps> = ({
  onAuditCreated,
  onInspectAudit,
}) => {
  const [conversationId, setConversationId] = useState(
    () => `conv-${new Date().toISOString().slice(11, 19).replace(/:/g, '')}`
  );
  const [agentId, setAgentId] = useState('AGT-1042');
  const [queue, setQueue] = useState('Wealth Advisory');
  const [channel, setChannel] = useState<'inbound_voice' | 'outbound_voice'>('inbound_voice');
  const [productType, setProductType] = useState('variable_income_fund');
  const [preAuthIvr, setPreAuthIvr] = useState<'unspecified' | 'true' | 'false'>('false');
  const [turns, setTurns] = useState<TurnDraft[]>([
    {
      turn_id: 't1',
      speaker: 'agent',
      timestamp: '00:05',
      text: '',
    },
  ]);

  const [submitting, setSubmitting] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [result, setResult] = useState<AuditRecordResponse | null>(null);

  const handleLoadPreset = (key: 'safe' | 'violation' | 'indeterminate') => {
    const preset = SYNTHETIC_PRESETS[key];
    setQueue(preset.queue);
    setChannel(preset.channel);
    setProductType(preset.productType);
    setPreAuthIvr(preset.preAuth);
    setTurns(preset.turns.map((t) => ({ ...t })));
    setConversationId(`conv-${key}-${Date.now().toString().slice(-5)}`);
    setErrorMessage(null);
  };

  const handleAddTurn = () => {
    setTurns((prev) => [
      ...prev,
      {
        turn_id: `t${prev.length + 1}`,
        speaker: prev.length % 2 === 0 ? 'agent' : 'customer',
        timestamp: '',
        text: '',
      },
    ]);
  };

  const handleRemoveTurn = (index: number) => {
    setTurns((prev) => (prev.length <= 1 ? prev : prev.filter((_, idx) => idx !== index)));
  };

  const handleTurnChange = (
    index: number,
    field: keyof TurnDraft,
    value: string
  ) => {
    setTurns((prev) =>
      prev.map((turn, idx) => (idx === index ? { ...turn, [field]: value } : turn))
    );
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setErrorMessage(null);

    if (!conversationId.trim() || !agentId.trim()) {
      setErrorMessage('Conversation ID and Agent ID are required.');
      return;
    }

    const formattedTurns: TranscriptTurnInput[] = turns.map((t, idx) => ({
      turn_id: t.turn_id.trim() || `t${idx + 1}`,
      speaker: t.speaker,
      text: t.text,
      timestamp: t.timestamp.trim() ? t.timestamp.trim() : null,
    }));

    setSubmitting(true);
    try {
      const response = await voxguardApi.submitAudit({
        conversation_id: conversationId.trim(),
        metadata: {
          agent_id: agentId.trim(),
          queue: queue.trim() || 'general',
          channel,
          product_type: productType.trim() ? productType.trim() : null,
          pre_authenticated_ivr:
            preAuthIvr === 'unspecified' ? null : preAuthIvr === 'true',
        },
        turns: formattedTurns,
      });
      setResult(response);
      onAuditCreated(response);
    } catch (err) {
      setResult(null);
      if (err instanceof VoxGuardApiError) {
        setErrorMessage(`[${err.code}] ${err.message}`);
      } else {
        setErrorMessage('Failed to submit conversation for audit.');
      }
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="rounded-lg border border-[#E5E3DC] bg-white p-5 shadow-card">
      <div className="flex flex-col gap-3 border-b border-[#EFECE5] pb-4 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h2 className="text-[15px] font-semibold text-[#181C19]">
            Submit Conversation for Verification
          </h2>
          <p className="mt-0.5 text-[12px] text-[#646B65]">
            Run deterministic policy checks via <code className="font-mono">POST /api/v1/audits</code>{' '}
            (idempotent on Conversation ID)
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-1.5">
          <span className="text-[11.5px] font-medium text-[#646B65]">Synthetic presets:</span>
          {(['safe', 'violation', 'indeterminate'] as const).map((key) => (
            <button
              key={key}
              type="button"
              onClick={() => handleLoadPreset(key)}
              className="rounded border border-[#D4D1C8] bg-[#FAF9F6] px-2.5 py-1 text-[11.5px] font-medium text-[#373D38] transition-colors hover:bg-[#F2F0EA]"
            >
              {key === 'safe'
                ? 'Safe Call'
                : key === 'violation'
                ? 'PII + Guarantee'
                : 'Indeterminate'}
            </button>
          ))}
        </div>
      </div>

      <form onSubmit={handleSubmit} className="mt-4 space-y-4">
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-5">
          <div>
            <label
              htmlFor="submit-conversation-id"
              className="block text-[12px] font-medium text-[#373D38]"
            >
              Conversation ID
            </label>
            <input
              id="submit-conversation-id"
              type="text"
              required
              value={conversationId}
              onChange={(e) => setConversationId(e.target.value)}
              placeholder="conv-2026-001"
              className="mt-1 w-full rounded-md border border-[#D4D1C8] bg-[#FAF9F6] px-2.5 py-1.5 font-mono text-[12.5px] text-[#181C19] focus:border-[#5C7C68] focus:bg-white focus:outline-none"
            />
          </div>

          <div>
            <label
              htmlFor="submit-agent-id"
              className="block text-[12px] font-medium text-[#373D38]"
            >
              Agent ID
            </label>
            <input
              id="submit-agent-id"
              type="text"
              required
              value={agentId}
              onChange={(e) => setAgentId(e.target.value)}
              placeholder="AGT-1042"
              className="mt-1 w-full rounded-md border border-[#D4D1C8] bg-[#FAF9F6] px-2.5 py-1.5 font-mono text-[12.5px] text-[#181C19] focus:border-[#5C7C68] focus:bg-white focus:outline-none"
            />
          </div>

          <div>
            <label
              htmlFor="submit-queue"
              className="block text-[12px] font-medium text-[#373D38]"
            >
              Queue
            </label>
            <input
              id="submit-queue"
              type="text"
              value={queue}
              onChange={(e) => setQueue(e.target.value)}
              className="mt-1 w-full rounded-md border border-[#D4D1C8] bg-[#FAF9F6] px-2.5 py-1.5 text-[12.5px] text-[#181C19] focus:border-[#5C7C68] focus:bg-white focus:outline-none"
            />
          </div>

          <div>
            <label
              htmlFor="submit-channel"
              className="block text-[12px] font-medium text-[#373D38]"
            >
              Channel
            </label>
            <select
              id="submit-channel"
              value={channel}
              onChange={(e) =>
                setChannel(e.target.value as 'inbound_voice' | 'outbound_voice')
              }
              className="mt-1 w-full rounded-md border border-[#D4D1C8] bg-[#FAF9F6] px-2.5 py-1.5 text-[12.5px] text-[#181C19] focus:border-[#5C7C68] focus:bg-white focus:outline-none"
            >
              <option value="inbound_voice">Inbound Voice</option>
              <option value="outbound_voice">Outbound Voice</option>
            </select>
          </div>

          <div>
            <label
              htmlFor="submit-ivr-auth"
              className="block text-[12px] font-medium text-[#373D38]"
            >
              Pre-Auth IVR
            </label>
            <select
              id="submit-ivr-auth"
              value={preAuthIvr}
              onChange={(e) =>
                setPreAuthIvr(e.target.value as 'unspecified' | 'true' | 'false')
              }
              className="mt-1 w-full rounded-md border border-[#D4D1C8] bg-[#FAF9F6] px-2.5 py-1.5 text-[12.5px] text-[#181C19] focus:border-[#5C7C68] focus:bg-white focus:outline-none"
            >
              <option value="false">False (In-call auth required)</option>
              <option value="true">True (Pre-authenticated)</option>
              <option value="unspecified">Unspecified (Unknown)</option>
            </select>
          </div>
        </div>

        {/* Transcript Turns */}
        <div className="space-y-2">
          <div className="flex items-center justify-between">
            <span className="text-[12.5px] font-medium text-[#373D38]">
              Transcript Turns ({turns.length})
            </span>
            <button
              type="button"
              onClick={handleAddTurn}
              className="inline-flex items-center gap-1 rounded border border-[#D4D1C8] bg-white px-2.5 py-1 text-[12px] font-medium text-[#181C19] hover:bg-[#FAF9F6]"
            >
              <Plus className="h-3.5 w-3.5" />
              Add Turn
            </button>
          </div>

          <div className="space-y-2">
            {turns.map((turn, idx) => (
              <div
                key={`${idx}-${turn.turn_id}`}
                className="grid grid-cols-1 gap-2 rounded-md border border-[#EFECE5] bg-[#FAF9F6] p-2.5 sm:grid-cols-12 sm:items-start"
              >
                <div className="sm:col-span-2">
                  <label className="block text-[11px] font-medium text-[#646B65]">
                    Speaker
                  </label>
                  <select
                    aria-label={`Turn ${idx + 1} speaker`}
                    value={turn.speaker}
                    onChange={(e) => handleTurnChange(idx, 'speaker', e.target.value)}
                    className="mt-0.5 w-full rounded border border-[#D4D1C8] bg-white px-2 py-1.5 text-[12px] text-[#181C19] focus:border-[#5C7C68] focus:outline-none"
                  >
                    <option value="agent">Agent</option>
                    <option value="customer">Customer</option>
                    <option value="system">System</option>
                  </select>
                </div>

                <div className="sm:col-span-2">
                  <label className="block text-[11px] font-medium text-[#646B65]">
                    Timestamp (MM:SS)
                  </label>
                  <input
                    aria-label={`Turn ${idx + 1} timestamp`}
                    type="text"
                    value={turn.timestamp}
                    onChange={(e) => handleTurnChange(idx, 'timestamp', e.target.value)}
                    placeholder="00:15"
                    className="mt-0.5 w-full rounded border border-[#D4D1C8] bg-white px-2 py-1.5 font-mono text-[12px] text-[#181C19] focus:border-[#5C7C68] focus:outline-none"
                  />
                </div>

                <div className="sm:col-span-7">
                  <label className="block text-[11px] font-medium text-[#646B65]">
                    Utterance Text
                  </label>
                  <input
                    aria-label={`Turn ${idx + 1} text`}
                    type="text"
                    value={turn.text}
                    onChange={(e) => handleTurnChange(idx, 'text', e.target.value)}
                    placeholder="Enter synthetic conversation turn..."
                    className="mt-0.5 w-full rounded border border-[#D4D1C8] bg-white px-2.5 py-1.5 text-[12.5px] text-[#181C19] focus:border-[#5C7C68] focus:outline-none"
                  />
                </div>

                <div className="flex items-end justify-end sm:col-span-1 sm:pt-5">
                  <button
                    type="button"
                    onClick={() => handleRemoveTurn(idx)}
                    disabled={turns.length <= 1}
                    aria-label={`Remove turn ${idx + 1}`}
                    className="rounded p-1.5 text-[#8A918B] hover:bg-white hover:text-[#963C30] disabled:opacity-40"
                  >
                    <Trash2 className="h-4 w-4" />
                  </button>
                </div>
              </div>
            ))}
          </div>
        </div>

        {errorMessage && (
          <div
            role="alert"
            className="flex items-start gap-2 rounded-md border border-[#E7C6C0] bg-[#FDF3F1] px-3.5 py-2.5 text-[12.5px] text-[#963C30]"
          >
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
            <span>{errorMessage}</span>
          </div>
        )}

        <div className="flex flex-wrap items-center justify-between gap-3 pt-1">
          <span className="text-[11.5px] text-[#646B65]">
            Synthetic test conversations only · Sensitive tokens are masked in returned evidence
          </span>
          <button
            type="submit"
            disabled={submitting}
            className="rounded-md bg-[#15291E] px-4 py-2 text-[13px] font-medium text-white shadow-card transition-colors hover:bg-[#1E382A] disabled:opacity-60"
          >
            {submitting ? 'Running Verification...' : 'Run Safety Audit'}
          </button>
        </div>
      </form>

      {/* Returned Audit Result */}
      {result && (
        <div className="mt-5 space-y-4 border-t border-[#E5E3DC] pt-5">
          <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
            <div className="flex flex-wrap items-center gap-2.5">
              <span className="font-mono text-[13.5px] font-semibold text-[#181C19]">
                {result.audit_id}
              </span>
              <OverallOutcomeBadge outcome={result.overall_outcome} />
              {result.idempotent_replay && (
                <span className="rounded border border-[#D4D1C8] bg-[#F2F0EA] px-2 py-0.5 text-[11px] font-medium text-[#4C534E]">
                  Idempotent Replay
                </span>
              )}
              <span className="tabular-nums font-mono text-[12px] text-[#646B65]">
                {result.latency_ms.toFixed(2)} ms · {result.policy_version}
              </span>
            </div>

            <button
              type="button"
              onClick={() => onInspectAudit(result.audit_id)}
              className="inline-flex items-center gap-1 rounded border border-[#D4D1C8] bg-white px-3 py-1.5 text-[12px] font-medium text-[#181C19] hover:bg-[#FAF9F6]"
            >
              Inspect in Violation Details
              <ArrowUpRight className="h-3.5 w-3.5" />
            </button>
          </div>

          <p className="text-[13px] text-[#373D38]">{result.assessment_note}</p>

          <div className="space-y-2">
            {result.rule_results.map((rule) => (
              <div
                key={rule.rule_id}
                className="rounded-md border border-[#E5E3DC] bg-[#FAF9F6] p-3.5"
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="font-mono text-[11.5px] font-semibold text-[#181C19]">
                      {rule.rule_id}
                    </span>
                    <span className="text-[13px] font-medium text-[#181C19]">
                      {rule.rule_name}
                    </span>
                  </div>
                  <div className="flex items-center gap-2">
                    <SeverityBadge severity={rule.severity} />
                    <CheckOutcomeBadge outcome={rule.outcome} />
                  </div>
                </div>

                <p className="mt-1.5 text-[12.5px] text-[#373D38]">{rule.explanation}</p>
                {rule.indeterminate_reason && (
                  <p className="mt-1 text-[12px] text-[#846123]">
                    Reason: {rule.indeterminate_reason}
                  </p>
                )}

                {rule.evidence.length > 0 && (
                  <div className="mt-2.5 space-y-1.5">
                    {rule.evidence.map((ev, idx) => (
                      <div
                        key={`${rule.rule_id}-${ev.turn_id}-${idx}`}
                        className="rounded border border-[#E5E3DC] bg-white px-3 py-2 text-[12px]"
                      >
                        <div className="flex flex-wrap items-center gap-2 text-[#646B65]">
                          <span className="font-mono font-semibold text-[#181C19]">
                            {ev.turn_id}
                          </span>
                          <span className="uppercase">{ev.speaker}</span>
                          {ev.timestamp_sec !== null && (
                            <span className="tabular-nums font-mono">{ev.timestamp_sec}s</span>
                          )}
                          <span className="font-mono text-[11px] text-[#8A918B]">
                            {ev.matched_criterion}
                          </span>
                        </div>
                        <div className="mt-1 font-mono text-[12px] text-[#181C19]">
                          {ev.masked_excerpt}
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            ))}
          </div>

          <DisclaimerBanner disclaimer={result.compliance_disclaimer} />
        </div>
      )}
    </div>
  );
};
